"""Painel provisório da Fase 6: mostra que o app está falando com o serviço.

Decisão do usuário (Fase 6): até a tela de login (Fase 7), a área central mostra este painel com a
versão do DriveLan e o nome do computador. A Fase 7 o substitui pela tela de login.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class PainelConectado(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("painelConectado")
        cartao = QFrame(self)
        cartao.setObjectName("cartao")
        self.titulo = QLabel(self.tr("Conectado ao serviço do DriveLan"), cartao)
        self.titulo.setObjectName("tituloCartao")
        self.detalhes = QLabel(cartao)
        self.detalhes.setObjectName("textoMono")
        interno = QVBoxLayout(cartao)
        interno.setContentsMargins(24, 20, 24, 20)
        interno.setSpacing(8)
        interno.addWidget(self.titulo)
        interno.addWidget(self.detalhes)
        disposicao = QVBoxLayout(self)
        disposicao.setContentsMargins(24, 24, 24, 24)
        disposicao.addStretch(1)
        disposicao.addWidget(cartao, 0, Qt.AlignmentFlag.AlignHCenter)
        disposicao.addStretch(2)

    def definir_servico(self, versao: str, host: str) -> None:
        self.detalhes.setText(self.tr("Versão {versao} · {host}").format(versao=versao, host=host))
