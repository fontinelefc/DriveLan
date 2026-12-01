"""Estados comuns a todas as listas (FSD 12.2): carregando, vazio, erro e serviço indisponível.

São só exibição: as ações ("Tentar novamente", ação sugerida do estado vazio) saem por sinais para
o controller decidir o que fazer (FSD 5.4).
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

LARGURA_TEXTO = 520


def _rotulo(texto: str, nome: str, parent: QWidget) -> QLabel:
    rotulo = QLabel(texto, parent)
    rotulo.setObjectName(nome)
    rotulo.setWordWrap(True)
    rotulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return rotulo


def _centralizar(widget: QWidget) -> QHBoxLayout:
    """Centraliza sem alinhamento no item (que quebraria a altura de textos com várias linhas)."""
    linha = QHBoxLayout()
    linha.addStretch(1)
    linha.addWidget(widget, 100)
    linha.addStretch(1)
    return linha


def _disposicao_central(widget: QWidget) -> QVBoxLayout:
    disposicao = QVBoxLayout(widget)
    disposicao.setContentsMargins(24, 24, 24, 24)
    disposicao.setSpacing(12)
    disposicao.addStretch(1)
    return disposicao


class EstadoCarregando(QWidget):
    """Indicador e texto "Carregando…"."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("estadoCarregando")
        disposicao = _disposicao_central(self)
        self.indicador = QProgressBar(self)
        self.indicador.setObjectName("indicadorCarregando")
        self.indicador.setRange(0, 0)  # indeterminado
        self.indicador.setTextVisible(False)
        self.indicador.setFixedWidth(160)
        self.texto = _rotulo(self.tr("Carregando…"), "textoEstado", self)
        disposicao.addWidget(self.indicador, 0, Qt.AlignmentFlag.AlignHCenter)
        disposicao.addWidget(self.texto)
        disposicao.addStretch(1)


class EstadoVazio(QWidget):
    """Texto explicativo e, opcionalmente, um botão com a ação sugerida."""

    acao_pedida = Signal()

    def __init__(
        self, texto: str, texto_acao: str | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("estadoVazio")
        disposicao = _disposicao_central(self)
        self.texto = _rotulo(texto, "textoEstado", self)
        disposicao.addWidget(self.texto)
        self.botao_acao: QPushButton | None = None
        if texto_acao:
            self.botao_acao = QPushButton(texto_acao, self)
            self.botao_acao.setProperty("variante", "primario")
            self.botao_acao.clicked.connect(self.acao_pedida)
            disposicao.addWidget(self.botao_acao, 0, Qt.AlignmentFlag.AlignHCenter)
        disposicao.addStretch(1)


class EstadoErro(QWidget):
    """Alerta vermelho com a mensagem e o botão "Tentar novamente"."""

    tentar_novamente = Signal()

    def __init__(self, mensagem: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("estadoErro")
        disposicao = _disposicao_central(self)
        self.alerta = QFrame(self)
        self.alerta.setObjectName("alertaErro")
        interno = QVBoxLayout(self.alerta)
        interno.setContentsMargins(16, 12, 16, 12)
        interno.setSpacing(8)
        self.texto = QLabel(mensagem, self.alerta)
        self.texto.setObjectName("textoAlerta")
        self.texto.setWordWrap(True)
        self.botao = QPushButton(self.tr("Tentar novamente"), self.alerta)
        self.botao.setProperty("variante", "fantasma")
        self.botao.clicked.connect(self.tentar_novamente)
        interno.addWidget(self.texto)
        interno.addWidget(self.botao, 0, Qt.AlignmentFlag.AlignLeft)
        self.alerta.setMaximumWidth(560)
        disposicao.addLayout(_centralizar(self.alerta))
        disposicao.addStretch(1)

    def definir_mensagem(self, mensagem: str) -> None:
        self.texto.setText(mensagem)


class EstadoServicoIndisponivel(QWidget):
    """Tela "serviço indisponível"; a nova tentativa a cada 5 s é do controller (FSD 12.2)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("estadoServicoIndisponivel")
        disposicao = _disposicao_central(self)
        self.texto = _rotulo(
            self.tr(
                "O serviço do DriveLan não está respondendo. Aguarde alguns instantes ou "
                "reinicie o computador."
            ),
            "textoServicoIndisponivel",
            self,
        )
        self.texto.setMaximumWidth(LARGURA_TEXTO)
        disposicao.addLayout(_centralizar(self.texto))
        disposicao.addStretch(1)
