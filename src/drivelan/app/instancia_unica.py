"""Instância única do app por usuário do SO (FSD 5.2).

Na inicialização, o app tenta conectar a um `QLocalServer` de nome exclusivo do usuário do SO
(`drivelan-app-<SID ou UID>`). Se já houver uma instância, envia a ela o pedido "mostrar janela" e
encerra; a instância existente traz a janela para frente.

Segurança: no Linux, o servidor fica dentro de `$XDG_RUNTIME_DIR` (pasta privada do usuário,
0700), para que outro usuário não consiga ocupar o nome antes em `/tmp`. Nos dois sistemas, o
acesso é restrito ao próprio usuário (`UserAccessOption`).

Desenvolvimento: com `--servico-local`, o nome ganha o sufixo `-dev-<hash>` do endereço, para que
dois apps apontados para serviços diferentes (dono e cliente, FSD 4.1) rodem juntos.
"""

import hashlib
import os
import sys
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtNetwork import QLocalServer, QLocalSocket

PEDIDO_MOSTRAR = b"mostrar\n"
ESPERA_CONEXAO_MS = 500
"""Espera curta, feita na partida, antes de a janela existir."""


def identificador_usuario_so() -> str:
    """UID em texto (Linux) ou SID (Windows), o mesmo formato de `so_usuario` (FSD 11.2)."""
    if sys.platform == "win32":
        import win32api
        import win32security

        token = win32security.OpenProcessToken(
            win32api.GetCurrentProcess(), win32security.TOKEN_QUERY
        )
        sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
        return str(win32security.ConvertSidToStringSid(sid))
    return str(os.getuid())


def nome_instancia(endereco_dev: str | None = None, *, usuario_so: str | None = None) -> str:
    """Nome do servidor local da instância única (FSD 5.2)."""
    nome = f"drivelan-app-{usuario_so or identificador_usuario_so()}"
    if endereco_dev is not None:
        nome += "-dev-" + hashlib.sha256(endereco_dev.encode("utf-8")).hexdigest()[:12]
    execucao = os.environ.get("XDG_RUNTIME_DIR")
    if sys.platform != "win32" and execucao and Path(execucao).is_dir():
        return str(Path(execucao) / nome)
    return nome


class InstanciaUnica(QObject):
    """Garante uma instância por usuário do SO; emite `mostrar_janela` a cada pedido recebido."""

    mostrar_janela = Signal()

    def __init__(self, nome: str) -> None:
        super().__init__()
        self._nome = nome
        self._servidor = QLocalServer(self)
        self._servidor.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._servidor.newConnection.connect(self._nova_conexao)

    @property
    def nome(self) -> str:
        return self._nome

    def avisar_existente(self) -> bool:
        """Se já houver instância, envia "mostrar janela" e devolve `True`."""
        socket = QLocalSocket()
        socket.connectToServer(self._nome)
        if not socket.waitForConnected(ESPERA_CONEXAO_MS):
            return False
        socket.write(PEDIDO_MOSTRAR)
        socket.flush()
        socket.waitForBytesWritten(ESPERA_CONEXAO_MS)
        socket.disconnectFromServer()
        return True

    def iniciar(self) -> bool:
        """Assume a instância única. Devolve `False` se outra instância já estava rodando.

        Um servidor que sobrou de uma queda (ninguém respondendo) é removido antes de escutar.
        """
        if self.avisar_existente():
            return False
        QLocalServer.removeServer(self._nome)
        if not self._servidor.listen(self._nome):
            raise OSError(f"instância única indisponível: {self._servidor.errorString()}")
        return True

    def parar(self) -> None:
        self._servidor.close()

    @Slot()
    def _nova_conexao(self) -> None:
        while (conexao := self._servidor.nextPendingConnection()) is not None:
            conexao.readyRead.connect(self._ler)
            conexao.disconnected.connect(conexao.deleteLater)
            if conexao.bytesAvailable():
                self._ler_de(conexao)

    @Slot()
    def _ler(self) -> None:
        conexao = self.sender()
        if isinstance(conexao, QLocalSocket):
            self._ler_de(conexao)

    def _ler_de(self, conexao: QLocalSocket) -> None:
        if PEDIDO_MOSTRAR.strip() in bytes(conexao.readAll().data()):
            self.mostrar_janela.emit()
