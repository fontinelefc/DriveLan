"""Redimensionamento pelas bordas de uma janela sem moldura do sistema (FSD 12.1).

Um filtro de eventos instalado na aplicação acompanha o mouse sobre a janela: perto de uma borda
(6 px), mostra o cursor de redimensionamento e, ao pressionar, chama
`QWindow.startSystemResize(bordas)`, que funciona no X11, no Wayland e no Windows. Com a janela
maximizada, nada é feito.
"""

from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QWidget

MARGEM_BORDA = 6

_CURSORES = {
    Qt.Edge.LeftEdge: Qt.CursorShape.SizeHorCursor,
    Qt.Edge.RightEdge: Qt.CursorShape.SizeHorCursor,
    Qt.Edge.TopEdge: Qt.CursorShape.SizeVerCursor,
    Qt.Edge.BottomEdge: Qt.CursorShape.SizeVerCursor,
}


def bordas_na_posicao(largura: int, altura: int, posicao: QPoint) -> Qt.Edge:
    """Bordas (combinadas nos cantos) sob `posicao`, em coordenadas da janela."""
    bordas = Qt.Edge(0)
    if posicao.x() < MARGEM_BORDA:
        bordas |= Qt.Edge.LeftEdge
    elif posicao.x() >= largura - MARGEM_BORDA:
        bordas |= Qt.Edge.RightEdge
    if posicao.y() < MARGEM_BORDA:
        bordas |= Qt.Edge.TopEdge
    elif posicao.y() >= altura - MARGEM_BORDA:
        bordas |= Qt.Edge.BottomEdge
    return bordas


def cursor_das_bordas(bordas: Qt.Edge) -> Qt.CursorShape | None:
    esquerda_cima = Qt.Edge.LeftEdge | Qt.Edge.TopEdge
    direita_baixo = Qt.Edge.RightEdge | Qt.Edge.BottomEdge
    direita_cima = Qt.Edge.RightEdge | Qt.Edge.TopEdge
    esquerda_baixo = Qt.Edge.LeftEdge | Qt.Edge.BottomEdge
    if bordas in (esquerda_cima, direita_baixo):
        return Qt.CursorShape.SizeFDiagCursor
    if bordas in (direita_cima, esquerda_baixo):
        return Qt.CursorShape.SizeBDiagCursor
    return _CURSORES.get(bordas)


class MolduraJanela(QObject):
    """Filtro de eventos que dá bordas redimensionáveis à `janela`."""

    def __init__(self, janela: QWidget) -> None:
        super().__init__(janela)
        self._janela = janela
        self._cursor_ativo = False

    def _bordas(self, evento: QMouseEvent) -> Qt.Edge:
        if self._janela.isMaximized() or self._janela.isFullScreen():
            return Qt.Edge(0)
        local = self._janela.mapFromGlobal(evento.globalPosition().toPoint())
        return bordas_na_posicao(self._janela.width(), self._janela.height(), local)

    def eventFilter(self, alvo: QObject, evento: QEvent) -> bool:
        if not isinstance(alvo, QWidget) or alvo.window() is not self._janela:
            return False
        if evento.type() is QEvent.Type.MouseMove and isinstance(evento, QMouseEvent):
            if evento.buttons() == Qt.MouseButton.NoButton:
                self._atualizar_cursor(self._bordas(evento))
        elif evento.type() is QEvent.Type.MouseButtonPress and isinstance(evento, QMouseEvent):
            bordas = self._bordas(evento)
            if evento.button() is Qt.MouseButton.LeftButton and bordas != Qt.Edge(0):
                janela = self._janela.windowHandle()
                if janela is not None and janela.startSystemResize(bordas):
                    return True
        elif evento.type() is QEvent.Type.Leave and alvo is self._janela:
            self._atualizar_cursor(Qt.Edge(0))
        return False

    def _atualizar_cursor(self, bordas: Qt.Edge) -> None:
        cursor = cursor_das_bordas(bordas)
        if cursor is not None:
            self._janela.setCursor(cursor)
            self._cursor_ativo = True
        elif self._cursor_ativo:
            self._janela.unsetCursor()
            self._cursor_ativo = False
