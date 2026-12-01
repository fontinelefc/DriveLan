"""`POST /local/v1/app/erros`: erros do app gravados no log do serviço (FSD 19.1.2 e 23.8).

Sessão **SO**: basta a identidade do usuário do SO, verificada pelo middleware, porque o app
também precisa registrar erros sem conta logada. Cada registro vira uma linha do log com a origem
`app` e o usuário do SO e o PID de quem enviou (FSD 19.1.2). Os registros guardados na
contingência do app (FSD 19.1.5) chegam com a hora original, preservada no log.

Corpo: `{"registros": [{"ocorrido_em", "nivel", "modulo", "mensagem", "pilha"?, "codigo"?}]}`.
Qualquer item fora do formato invalida o pedido inteiro (`400 requisicao_invalida`), para o app
não apagar a contingência achando que tudo foi gravado.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from aiohttp import web

from drivelan.comum.protocolo import CodigoErro, agora_utc, codigo_log_valido, ler_data_iso
from drivelan.servico.api.local.aplicacao import (
    CHAVE_DEPENDENCIAS,
    ErroRota,
    identidade_do_pedido,
    ler_corpo_json,
    responder_json,
)
from drivelan.servico.log_erros import NivelLog

ORIGEM_APP = "app"
"""Origem das linhas de erros do app no log (FSD 19.1.2)."""

LIMITE_REGISTROS = 100
LIMITE_MENSAGEM = 2_000
LIMITE_PILHA = 16_000
LIMITE_MODULO = 200
NIVEIS_ACEITOS = {NivelLog.ERRO.value: NivelLog.ERRO, NivelLog.CRITICO.value: NivelLog.CRITICO}


@dataclass(frozen=True, slots=True)
class RegistroApp:
    """Um erro do app já validado."""

    ocorrido_em: datetime
    nivel: NivelLog
    modulo: str
    mensagem: str
    pilha: str | None
    codigo: str | None


def _invalido() -> ErroRota:
    return ErroRota.de_codigo(CodigoErro.REQUISICAO_INVALIDA)


def _texto(valor: object, limite: int, *, obrigatorio: bool = True) -> str | None:
    if valor is None and not obrigatorio:
        return None
    if not isinstance(valor, str) or len(valor) > limite or (obrigatorio and not valor.strip()):
        raise _invalido()
    return valor


def _ler_momento(valor: object) -> datetime:
    """Hora original do erro; uma data no futuro (relógio adiantado) vira agora."""
    if not isinstance(valor, str):
        raise _invalido()
    try:
        momento = ler_data_iso(valor)
    except ValueError:
        raise _invalido() from None
    agora = agora_utc()
    return agora if momento > agora else momento


def ler_registro(objeto: object) -> RegistroApp:
    """Valida um item de `registros` (formato e faixa, FSD 14.2)."""
    if not isinstance(objeto, dict):
        raise _invalido()
    texto_nivel = objeto.get("nivel")
    nivel = NIVEIS_ACEITOS.get(texto_nivel) if isinstance(texto_nivel, str) else None
    if nivel is None:
        raise _invalido()
    codigo = _texto(objeto.get("codigo"), 8, obrigatorio=False)
    if codigo is not None and not codigo_log_valido(codigo):
        raise _invalido()
    return RegistroApp(
        ocorrido_em=_ler_momento(objeto.get("ocorrido_em")),
        nivel=nivel,
        modulo=_texto(objeto.get("modulo"), LIMITE_MODULO) or "",
        mensagem=_texto(objeto.get("mensagem"), LIMITE_MENSAGEM) or "",
        pilha=_texto(objeto.get("pilha"), LIMITE_PILHA, obrigatorio=False),
        codigo=codigo,
    )


def ler_registros(corpo: dict[str, Any]) -> list[RegistroApp]:
    registros = corpo.get("registros")
    if not isinstance(registros, list) or not 1 <= len(registros) <= LIMITE_REGISTROS:
        raise _invalido()
    return [ler_registro(item) for item in registros]


async def registrar_erros(pedido: web.Request) -> web.Response:
    dependencias = pedido.app[CHAVE_DEPENDENCIAS]
    identidade = identidade_do_pedido(pedido)
    registros = ler_registros(await ler_corpo_json(pedido))
    for registro in registros:
        contexto: dict[str, object] = {
            "usuario_so": identidade.usuario_so,
            "pid": identidade.pid,
            "modulo": registro.modulo,
        }
        if registro.codigo is not None:
            contexto["codigo"] = registro.codigo
        dependencias.log.registrar(
            registro.nivel,
            ORIGEM_APP,
            registro.mensagem,
            contexto,
            momento=registro.ocorrido_em,
            pilha_texto=registro.pilha,
        )
    return responder_json({"gravados": len(registros)})
