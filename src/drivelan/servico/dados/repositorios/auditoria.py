"""Repositório da auditoria: somente inclusão (FSD 11.2 e 17.1).

A consulta com filtros, FTS5 e paginação é da Fase 9. Nenhum registro é editado; a exclusão é só
pela retenção (FSD 17.5).
"""

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NovoRegistroAuditoria:
    acao: str
    ator_tipo: str
    ocorrido_em: str
    identidade_id: int | None = None
    ator_rotulo: str | None = None
    pasta_id: int | None = None
    pasta_nome: str | None = None
    alvo_caminho: str | None = None
    alvo_caminho_novo: str | None = None
    detalhes_json: str | None = None


def inserir(conexao: sqlite3.Connection, registro: NovoRegistroAuditoria) -> int:
    cursor = conexao.execute(
        """
        INSERT INTO auditoria (
            pasta_id, pasta_nome, ator_tipo, identidade_id, ator_rotulo, acao,
            alvo_caminho, alvo_caminho_novo, detalhes, ocorrido_em
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            registro.pasta_id,
            registro.pasta_nome,
            registro.ator_tipo,
            registro.identidade_id,
            registro.ator_rotulo,
            registro.acao,
            registro.alvo_caminho,
            registro.alvo_caminho_novo,
            registro.detalhes_json,
            registro.ocorrido_em,
        ),
    )
    if cursor.lastrowid is None:
        raise sqlite3.DatabaseError("inclusão na auditoria sem identificador")
    return cursor.lastrowid
