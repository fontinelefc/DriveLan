"""Contas e sessão com o `drivelan-service` real (subprocesso), FSD 13.1 a 13.7, 14.4 e 15.5.

Usa o Argon2id de produção (64 MiB, 3 iterações). O segundo processo do app é simulado por um
subprocesso Python que abre o WebSocket de eventos e faz login: a sessão fica vinculada ao PID
dele, e um novo login na mesma conta (deste processo) precisa encerrá-la com `sessao_encerrada`.
"""

import asyncio
import json
import signal
import subprocess
import sys
import textwrap
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio

from drivelan.comum.canal_local import (
    ClienteCanalLocal,
    ErroCanalLocal,
    ServicoIndisponivel,
    cabecalhos_sessao,
)
from drivelan.comum.contas import mensagem_login_incorreto, mensagem_sessao_terminou
from drivelan.comum.diretorios import diretorios_servico
from drivelan.comum.protocolo import CodigoErro

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="sinais e socket Unix (Linux)")

TEMPO_LIMITE = 30.0

SEGUNDO_APP = textwrap.dedent(
    """
    import asyncio, json, sys
    from drivelan.comum.canal_local import ClienteCanalLocal

    async def principal(endereco, nome, pin):
        async with ClienteCanalLocal(endereco) as cliente:
            ws = await cliente.abrir_eventos()
            await cliente.pedir_json("POST", "sessao", json={"nome": nome, "pin": pin})
            print("pronto", flush=True)
            mensagem = await ws.receive_str(timeout=30)
            print(mensagem, flush=True)
            await ws.close()

    asyncio.run(principal(*sys.argv[1:4]))
    """
)


@pytest_asyncio.fixture
async def servico(pasta_curta: Path) -> AsyncIterator[str]:
    dados = pasta_curta / "s"
    processo = subprocess.Popen(  # noqa: S603 — comando fixo do próprio projeto
        [sys.executable, "-m", "drivelan.servico", "--console", "--dados", str(dados)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    endereco = diretorios_servico(dados).canal_local
    try:
        await _esperar_pronto(endereco)
        yield endereco
    finally:
        if processo.poll() is None:
            processo.send_signal(signal.SIGTERM)
            try:
                processo.wait(20)
            except subprocess.TimeoutExpired:
                processo.kill()
                processo.wait()


async def _esperar_pronto(endereco: str) -> None:
    async def tentar() -> None:
        while True:
            try:
                async with ClienteCanalLocal(endereco) as cliente:
                    if (await cliente.obter_estado()).pronto:
                        return
            except (ServicoIndisponivel, ErroCanalLocal):
                pass
            await asyncio.sleep(0.2)

    await asyncio.wait_for(tentar(), TEMPO_LIMITE)


async def _pedir(
    cliente: ClienteCanalLocal, metodo: str, rota: str, token: str | None = None, **corpo: Any
) -> Any:
    opcoes: dict[str, Any] = {"json": corpo} if corpo else {}
    if token is not None:
        opcoes["headers"] = cabecalhos_sessao(token)
    return await cliente.pedir_json(metodo, rota, **opcoes)


@pytest.mark.asyncio
async def test_ciclo_completo_da_conta(servico: str) -> None:
    async with ClienteCanalLocal(servico, tempo_limite=TEMPO_LIMITE) as cliente:
        await _pedir(cliente, "POST", "contas", nome="joao", pin="1234")
        login = await _pedir(cliente, "POST", "sessao", nome="JOAO", pin="1234")
        token = login["sessao"]
        resposta = await _pedir(cliente, "PUT", "conta/nome", token, nome="joao.silva")
        assert resposta["conta"]["nome"] == "joao.silva"
        await _pedir(cliente, "PUT", "conta/pin", token, pin_atual="1234", pin_novo="9876")
        await _pedir(cliente, "DELETE", "sessao", token)

        with pytest.raises(ErroCanalLocal) as erro:
            await _pedir(cliente, "PUT", "conta/nome", token, nome="outro")
        assert erro.value.erro is not None
        assert erro.value.erro.mensagem == mensagem_sessao_terminou()

        with pytest.raises(ErroCanalLocal) as erro:
            await _pedir(cliente, "POST", "sessao", nome="joao.silva", pin="1234")
        assert erro.value.erro is not None
        assert erro.value.erro.mensagem == mensagem_login_incorreto(4)

        novo = await _pedir(cliente, "POST", "sessao", nome="joao.silva", pin="9876")
        await _pedir(cliente, "DELETE", "conta", novo["sessao"], pin="9876")
        with pytest.raises(ErroCanalLocal) as erro:
            await _pedir(cliente, "POST", "sessao", nome="joao.silva", pin="9876")
        assert erro.value.erro is not None
        assert erro.value.erro.codigo is CodigoErro.PIN_INCORRETO


@pytest.mark.asyncio
async def test_login_em_outro_processo_encerra_a_sessao_anterior(servico: str) -> None:
    async with ClienteCanalLocal(servico, tempo_limite=TEMPO_LIMITE) as cliente:
        await _pedir(cliente, "POST", "contas", nome="maria", pin="2468")
        segundo = await asyncio.create_subprocess_exec(
            sys.executable,
            "-c",
            SEGUNDO_APP,
            servico,
            "maria",
            "2468",
            stdout=asyncio.subprocess.PIPE,
        )
        try:
            assert segundo.stdout is not None
            linha = await asyncio.wait_for(segundo.stdout.readline(), TEMPO_LIMITE)
            assert linha.decode().strip() == "pronto"
            await _pedir(cliente, "POST", "sessao", nome="maria", pin="2468")
            linha = await asyncio.wait_for(segundo.stdout.readline(), TEMPO_LIMITE)
            evento = json.loads(linha)
            assert evento["tipo"] == "sessao_encerrada"
            assert evento["dados"] == {"motivo": "outra_sessao"}
            assert await asyncio.wait_for(segundo.wait(), TEMPO_LIMITE) == 0
        finally:
            if segundo.returncode is None:
                segundo.kill()
                await segundo.wait()
