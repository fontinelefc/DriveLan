"""Carregador da folha de estilo central `recursos/estilo/drivelan.qss` (FSD 12.1).

Os tokens ficam declarados num bloco de comentário, entre as linhas `TOKENS` e `FIM-TOKENS`, no
formato `@nome: valor;`. Na carga, cada `@nome` usado nas regras é trocado pelo valor. Um token
usado e não declarado é erro, para que uma cor nunca fique faltando sem ninguém perceber.

Este é o **único** módulo do app que chama `setStyleSheet`: nenhum widget define cores no código.
"""

import re
from pathlib import Path

from PySide6.QtWidgets import QApplication

_RE_BLOCO = re.compile(r"^\s*\*?\s*TOKENS\s*$(.*?)^\s*\*?\s*FIM-TOKENS\s*$", re.M | re.S)
_RE_DECLARACAO = re.compile(r"^\s*\*?\s*@([a-z][a-z0-9-]*)\s*:\s*(.+?);", re.M)
_RE_USO = re.compile(r"@([a-z][a-z0-9-]*)")
_RE_COMENTARIO = re.compile(r"/\*.*?\*/", re.S)


class EstiloInvalido(Exception):
    """A folha QSS não tem o bloco de tokens ou usa um token não declarado."""


def ler_tokens(texto: str) -> dict[str, str]:
    """Tokens do bloco `TOKENS … FIM-TOKENS` (`{"fundo-base": "#0E1024", ...}`)."""
    bloco = _RE_BLOCO.search(texto)
    if bloco is None:
        raise EstiloInvalido("bloco TOKENS ausente")
    tokens = {nome: valor.strip() for nome, valor in _RE_DECLARACAO.findall(bloco.group(1))}
    if not tokens:
        raise EstiloInvalido("bloco TOKENS vazio")
    return tokens


def montar_estilo(texto: str) -> str:
    """Remove os comentários e substitui os tokens nas regras."""
    tokens = ler_tokens(texto)
    regras = _RE_COMENTARIO.sub("", texto)

    def _trocar(achado: re.Match[str]) -> str:
        nome = achado.group(1)
        try:
            return tokens[nome]
        except KeyError:
            raise EstiloInvalido(f"token não declarado: @{nome}") from None

    return _RE_USO.sub(_trocar, regras)


def carregar_estilo(arquivo: Path) -> str:
    return montar_estilo(arquivo.read_text(encoding="utf-8"))


def aplicar_estilo(aplicacao: QApplication, arquivo: Path) -> None:
    aplicacao.setStyleSheet(carregar_estilo(arquivo))
