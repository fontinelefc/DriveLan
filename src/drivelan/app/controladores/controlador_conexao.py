"""Conexão do app com o serviço e tela "serviço indisponível" (FSD 12.2 e 23.8).

Ciclo:

1. `GET /local/v1/estado`. Sem resposta, resposta fora do formato ou `pronto: false` → tela
   "serviço indisponível" e nova tentativa em 5 segundos.
2. Com o serviço pronto, abre o WebSocket de eventos `GET /local/v1/eventos` (só com a identidade
   do usuário do SO, permitido pela seção 23.8) e emite `conectado(estado)`: a partir daí, o
   `ControladorSessao` decide a tela (login, desbloqueio...).
3. As mensagens do WebSocket viram `PonteAssincrona.evento_recebido`. Quando o WebSocket fecha
   (serviço parado), emite `desconectado` e volta ao passo 1.

O WebSocket deste processo também mantém viva a sessão de conta do app (FSD 15.5).

Ao conectar, os erros guardados na contingência do app são enviados ao serviço (FSD 19.1.5).
"""

import json
from enum import StrEnum

import aiohttp
from PySide6.QtCore import QObject, QTimer, Signal

from drivelan.app.log_app import LogApp
from drivelan.app.ponte_assincrona import PonteAssincrona, TarefaPonte
from drivelan.app.telas.janela_principal import JanelaPrincipal
from drivelan.comum.canal_local import ClienteCanalLocal, EstadoServico, ServicoIndisponivel
from drivelan.comum.protocolo import MensagemEvento

INTERVALO_NOVA_TENTATIVA_MS = 5_000
"""Nova tentativa automática a cada 5 segundos (FSD 12.2)."""


class SituacaoConexao(StrEnum):
    CARREGANDO = "carregando"
    INDISPONIVEL = "indisponivel"
    CONECTADO = "conectado"


class ServicoNaoPronto(ServicoIndisponivel):
    """O serviço respondeu, mas ainda não terminou a inicialização (FSD 6.1)."""


async def consultar_estado(cliente: ClienteCanalLocal) -> EstadoServico:
    estado = await cliente.obter_estado()
    if not estado.pronto:
        raise ServicoNaoPronto("serviço iniciando")
    return estado


async def abrir_eventos(cliente: ClienteCanalLocal) -> aiohttp.ClientWebSocketResponse:
    return await cliente.abrir_eventos()


class ControladorConexao(QObject):
    situacao_mudou = Signal(str)
    conectado = Signal(object)
    """`EstadoServico` do serviço que acabou de conectar."""
    desconectado = Signal()

    def __init__(
        self,
        ponte: PonteAssincrona,
        janela: JanelaPrincipal,
        log: LogApp | None = None,
        *,
        intervalo_ms: int = INTERVALO_NOVA_TENTATIVA_MS,
    ) -> None:
        super().__init__()
        self._ponte = ponte
        self._janela = janela
        self._log = log
        self._situacao = SituacaoConexao.CARREGANDO
        self._tarefa: TarefaPonte | None = None
        self._parado = False
        self._temporizador = QTimer(self)
        self._temporizador.setSingleShot(True)
        self._temporizador.setInterval(intervalo_ms)
        self._temporizador.timeout.connect(self._consultar)

    @property
    def situacao(self) -> SituacaoConexao:
        return self._situacao

    def iniciar(self) -> None:
        self._parado = False
        self._janela.mostrar_carregando()
        self._consultar()

    def parar(self) -> None:
        self._parado = True
        self._temporizador.stop()
        if self._tarefa is not None:
            self._tarefa.cancelar()
            self._tarefa = None

    # ------------------------------------------------------------ ciclo

    def _executar(self, tarefa: TarefaPonte) -> TarefaPonte:
        self._tarefa = tarefa
        tarefa.falhou.connect(self._ao_perder_servico)
        return tarefa

    def _consultar(self) -> None:
        if self._parado:
            return
        self._executar(self._ponte.executar(consultar_estado)).concluida.connect(
            self._ao_receber_estado
        )

    def _ao_receber_estado(self, estado: EstadoServico) -> None:
        if self._parado:
            return
        tarefa = self._executar(self._ponte.executar(abrir_eventos))
        tarefa.concluida.connect(lambda ws: self._ao_abrir_eventos(estado, ws))

    def _ao_abrir_eventos(self, estado: EstadoServico, ws: aiohttp.ClientWebSocketResponse) -> None:
        if self._parado:
            return
        self._mudar(SituacaoConexao.CONECTADO)
        self.conectado.emit(estado)
        if self._log is not None:
            self._log.enviar_contingencia()
        tarefa = self._executar(self._ponte.executar(lambda _cliente: self._ler_eventos(ws)))
        tarefa.concluida.connect(lambda _resultado: self._ao_perder_servico(None))

    async def _ler_eventos(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        """Repassa as mensagens até o WebSocket fechar; mensagens fora do formato são ignoradas."""
        try:
            async for mensagem in ws:
                if mensagem.type is aiohttp.WSMsgType.TEXT:
                    try:
                        evento = MensagemEvento.de_json(json.loads(mensagem.data))
                    except ValueError:
                        continue
                    self._ponte.publicar(evento)
                elif mensagem.type is aiohttp.WSMsgType.ERROR:
                    break
        finally:
            await ws.close()

    def _ao_perder_servico(self, _erro: object) -> None:
        if self._parado:
            return
        estava_conectado = self._situacao is SituacaoConexao.CONECTADO
        self._janela.mostrar_servico_indisponivel()
        self._mudar(SituacaoConexao.INDISPONIVEL)
        if estava_conectado:
            self.desconectado.emit()
        self._temporizador.start()

    def _mudar(self, situacao: SituacaoConexao) -> None:
        self._situacao = situacao
        self.situacao_mudou.emit(situacao.value)
