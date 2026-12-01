"""Testes da instância única do app por usuário do SO (FSD 5.2)."""

import os
import sys
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from drivelan.app.instancia_unica import InstanciaUnica, nome_instancia


@pytest.fixture
def nome(pasta_curta: Path) -> str:
    return str(pasta_curta / "inst")


def test_segunda_instancia_avisa_a_primeira(qtbot: QtBot, nome: str) -> None:
    primeira = InstanciaUnica(nome)
    assert primeira.iniciar()
    try:
        with qtbot.waitSignal(primeira.mostrar_janela, timeout=3000):
            assert not InstanciaUnica(nome).iniciar()
    finally:
        primeira.parar()


@pytest.mark.skipif(sys.platform == "win32", reason="arquivo de socket (Linux)")
def test_servidor_que_sobrou_de_uma_queda_e_recuperado(qtbot: QtBot, nome: str) -> None:
    Path(nome).write_text("")  # arquivo órfão, sem ninguém escutando
    instancia = InstanciaUnica(nome)
    try:
        assert instancia.iniciar()
    finally:
        instancia.parar()


def test_depois_de_parar_outra_instancia_assume(qtbot: QtBot, nome: str) -> None:
    primeira = InstanciaUnica(nome)
    assert primeira.iniciar()
    primeira.parar()
    segunda = InstanciaUnica(nome)
    try:
        assert segunda.iniciar()
    finally:
        segunda.parar()


@pytest.mark.skipif(sys.platform == "win32", reason="UID (Linux)")
def test_nome_por_usuario_do_so_e_sufixo_de_desenvolvimento(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    producao = nome_instancia()
    assert producao == str(tmp_path / f"drivelan-app-{os.getuid()}")
    dev_a = nome_instancia("/a/local.sock")
    dev_b = nome_instancia("/b/local.sock")
    assert dev_a.startswith(producao + "-dev-") and dev_a != dev_b
    monkeypatch.delenv("XDG_RUNTIME_DIR")
    assert nome_instancia(usuario_so="1000") == "drivelan-app-1000"
