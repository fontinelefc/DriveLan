"""Peças comuns dos formulários: rótulo de campo, mensagem de resultado e cartão centralizado.

Só exibição (FSD 5.4). As cores vêm da QSS pelos nomes de objeto e pela propriedade `tipo` da
mensagem (`erro` ou `sucesso`); nenhum widget define cores no código (FSD 12.1).
"""

from enum import StrEnum

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLayout, QVBoxLayout, QWidget


class TipoMensagem(StrEnum):
    ERRO = "erro"
    SUCESSO = "sucesso"


class MensagemFormulario(QLabel):
    """Texto de resultado de um formulário; some quando vazio."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("mensagemFormulario")
        self.setWordWrap(True)
        self.hide()

    @property
    def tipo(self) -> str:
        return str(self.property("tipo") or "")

    def definir(self, texto: str | None, tipo: TipoMensagem = TipoMensagem.ERRO) -> None:
        self.setText(texto or "")
        self.setProperty("tipo", tipo.value)
        self.style().unpolish(self)
        self.style().polish(self)
        self.setVisible(bool(texto))

    def limpar(self) -> None:
        self.definir(None)


def rotulo_campo(texto: str, parent: QWidget | None = None) -> QLabel:
    rotulo = QLabel(texto, parent)
    rotulo.setObjectName("rotuloCampo")
    return rotulo


def campo(texto: str, widget: QWidget, parent: QWidget | None = None) -> QVBoxLayout:
    """Rótulo acima do campo."""
    disposicao = QVBoxLayout()
    disposicao.setSpacing(6)
    disposicao.addWidget(rotulo_campo(texto, parent))
    disposicao.addWidget(widget)
    return disposicao


def centralizar_horizontal(widget: QWidget) -> QHBoxLayout:
    """Centraliza sem alinhamento no item: textos com quebra de linha mantêm a altura certa."""
    linha = QHBoxLayout()
    linha.addStretch(1)
    linha.addWidget(widget)
    linha.addStretch(1)
    return linha


def cartao(nome_objeto: str, parent: QWidget | None = None) -> tuple[QFrame, QVBoxLayout]:
    """Cartão (`#cartao`, `#cartaoAutenticacao`...) com a disposição interna já criada."""
    quadro = QFrame(parent)
    quadro.setObjectName(nome_objeto)
    interno = QVBoxLayout(quadro)
    interno.setContentsMargins(32, 28, 32, 28)
    interno.setSpacing(16)
    return quadro, interno


def adicionar_centralizado(disposicao: QVBoxLayout, item: QWidget | QLayout) -> None:
    """Item centralizado verticalmente na área (espaço igual acima e abaixo)."""
    disposicao.addStretch(1)
    if isinstance(item, QWidget):
        disposicao.addLayout(centralizar_horizontal(item))
    else:
        disposicao.addLayout(item)
    disposicao.addStretch(1)
