"""Testes da `PonteAssincrona`: resultados por sinais na thread da interface (FSD 5.4)."""

import asyncio
import threading

import pytest
from pytestqt.qtbot import QtBot

from drivelan.app.ponte_assincrona import PonteAssincrona
from drivelan.comum.canal_local import ClienteCanalLocal, ServicoIndisponivel


def test_resultado_chega_na_thread_da_interface(qtbot: QtBot, ponte: PonteAssincrona) -> None:
    threads: dict[str, threading.Thread] = {}

    async def trabalho(_cliente: ClienteCanalLocal) -> int:
        threads["corrotina"] = threading.current_thread()
        await asyncio.sleep(0.01)
        return 42

    recebidos: list[tuple[object, threading.Thread]] = []
    tarefa = ponte.executar(trabalho)
    tarefa.concluida.connect(lambda valor: recebidos.append((valor, threading.current_thread())))
    qtbot.waitUntil(lambda: bool(recebidos), timeout=3000)
    assert recebidos[0] == (42, threading.main_thread())
    assert threads["corrotina"] is ponte.thread_do_laco
    assert ponte.tarefas_pendentes == 0


def test_falha_esperada_chega_em_falhou_sem_erro_inesperado(
    qtbot: QtBot, ponte: PonteAssincrona
) -> None:
    inesperados: list[object] = []
    ponte.erro_inesperado.connect(inesperados.append)

    async def estado(cliente: ClienteCanalLocal) -> object:
        return await cliente.obter_estado()

    tarefa = ponte.executar(estado)
    with qtbot.waitSignal(tarefa.falhou, timeout=3000) as sinal:
        pass
    assert isinstance(sinal.args[0], ServicoIndisponivel)
    assert inesperados == []


def test_falha_inesperada_tambem_vai_para_erro_inesperado(
    qtbot: QtBot, ponte: PonteAssincrona
) -> None:
    async def quebra(_cliente: ClienteCanalLocal) -> object:
        raise ValueError("falha")

    with qtbot.waitSignal(ponte.erro_inesperado, timeout=3000) as sinal:
        ponte.executar(quebra)
    assert isinstance(sinal.args[0], ValueError)


def test_cancelar_nao_emite_resultado(qtbot: QtBot, ponte: PonteAssincrona) -> None:
    async def demorada(_cliente: ClienteCanalLocal) -> object:
        await asyncio.sleep(30)
        return "não deveria chegar"

    recebidos: list[object] = []
    tarefa = ponte.executar(demorada)
    tarefa.concluida.connect(recebidos.append)
    tarefa.falhou.connect(recebidos.append)
    tarefa.cancelar()
    qtbot.waitUntil(lambda: ponte.tarefas_pendentes == 0, timeout=3000)
    qtbot.wait(50)
    assert recebidos == []


def test_publicar_entrega_na_thread_da_interface(qtbot: QtBot, ponte: PonteAssincrona) -> None:
    recebidos: list[tuple[object, threading.Thread]] = []
    ponte.evento_recebido.connect(lambda m: recebidos.append((m, threading.current_thread())))

    async def publica(_cliente: ClienteCanalLocal) -> None:
        ponte.publicar({"tipo": "teste"})

    ponte.executar(publica)
    qtbot.waitUntil(lambda: bool(recebidos), timeout=3000)
    assert recebidos[0] == ({"tipo": "teste"}, threading.main_thread())


def test_encerrar_cancela_pendentes_e_e_idempotente(qtbot: QtBot, ponte: PonteAssincrona) -> None:
    async def demorada(_cliente: ClienteCanalLocal) -> None:
        await asyncio.sleep(30)

    ponte.executar(demorada)
    ponte.encerrar()
    ponte.encerrar()
    assert not ponte.thread_do_laco.is_alive()
    with pytest.raises(RuntimeError):
        ponte.executar(demorada)
