"""Tela de cadastro (FSD 12.3): nome, PIN, confirmação, "Criar conta" e "Voltar"."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from drivelan.app.componentes.formulario import campo
from drivelan.app.telas.tela_autenticacao import TelaAutenticacao, campo_nome
from drivelan.comum.contas import TAMANHO_PIN_CONTA


class TelaCadastro(TelaAutenticacao):
    criar_pedido = Signal(str, str, str)
    """(nome, pin, confirmação)"""
    voltar_pedido = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("telaCadastro", "", parent)
        self.titulo.setText(self.tr("Criar conta"))
        self.nome = campo_nome(self.cartao)
        self.pin = self._pin(TAMANHO_PIN_CONTA)
        self.confirmacao = self._pin(TAMANHO_PIN_CONTA)
        self.corpo.addLayout(campo(self.tr("Nome de usuário"), self.nome, self.cartao))
        self.corpo.addLayout(campo(self.tr("PIN (4 dígitos)"), self.pin, self.cartao))
        self.corpo.addLayout(campo(self.tr("Confirmar PIN"), self.confirmacao, self.cartao))
        self.botao_principal.setText(self.tr("Criar conta"))
        self.botao_voltar = self._adicionar_link(self.tr("Voltar"))

        self.nome.returnPressed.connect(self.pin.setFocus)
        self.pin.concluido.connect(self.confirmacao.setFocus)
        self.confirmacao.concluido.connect(self.botao_principal.setFocus)
        self.botao_principal.clicked.connect(self._pedir_criacao)
        self.botao_voltar.clicked.connect(self.voltar_pedido)

    def _pedir_criacao(self) -> None:
        self.criar_pedido.emit(self.nome.text().strip(), self.pin.valor(), self.confirmacao.valor())

    def preparar(self) -> None:
        self.nome.clear()
        for pin in (self.pin, self.confirmacao):
            pin.limpar()
            pin.definir_erro(False)
        self.definir_mensagem(None)
        self.definir_ocupado(False)
        self.nome.setFocus()

    def sinalizar_erro_pin(self) -> None:
        for pin in (self.pin, self.confirmacao):
            pin.limpar()
            pin.tremer()
        self.pin.setFocus()
