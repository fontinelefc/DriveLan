"""Testes dos recursos embutidos: fontes e ícone (FSD 3.3)."""

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from drivelan.app.recursos import (
    FAMILIA_INTERFACE,
    FAMILIA_MONO,
    aplicar_fonte_padrao,
    carregar_fontes,
    icone_app,
)


def test_fontes_embutidas_sao_registradas(qapp: QApplication) -> None:
    familias = carregar_fontes()
    assert {FAMILIA_INTERFACE, FAMILIA_MONO} <= familias
    assert FAMILIA_INTERFACE in QFontDatabase.families()


def test_fonte_padrao_inter_14px(qapp: QApplication) -> None:
    carregar_fontes()
    aplicar_fonte_padrao(qapp)
    assert qapp.font().family() == FAMILIA_INTERFACE
    assert qapp.font().pixelSize() == 14


def test_icone_da_logo_oficial(qapp: QApplication) -> None:
    assert not icone_app().isNull()
