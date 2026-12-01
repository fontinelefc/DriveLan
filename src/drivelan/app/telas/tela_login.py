"""Tela de login (FSD 12.3): "Nome de usuário", PIN de 4 dígitos, "Entrar" e "Criar conta"."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from drivelan.app.componentes.formulario import campo
from drivelan.app.telas.tela_autenticacao import TelaAutenticacao, campo_nome
from drivelan.comum.contas import TAMANHO_PIN_CONTA


class TelaLogin(TelaAutenticacao):
    entrar_pedido = Signal(str, str)
    """(nome, pin)"""
    criar_conta_pedida = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("telaLogin", "", parent)
        self.titulo.setText(self.tr("Entrar no DriveLan"))
        self.nome = campo_nome(self.cartao)
        self.pin = self._pin(TAMANHO_PIN_CONTA)
        self.corpo.addLayout(campo(self.tr("Nome de usuário"), self.nome, self.cartao))
        self.corpo.addLayout(campo(self.tr("PIN (4 dígitos)"), self.pin, self.cartao))
        self.botao_principal.setText(self.tr("Entrar"))
        self.botao_criar_conta = self._adicionar_link(self.tr("Criar conta"))

        self.nome.returnPressed.connect(self.pin.setFocus)
        self.pin.concluido.connect(self.botao_principal.setFocus)
        self.botao_principal.clicked.connect(self._pedir_entrada)
        self.botao_criar_conta.clicked.connect(self.criar_conta_pedida)

    def _pedir_entrada(self) -> None:
        self.entrar_pedido.emit(self.nome.text().strip(), self.pin.valor())

    def preparar(self, nome: str | None = None) -> None:
        """Estado inicial ao mostrar a tela; mantém o nome informado, se houver."""
        if nome is not None:
            self.nome.setText(nome)
        self.pin.limpar()
        self.pin.definir_erro(False)
        self.definir_ocupado(False)
        (self.pin if self.nome.text() else self.nome).setFocus()

    def sinalizar_erro_pin(self) -> None:
        self.pin.limpar()
        self.pin.tremer()
