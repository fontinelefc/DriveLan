"""Barra de título própria de 38 px (FSD 12.1 e docs/DESIGN.md, "Desktop Window Titlebar").

Arrasto com `QWindow.startSystemMove()` (funciona também no Wayland); clique duplo maximiza ou
restaura. No Windows, a área de arrasto e o botão maximizar também são informados ao sistema por
`WM_NCHITTEST` (Snap Layouts), em `app/janela_windows.py`.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from drivelan.app.componentes.botao_glifo import BotaoGlifo, Glifo

ALTURA_BARRA = 38
LARGURA_BOTAO = 46


class BarraTitulo(QFrame):
    """Título centralizado e botões minimizar, maximizar/restaurar e fechar."""

    minimizar_pedido = Signal()
    maximizar_pedido = Signal()
    """Alternar entre maximizada e normal."""
    fechar_pedido = Signal()

    def __init__(self, titulo: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("barraTitulo")
        self.setFixedHeight(ALTURA_BARRA)

        self.rotulo = QLabel(titulo, self)
        self.rotulo.setObjectName("tituloJanela")
        self.rotulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rotulo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.botao_minimizar = self._criar_botao(Glifo.MINIMIZAR, self.tr("Minimizar"))
        self.botao_maximizar = self._criar_botao(Glifo.MAXIMIZAR, self.tr("Maximizar"))
        self.botao_fechar = self._criar_botao(Glifo.FECHAR, self.tr("Fechar"))
        self.botao_minimizar.clicked.connect(self.minimizar_pedido)
        self.botao_maximizar.clicked.connect(self.maximizar_pedido)
        self.botao_fechar.clicked.connect(self.fechar_pedido)

        disposicao = QHBoxLayout(self)
        disposicao.setContentsMargins(0, 0, 0, 0)
        disposicao.setSpacing(0)
        # Espaço à esquerda do mesmo tamanho dos botões, para o título ficar centrado na janela.
        disposicao.addSpacing(LARGURA_BOTAO * 3)
        disposicao.addWidget(self.rotulo, 1)
        for botao in (self.botao_minimizar, self.botao_maximizar, self.botao_fechar):
            disposicao.addWidget(botao)

    def _criar_botao(self, glifo: Glifo, dica: str) -> BotaoGlifo:
        botao = BotaoGlifo(glifo, self)
        botao.setObjectName("botaoTitulo")
        botao.setFixedSize(LARGURA_BOTAO, ALTURA_BARRA)
        botao.setToolTip(dica)
        return botao

    def definir_maximizada(self, maximizada: bool) -> None:
        """Troca o glifo e a dica do botão maximizar/restaurar."""
        if maximizada:
            self.botao_maximizar.definir_glifo(Glifo.RESTAURAR)
            self.botao_maximizar.setToolTip(self.tr("Restaurar"))
        else:
            self.botao_maximizar.definir_glifo(Glifo.MAXIMIZAR)
            self.botao_maximizar.setToolTip(self.tr("Maximizar"))

    def area_de_arrasto(self, x: int) -> bool:
        """Se a posição `x` (coordenada da barra) fica fora dos botões."""
        return x < self.width() - LARGURA_BOTAO * 3

    def mousePressEvent(self, evento: QMouseEvent) -> None:
        if evento.button() is Qt.MouseButton.LeftButton and self.area_de_arrasto(
            int(evento.position().x())
        ):
            janela = self.window().windowHandle()
            if janela is not None:
                janela.startSystemMove()
            evento.accept()
            return
        super().mousePressEvent(evento)

    def mouseDoubleClickEvent(self, evento: QMouseEvent) -> None:
        if evento.button() is Qt.MouseButton.LeftButton and self.area_de_arrasto(
            int(evento.position().x())
        ):
            self.maximizar_pedido.emit()
            evento.accept()
            return
        super().mouseDoubleClickEvent(evento)
