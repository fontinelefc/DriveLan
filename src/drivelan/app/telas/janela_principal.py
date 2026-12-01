"""Janela principal do app (FSD 12.1 e 12.2).

Sem moldura do sistema: barra de título própria de 38 px e bordas de redimensionamento. Mínimo
800 × 600, tamanho inicial 1200 × 800. Barra lateral (240/64 px), área central e espaço para o
painel direito de 320 px (oculto até a Fase 16).

Telas de espera (carregando, serviço indisponível) e de autenticação (login, cadastro, troca
obrigatória de PIN e desbloqueio) ocupam a área toda, sem barra lateral; as telas da conta logada
mostram a barra lateral.

É só exibição (FSD 5.4): o controller escolhe o que mostrar pelos métodos `mostrar_*` e decide o
que o botão fechar faz (`definir_ao_fechar`).
"""

import sys
from collections.abc import Callable
from enum import StrEnum
from typing import Any

from PySide6.QtCore import QByteArray, QEvent, Qt, Signal
from PySide6.QtGui import QCloseEvent, QResizeEvent, QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from drivelan.app.componentes.barra_lateral import BarraLateral
from drivelan.app.componentes.barra_titulo import BarraTitulo
from drivelan.app.componentes.estados_lista import EstadoCarregando, EstadoServicoIndisponivel
from drivelan.app.componentes.formulario import TipoMensagem
from drivelan.app.componentes.moldura_janela import MolduraJanela
from drivelan.app.telas.dialogo_excluir_conta import DialogoExcluirConta
from drivelan.app.telas.painel_inicio import PainelInicio
from drivelan.app.telas.tela_cadastro import TelaCadastro
from drivelan.app.telas.tela_configuracoes_usuario import TelaConfiguracoesUsuario
from drivelan.app.telas.tela_desbloqueio import TelaDesbloqueio
from drivelan.app.telas.tela_login import TelaLogin
from drivelan.app.telas.tela_troca_pin import TelaTrocaPin

LARGURA_MINIMA, ALTURA_MINIMA = 800, 600
LARGURA_INICIAL, ALTURA_INICIAL = 1200, 800
LARGURA_PAINEL_DIREITO = 320
LARGURA_RECOLHER_AUTOMATICO = 960
"""Abaixo desta largura, a barra lateral recolhe sozinha."""

ITEM_INICIO = "inicio"
ITEM_CONFIGURACOES_USUARIO = "configuracoes_usuario"
ITENS_ATIVOS = {ITEM_INICIO, ITEM_CONFIGURACOES_USUARIO}
"""Itens da barra lateral com tela construída até a Fase 7."""


class Tela(StrEnum):
    CARREGANDO = "carregando"
    SERVICO_INDISPONIVEL = "servico_indisponivel"
    LOGIN = "login"
    CADASTRO = "cadastro"
    TROCA_PIN = "troca_pin"
    DESBLOQUEIO = "desbloqueio"
    INICIO = "inicio"
    CONFIGURACOES_USUARIO = "configuracoes_usuario"


TELAS_DA_CONTA = {Tela.INICIO, Tela.CONFIGURACOES_USUARIO}
"""Telas que mostram a barra lateral (conta logada)."""

_ITEM_DA_TELA = {Tela.INICIO: ITEM_INICIO, Tela.CONFIGURACOES_USUARIO: ITEM_CONFIGURACOES_USUARIO}


class JanelaPrincipal(QWidget):
    fechada_de_vez = Signal()
    """O botão fechar encerrou a janela (sem sessão em segundo plano): o app deve sair."""

    def __init__(self) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setObjectName("janelaPrincipal")
        self.setWindowTitle(self.tr("DriveLan"))
        self.setMinimumSize(LARGURA_MINIMA, ALTURA_MINIMA)
        self.resize(LARGURA_INICIAL, ALTURA_INICIAL)
        self.setMouseTracking(True)
        self._ao_fechar: Callable[[], bool] | None = None

        self.barra_titulo = BarraTitulo(self.tr("DriveLan"), self)
        self.barra_titulo.minimizar_pedido.connect(self.showMinimized)
        self.barra_titulo.maximizar_pedido.connect(self.alternar_maximizada)
        self.barra_titulo.fechar_pedido.connect(self.close)

        self.barra_lateral = BarraLateral(self)
        self.barra_lateral.ativar_itens(ITENS_ATIVOS)
        self.carregando = EstadoCarregando(self)
        self.servico_indisponivel = EstadoServicoIndisponivel(self)
        self.tela_login = TelaLogin(self)
        self.tela_cadastro = TelaCadastro(self)
        self.tela_troca_pin = TelaTrocaPin(self)
        self.tela_desbloqueio = TelaDesbloqueio(self)
        self.painel_inicio = PainelInicio(self)
        self.configuracoes_usuario = TelaConfiguracoesUsuario(self)
        self.central = QStackedWidget(self)
        self.central.setObjectName("areaCentral")
        self._telas: dict[Tela, QWidget] = {
            Tela.CARREGANDO: self.carregando,
            Tela.SERVICO_INDISPONIVEL: self.servico_indisponivel,
            Tela.LOGIN: self.tela_login,
            Tela.CADASTRO: self.tela_cadastro,
            Tela.TROCA_PIN: self.tela_troca_pin,
            Tela.DESBLOQUEIO: self.tela_desbloqueio,
            Tela.INICIO: self.painel_inicio,
            Tela.CONFIGURACOES_USUARIO: self.configuracoes_usuario,
        }
        for widget in self._telas.values():
            self.central.addWidget(widget)

        self.painel_direito = QFrame(self)
        self.painel_direito.setObjectName("painelDireito")
        self.painel_direito.setFixedWidth(LARGURA_PAINEL_DIREITO)
        self.painel_direito.hide()

        corpo = QHBoxLayout()
        corpo.setContentsMargins(0, 0, 0, 0)
        corpo.setSpacing(0)
        corpo.addWidget(self.barra_lateral)
        corpo.addWidget(self.central, 1)
        corpo.addWidget(self.painel_direito)

        disposicao = QVBoxLayout(self)
        disposicao.setContentsMargins(0, 0, 0, 0)
        disposicao.setSpacing(0)
        disposicao.addWidget(self.barra_titulo)
        disposicao.addLayout(corpo, 1)

        self.dialogo_excluir_conta = DialogoExcluirConta(self)

        self._moldura = MolduraJanela(self)
        aplicacao = QApplication.instance()
        if aplicacao is not None:
            aplicacao.installEventFilter(self._moldura)
        self.mostrar_carregando()

    # ------------------------------------------------------------ telas

    @property
    def tela_atual(self) -> Tela:
        atual = self.central.currentWidget()
        return next(tela for tela, widget in self._telas.items() if widget is atual)

    def _mostrar(self, tela: Tela) -> None:
        if tela not in TELAS_DA_CONTA:
            self.dialogo_excluir_conta.fechar()
        self.central.setCurrentWidget(self._telas[tela])
        self.barra_lateral.setVisible(tela in TELAS_DA_CONTA)
        self.barra_lateral.marcar_atual(_ITEM_DA_TELA.get(tela))

    def mostrar_carregando(self) -> None:
        self._mostrar(Tela.CARREGANDO)

    def mostrar_servico_indisponivel(self) -> None:
        self._mostrar(Tela.SERVICO_INDISPONIVEL)

    def mostrar_login(
        self,
        mensagem: str | None = None,
        tipo: TipoMensagem = TipoMensagem.ERRO,
        *,
        nome: str | None = None,
    ) -> None:
        self.tela_login.preparar(nome)
        self.tela_login.definir_mensagem(mensagem, tipo)
        self._mostrar(Tela.LOGIN)

    def mostrar_cadastro(self) -> None:
        self.tela_cadastro.preparar()
        self._mostrar(Tela.CADASTRO)

    def mostrar_troca_pin(self) -> None:
        self.tela_troca_pin.preparar()
        self._mostrar(Tela.TROCA_PIN)

    def mostrar_desbloqueio(self, nome_conta: str) -> None:
        self.tela_desbloqueio.preparar(nome_conta)
        self._mostrar(Tela.DESBLOQUEIO)

    def mostrar_inicio(self, nome_conta: str, host: str) -> None:
        self.painel_inicio.definir_conta(nome_conta, host)
        self._mostrar(Tela.INICIO)

    def mostrar_configuracoes_usuario(self, nome_conta: str) -> None:
        self.configuracoes_usuario.preparar(nome_conta)
        self._mostrar(Tela.CONFIGURACOES_USUARIO)

    # ------------------------------------------------------------ janela

    def definir_ao_fechar(self, decidir: Callable[[], bool] | None) -> None:
        """`decidir()` devolve `True` para só ocultar a janela (sessão mantida, FSD 15.3)."""
        self._ao_fechar = decidir

    def closeEvent(self, evento: QCloseEvent) -> None:
        if self._ao_fechar is not None and self._ao_fechar():
            evento.ignore()
            self.hide()
            return
        super().closeEvent(evento)
        self.fechada_de_vez.emit()

    def alternar_maximizada(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def trazer_para_frente(self) -> None:
        """Pedido de outra instância (FSD 5.2)."""
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, evento: QEvent) -> None:
        if evento.type() is QEvent.Type.WindowStateChange:
            maximizada = self.isMaximized()
            self.barra_titulo.definir_maximizada(maximizada)
            self.setProperty("maximizada", maximizada)
        super().changeEvent(evento)

    def resizeEvent(self, evento: QResizeEvent) -> None:
        self.barra_lateral.definir_estreita(self.width() < LARGURA_RECOLHER_AUTOMATICO)
        super().resizeEvent(evento)

    def showEvent(self, evento: QShowEvent) -> None:
        super().showEvent(evento)
        if sys.platform == "win32":
            from drivelan.app import janela_windows

            janela_windows.preparar_janela(self)

    def nativeEvent(
        self, tipo: "QByteArray | bytes | bytearray | memoryview[int]", mensagem: int
    ) -> Any:
        if sys.platform == "win32":
            from drivelan.app import janela_windows

            tratado = janela_windows.tratar_evento_nativo(self, mensagem)
            if tratado is not None:
                return True, tratado
        return super().nativeEvent(tipo, mensagem)
