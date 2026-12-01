"""Barra lateral de navegação (FSD 12.1 e 12.2): 240 px, recolhível para 64 px.

Itens da seção 12.2: Início, Minhas pastas, Pastas que acesso, Pastas da rede, Transferências e,
no rodapé, Configurações de usuário e Configurações do app. Cada item fica desativado até a fase
que constrói a sua tela (`ativar_itens`); na Fase 7, Início e Configurações de usuário.

A barra recolhe pelo botão de menu ou sozinha quando a janela fica estreita (`definir_estreita`);
ao alargar a janela, volta à escolha do usuário.
"""

from dataclasses import dataclass

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from drivelan.app.componentes.botao_glifo import BotaoGlifo, Glifo
from drivelan.comum.i18n import QT_TRANSLATE_NOOP, traduzir

LARGURA_EXPANDIDA = 240
LARGURA_RECOLHIDA = 64
CONTEXTO = "BarraLateral"


@dataclass(frozen=True, slots=True)
class ItemNavegacao:
    chave: str
    texto: str


# Textos da seção 12.2, marcados para o lupdate e traduzidos na hora de exibir.
_PRINCIPAIS = (
    ("inicio", QT_TRANSLATE_NOOP("BarraLateral", "Início")),
    ("minhas_pastas", QT_TRANSLATE_NOOP("BarraLateral", "Minhas pastas")),
    ("pastas_que_acesso", QT_TRANSLATE_NOOP("BarraLateral", "Pastas que acesso")),
    ("pastas_da_rede", QT_TRANSLATE_NOOP("BarraLateral", "Pastas da rede")),
    ("transferencias", QT_TRANSLATE_NOOP("BarraLateral", "Transferências")),
)
_RODAPE = (
    ("configuracoes_usuario", QT_TRANSLATE_NOOP("BarraLateral", "Configurações de usuário")),
    ("configuracoes_app", QT_TRANSLATE_NOOP("BarraLateral", "Configurações do app")),
)


def itens_principais() -> list[ItemNavegacao]:
    return [ItemNavegacao(chave, traduzir(CONTEXTO, texto)) for chave, texto in _PRINCIPAIS]


def itens_rodape() -> list[ItemNavegacao]:
    return [ItemNavegacao(chave, traduzir(CONTEXTO, texto)) for chave, texto in _RODAPE]


class BarraLateral(QFrame):
    """Navegação principal. Emite `item_escolhido(chave)` (ainda sem itens ativos)."""

    item_escolhido = Signal(str)
    recolhida_mudou = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("barraLateral")
        self._preferencia_recolhida = False
        self._estreita = False
        self._botoes: dict[str, tuple[QPushButton, str]] = {}

        self.botao_recolher = BotaoGlifo(Glifo.MENU, self)
        self.botao_recolher.setObjectName("botaoRecolher")
        self.botao_recolher.setFixedSize(40, 40)
        self.botao_recolher.clicked.connect(self.alternar)

        topo = QHBoxLayout()
        topo.setContentsMargins(12, 8, 12, 8)  # (64 - 40) / 2: centrado também quando recolhida
        topo.addWidget(self.botao_recolher)
        topo.addStretch(1)

        disposicao = QVBoxLayout(self)
        disposicao.setContentsMargins(0, 0, 0, 12)
        disposicao.setSpacing(4)
        disposicao.addLayout(topo)
        for item in itens_principais():
            disposicao.addWidget(self._criar_item(item))
        disposicao.addStretch(1)
        divisor = QFrame(self)
        divisor.setObjectName("divisorBarraLateral")
        divisor.setFixedHeight(1)
        disposicao.addWidget(divisor)
        for item in itens_rodape():
            disposicao.addWidget(self._criar_item(item))
        self._aplicar()

    def _criar_item(self, item: ItemNavegacao) -> QPushButton:
        botao = QPushButton(item.texto, self)
        botao.setObjectName("itemNavegacao")
        botao.setToolTip(item.texto)
        botao.setEnabled(False)  # ativado quando a tela do item existir (`ativar_itens`)
        botao.clicked.connect(lambda: self.item_escolhido.emit(item.chave))
        self._botoes[item.chave] = (botao, item.texto)
        return botao

    @property
    def recolhida(self) -> bool:
        return self._preferencia_recolhida or self._estreita

    def botao(self, chave: str) -> QPushButton:
        return self._botoes[chave][0]

    def ativar_itens(self, chaves: set[str]) -> None:
        for chave, (botao, _texto) in self._botoes.items():
            botao.setEnabled(chave in chaves)

    def marcar_atual(self, chave: str | None) -> None:
        """Destaca o item da tela em exibição (seletor `[atual="true"]` da QSS)."""
        for item, (botao, _texto) in self._botoes.items():
            botao.setProperty("atual", item == chave)
            botao.style().unpolish(botao)
            botao.style().polish(botao)

    def alternar(self) -> None:
        """Botão de menu: recolhe ou expande (enquanto a janela está estreita, fica recolhida)."""
        self._preferencia_recolhida = not self._preferencia_recolhida
        self._aplicar()

    def definir_estreita(self, estreita: bool) -> None:
        if estreita != self._estreita:
            self._estreita = estreita
            self._aplicar()

    def _aplicar(self) -> None:
        recolhida = self.recolhida
        self.setFixedWidth(LARGURA_RECOLHIDA if recolhida else LARGURA_EXPANDIDA)
        self.setProperty("recolhida", recolhida)
        for botao, texto in self._botoes.values():
            # Sem ícones definidos ainda: recolhida mostra a inicial; o nome fica na dica.
            botao.setText(texto[:1] if recolhida else texto)
        self.botao_recolher.setToolTip(
            self.tr("Expandir menu") if recolhida else self.tr("Recolher menu")
        )
        self.botao_recolher.setEnabled(not self._estreita)
        # Reaplica a QSS (seletor [recolhida="true"]) na barra e nos itens.
        for widget in (self, *(botao for botao, _ in self._botoes.values())):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self.recolhida_mudou.emit(recolhida)
