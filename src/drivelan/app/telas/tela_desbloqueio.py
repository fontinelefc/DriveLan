"""Tela de desbloqueio (FSD 12.4 e 15.3).

Aparece ao reabrir a janela com uma sessão em segundo plano: nome da conta, PIN de 4 dígitos,
"Entrar" e "Entrar com outra conta" (que encerra a sessão atual e volta ao login).
"""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QWidget

from drivelan.app.componentes.formulario import campo
from drivelan.app.telas.tela_autenticacao import TelaAutenticacao
from drivelan.comum.contas import TAMANHO_PIN_CONTA


class TelaDesbloqueio(TelaAutenticacao):
    desbloquear_pedido = Signal(str)
    """(pin)"""
    outra_conta_pedida = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("telaDesbloqueio", "", parent)
        self.titulo.setText(self.tr("Desbloquear"))
        self.nome_conta = QLabel(self.cartao)
        self.nome_conta.setObjectName("nomeContaDesbloqueio")
        self.pin = self._pin(TAMANHO_PIN_CONTA)
        self.corpo.addWidget(self.nome_conta)
        self.corpo.addLayout(campo(self.tr("PIN (4 dígitos)"), self.pin, self.cartao))
        self.botao_principal.setText(self.tr("Entrar"))
        self.botao_outra_conta = self._adicionar_link(self.tr("Entrar com outra conta"))

        self.pin.concluido.connect(self.botao_principal.setFocus)
        self.botao_principal.clicked.connect(lambda: self.desbloquear_pedido.emit(self.pin.valor()))
        self.botao_outra_conta.clicked.connect(self.outra_conta_pedida)

    def preparar(self, nome_conta: str) -> None:
        self.nome_conta.setText(nome_conta)
        self.pin.limpar()
        self.pin.definir_erro(False)
        self.definir_mensagem(None)
        self.definir_ocupado(False)
        self.pin.setFocus()

    def sinalizar_erro_pin(self) -> None:
        self.pin.limpar()
        self.pin.tremer()
