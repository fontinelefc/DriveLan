"""Configurações de usuário (FSD 12.12).

Alterar nome (campo + "Salvar"); alterar PIN ("PIN atual", "Novo PIN", "Confirmar"); "Excluir
minha conta" (vermelho); "Sair da conta". Só exibição: as ações saem por sinais (FSD 5.4).
"""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from drivelan.app.componentes.formulario import MensagemFormulario, TipoMensagem, campo, cartao
from drivelan.app.componentes.pin_segmentado import PinSegmentado
from drivelan.app.telas.tela_autenticacao import campo_nome
from drivelan.comum.contas import TAMANHO_PIN_CONTA

LARGURA_CONTEUDO = 560


def _titulo_secao(texto: str, parent: QWidget) -> QLabel:
    rotulo = QLabel(texto, parent)
    rotulo.setObjectName("tituloSecao")
    return rotulo


def _botao_a_direita(botao: QPushButton) -> QHBoxLayout:
    linha = QHBoxLayout()
    linha.addStretch(1)
    linha.addWidget(botao)
    return linha


class TelaConfiguracoesUsuario(QWidget):
    salvar_nome_pedido = Signal(str)
    salvar_pin_pedido = Signal(str, str, str)
    """(PIN atual, novo PIN, confirmação)"""
    excluir_conta_pedida = Signal()
    sair_pedido = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("telaConfiguracoesUsuario")
        conteudo = QWidget(self)
        conteudo.setObjectName("conteudoPagina")
        conteudo.setMaximumWidth(LARGURA_CONTEUDO)
        coluna = QVBoxLayout(conteudo)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(16)
        titulo = QLabel(self.tr("Configurações de usuário"), conteudo)
        titulo.setObjectName("tituloPagina")
        coluna.addWidget(titulo)

        # Alterar nome
        quadro_nome, nome = cartao("cartao", conteudo)
        self.nome = campo_nome(quadro_nome)
        self.mensagem_nome = MensagemFormulario(quadro_nome)
        self.botao_salvar_nome = QPushButton(self.tr("Salvar"), quadro_nome)
        self.botao_salvar_nome.setProperty("variante", "primario")
        nome.addWidget(_titulo_secao(self.tr("Alterar nome"), quadro_nome))
        nome.addLayout(campo(self.tr("Nome de usuário"), self.nome, quadro_nome))
        nome.addWidget(self.mensagem_nome)
        nome.addLayout(_botao_a_direita(self.botao_salvar_nome))
        coluna.addWidget(quadro_nome)

        # Alterar PIN
        quadro_pin, pin = cartao("cartao", conteudo)
        self.pin_atual = PinSegmentado(TAMANHO_PIN_CONTA, quadro_pin, centralizado=False)
        self.pin_novo = PinSegmentado(TAMANHO_PIN_CONTA, quadro_pin, centralizado=False)
        self.pin_confirmacao = PinSegmentado(TAMANHO_PIN_CONTA, quadro_pin, centralizado=False)
        self.mensagem_pin = MensagemFormulario(quadro_pin)
        self.botao_salvar_pin = QPushButton(self.tr("Salvar"), quadro_pin)
        self.botao_salvar_pin.setProperty("variante", "primario")
        pin.addWidget(_titulo_secao(self.tr("Alterar PIN"), quadro_pin))
        pin.addLayout(campo(self.tr("PIN atual"), self.pin_atual, quadro_pin))
        pin.addLayout(campo(self.tr("Novo PIN"), self.pin_novo, quadro_pin))
        pin.addLayout(campo(self.tr("Confirmar"), self.pin_confirmacao, quadro_pin))
        pin.addWidget(self.mensagem_pin)
        pin.addLayout(_botao_a_direita(self.botao_salvar_pin))
        coluna.addWidget(quadro_pin)

        # Conta
        quadro_conta, conta = cartao("cartao", conteudo)
        self.botao_sair = QPushButton(self.tr("Sair da conta"), quadro_conta)
        self.botao_excluir = QPushButton(self.tr("Excluir minha conta"), quadro_conta)
        self.botao_excluir.setProperty("variante", "perigo")
        linha = QHBoxLayout()
        linha.addWidget(self.botao_sair)
        linha.addStretch(1)
        linha.addWidget(self.botao_excluir)
        conta.addLayout(linha)
        coluna.addWidget(quadro_conta)
        coluna.addStretch(1)

        centro = QHBoxLayout()
        centro.addStretch(1)
        centro.addWidget(conteudo, 100)
        centro.addStretch(1)
        pagina = QWidget(self)
        pagina.setObjectName("conteudoPagina")
        disposicao_pagina = QVBoxLayout(pagina)
        disposicao_pagina.setContentsMargins(24, 24, 24, 24)
        disposicao_pagina.addLayout(centro)
        rolagem = QScrollArea(self)
        rolagem.setObjectName("rolagemPagina")
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(pagina)
        disposicao = QVBoxLayout(self)
        disposicao.setContentsMargins(0, 0, 0, 0)
        disposicao.addWidget(rolagem)

        self.nome.returnPressed.connect(self._pedir_nome)
        self.botao_salvar_nome.clicked.connect(self._pedir_nome)
        self.pin_atual.concluido.connect(self.pin_novo.setFocus)
        self.pin_novo.concluido.connect(self.pin_confirmacao.setFocus)
        self.pin_confirmacao.concluido.connect(self.botao_salvar_pin.setFocus)
        self.botao_salvar_pin.clicked.connect(
            lambda: self.salvar_pin_pedido.emit(
                self.pin_atual.valor(), self.pin_novo.valor(), self.pin_confirmacao.valor()
            )
        )
        self.botao_excluir.clicked.connect(self.excluir_conta_pedida)
        self.botao_sair.clicked.connect(self.sair_pedido)

    def _pedir_nome(self) -> None:
        self.salvar_nome_pedido.emit(self.nome.text().strip())

    def preparar(self, nome_conta: str) -> None:
        self.nome.setText(nome_conta)
        self.limpar_pins()
        self.mensagem_nome.limpar()
        self.mensagem_pin.limpar()
        self.definir_ocupado(False)

    def limpar_pins(self) -> None:
        for pin in (self.pin_atual, self.pin_novo, self.pin_confirmacao):
            pin.limpar()
            pin.definir_erro(False)

    def definir_mensagem_nome(
        self, texto: str | None, tipo: TipoMensagem = TipoMensagem.ERRO
    ) -> None:
        self.mensagem_nome.definir(texto, tipo)

    def definir_mensagem_pin(
        self, texto: str | None, tipo: TipoMensagem = TipoMensagem.ERRO
    ) -> None:
        self.mensagem_pin.definir(texto, tipo)

    def sinalizar_erro_pin(self) -> None:
        self.limpar_pins()
        for pin in (self.pin_atual, self.pin_novo, self.pin_confirmacao):
            pin.tremer()
        self.pin_atual.setFocus()

    def definir_ocupado(self, ocupado: bool) -> None:
        for botao in (self.botao_salvar_nome, self.botao_salvar_pin, self.botao_sair):
            botao.setEnabled(not ocupado)
