"""Hash Argon2id dos PINs (FSD 15.1): parâmetros, verificação e execução fora do laço."""

import asyncio
import threading

import pytest
from argon2 import extract_parameters
from tests.servico.conftest import PARAMETROS_RAPIDOS

from drivelan.servico.regras.credenciais import PARAMETROS_PRODUCAO, HasherPin


def test_parametros_de_producao_da_secao_15_1() -> None:
    assert PARAMETROS_PRODUCAO.memoria_kib == 64 * 1024
    assert PARAMETROS_PRODUCAO.iteracoes == 3
    assert PARAMETROS_PRODUCAO.paralelismo == 1
    assert PARAMETROS_PRODUCAO.tamanho_sal == 16


def test_hash_de_producao_e_argon2id_com_os_parametros() -> None:
    hasher = HasherPin()
    codificado = hasher.gerar_sincrono("1234")
    assert codificado.startswith("$argon2id$")
    parametros = extract_parameters(codificado)
    assert parametros.memory_cost == 64 * 1024
    assert parametros.time_cost == 3
    assert parametros.parallelism == 1
    assert parametros.salt_len == 16
    assert "1234" not in codificado
    assert hasher.verificar_sincrono(codificado, "1234")
    assert not hasher.verificar_sincrono(codificado, "4321")


def test_sal_aleatorio() -> None:
    hasher = HasherPin(PARAMETROS_RAPIDOS)
    assert hasher.gerar_sincrono("1234") != hasher.gerar_sincrono("1234")


def test_hash_inutilizado_ou_invalido_nunca_confere() -> None:
    hasher = HasherPin(PARAMETROS_RAPIDOS)
    assert not hasher.verificar_sincrono("!excluida", "1234")
    assert not hasher.verificar_sincrono("", "1234")


@pytest.mark.asyncio
async def test_calculo_fora_da_thread_do_laco() -> None:
    hasher = HasherPin(PARAMETROS_RAPIDOS)
    threads: list[str] = []
    original = hasher.gerar_sincrono

    def espiao(segredo: str) -> str:
        threads.append(threading.current_thread().name)
        return original(segredo)

    hasher.gerar_sincrono = espiao  # type: ignore[method-assign]
    codificado = await hasher.gerar("5555")
    assert threads and threads[0] != threading.current_thread().name
    assert await hasher.verificar(codificado, "5555")
    assert not await hasher.verificar(codificado, "5556")


@pytest.mark.asyncio
async def test_hash_ficticio_calculado_uma_vez() -> None:
    hasher = HasherPin(PARAMETROS_RAPIDOS)
    await asyncio.gather(hasher.preparar(), hasher.preparar())
    primeiro = hasher._hash_ficticio
    assert primeiro is not None
    await hasher.verificar_ficticio("1234")
    assert hasher._hash_ficticio == primeiro
