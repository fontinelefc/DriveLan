"""PIN segmentado (docs/DESIGN.md, "Segmented PIN Authentication Inputs"; FSD 12.3 e 12.7).

Uma caixa de 48 × 56 px por dígito (4 para a conta, 6 para a pasta), em JetBrains Mono. O PIN
fica oculto: não existe "Visualizar PIN" (FSD 2). Aceita só dígitos, avança sozinho, volta com
Backspace, aceita colar o PIN inteiro e emite `concluido` quando todas as caixas estão preenchidas.

As cores de foco e de erro vêm da QSS (`#caixaPin`, `#caixaPin[erro="true"]`); em erro, o campo
treme na horizontal (animação das margens, sem mexer no layout de quem o contém).
"""

import math

from PySide6.QtCore import QEvent, QObject, QRegularExpression, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QGuiApplication, QKeyEvent, QKeySequence, QRegularExpressionValidator
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QWidget

LARGURA_CAIXA, ALTURA_CAIXA = 48, 56
ESPACO_ENTRE_CAIXAS = 12
MARGEM_TREMOR = 12
"""Folga lateral reservada para o tremor não cortar as caixas."""

DURACAO_TREMOR_MS = 420
AMPLITUDE_TREMOR = 8
OSCILACOES_TREMOR = 3


class PinSegmentado(QWidget):
    concluido = Signal()
    alterado = Signal()

    def __init__(
        self, digitos: int, parent: QWidget | None = None, *, centralizado: bool = True
    ) -> None:
        super().__init__(parent)
        self.setObjectName("pinSegmentado")
        self._margem_esquerda = MARGEM_TREMOR if centralizado else 0
        self._disposicao = QHBoxLayout(self)
        self._disposicao.setSpacing(ESPACO_ENTRE_CAIXAS)
        self._disposicao.setContentsMargins(self._margem_esquerda, 0, MARGEM_TREMOR, 0)
        if centralizado:
            self._disposicao.addStretch(1)
        validador = QRegularExpressionValidator(QRegularExpression("[0-9]"), self)
        self.caixas: list[QLineEdit] = []
        for indice in range(digitos):
            caixa = QLineEdit(self)
            caixa.setObjectName("caixaPin")
            caixa.setFixedSize(LARGURA_CAIXA, ALTURA_CAIXA)
            caixa.setMaxLength(1)
            caixa.setAlignment(Qt.AlignmentFlag.AlignCenter)
            caixa.setEchoMode(QLineEdit.EchoMode.Password)
            caixa.setValidator(validador)
            caixa.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
            caixa.setAccessibleName(self.tr("Dígito {n} do PIN").format(n=indice + 1))
            caixa.textEdited.connect(lambda texto, i=indice: self._ao_digitar(i, texto))
            caixa.installEventFilter(self)
            self.caixas.append(caixa)
            self._disposicao.addWidget(caixa)
        self._disposicao.addStretch(1)
        self.setFocusProxy(self.caixas[0])
        self._tremor = QVariantAnimation(self)
        self._tremor.setDuration(DURACAO_TREMOR_MS)
        self._tremor.setStartValue(0.0)
        self._tremor.setEndValue(1.0)
        self._tremor.valueChanged.connect(self._aplicar_tremor)
        self._tremor.finished.connect(lambda: self._aplicar_tremor(1.0))

    # ------------------------------------------------------------ valor

    @property
    def digitos(self) -> int:
        return len(self.caixas)

    def valor(self) -> str:
        return "".join(caixa.text() for caixa in self.caixas)

    def completo(self) -> bool:
        return len(self.valor()) == self.digitos

    def limpar(self) -> None:
        for caixa in self.caixas:
            caixa.clear()
        self.caixas[0].setFocus()

    def definir_valor(self, texto: str) -> None:
        """Distribui os dígitos de `texto` pelas caixas (usado ao colar)."""
        digitos = [c for c in texto if c in "0123456789"][: self.digitos]
        for indice, caixa in enumerate(self.caixas):
            caixa.setText(digitos[indice] if indice < len(digitos) else "")
        self.alterado.emit()
        foco = min(len(digitos), self.digitos - 1)
        self.caixas[foco].setFocus()
        if len(digitos) == self.digitos:
            self.concluido.emit()

    # ------------------------------------------------------------ erro e tremor

    def definir_erro(self, erro: bool) -> None:
        for caixa in self.caixas:
            caixa.setProperty("erro", erro)
            caixa.style().unpolish(caixa)
            caixa.style().polish(caixa)

    @property
    def em_erro(self) -> bool:
        return bool(self.caixas[0].property("erro"))

    def tremer(self) -> None:
        """Animação horizontal de erro (docs/DESIGN.md)."""
        self.definir_erro(True)
        self._tremor.stop()
        self._tremor.start()

    def _aplicar_tremor(self, progresso: object) -> None:
        t = float(progresso)  # type: ignore[arg-type]
        deslocamento = round(
            AMPLITUDE_TREMOR * math.sin(t * math.pi * 2 * OSCILACOES_TREMOR) * (1 - t)
        )
        # Sem folga à esquerda (alinhado com o rótulo), o tremor só desloca para a direita.
        esquerda = max(self._margem_esquerda + deslocamento, 0)
        self._disposicao.setContentsMargins(esquerda, 0, MARGEM_TREMOR - deslocamento, 0)

    # ------------------------------------------------------------ digitação

    def _ao_digitar(self, indice: int, texto: str) -> None:
        if self.em_erro:
            self.definir_erro(False)
        self.alterado.emit()
        if texto and indice + 1 < self.digitos:
            self.caixas[indice + 1].setFocus()
            self.caixas[indice + 1].selectAll()
        elif texto and self.completo():
            self.concluido.emit()

    def eventFilter(self, objeto: QObject, evento: QEvent) -> bool:
        if (
            evento.type() is QEvent.Type.KeyPress
            and isinstance(evento, QKeyEvent)
            and isinstance(objeto, QLineEdit)
            and objeto in self.caixas
            and self._tratar_tecla(self.caixas.index(objeto), evento)
        ):
            return True
        return super().eventFilter(objeto, evento)

    def _tratar_tecla(self, indice: int, evento: QKeyEvent) -> bool:
        caixa = self.caixas[indice]
        if evento.matches(QKeySequence.StandardKey.Paste):
            self.definir_valor(QGuiApplication.clipboard().text())
            return True
        tecla = evento.key()
        if tecla == Qt.Key.Key_Backspace and not caixa.text() and indice > 0:
            anterior = self.caixas[indice - 1]
            anterior.clear()
            anterior.setFocus()
            self.alterado.emit()
            return True
        if tecla == Qt.Key.Key_Left and indice > 0:
            self.caixas[indice - 1].setFocus()
            return True
        if tecla == Qt.Key.Key_Right and indice + 1 < self.digitos:
            self.caixas[indice + 1].setFocus()
            return True
        if len(evento.text()) == 1 and evento.text() in "0123456789" and caixa.text():
            # Caixa já preenchida: o novo dígito substitui o atual.
            caixa.setText(evento.text())
            self._ao_digitar(indice, evento.text())
            return True
        return False
