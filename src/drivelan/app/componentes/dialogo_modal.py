"""Diálogo modal dentro da janela (FSD 12.1).

Sem `backdrop-filter`: o modal cobre a janela com o fundo escuro semitransparente `@fundo-modal`
e mostra um cartão centralizado. Fica dentro da própria janela (não é outra janela do sistema),
o que evita diferenças de transparência entre Wayland, X11 e Windows. Esc fecha.
"""

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QVBoxLayout, QWidget

from drivelan.app.componentes.formulario import adicionar_centralizado, cartao

LARGURA_CARTAO_MODAL = 440


class DialogoModal(QWidget):
    fechado = Signal()

    def __init__(self, janela: QWidget) -> None:
        super().__init__(janela)
        self.setObjectName("sobreposicaoModal")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.cartao, self.conteudo = cartao("cartaoModal", self)
        self.cartao.setFixedWidth(LARGURA_CARTAO_MODAL)
        disposicao = QVBoxLayout(self)
        disposicao.setContentsMargins(24, 24, 24, 24)
        adicionar_centralizado(disposicao, self.cartao)
        janela.installEventFilter(self)
        self.hide()

    def abrir(self) -> None:
        janela = self.parentWidget()
        if janela is not None:
            self.setGeometry(janela.rect())
        self.raise_()
        self.show()

    def fechar(self) -> None:
        if self.isVisible():
            self.hide()
            self.fechado.emit()

    def eventFilter(self, objeto: QObject, evento: QEvent) -> bool:
        # Acompanha o tamanho da janela enquanto aberto.
        if objeto is self.parentWidget() and evento.type() is QEvent.Type.Resize:
            janela = self.parentWidget()
            if janela is not None:
                self.setGeometry(janela.rect())
        return super().eventFilter(objeto, evento)

    def keyPressEvent(self, evento: QKeyEvent) -> None:
        if evento.key() == Qt.Key.Key_Escape:
            self.fechar()
            return
        super().keyPressEvent(evento)
