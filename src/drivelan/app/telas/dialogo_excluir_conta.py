"""Diálogo "Excluir conta" (FSD 12.13): exige o PIN atual; opções "Excluir conta" e "Cancelar"."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from drivelan.app.componentes.dialogo_modal import DialogoModal
from drivelan.app.componentes.formulario import MensagemFormulario, TipoMensagem, campo
from drivelan.app.componentes.pin_segmentado import PinSegmentado
from drivelan.comum.contas import TAMANHO_PIN_CONTA


class DialogoExcluirConta(DialogoModal):
    confirmar_pedido = Signal(str)
    """(pin)"""

    def __init__(self, janela: QWidget) -> None:
        super().__init__(janela)
        self.titulo = QLabel(self.tr("Excluir conta"), self.cartao)
        self.titulo.setObjectName("tituloCartao")
        self.texto = QLabel(
            self.tr("Digite seu PIN para excluir a conta. Esta ação não pode ser desfeita."),
            self.cartao,
        )
        self.texto.setObjectName("textoSuave")
        self.texto.setWordWrap(True)
        self.pin = PinSegmentado(TAMANHO_PIN_CONTA, self.cartao)
        self.mensagem = MensagemFormulario(self.cartao)
        self.botao_cancelar = QPushButton(self.tr("Cancelar"), self.cartao)
        self.botao_excluir = QPushButton(self.tr("Excluir conta"), self.cartao)
        self.botao_excluir.setProperty("variante", "perigo")
        botoes = QHBoxLayout()
        botoes.addStretch(1)
        botoes.addWidget(self.botao_cancelar)
        botoes.addWidget(self.botao_excluir)

        self.conteudo.addWidget(self.titulo)
        self.conteudo.addWidget(self.texto)
        self.conteudo.addLayout(campo(self.tr("PIN (4 dígitos)"), self.pin, self.cartao))
        self.conteudo.addWidget(self.mensagem)
        self.conteudo.addLayout(botoes)

        self.pin.concluido.connect(self.botao_excluir.setFocus)
        self.botao_cancelar.clicked.connect(self.fechar)
        self.botao_excluir.clicked.connect(lambda: self.confirmar_pedido.emit(self.pin.valor()))

    def abrir(self) -> None:
        self.pin.limpar()
        self.pin.definir_erro(False)
        self.mensagem.limpar()
        self.definir_ocupado(False)
        super().abrir()
        self.pin.setFocus()

    def definir_mensagem(self, texto: str | None, tipo: TipoMensagem = TipoMensagem.ERRO) -> None:
        self.mensagem.definir(texto, tipo)

    def definir_ocupado(self, ocupado: bool) -> None:
        self.botao_excluir.setEnabled(not ocupado)

    def sinalizar_erro_pin(self) -> None:
        self.pin.limpar()
        self.pin.tremer()
