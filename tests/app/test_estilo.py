"""Testes do carregador da QSS central e da regra "nenhum widget define cores" (FSD 12.1)."""

import re
from pathlib import Path

import pytest

from drivelan.app.estilo import EstiloInvalido, carregar_estilo, ler_tokens, montar_estilo
from drivelan.app.recursos import arquivo_estilo

RAIZ = Path(__file__).resolve().parents[2]
PASTA_APP = RAIZ / "src" / "drivelan" / "app"

PALETA_FSD_12_1 = {
    "fundo-base": "#0E1024",
    "fundo-painel": "#181B3A",
    "fundo-elevado": "#22264C",
    "borda": "#2A2E5C",
    "primaria": "#3D6BFF",
    "secundaria": "#8B5CF6",
    "terciaria": "#22D3EE",
    "texto": "#F1F3FF",
    "texto-suave": "#A3A8D6",
    "status-online": "#22C55E",
    "status-offline": "#64748B",
    "status-atencao": "#F59E0B",
    "status-erro": "#F43F5E",
    "fundo-modal": "rgba(5, 7, 18, 0.6)",
    "raio-cartao": "12px",
    "raio-controle": "8px",
}


def test_tokens_da_folha_oficial_seguem_a_paleta_do_fsd() -> None:
    tokens = ler_tokens(arquivo_estilo().read_text(encoding="utf-8"))
    for nome, valor in PALETA_FSD_12_1.items():
        assert tokens[nome] == valor
    assert tokens["fonte-interface"] == '"Inter"'
    assert tokens["fonte-mono"] == '"JetBrains Mono"'


def test_folha_oficial_carrega_sem_tokens_sobrando() -> None:
    estilo = carregar_estilo(arquivo_estilo())
    assert "@" not in estilo
    assert "/*" not in estilo
    assert "#0E1024" in estilo and "#botaoTitulo" in estilo


def test_cores_das_regras_vem_so_dos_tokens() -> None:
    # Nas regras (fora do bloco de comentário dos tokens) não pode haver cor escrita à mão.
    texto = arquivo_estilo().read_text(encoding="utf-8")
    regras = re.sub(r"/\*.*?\*/", "", texto, flags=re.S)
    assert not re.search(r"#[0-9A-Fa-f]{3,8}\b", regras)
    assert "rgba(" not in regras and "rgb(" not in regras


def test_substitui_o_token_mais_longo_sem_confundir_prefixos() -> None:
    texto = "/*\n * TOKENS\n * @texto: #111;\n * @texto-suave: #222;\n * FIM-TOKENS\n */\n"
    texto += "A { color: @texto; } B { color: @texto-suave; }"
    assert montar_estilo(texto).strip() == "A { color: #111; } B { color: #222; }"


def test_token_nao_declarado_e_erro() -> None:
    texto = "/*\n * TOKENS\n * @a: 1px;\n * FIM-TOKENS\n */\nA { margin: @b; }"
    with pytest.raises(EstiloInvalido, match="@b"):
        montar_estilo(texto)


def test_sem_bloco_de_tokens_e_erro() -> None:
    with pytest.raises(EstiloInvalido):
        montar_estilo("A { color: red; }")


# ---------------------------------------------------------------- nenhuma cor no código

_PROIBIDOS = [
    (re.compile(r"""["']#[0-9A-Fa-f]{3,8}["']"""), "cor hexadecimal"),
    (re.compile(r"\brgba?\("), "rgb()/rgba()"),
    (re.compile(r"""QColor\(\s*["'\d]"""), "QColor com valor"),
    (re.compile(r"Qt\.GlobalColor|Qt\.(white|black|red|green|blue)\b"), "cor do Qt"),
    (re.compile(r"\.setStyleSheet\("), "setStyleSheet fora do carregador"),
]


def _arquivos_do_app() -> list[Path]:
    return [a for a in PASTA_APP.rglob("*.py") if a.name != "estilo.py"]


@pytest.mark.parametrize("arquivo", _arquivos_do_app(), ids=lambda a: a.name)
def test_nenhum_widget_define_cores_no_codigo(arquivo: Path) -> None:
    texto = arquivo.read_text(encoding="utf-8")
    for padrao, descricao in _PROIBIDOS:
        assert not padrao.search(texto), f"{arquivo.name}: {descricao}"
