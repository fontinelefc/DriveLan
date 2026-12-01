"""Rotas da própria conta no canal local (FSD 23.8, grupo "Conta"), todas com sessão (C).

| Rota | Corpo | Resposta |
|---|---|---|
| `PUT /local/v1/conta/pin` | `{"pin_atual"?, "pin_novo"}` | `{"ok": true}` |
| `PUT /local/v1/conta/nome` | `{"nome"}` | `{"conta": {"uuid", "nome", "host"}}` |
| `DELETE /local/v1/conta` | `{"pin"}` | `{"ok": true}` |

`PUT /conta/pin` é a única rota (além de sair) aceita com o PIN temporário pendente: é a troca
obrigatória (FSD 12.4 e 13.3), que não pede o PIN atual.
"""

from aiohttp import web

from drivelan.comum.protocolo import PREFIXO_LOCAL
from drivelan.servico.api.local.aplicacao import (
    exigir_sessao,
    ler_corpo_json,
    regras_contas,
    responder_json,
    texto_do_corpo,
    texto_opcional_do_corpo,
)
from drivelan.servico.api.local.sessao import LIMITE_NOME, LIMITE_PIN, conta_para_json


async def trocar_pin(pedido: web.Request) -> web.Response:
    sessao = exigir_sessao(pedido, aceitar_pin_temporario=True)
    corpo = await ler_corpo_json(pedido)
    await regras_contas(pedido).trocar_pin(
        sessao,
        texto_opcional_do_corpo(corpo, "pin_atual", LIMITE_PIN),
        texto_do_corpo(corpo, "pin_novo", LIMITE_PIN),
    )
    return responder_json({"ok": True})


async def trocar_nome(pedido: web.Request) -> web.Response:
    sessao = exigir_sessao(pedido)
    corpo = await ler_corpo_json(pedido)
    await regras_contas(pedido).trocar_nome(sessao, texto_do_corpo(corpo, "nome", LIMITE_NOME))
    return responder_json({"conta": conta_para_json(sessao.conta)})


async def excluir(pedido: web.Request) -> web.Response:
    sessao = exigir_sessao(pedido)
    corpo = await ler_corpo_json(pedido)
    await regras_contas(pedido).excluir(sessao, texto_do_corpo(corpo, "pin", LIMITE_PIN))
    return responder_json({"ok": True})


def registrar_rotas(rotas: web.UrlDispatcher) -> None:
    rotas.add_put(f"{PREFIXO_LOCAL}/conta/pin", trocar_pin)
    rotas.add_put(f"{PREFIXO_LOCAL}/conta/nome", trocar_nome)
    rotas.add_delete(f"{PREFIXO_LOCAL}/conta", excluir)
