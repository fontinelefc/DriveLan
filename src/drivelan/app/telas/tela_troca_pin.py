"""Troca obrigatória do PIN temporário (FSD 12.4 e 13.3).

Campos "Novo PIN" e "Confirmar novo PIN". Não há como pular nem acessar o dashboard antes da troca.
"""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from drivelan.app.componentes.formulario import campo
from drivelan.app.telas.tela_autenticacao import TelaAutenticacao
from drivelan.comum.contas import TAMANHO_PIN_CONTA


class TelaTrocaPin(TelaAutenticacao):
    trocar_pedido = Signal(str, str)
    """(novo PIN, confirmação)"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("telaTrocaPin", "", parent)
        self.titulo.setText(self.tr("Troque seu PIN temporário"))
        self.novo = self._pin(TAMANHO_PIN_CONTA)
        self.confirmacao = self._pin(TAMANHO_PIN_CONTA)
        self.corpo.addLayout(campo(self.tr("Novo PIN"), self.novo, self.cartao))
        self.corpo.addLayout(campo(self.tr("Confirmar novo PIN"), self.confirmacao, self.cartao))
        self.botao_principal.setText(self.tr("Salvar"))

        self.novo.concluido.connect(self.confirmacao.setFocus)
        self.confirmacao.concluido.connect(self.botao_principal.setFocus)
        self.botao_principal.clicked.connect(
            lambda: self.trocar_pedido.emit(self.novo.valor(), self.confirmacao.valor())
        )

    def preparar(self) -> None:
        for pin in (self.novo, self.confirmacao):
            pin.limpar()
            pin.definir_erro(False)
        self.definir_mensagem(None)
        self.definir_ocupado(False)
        self.novo.setFocus()

    def sinalizar_erro_pin(self) -> None:
        for pin in (self.novo, self.confirmacao):
            pin.limpar()
            pin.tremer()
        self.novo.setFocus()
