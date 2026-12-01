"""Erros do app: envio ao log do serviço e contingência local (FSD 19.1.1, 19.1.2 e 19.1.5).

O app não tem log próprio: os erros vão ao serviço pela rota `POST /local/v1/app/erros`, que os
grava com a origem `app` e o usuário do SO. Se o serviço não responder, o registro vai para
`log-contingencia/AAAA-MM-DD.log` na pasta de dados do usuário (uma linha JSON por erro) e é
enviado quando o canal voltar; o arquivo é apagado em seguida.

Toda gravação e leitura de arquivo acontece no laço da ponte, por `asyncio.to_thread`, nunca na
thread da interface. Os erros chegam de qualquer thread (`sys.excepthook`, `threading.excepthook`
e tarefas da ponte) e são repassados à thread da interface por um sinal antes de ir para a ponte.

Segurança: o registro leva só a mensagem fixa, o módulo e a pilha sem variáveis locais (FSD 24.5).
"""

import asyncio
import json
import os
import sys
import threading
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from types import TracebackType
from typing import Any, TextIO

from PySide6.QtCore import QObject, Signal, Slot

from drivelan.app.ponte_assincrona import PonteAssincrona
from drivelan.comum.canal_local import ClienteCanalLocal, ErroCanalLocal, ServicoIndisponivel
from drivelan.comum.diretorios import criar_diretorio_privado
from drivelan.comum.protocolo import agora_utc, formatar_data_iso, gerar_codigo_log

ROTA_ERROS = "app/erros"
MENSAGEM_ERRO_INESPERADO = "Erro inesperado no app"
LOTE_ENVIO = 100
"""Registros por pedido (o serviço aceita até 100)."""
LIMITE_PILHA = 16_000
LIMITE_MODULO = 200
SUFIXO_ENVIANDO = ".enviando"
_MODO_ARQUIVO = 0o600


@dataclass(frozen=True, slots=True)
class RegistroErroApp:
    """Um erro do app no formato da rota `app/erros`."""

    ocorrido_em: str
    nivel: str
    modulo: str
    mensagem: str
    pilha: str | None
    codigo: str

    def para_json(self) -> dict[str, Any]:
        return {
            "ocorrido_em": self.ocorrido_em,
            "nivel": self.nivel,
            "modulo": self.modulo,
            "mensagem": self.mensagem,
            "pilha": self.pilha,
            "codigo": self.codigo,
        }


def _modulo_da_pilha(rastro: TracebackType | None) -> str:
    """Módulo do quadro mais interno (`drivelan.app.x` → `app.x`)."""
    nome = "app"
    while rastro is not None:
        nome = str(rastro.tb_frame.f_globals.get("__name__", nome))
        rastro = rastro.tb_next
    return nome.removeprefix("drivelan.")[:LIMITE_MODULO] or "app"


def criar_registro(excecao: BaseException, *, nivel: str = "ERRO") -> RegistroErroApp:
    """Registro de um erro inesperado, com código curto novo (FSD 19.1.4)."""
    pilha = "".join(traceback.format_exception(excecao))
    if len(pilha) > LIMITE_PILHA:
        pilha = pilha[-LIMITE_PILHA:]  # o fim da pilha é o que localiza o erro
    return RegistroErroApp(
        ocorrido_em=formatar_data_iso(agora_utc()),
        nivel=nivel,
        modulo=_modulo_da_pilha(excecao.__traceback__),
        mensagem=MENSAGEM_ERRO_INESPERADO,
        pilha=pilha,
        codigo=gerar_codigo_log(),
    )


# ---------------------------------------------------------------- contingência em arquivo


class Contingencia:
    """Arquivos `log-contingencia/AAAA-MM-DD.log` (JSON Lines). Métodos síncronos, de disco.

    Uma trava evita que um erro novo seja gravado no arquivo enquanto ele é enviado: antes do
    envio, o arquivo é renomeado para `<nome>.enviando`; os erros novos vão para um arquivo novo.
    """

    def __init__(self, pasta: Path, *, hoje: Callable[[], date] = date.today) -> None:
        self._pasta = pasta
        self._hoje = hoje
        self._trava = threading.Lock()

    @property
    def pasta(self) -> Path:
        return self._pasta

    def gravar(self, registro: RegistroErroApp) -> None:
        linha = json.dumps(registro.para_json(), ensure_ascii=False) + "\n"
        with self._trava:
            criar_diretorio_privado(self._pasta)
            arquivo = self._pasta / f"{self._hoje():%Y-%m-%d}.log"
            descritor = os.open(arquivo, os.O_WRONLY | os.O_CREAT | os.O_APPEND, _MODO_ARQUIVO)
            with os.fdopen(descritor, "a", encoding="utf-8") as saida:
                saida.write(linha)

    def separar_para_envio(self) -> list[Path]:
        """Renomeia os arquivos pendentes para `.enviando` e devolve todos, do mais antigo."""
        with self._trava:
            if not self._pasta.is_dir():
                return []
            for arquivo in self._pasta.glob("*.log"):
                destino = arquivo.with_name(arquivo.name + SUFIXO_ENVIANDO)
                if destino.exists():
                    # Sobrou de um envio interrompido: junta antes de renomear.
                    with destino.open("a", encoding="utf-8") as saida:
                        saida.write(arquivo.read_text(encoding="utf-8"))
                    arquivo.unlink()
                else:
                    arquivo.rename(destino)
            return sorted(self._pasta.glob(f"*.log{SUFIXO_ENVIANDO}"))

    @staticmethod
    def ler(arquivo: Path) -> list[dict[str, Any]]:
        """Registros válidos do arquivo (linhas corrompidas são ignoradas)."""
        registros: list[dict[str, Any]] = []
        for linha in arquivo.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                objeto = json.loads(linha)
            except json.JSONDecodeError:
                continue
            if isinstance(objeto, dict):
                registros.append(objeto)
        return registros


# ---------------------------------------------------------------- envio pela ponte


class LogApp(QObject):
    """Recebe erros do app de qualquer thread e os envia ao serviço (ou guarda na contingência)."""

    registro_tratado = Signal(object)
    """`RegistroErroApp` depois de enviado ou guardado (usado nos testes)."""
    contingencia_enviada = Signal(int)
    """Quantidade de registros da contingência entregues ao serviço."""
    _erro_recebido = Signal(object)

    def __init__(
        self, ponte: PonteAssincrona, contingencia: Contingencia, *, saida: TextIO | None = None
    ) -> None:
        super().__init__()
        self._ponte = ponte
        self._contingencia = contingencia
        self._saida = saida if saida is not None else sys.stderr
        self._erro_recebido.connect(self._enviar)
        ponte.erro_inesperado.connect(self.registrar_excecao)

    def registrar_excecao(self, excecao: BaseException) -> str:
        """Registra um erro inesperado e devolve o código curto (de qualquer thread)."""
        registro = criar_registro(excecao)
        self._erro_recebido.emit(registro)
        return registro.codigo

    @Slot(object)
    def _enviar(self, registro: RegistroErroApp) -> None:
        tarefa = self._ponte.executar(lambda cliente: self._enviar_ou_guardar(cliente, registro))
        tarefa.concluida.connect(self.registro_tratado)

    async def _enviar_ou_guardar(
        self, cliente: ClienteCanalLocal, registro: RegistroErroApp
    ) -> RegistroErroApp:
        try:
            await cliente.pedir_json("POST", ROTA_ERROS, json={"registros": [registro.para_json()]})
        except ServicoIndisponivel:
            await asyncio.to_thread(self._guardar, registro)
        except ErroCanalLocal:
            # O serviço recusou o formato: guardar de novo só repetiria a recusa.
            self._escrever_saida(registro)
        return registro

    def _guardar(self, registro: RegistroErroApp) -> None:
        try:
            self._contingencia.gravar(registro)
        except OSError:
            self._escrever_saida(registro)  # último recurso: a saída de erro padrão

    def _escrever_saida(self, registro: RegistroErroApp) -> None:
        try:
            self._saida.write(json.dumps(registro.para_json(), ensure_ascii=False) + "\n")
            self._saida.flush()
        except (OSError, ValueError):
            pass

    # ------------------------------------------------------------ contingência

    def enviar_contingencia(self) -> None:
        """Envia os registros guardados (chamado quando o canal volta, FSD 19.1.5)."""
        tarefa = self._ponte.executar(self._enviar_contingencia)
        tarefa.concluida.connect(self._ao_enviar_contingencia)

    @Slot(object)
    def _ao_enviar_contingencia(self, quantidade: object) -> None:
        self.contingencia_enviada.emit(int(quantidade) if isinstance(quantidade, int) else 0)

    async def _enviar_contingencia(self, cliente: ClienteCanalLocal) -> int:
        enviados = 0
        for arquivo in await asyncio.to_thread(self._contingencia.separar_para_envio):
            registros = await asyncio.to_thread(Contingencia.ler, arquivo)
            for inicio in range(0, len(registros), LOTE_ENVIO):
                lote = registros[inicio : inicio + LOTE_ENVIO]
                try:
                    await cliente.pedir_json("POST", ROTA_ERROS, json={"registros": lote})
                except ServicoIndisponivel:
                    return enviados  # o arquivo `.enviando` fica para a próxima vez
                except ErroCanalLocal:
                    continue  # lote recusado pelo formato: não adianta reenviar
                enviados += len(lote)
            await asyncio.to_thread(arquivo.unlink, missing_ok=True)
        return enviados


# ---------------------------------------------------------------- ganchos do Python


def instalar_ganchos(log: LogApp) -> None:
    """Exceções não tratadas (inclusive nos slots do Qt e em outras threads) vão para o log."""
    gancho_anterior = sys.excepthook

    def _gancho(
        tipo: type[BaseException], valor: BaseException, rastro: TracebackType | None
    ) -> None:
        if not issubclass(tipo, KeyboardInterrupt):
            log.registrar_excecao(valor)
        gancho_anterior(tipo, valor, rastro)

    def _gancho_thread(argumentos: threading.ExceptHookArgs) -> None:
        if argumentos.exc_value is not None:
            log.registrar_excecao(argumentos.exc_value)

    sys.excepthook = _gancho
    threading.excepthook = _gancho_thread
