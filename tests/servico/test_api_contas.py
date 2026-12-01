"""Rotas de contas e sessão do canal local sobre o socket real (FSD 23.8, 15.5 e 15.7)."""

import io
import json
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import aiohttp
import pytest
import pytest_asyncio
from tests.servico.conftest import PARAMETROS_RAPIDOS

from drivelan.comum.canal_local import (
    ClienteCanalLocal,
    ErroCanalLocal,
    cabecalhos_sessao,
    url_local,
)
from drivelan.comum.contas import (
    TIPO_EVENTO_SESSAO_ENCERRADA,
    mensagem_conta_bloqueada,
    mensagem_conta_criada,
    mensagem_login_incorreto,
    mensagem_sessao_terminou,
)
from drivelan.comum.protocolo import CodigoErro, MensagemEvento, mensagem_ou_generica
from drivelan.servico.api.local.aplicacao import DependenciasCanal, criar_aplicacao
from drivelan.servico.api.local.servidor import CanalLocal
from drivelan.servico.dados.banco import BancoDados
from drivelan.servico.log_erros import LogErros
from drivelan.servico.regras.contas import RegrasContas
from drivelan.servico.regras.credenciais import HasherPin
from drivelan.servico.regras.sessoes import GerenciadorSessoes

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="socket Unix (Linux)")

PIN = "1234"


@dataclass
class Ambiente:
    endereco: str
    banco: BancoDados
    sessoes: GerenciadorSessoes


@pytest_asyncio.fixture
async def ambiente(pasta_curta: Path) -> AsyncIterator[Ambiente]:
    log = LogErros(pasta_curta / "logs", saida_erro=io.StringIO())
    banco = BancoDados.abrir(pasta_curta / "dados" / "drivelan.db", log)
    sessoes = GerenciadorSessoes(log)
    contas = RegrasContas(banco, HasherPin(PARAMETROS_RAPIDOS), sessoes)
    dependencias = DependenciasCanal(log=log, pronto=lambda: True, sessoes=sessoes, contas=contas)
    endereco = str(pasta_curta / "local.sock")
    canal = CanalLocal(endereco, criar_aplicacao(dependencias), log, producao=False)
    await canal.iniciar()
    try:
        yield Ambiente(endereco, banco, sessoes)
    finally:
        await canal.parar()
        banco.fechar()


async def _pedir(
    cliente: ClienteCanalLocal, metodo: str, rota: str, token: str | None = None, **corpo: Any
) -> Any:
    opcoes: dict[str, Any] = {"json": corpo} if corpo else {}
    if token is not None:
        opcoes["headers"] = cabecalhos_sessao(token)
    return await cliente.pedir_json(metodo, rota, **opcoes)


async def _falha(
    cliente: ClienteCanalLocal, metodo: str, rota: str, token: str | None = None, **corpo: Any
) -> ErroCanalLocal:
    with pytest.raises(ErroCanalLocal) as erro:
        await _pedir(cliente, metodo, rota, token, **corpo)
    assert erro.value.erro is not None, "resposta fora do formato 23.6"
    return erro.value


async def _entrar(cliente: ClienteCanalLocal, nome: str = "joao") -> str:
    await _pedir(cliente, "POST", "contas", nome=nome, pin=PIN)
    resposta = await _pedir(cliente, "POST", "sessao", nome=nome, pin=PIN)
    return str(resposta["sessao"])


@pytest.mark.asyncio
async def test_cadastro_login_e_saida(ambiente: Ambiente) -> None:
    async with ClienteCanalLocal(ambiente.endereco) as cliente:
        criada = await _pedir(cliente, "POST", "contas", nome="João", pin=PIN)
        assert criada["conta"]["nome"] == "João"
        assert criada["mensagem"] == mensagem_conta_criada()
        login = await _pedir(cliente, "POST", "sessao", nome="joão", pin=PIN)
        assert login["pin_temporario"] is False
        assert login["conta"]["uuid"] == criada["conta"]["uuid"]
        assert login["conta"]["host"]
        token = login["sessao"]
        assert await _pedir(cliente, "POST", "sessao/desbloquear", token, pin=PIN) == {
            "ok": True,
            "pin_temporario": False,
        }
        assert await _pedir(cliente, "DELETE", "sessao", token) == {"ok": True}
        erro = await _falha(cliente, "POST", "sessao/desbloquear", token, pin=PIN)
        assert erro.status == 401


@pytest.mark.asyncio
async def test_rotas_c_sem_sessao_respondem_401(ambiente: Ambiente) -> None:
    async with ClienteCanalLocal(ambiente.endereco) as cliente:
        for metodo, rota in [
            ("POST", "sessao/desbloquear"),
            ("DELETE", "sessao"),
            ("PUT", "conta/pin"),
            ("PUT", "conta/nome"),
            ("DELETE", "conta"),
        ]:
            for token in (None, "token-inventado"):
                erro = await _falha(cliente, metodo, rota, token, pin=PIN)
                assert erro.status == 401
                assert erro.erro is not None
                assert erro.erro.codigo is CodigoErro.SESSAO_INVALIDA
                assert erro.erro.mensagem == mensagem_sessao_terminou()


@pytest.mark.asyncio
async def test_erros_de_formato_e_de_pin_no_formato_23_6(ambiente: Ambiente) -> None:
    async with ClienteCanalLocal(ambiente.endereco) as cliente:
        erro = await _falha(cliente, "POST", "contas", nome="a b", pin=PIN)
        assert (erro.status, erro.erro and erro.erro.codigo) == (400, CodigoErro.NOME_INVALIDO)
        erro = await _falha(cliente, "POST", "contas", nome=123, pin=PIN)
        assert (erro.status, erro.erro and erro.erro.codigo) == (
            400,
            CodigoErro.REQUISICAO_INVALIDA,
        )
        erro = await _falha(cliente, "POST", "sessao", nome="x" * 129, pin=PIN)
        assert erro.status == 400
        await _pedir(cliente, "POST", "contas", nome="joao", pin=PIN)
        erro = await _falha(cliente, "POST", "contas", nome="JOAO", pin=PIN)
        assert (erro.status, erro.erro and erro.erro.codigo) == (409, CodigoErro.NOME_EXISTENTE)
        erro = await _falha(cliente, "POST", "sessao", nome="joao", pin="0000")
        assert erro.status == 401
        assert erro.erro is not None
        assert erro.erro.codigo is CodigoErro.PIN_INCORRETO
        assert erro.erro.mensagem == mensagem_login_incorreto(4)
        assert erro.erro.dados == {"tentativas_restantes": 4}


@pytest.mark.asyncio
async def test_pin_temporario_so_permite_trocar_o_pin(ambiente: Ambiente) -> None:
    async with ClienteCanalLocal(ambiente.endereco) as cliente:
        await _pedir(cliente, "POST", "contas", nome="joao", pin=PIN)
        ambiente.banco.escrever_sincrono(lambda c: c.execute("UPDATE conta SET pin_temporario = 1"))
        login = await _pedir(cliente, "POST", "sessao", nome="joao", pin=PIN)
        assert login["pin_temporario"] is True
        token = login["sessao"]
        erro = await _falha(cliente, "PUT", "conta/nome", token, nome="outro")
        assert erro.status == 403
        assert erro.erro is not None
        assert erro.erro.mensagem == mensagem_ou_generica(CodigoErro.ACESSO_NEGADO)
        await _pedir(cliente, "PUT", "conta/pin", token, pin_novo="9876")
        resposta = await _pedir(cliente, "PUT", "conta/nome", token, nome="joao.silva")
        assert resposta["conta"]["nome"] == "joao.silva"


@pytest.mark.asyncio
async def test_troca_de_pin_nome_e_exclusao(ambiente: Ambiente) -> None:
    async with ClienteCanalLocal(ambiente.endereco) as cliente:
        token = await _entrar(cliente)
        await _pedir(cliente, "PUT", "conta/pin", token, pin_atual=PIN, pin_novo="5678")
        erro = await _falha(cliente, "DELETE", "conta", token, pin=PIN)
        assert erro.erro is not None
        assert erro.erro.codigo is CodigoErro.PIN_INCORRETO
        assert await _pedir(cliente, "DELETE", "conta", token, pin="5678") == {"ok": True}
        erro = await _falha(cliente, "PUT", "conta/nome", token, nome="novo")
        assert erro.status == 401


@pytest.mark.asyncio
async def test_websocket_do_processo_recebe_sessao_encerrada(ambiente: Ambiente) -> None:
    async with (
        ClienteCanalLocal(ambiente.endereco) as cliente,
        aiohttp.ClientSession(connector=aiohttp.UnixConnector(ambiente.endereco)) as sessao_http,
        sessao_http.ws_connect(url_local("eventos")) as ws,
    ):
        token = await _entrar(cliente)
        for _ in range(4):
            await _falha(cliente, "POST", "sessao/desbloquear", token, pin="0000")
        erro = await _falha(cliente, "POST", "sessao/desbloquear", token, pin="0000")
        assert erro.erro is not None
        assert erro.erro.mensagem == mensagem_conta_bloqueada()
        mensagem = MensagemEvento.de_json(json.loads(await ws.receive_str(timeout=5)))
        assert mensagem.tipo == TIPO_EVENTO_SESSAO_ENCERRADA
        assert mensagem.dados == {"motivo": "conta_bloqueada"}


@pytest.mark.asyncio
async def test_fechar_o_websocket_inicia_a_contagem_da_sessao(ambiente: Ambiente) -> None:
    async with ClienteCanalLocal(ambiente.endereco) as cliente:
        async with (
            aiohttp.ClientSession(connector=aiohttp.UnixConnector(ambiente.endereco)) as http,
            http.ws_connect(url_local("eventos")) as ws,
        ):
            await ws.send_str("ping")
            token = await _entrar(cliente)
            (sessao,) = ambiente.sessoes._por_hash.values()
            assert sessao.eventos_fechados_desde is None
        # O WebSocket fechou; a conexão HTTP do cliente continua e a sessão segue válida.
        for _ in range(50):
            if sessao.eventos_fechados_desde is not None:
                break
            await _pedir(cliente, "POST", "sessao/desbloquear", token, pin=PIN)
        assert sessao.eventos_fechados_desde is not None
        assert await _pedir(cliente, "POST", "sessao/desbloquear", token, pin=PIN)
