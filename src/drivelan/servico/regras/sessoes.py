"""Sessões locais de conta (FSD 15.3, 15.5 e 14.4), mantidas **só em memória**.

- O login devolve um token de 32 bytes aleatórios (base64url). O serviço guarda apenas o SHA-256
  do token; o valor fica só na memória do app.
- A sessão fica vinculada à conta, ao usuário do SO e ao processo do app (PID + horário de criação,
  para que um PID reaproveitado não herde a sessão). Ela **não** fica presa a uma conexão.
- A cada pedido, o token precisa vir do mesmo usuário do SO e do mesmo processo. Caso contrário, o
  pedido é recusado com `401 sessao_invalida` e o caso vai para o log de erros como acesso
  inválido (FSD 15.5 e 19.1.1), sem o token.
- Uma conta tem no máximo uma sessão no computador (14.4), e um processo do app tem no máximo uma
  sessão: um novo login encerra a anterior.
- A sessão termina quando o processo do app termina ou quando o WebSocket de eventos desse processo
  fica fechado por mais de 60 segundos. Fechar uma conexão HTTP nunca encerra a sessão.

O gerenciador vive no laço `asyncio` do serviço; nenhuma função aqui bloqueia.
"""

import base64
import hashlib
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from drivelan.comum.contas import MotivoSessaoEncerrada, mensagem_sessao_terminou
from drivelan.comum.protocolo import CodigoErro
from drivelan.servico.log_erros import LogErros, origem_de
from drivelan.servico.plataforma import IdentidadeCliente, processo_ainda_existe
from drivelan.servico.regras.erros import ErroRegra

ORIGEM_LOG = origem_de(__name__)

BYTES_TOKEN = 32
TEMPO_MAXIMO_SEM_EVENTOS = 60.0
"""Segundos com o WebSocket de eventos do processo fechado até a sessão terminar (FSD 15.5)."""

INTERVALO_VERIFICACAO = 10.0
"""A tarefa periódica confere processos e WebSockets a cada 10 segundos."""

MOTIVOS_NOTIFICADOS = frozenset(
    {
        MotivoSessaoEncerrada.OUTRA_SESSAO,
        MotivoSessaoEncerrada.CONTA_BLOQUEADA,
        MotivoSessaoEncerrada.EXPIRADA,
    }
)
"""Motivos avisados ao app pelo evento `sessao_encerrada`; os demais partem do próprio app."""

type Notificador = Callable[[IdentidadeCliente, MotivoSessaoEncerrada], None]


class SessaoInvalida(ErroRegra):
    """Token ausente, desconhecido, encerrado ou de outro usuário do SO ou processo."""

    def __init__(self) -> None:
        super().__init__(CodigoErro.SESSAO_INVALIDA, mensagem_sessao_terminou())


@dataclass(frozen=True, slots=True)
class DadosConta:
    """O que a sessão guarda da conta (atualizado quando o nome ou o PIN mudam)."""

    conta_id: int
    conta_uuid: str
    identidade_id: int
    nome: str
    host: str
    pin_temporario: bool


@dataclass(slots=True)
class Sessao:
    conta: DadosConta
    cliente: IdentidadeCliente
    hash_token: str
    eventos_fechados_desde: float | None = field(default=None)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("ascii", errors="replace")).hexdigest()


def gerar_token() -> str:
    """32 bytes aleatórios em base64url, sem preenchimento (FSD 15.1)."""
    return base64.urlsafe_b64encode(secrets.token_bytes(BYTES_TOKEN)).rstrip(b"=").decode("ascii")


class GerenciadorSessoes:
    def __init__(
        self,
        log: LogErros,
        *,
        relogio: Callable[[], float] = time.monotonic,
        processo_existe: Callable[[IdentidadeCliente], bool] = processo_ainda_existe,
    ) -> None:
        self._log = log
        self._relogio = relogio
        self._processo_existe = processo_existe
        self._por_hash: dict[str, Sessao] = {}
        self._eventos_abertos: Callable[[IdentidadeCliente], bool] = lambda _cliente: False
        self._notificar: Notificador = lambda _cliente, _motivo: None

    def __len__(self) -> int:
        return len(self._por_hash)

    def ligar_eventos(
        self, eventos_abertos: Callable[[IdentidadeCliente], bool], notificar: Notificador
    ) -> None:
        """Liga o gerenciador ao registro de WebSockets do canal local."""
        self._eventos_abertos = eventos_abertos
        self._notificar = notificar

    # ------------------------------------------------------------ criação e validação

    def criar(self, conta: DadosConta, cliente: IdentidadeCliente) -> str:
        """Abre a sessão e devolve o token. Encerra a sessão anterior da conta e a do processo."""
        for sessao in list(self._por_hash.values()):
            if sessao.cliente == cliente:
                self._remover(sessao, MotivoSessaoEncerrada.SAIU)
            elif sessao.conta.conta_id == conta.conta_id:
                self._remover(sessao, MotivoSessaoEncerrada.OUTRA_SESSAO)
        token = gerar_token()
        sessao = Sessao(conta, cliente, _hash_token(token))
        if not self._eventos_abertos(cliente):
            sessao.eventos_fechados_desde = self._relogio()
        self._por_hash[sessao.hash_token] = sessao
        return token

    def validar(self, token: str | None, cliente: IdentidadeCliente) -> Sessao:
        """Sessão do token, se for do mesmo usuário do SO e do mesmo processo (FSD 15.5)."""
        if not token:
            raise SessaoInvalida()
        sessao = self._por_hash.get(_hash_token(token))
        if sessao is None:
            raise SessaoInvalida()
        if sessao.cliente != cliente:
            self._log.erro(
                ORIGEM_LOG,
                "Sessão local apresentada por outro usuário do SO ou processo",
                {
                    "usuario_so": cliente.usuario_so,
                    "pid": cliente.pid,
                    "usuario_so_esperado": sessao.cliente.usuario_so,
                    "pid_esperado": sessao.cliente.pid,
                },
            )
            raise SessaoInvalida()
        return sessao

    def da_conta(self, conta_id: int) -> list[Sessao]:
        return [s for s in self._por_hash.values() if s.conta.conta_id == conta_id]

    # ------------------------------------------------------------ alterações

    def atualizar_conta(
        self, conta_id: int, *, nome: str | None = None, pin_trocado: bool = False
    ) -> None:
        """Novo nome ou fim da exigência de troca de PIN refletidos nas sessões da conta."""
        for sessao in self.da_conta(conta_id):
            sessao.conta = replace(
                sessao.conta,
                nome=nome if nome is not None else sessao.conta.nome,
                pin_temporario=sessao.conta.pin_temporario and not pin_trocado,
            )

    def encerrar(self, sessao: Sessao, motivo: MotivoSessaoEncerrada) -> None:
        if self._por_hash.get(sessao.hash_token) is sessao:
            self._remover(sessao, motivo)

    def encerrar_da_conta(self, conta_id: int, motivo: MotivoSessaoEncerrada) -> int:
        sessoes = self.da_conta(conta_id)
        for sessao in sessoes:
            self._remover(sessao, motivo)
        return len(sessoes)

    def _remover(self, sessao: Sessao, motivo: MotivoSessaoEncerrada) -> None:
        self._por_hash.pop(sessao.hash_token, None)
        if motivo in MOTIVOS_NOTIFICADOS:
            self._notificar(sessao.cliente, motivo)

    # ------------------------------------------------------------ WebSocket e processo

    def ao_abrir_eventos(self, cliente: IdentidadeCliente) -> None:
        for sessao in self._por_hash.values():
            if sessao.cliente == cliente:
                sessao.eventos_fechados_desde = None

    def ao_fechar_eventos(self, cliente: IdentidadeCliente) -> None:
        if self._eventos_abertos(cliente):
            return  # outro WebSocket do mesmo processo continua aberto
        agora = self._relogio()
        for sessao in self._por_hash.values():
            if sessao.cliente == cliente and sessao.eventos_fechados_desde is None:
                sessao.eventos_fechados_desde = agora

    def verificar_expiradas(self) -> int:
        """Encerra as sessões de processos terminados ou sem WebSocket há mais de 60 s."""
        agora = self._relogio()
        encerradas = 0
        for sessao in list(self._por_hash.values()):
            if not self._processo_existe(sessao.cliente):
                self._remover(sessao, MotivoSessaoEncerrada.SAIU)
                encerradas += 1
                continue
            if self._eventos_abertos(sessao.cliente):
                sessao.eventos_fechados_desde = None
                continue
            if sessao.eventos_fechados_desde is None:
                sessao.eventos_fechados_desde = agora
            elif agora - sessao.eventos_fechados_desde > TEMPO_MAXIMO_SEM_EVENTOS:
                self._remover(sessao, MotivoSessaoEncerrada.EXPIRADA)
                encerradas += 1
        return encerradas
