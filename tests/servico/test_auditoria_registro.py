"""Gravação de eventos na auditoria (FSD 17): campos, ator e recusa de segredos."""

import io
import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from drivelan.servico.dados.banco import BancoDados
from drivelan.servico.log_erros import LogErros
from drivelan.servico.regras.auditoria import AcaoAuditoria, AtorAuditoria, registrar

AGORA = "2026-12-01T12:00:00.000Z"


@pytest.fixture
def banco(tmp_path: Path) -> Iterator[BancoDados]:
    log = LogErros(tmp_path / "logs", saida_erro=io.StringIO())
    instancia = BancoDados.abrir(tmp_path / "drivelan.db", log)
    yield instancia
    instancia.fechar()


def test_codigos_da_secao_17_2() -> None:
    assert len(AcaoAuditoria) == 40
    assert AcaoAuditoria.CONTA_BLOQUEADA == "conta_bloqueada"
    assert AcaoAuditoria("identidade_nome_alterado")


def test_registro_com_detalhes_em_json(banco: BancoDados) -> None:
    def gravar(conexao: sqlite3.Connection) -> int:
        return registrar(
            conexao,
            AcaoAuditoria.ADMIN_LOGS_LIMPOS,
            AtorAuditoria.ADMINISTRADOR,
            AGORA,
            ator_rotulo="Administrador do sistema",
            detalhes={"escopo": "mês", "quantidade": 3},
        )

    identificador = banco.gravar_em_transacao_sincrono(gravar)
    linha = banco.ler_sincrono(
        lambda c: c.execute(
            "SELECT acao, ator_tipo, ator_rotulo, detalhes, ocorrido_em FROM auditoria "
            "WHERE id = ?",
            (identificador,),
        ).fetchone()
    )
    assert linha[:3] == ("admin_logs_limpos", "administrador", "Administrador do sistema")
    assert json.loads(linha[3]) == {"escopo": "mês", "quantidade": 3}
    assert linha[4] == AGORA


@pytest.mark.parametrize(
    "detalhes",
    [
        {"pin": "1234"},
        {"token_acesso": "x"},
        {"externo": {"chave": "y"}},
        {"lista": [{"senha": 1}]},
    ],
)
def test_segredos_sao_recusados(banco: BancoDados, detalhes: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="segredos"):
        banco.gravar_em_transacao_sincrono(
            lambda c: registrar(
                c, AcaoAuditoria.CONTA_PIN_TROCADO, AtorAuditoria.SISTEMA, AGORA, detalhes=detalhes
            )
        )
    assert banco.ler_sincrono(lambda c: c.execute("SELECT COUNT(*) FROM auditoria").fetchone()) == (
        0,
    )


def test_evento_de_usuario_exige_identidade(banco: BancoDados) -> None:
    with pytest.raises(ValueError, match="identidade"):
        banco.gravar_em_transacao_sincrono(
            lambda c: registrar(c, AcaoAuditoria.CONTA_EXCLUIDA, AtorAuditoria.USUARIO, AGORA)
        )
