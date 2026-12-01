"""Testes dos erros do app: envio ao serviço e contingência local (FSD 19.1.2 e 19.1.5)."""

import io
import json
import os
import stat
import sys
import threading
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot
from tests.app.conftest import ServicoFalso

from drivelan.app.log_app import (
    MENSAGEM_ERRO_INESPERADO,
    SUFIXO_ENVIANDO,
    Contingencia,
    LogApp,
    criar_registro,
    instalar_ganchos,
)
from drivelan.app.ponte_assincrona import PonteAssincrona
from drivelan.comum.protocolo import codigo_log_valido

POSIX = os.name == "posix"
HOJE = date(2026, 11, 28)


def _falha() -> BaseException:
    try:
        raise RuntimeError("falha de teste")
    except RuntimeError as erro:
        return erro


@pytest.fixture
def contingencia(pasta_curta: Path) -> Contingencia:
    return Contingencia(pasta_curta / "log-contingencia", hoje=lambda: HOJE)


@pytest.fixture
def log_app(
    qtbot: QtBot, servico_falso: ServicoFalso, contingencia: Contingencia
) -> Iterator[LogApp]:
    ponte = PonteAssincrona(servico_falso.endereco, tempo_limite=2)
    try:
        yield LogApp(ponte, contingencia, saida=io.StringIO())
    finally:
        ponte.encerrar()


def test_registro_tem_codigo_modulo_e_pilha_sem_variaveis_locais() -> None:
    segredo_local = "123456"  # noqa: F841 — variável local não pode ir para o log
    registro = criar_registro(_falha())
    assert codigo_log_valido(registro.codigo)
    assert registro.mensagem == MENSAGEM_ERRO_INESPERADO
    assert registro.nivel == "ERRO"
    assert registro.modulo.endswith("test_log_app")
    assert registro.pilha is not None and "RuntimeError: falha de teste" in registro.pilha
    assert "123456" not in json.dumps(registro.para_json())


def test_erro_com_servico_no_ar_vai_para_o_servico(
    qtbot: QtBot, servico_falso: ServicoFalso, log_app: LogApp, contingencia: Contingencia
) -> None:
    servico_falso.iniciar()
    with qtbot.waitSignal(log_app.registro_tratado, timeout=3000):
        codigo = log_app.registrar_excecao(_falha())
    assert [r["codigo"] for r in servico_falso.erros_recebidos] == [codigo]
    assert not contingencia.pasta.exists()


def test_sem_servico_grava_contingencia_e_envia_quando_volta(
    qtbot: QtBot, servico_falso: ServicoFalso, log_app: LogApp, contingencia: Contingencia
) -> None:
    with qtbot.waitSignal(log_app.registro_tratado, timeout=3000):
        primeiro = log_app.registrar_excecao(_falha())
    with qtbot.waitSignal(log_app.registro_tratado, timeout=3000):
        segundo = log_app.registrar_excecao(_falha())
    arquivo = contingencia.pasta / "2026-11-28.log"
    linhas = arquivo.read_text(encoding="utf-8").splitlines()
    assert [json.loads(linha)["codigo"] for linha in linhas] == [primeiro, segundo]
    if POSIX:
        assert stat.S_IMODE(contingencia.pasta.stat().st_mode) == 0o700
        assert stat.S_IMODE(arquivo.stat().st_mode) == 0o600

    servico_falso.iniciar()
    with qtbot.waitSignal(log_app.contingencia_enviada, timeout=3000) as sinal:
        log_app.enviar_contingencia()
    assert sinal.args == [2]
    assert [r["codigo"] for r in servico_falso.erros_recebidos] == [primeiro, segundo]
    assert list(contingencia.pasta.iterdir()) == []


def test_envio_interrompido_fica_para_a_proxima_vez(
    qtbot: QtBot, servico_falso: ServicoFalso, log_app: LogApp, contingencia: Contingencia
) -> None:
    contingencia.gravar(criar_registro(_falha()))
    with qtbot.waitSignal(log_app.contingencia_enviada, timeout=3000) as sinal:
        log_app.enviar_contingencia()  # serviço fora do ar
    assert sinal.args == [0]
    assert [a.name for a in contingencia.pasta.iterdir()] == [f"2026-11-28.log{SUFIXO_ENVIANDO}"]
    contingencia.gravar(criar_registro(_falha()))  # erro novo durante a falha

    servico_falso.iniciar()
    with qtbot.waitSignal(log_app.contingencia_enviada, timeout=3000) as sinal:
        log_app.enviar_contingencia()
    assert sinal.args == [2]
    assert list(contingencia.pasta.iterdir()) == []


def test_recusa_do_servico_nao_volta_para_a_contingencia(
    qtbot: QtBot, servico_falso: ServicoFalso, log_app: LogApp, contingencia: Contingencia
) -> None:
    servico_falso.responder_erros_com = 400
    servico_falso.iniciar()
    with qtbot.waitSignal(log_app.registro_tratado, timeout=3000):
        log_app.registrar_excecao(_falha())
    assert not contingencia.pasta.exists()


def test_linhas_corrompidas_sao_ignoradas(contingencia: Contingencia) -> None:
    contingencia.pasta.mkdir(parents=True)
    arquivo = contingencia.pasta / "2026-11-27.log"
    arquivo.write_text('{"a": 1}\nnão é json\n[1]\n{"b": 2}\n', encoding="utf-8")
    assert Contingencia.ler(arquivo) == [{"a": 1}, {"b": 2}]


def test_erros_da_ponte_e_de_outras_threads_chegam_ao_log(
    qtbot: QtBot, servico_falso: ServicoFalso, log_app: LogApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    servico_falso.iniciar()
    monkeypatch.setattr(sys, "excepthook", lambda *_: None)
    monkeypatch.setattr(threading, "excepthook", lambda _a: None)
    instalar_ganchos(log_app)

    def quebra() -> None:
        raise ValueError("erro numa thread")

    with qtbot.waitSignal(log_app.registro_tratado, timeout=3000):
        thread = threading.Thread(target=quebra)
        thread.start()
        thread.join()
    with qtbot.waitSignal(log_app.registro_tratado, timeout=3000):
        sys.excepthook(KeyError, KeyError("x"), None)
    assert len(servico_falso.erros_recebidos) == 2
