"""PIN segmentado (docs/DESIGN.md e FSD 12.3): só dígitos, avanço, colar, erro e tremor."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QLineEdit
from pytestqt.qtbot import QtBot

from drivelan.app.componentes.pin_segmentado import ALTURA_CAIXA, LARGURA_CAIXA, PinSegmentado
from drivelan.app.estilo import aplicar_estilo
from drivelan.app.recursos import arquivo_estilo


@pytest.fixture
def pin(qtbot: QtBot, qapp: QApplication) -> PinSegmentado:
    aplicar_estilo(qapp, arquivo_estilo())
    widget = PinSegmentado(4)
    qtbot.addWidget(widget)
    widget.show()
    qtbot.waitExposed(widget)
    widget.caixas[0].setFocus()
    return widget


def test_caixas_de_48x56_ocultas(pin: PinSegmentado) -> None:
    assert pin.digitos == 4
    for caixa in pin.caixas:
        assert (caixa.width(), caixa.height()) == (LARGURA_CAIXA, ALTURA_CAIXA) == (48, 56)
        assert caixa.echoMode() is QLineEdit.EchoMode.Password
    assert PinSegmentado(6).digitos == 6


def test_digitacao_avanca_e_conclui(qtbot: QtBot, pin: PinSegmentado) -> None:
    with qtbot.waitSignal(pin.concluido, timeout=1000):
        qtbot.keyClicks(pin.caixas[0], "1")
        for indice, digito in enumerate("234", start=1):
            qtbot.keyClicks(pin.caixas[indice], digito)
    assert pin.valor() == "1234"
    assert pin.completo()


def test_so_aceita_digitos(qtbot: QtBot, pin: PinSegmentado) -> None:
    qtbot.keyClicks(pin.caixas[0], "a")
    qtbot.keyClicks(pin.caixas[0], "-")
    assert pin.valor() == ""


def test_backspace_volta_para_a_caixa_anterior(qtbot: QtBot, pin: PinSegmentado) -> None:
    pin.definir_valor("12")
    assert pin.caixas[2].hasFocus()
    qtbot.keyClick(pin.caixas[2], Qt.Key.Key_Backspace)
    assert pin.valor() == "1"
    assert pin.caixas[1].hasFocus()


def test_colar_distribui_os_digitos(qtbot: QtBot, pin: PinSegmentado) -> None:
    QGuiApplication.clipboard().setText(" 98-76 ")
    with qtbot.waitSignal(pin.concluido, timeout=1000):
        qtbot.keyClick(pin.caixas[0], Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert pin.valor() == "9876"


def test_erro_treme_e_some_ao_digitar(qtbot: QtBot, pin: PinSegmentado) -> None:
    pin.tremer()
    assert pin.em_erro
    assert all(caixa.property("erro") is True for caixa in pin.caixas)
    qtbot.waitUntil(lambda: pin.layout().contentsMargins().left() == 12, timeout=2000)
    qtbot.keyClicks(pin.caixas[0], "5")
    assert not pin.em_erro


def test_limpar(pin: PinSegmentado) -> None:
    pin.definir_valor("1234")
    pin.limpar()
    assert pin.valor() == ""
    assert pin.caixas[0].hasFocus()
