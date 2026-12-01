"""Base das telas de autenticação (login, cadastro, troca obrigatória e desbloqueio, FSD 12.3/12.4).

Composição: um cartão centralizado com a marca, o título, os campos, a mensagem de resultado, o
botão principal e os links. Só exibição: as ações saem por sinais (FSD 5.4).
"""

from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from drivelan.app.componentes.formulario import (
    MensagemFormulario,
    TipoMensagem,
    adicionar_centralizado,
    cartao,
)
from drivelan.app.componentes.pin_segmentado import PinSegmentado

LARGURA_CARTAO = 460
TAMANHO_LOGO = 56
LIMITE_CAMPO_NOME = 64
"""Limite de digitação do nome (o formato válido é de 3 a 32 caracteres, FSD 14.2)."""


def campo_nome(parent: QWidget) -> QLineEdit:
    campo = QLineEdit(parent)
    campo.setObjectName("campoTexto")
    campo.setMaxLength(LIMITE_CAMPO_NOME)
    return campo


def botao_link(texto: str, parent: QWidget) -> QPushButton:
    botao = QPushButton(texto, parent)
    botao.setProperty("variante", "link")
    return botao


class TelaAutenticacao(QWidget):
    def __init__(self, nome_objeto: str, titulo: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName(nome_objeto)
        self.cartao, interno = cartao("cartaoAutenticacao", self)
        self.cartao.setFixedWidth(LARGURA_CARTAO)

        self.logo = QLabel(self.cartao)
        self.logo.setObjectName("logoAutenticacao")
        icone = QApplication.windowIcon()
        if not icone.isNull():
            self.logo.setPixmap(icone.pixmap(TAMANHO_LOGO, TAMANHO_LOGO))
        self.marca = QLabel(self.tr("DriveLan"), self.cartao)
        self.marca.setObjectName("marcaAutenticacao")
        self.titulo = QLabel(titulo, self.cartao)
        self.titulo.setObjectName("tituloAutenticacao")
        self.titulo.setWordWrap(True)
        cabecalho = QHBoxLayout()
        cabecalho.setSpacing(12)
        cabecalho.addWidget(self.logo)
        cabecalho.addWidget(self.marca)
        cabecalho.addStretch(1)
        interno.addLayout(cabecalho)
        interno.addWidget(self.titulo)

        self.corpo = QVBoxLayout()
        self.corpo.setSpacing(16)
        interno.addLayout(self.corpo)

        self.mensagem = MensagemFormulario(self.cartao)
        interno.addWidget(self.mensagem)
        self.botao_principal = QPushButton(self.cartao)
        self.botao_principal.setProperty("variante", "primario")
        self.botao_principal.setObjectName("botaoPrincipal")
        self.botao_principal.setDefault(True)
        interno.addWidget(self.botao_principal)
        self.links = QHBoxLayout()
        self.links.addStretch(1)
        interno.addLayout(self.links)

        disposicao = QVBoxLayout(self)
        disposicao.setContentsMargins(24, 24, 24, 24)
        adicionar_centralizado(disposicao, self.cartao)

    def _adicionar_link(self, texto: str) -> QPushButton:
        botao = botao_link(texto, self.cartao)
        self.links.insertWidget(self.links.count() - 1, botao)
        return botao

    def _pin(self, digitos: int) -> PinSegmentado:
        return PinSegmentado(digitos, self.cartao)

    # ------------------------------------------------------------ estado (usado pelo controller)

    def definir_mensagem(self, texto: str | None, tipo: TipoMensagem = TipoMensagem.ERRO) -> None:
        self.mensagem.definir(texto, tipo)

    def definir_ocupado(self, ocupado: bool) -> None:
        """Botão desativado durante o envio (FSD 12.3)."""
        self.botao_principal.setEnabled(not ocupado)
