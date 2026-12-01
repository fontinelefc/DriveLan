"""Rotas de cadastro e sessão do canal local (FSD 23.8, grupo "Sessão").

| Rota | Sessão | Corpo | Resposta |
|---|---|---|---|
| `POST /local/v1/contas` | — | `{"nome", "pin"}` | `201 {"conta": {"uuid", "nome"}, "mensagem"}` |
| `POST /local/v1/sessao` | — | `{"nome", "pin"}` | `{"sessao", "conta": {...}, "pin_temporario"}` |
| `POST /local/v1/sessao/desbloquear` | C | `{"pin"}` | `{"ok": true}` |
| `DELETE /local/v1/sessao` | C | — | `{"ok": true}` |

A camada só confere tipos e tamanhos; as regras decidem (FSD 5.4). O token volta só na resposta do
login e nunca é registrado (FSD 24.5).
"""

from aiohttp import web

from drivelan.comum.contas import mensagem_conta_criada
from drivelan.comum.protocolo import PREFIXO_LOCAL
from drivelan.servico.api.local.aplicacao import (
    exigir_sessao,
    identidade_do_pedido,
    ler_corpo_json,
    regras_contas,
    responder_json,
    texto_do_corpo,
)
from drivelan.servico.regras.sessoes import DadosConta

LIMITE_NOME = 128
"""Tamanho máximo aceito no corpo; o formato (3 a 32) é conferido pela regra."""

LIMITE_PIN = 16


def conta_para_json(conta: DadosConta) -> dict[str, object]:
    return {"uuid": conta.conta_uuid, "nome": conta.nome, "host": conta.host}


async def cadastrar(pedido: web.Request) -> web.Response:
    corpo = await ler_corpo_json(pedido)
    criada = await regras_contas(pedido).cadastrar(
        texto_do_corpo(corpo, "nome", LIMITE_NOME), texto_do_corpo(corpo, "pin", LIMITE_PIN)
    )
    return responder_json(
        {"conta": {"uuid": criada.uuid, "nome": criada.nome}, "mensagem": mensagem_conta_criada()},
        status=201,
    )


async def entrar(pedido: web.Request) -> web.Response:
    corpo = await ler_corpo_json(pedido)
    resultado = await regras_contas(pedido).entrar(
        texto_do_corpo(corpo, "nome", LIMITE_NOME),
        texto_do_corpo(corpo, "pin", LIMITE_PIN),
        identidade_do_pedido(pedido),
    )
    return responder_json(
        {
            "sessao": resultado.token,
            "conta": conta_para_json(resultado.conta),
            "pin_temporario": resultado.conta.pin_temporario,
        }
    )


async def desbloquear(pedido: web.Request) -> web.Response:
    sessao = exigir_sessao(pedido, aceitar_pin_temporario=True)
    corpo = await ler_corpo_json(pedido)
    await regras_contas(pedido).desbloquear(sessao, texto_do_corpo(corpo, "pin", LIMITE_PIN))
    return responder_json({"ok": True, "pin_temporario": sessao.conta.pin_temporario})


async def sair(pedido: web.Request) -> web.Response:
    regras_contas(pedido).sair(exigir_sessao(pedido, aceitar_pin_temporario=True))
    return responder_json({"ok": True})


def registrar_rotas(rotas: web.UrlDispatcher) -> None:
    rotas.add_post(f"{PREFIXO_LOCAL}/contas", cadastrar)
    rotas.add_post(f"{PREFIXO_LOCAL}/sessao", entrar)
    rotas.add_post(f"{PREFIXO_LOCAL}/sessao/desbloquear", desbloquear)
    rotas.add_delete(f"{PREFIXO_LOCAL}/sessao", sair)
