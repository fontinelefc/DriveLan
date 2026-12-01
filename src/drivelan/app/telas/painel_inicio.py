"""Início (dashboard) provisório da Fase 7: conta logada e nome do computador (FSD 12.5).

O dashboard completo chega com as fases que trazem os dados: rede no cabeçalho (Fase 10), pastas
da rede (Fase 12), minhas pastas (Fase 13) e pastas que acesso (Fase 14).
"""

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from drivelan.app.componentes.formulario import adicionar_centralizado, cartao


class PainelInicio(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("painelInicio")
        self.cartao, interno = cartao("cartao", self)
        self.cartao.setMinimumWidth(360)
        self.conta = QLabel(self.cartao)
        self.conta.setObjectName("tituloCartao")
        self.computador = QLabel(self.cartao)
        self.computador.setObjectName("textoMono")
        interno.addWidget(self.conta)
        interno.addWidget(self.computador)
        disposicao = QVBoxLayout(self)
        disposicao.setContentsMargins(24, 24, 24, 24)
        adicionar_centralizado(disposicao, self.cartao)

    def definir_conta(self, nome: str, host: str) -> None:
        self.conta.setText(self.tr("Conta: {nome}").format(nome=nome))
        self.computador.setText(self.tr("Computador: {host}").format(host=host))
