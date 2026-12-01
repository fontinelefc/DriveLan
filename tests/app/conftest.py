"""Fixtures dos testes do app: Qt sem tela (offscreen), ponte e pasta curta para sockets."""

import asyncio
import os
import shutil
import tempfile
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from aiohttp import WSMsgType, web

from drivelan.app.ponte_assincrona import PonteAssincrona
from drivelan.comum.protocolo import MensagemEvento

# Precisa valer antes da QApplication, que o pytest-qt cria sob demanda (fixture `qapp`).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def pasta_curta() -> Iterator[Path]:
    """Pasta temporária de caminho curto, para caber no limite do socket Unix (108 bytes)."""
    caminho = Path(tempfile.mkdtemp(prefix="dl-"))
    try:
        yield caminho
    finally:
        shutil.rmtree(caminho, ignore_errors=True)


@pytest.fixture
def ponte(qapp: object, pasta_curta: Path) -> Iterator[PonteAssincrona]:
    """Ponte apontando para um socket que não existe (serviço indisponível)."""
    instancia = PonteAssincrona(str(pasta_curta / "sem-servico.sock"), tempo_limite=2)
    try:
        yield instancia
    finally:
        instancia.encerrar()


# ---------------------------------------------------------------- serviço falso


@dataclass(frozen=True)
class PedidoRecebido:
    metodo: str
    rota: str
    corpo: Any
    sessao: str | None


class ServicoFalso:
    """Canal local mínimo (estado, eventos e app/erros) num socket Unix, em thread própria.

    As demais rotas respondem o que o teste roteirizar em `responder(metodo, rota, status, corpo)`
    e ficam registradas em `pedidos`. Os testes do app não importam o serviço real (`servico/` e
    `app/` são separados); os testes de `tests/integracao/` usam o `drivelan-service` de verdade.
    """

    def __init__(self, endereco: Path) -> None:
        self.endereco = str(endereco)
        self.pronto = True
        self.erros_recebidos: list[dict[str, Any]] = []
        self.responder_erros_com: int | None = None
        self._laco = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._laco.run_forever, daemon=True)
        self._thread.start()
        self._runner: web.AppRunner | None = None
        self._sockets: set[web.WebSocketResponse] = set()
        self.roteiro: dict[tuple[str, str], tuple[int, Any]] = {}
        self.pedidos: list[PedidoRecebido] = []

    def _aplicacao(self) -> web.Application:
        aplicacao = web.Application()
        aplicacao.router.add_get("/local/v1/estado", self._estado)
        aplicacao.router.add_get("/local/v1/eventos", self._eventos)
        aplicacao.router.add_post("/local/v1/app/erros", self._erros)
        aplicacao.router.add_route("*", "/local/v1/{rota:.+}", self._roteirizada)
        return aplicacao

    def responder(self, metodo: str, rota: str, status: int, corpo: Any) -> None:
        self.roteiro[(metodo, rota)] = (status, corpo)

    def pedidos_para(self, metodo: str, rota: str) -> list[PedidoRecebido]:
        return [p for p in self.pedidos if (p.metodo, p.rota) == (metodo, rota)]

    async def _roteirizada(self, pedido: web.Request) -> web.Response:
        rota = pedido.match_info["rota"]
        corpo = await pedido.json() if pedido.can_read_body else None
        self.pedidos.append(
            PedidoRecebido(pedido.method, rota, corpo, pedido.headers.get("X-DriveLan-Sessao"))
        )
        status, resposta = self.roteiro.get(
            (pedido.method, rota),
            (404, erro_protocolo("nao_encontrado", "Não foi possível concluir a ação.")),
        )
        return web.json_response(resposta, status=status)

    async def _estado(self, _pedido: web.Request) -> web.Response:
        return web.json_response(
            {"versao": "9.9.9", "versao_protocolo": 1, "host": "pc-teste", "pronto": self.pronto}
        )

    async def _eventos(self, pedido: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse()
        await ws.prepare(pedido)
        self._sockets.add(ws)
        try:
            async for mensagem in ws:
                if mensagem.type is WSMsgType.ERROR:
                    break
        finally:
            self._sockets.discard(ws)
        return ws

    async def _erros(self, pedido: web.Request) -> web.Response:
        if self.responder_erros_com is not None:
            erro = {"erro": {"codigo": "requisicao_invalida", "mensagem": "x", "dados": {}}}
            return web.json_response(erro, status=self.responder_erros_com)
        corpo = await pedido.json()
        self.erros_recebidos.extend(corpo["registros"])
        return web.json_response({"gravados": len(corpo["registros"])})

    def _rodar(self, corrotina: Any) -> Any:
        return asyncio.run_coroutine_threadsafe(corrotina, self._laco).result(10)

    def iniciar(self) -> None:
        async def _iniciar() -> None:
            self._runner = web.AppRunner(self._aplicacao(), shutdown_timeout=0.5)
            await self._runner.setup()
            await web.UnixSite(self._runner, self.endereco).start()

        self._rodar(_iniciar())

    def parar(self) -> None:
        async def _parar() -> None:
            for ws in list(self._sockets):
                await ws.close()
            if self._runner is not None:
                await self._runner.cleanup()
                self._runner = None

        self._rodar(_parar())
        Path(self.endereco).unlink(missing_ok=True)

    def enviar_evento(self, mensagem: object) -> None:
        async def _enviar() -> None:
            for ws in list(self._sockets):
                await ws.send_json(mensagem)

        self._rodar(_enviar())

    @property
    def conexoes_eventos(self) -> int:
        return len(self._sockets)

    def encerrar(self) -> None:
        self.parar()
        self._laco.call_soon_threadsafe(self._laco.stop)
        self._thread.join(5)
        self._laco.close()


@pytest.fixture
def servico_falso(pasta_curta: Path) -> Iterator[ServicoFalso]:
    servico = ServicoFalso(pasta_curta / "s.sock")
    try:
        yield servico
    finally:
        servico.encerrar()


def evento_de_teste() -> dict[str, Any]:
    return MensagemEvento.criar("teste", {"n": 1}).para_json()


def erro_protocolo(codigo: str, mensagem: str, **dados: Any) -> dict[str, Any]:
    """Corpo de erro no formato da seção 23.6."""
    return {"erro": {"codigo": codigo, "mensagem": mensagem, "dados": dados}}
