"""Botão com glifo desenhado (minimizar, maximizar, restaurar, fechar, menu).

O glifo é desenhado com `QPainter`, para não depender de fonte de ícones. As cores vêm só da
folha QSS (FSD 12.1): `qproperty-corGlifo` e `qproperty-corGlifoHover` no seletor do botão. Sem
elas, usa a cor de texto do `palette()`, que também é definida pela QSS.
"""

from enum import StrEnum

from PySide6.QtCore import Property, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPalette, QPen
from PySide6.QtWidgets import QPushButton, QWidget

TAMANHO_GLIFO = 10.0
ESPESSURA = 1.0


class Glifo(StrEnum):
    MINIMIZAR = "minimizar"
    MAXIMIZAR = "maximizar"
    RESTAURAR = "restaurar"
    FECHAR = "fechar"
    MENU = "menu"


class BotaoGlifo(QPushButton):
    """`QPushButton` sem texto que desenha um `Glifo`; a propriedade `glifo` serve aos seletores."""

    def __init__(self, glifo: Glifo, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._glifo = glifo
        self._cor = QColor()
        self._cor_hover = QColor()
        self.setProperty("glifo", glifo.value)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.ArrowCursor)

    @property
    def glifo(self) -> Glifo:
        return self._glifo

    def definir_glifo(self, glifo: Glifo) -> None:
        self._glifo = glifo
        self.setProperty("glifo", glifo.value)
        self.update()

    # Cores lidas da QSS (qproperty-corGlifo / qproperty-corGlifoHover).
    def _obter_cor(self) -> QColor:
        return self._cor

    def _definir_cor(self, cor: QColor) -> None:
        self._cor = QColor(cor)
        self.update()

    def _obter_cor_hover(self) -> QColor:
        return self._cor_hover

    def _definir_cor_hover(self, cor: QColor) -> None:
        self._cor_hover = QColor(cor)
        self.update()

    corGlifo = Property(  # noqa: N815 — nome usado na QSS
        QColor, _obter_cor, _definir_cor, None, "Cor do glifo (qproperty-corGlifo)."
    )
    corGlifoHover = Property(  # noqa: N815
        QColor, _obter_cor_hover, _definir_cor_hover, None, "Cor do glifo com o mouse em cima."
    )

    def cor_atual(self) -> QColor:
        if self.underMouse() and self._cor_hover.isValid():
            return self._cor_hover
        if self._cor.isValid():
            return self._cor
        return self.palette().color(QPalette.ColorRole.ButtonText)

    def paintEvent(self, evento: QPaintEvent) -> None:
        super().paintEvent(evento)  # fundo e hover pela QSS
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, self._glifo is Glifo.FECHAR)
        caneta = QPen(self.cor_atual(), ESPESSURA)
        caneta.setCosmetic(True)
        pintor.setPen(caneta)
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        lado = TAMANHO_GLIFO
        x = round((self.width() - lado) / 2) + 0.5
        y = round((self.height() - lado) / 2) + 0.5
        caixa = QRectF(x, y, lado, lado)
        if self._glifo is Glifo.MINIMIZAR:
            meio = caixa.center().y()
            pintor.drawLine(QPointF(caixa.left(), meio), QPointF(caixa.right(), meio))
        elif self._glifo is Glifo.MAXIMIZAR:
            pintor.drawRect(caixa)
        elif self._glifo is Glifo.RESTAURAR:
            pintor.drawRect(caixa.adjusted(0, 2, -2, 0))
            pintor.drawPolyline(
                [
                    QPointF(caixa.left() + 2, caixa.top() + 2),
                    QPointF(caixa.left() + 2, caixa.top()),
                    QPointF(caixa.right(), caixa.top()),
                    QPointF(caixa.right(), caixa.bottom() - 2),
                    QPointF(caixa.right() - 2, caixa.bottom() - 2),
                ]
            )
        elif self._glifo is Glifo.FECHAR:
            pintor.drawLine(caixa.topLeft(), caixa.bottomRight())
            pintor.drawLine(caixa.topRight(), caixa.bottomLeft())
        else:  # MENU
            for fracao in (0.1, 0.5, 0.9):
                linha_y = caixa.top() + caixa.height() * fracao
                pintor.drawLine(QPointF(caixa.left(), linha_y), QPointF(caixa.right(), linha_y))
        pintor.end()
