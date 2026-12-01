"""Recursos embutidos do app: fontes, ícone e pastas de `recursos/` (FSD 3.3).

O app nunca depende de fontes instaladas no computador nem baixa nada (FSD 3.3 e 3.4). Durante o
desenvolvimento, `recursos/` fica na raiz do repositório; o empacotamento (Fase 27) decide onde
ele fica no pacote instalado e ajusta `pasta_recursos`.
"""

from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication

FAMILIA_INTERFACE = "Inter"
FAMILIA_MONO = "JetBrains Mono"
TAMANHO_FONTE_PADRAO = 14
"""Corpo padrão da interface: 14 px (docs/DESIGN.md, body-md)."""

ARQUIVO_LOGO = "drivelan-logo.jpg"


class RecursoAusente(Exception):
    """Um arquivo obrigatório de `recursos/` não foi encontrado ou não pôde ser carregado."""


def pasta_recursos() -> Path:
    """Pasta `recursos/` (raiz do repositório: `src/drivelan/app/recursos.py` → 4 níveis acima)."""
    return Path(__file__).resolve().parents[3] / "recursos"


def arquivo_estilo() -> Path:
    return pasta_recursos() / "estilo" / "drivelan.qss"


def carregar_fontes() -> set[str]:
    """Registra todas as fontes de `recursos/fontes/` e devolve as famílias registradas."""
    familias: set[str] = set()
    for arquivo in sorted((pasta_recursos() / "fontes").rglob("*.ttf")):
        identificador = QFontDatabase.addApplicationFont(str(arquivo))
        if identificador < 0:
            raise RecursoAusente(f"fonte inválida: {arquivo.name}")
        familias.update(QFontDatabase.applicationFontFamilies(identificador))
    for exigida in (FAMILIA_INTERFACE, FAMILIA_MONO):
        if exigida not in familias:
            raise RecursoAusente(f"família ausente: {exigida}")
    return familias


def aplicar_fonte_padrao(aplicacao: QApplication) -> None:
    """Inter em toda a interface (FSD 12.1); a QSS reforça a família e os tamanhos."""
    fonte = QFont(FAMILIA_INTERFACE)
    fonte.setPixelSize(TAMANHO_FONTE_PADRAO)
    aplicacao.setFont(fonte)


def icone_app() -> QIcon:
    """Ícone da janela a partir da logo oficial (formatos por plataforma: Fase 27)."""
    arquivo = pasta_recursos() / "icones" / ARQUIVO_LOGO
    icone = QIcon(str(arquivo))
    if icone.isNull():
        raise RecursoAusente(f"ícone ausente: {arquivo.name}")
    return icone
