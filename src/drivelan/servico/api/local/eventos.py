"""`GET /local/v1/eventos`: WebSocket de eventos do canal local (FSD 23.8).

O WebSocket é aberto com a identidade do usuário do SO (sessão "C ou SO") e mantido vivo por ping
a cada 30 segundos (FSD 23.5). O WebSocket do processo do app mantém a sessão de conta desse
processo (fechado por mais de 60 s, a sessão termina, FSD 15.5) e recebe os eventos dela, como
`sessao_encerrada` (Fase 7). Notificações, transferências e `mostrar_lixeira_so` entram nas fases
que os produzem.
"""

from aiohttp import WSMsgType, web

from drivelan.servico.api.local.aplicacao import CHAVE_DEPENDENCIAS, identidade_do_pedido

INTERVALO_PING = 30.0
"""Ping do WebSocket a cada 30 segundos (FSD 23.5)."""


async def abrir_eventos(pedido: web.Request) -> web.WebSocketResponse:
    dependencias = pedido.app[CHAVE_DEPENDENCIAS]
    identidade = identidade_do_pedido(pedido)
    ws = web.WebSocketResponse(heartbeat=INTERVALO_PING)
    await ws.prepare(pedido)
    dependencias.conexoes_eventos.adicionar(ws, identidade)
    try:
        async for mensagem in ws:
            if mensagem.type is WSMsgType.ERROR:
                break
            # Nenhuma mensagem do app é esperada nesta fase; são ignoradas.
    finally:
        dependencias.conexoes_eventos.remover(ws)
    return ws
