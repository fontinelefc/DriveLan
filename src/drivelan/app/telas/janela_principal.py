"""Janela principal do app (FSD 12.1 e 12.2).

Sem moldura do sistema: barra de título própria de 38 px e bordas de redimensionamento. Mínimo
800 × 600, tamanho inicial 1200 × 800. Barra lateral (240/64 px), área central e espaço para o
painel direito de 320 px (oculto até a Fase 16).

É só exibição (FSD 5.4): o controller escolhe o que mostrar pelos métodos `mostrar_*`.
"""

import sys
from enum import StrEnum
from typing import Any

from PySide6.QtCore import QByteArray, QEvent, Qt
from PySide6.QtGui import QResizeEvent, QShowEvent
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
from drivelan.app.componentes.moldura_janela import MolduraJanela
from drivelan.app.telas.painel_conectado import PainelConectado

LARGURA_MINIMA, ALTURA_MINIMA = 800, 600
LARGURA_INICIAL, ALTURA_INICIAL = 1200, 800
LARGURA_PAINEL_DIREITO = 320
LARGURA_RECOLHER_AUTOMATICO = 960
"""Abaixo desta largura, a barra lateral recolhe sozinha."""


class Tela(StrEnum):
    CARREGANDO = "carregando"
    SERVICO_INDISPONIVEL = "servico_indisponivel"
    CONECTADO = "conectado"


class JanelaPrincipal(QWidget):
    def __init__(self) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setObjectName("janelaPrincipal")
        self.setWindowTitle(self.tr("DriveLan"))
        self.setMinimumSize(LARGURA_MINIMA, ALTURA_MINIMA)
        self.resize(LARGURA_INICIAL, ALTURA_INICIAL)
        self.setMouseTracking(True)

        self.barra_titulo = BarraTitulo(self.tr("DriveLan"), self)
        self.barra_titulo.minimizar_pedido.connect(self.showMinimized)
        self.barra_titulo.maximizar_pedido.connect(self.alternar_maximizada)
        self.barra_titulo.fechar_pedido.connect(self.close)

        self.barra_lateral = BarraLateral(self)
        self.carregando = EstadoCarregando(self)
        self.servico_indisponivel = EstadoServicoIndisponivel(self)
        self.painel_conectado = PainelConectado(self)
        self.central = QStackedWidget(self)
        self.central.setObjectName("areaCentral")
        self._telas = {
            Tela.CARREGANDO: self.carregando,
            Tela.SERVICO_INDISPONIVEL: self.servico_indisponivel,
            Tela.CONECTADO: self.painel_conectado,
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

    def _mostrar(self, tela: Tela, *, estrutura: bool) -> None:
        self.central.setCurrentWidget(self._telas[tela])
        # A barra lateral faz parte da estrutura do app conectado; as telas de espera ocupam tudo.
        self.barra_lateral.setVisible(estrutura)

    def mostrar_carregando(self) -> None:
        self._mostrar(Tela.CARREGANDO, estrutura=False)

    def mostrar_servico_indisponivel(self) -> None:
        self._mostrar(Tela.SERVICO_INDISPONIVEL, estrutura=False)

    def mostrar_conectado(self, versao: str, host: str) -> None:
        self.painel_conectado.definir_servico(versao, host)
        self._mostrar(Tela.CONECTADO, estrutura=True)

    # ------------------------------------------------------------ janela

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
