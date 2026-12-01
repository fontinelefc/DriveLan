"""Repositório das contas locais e das suas identidades (FSD 11.2: `conta`, `identidade`,
`identidade_nome_historico`) e dos efeitos do bloqueio e da exclusão em outras tabelas.

Só SQL, sempre com parâmetros (sem regras de negócio, FSD 5.4). As funções recebem a conexão; quem
chama decide a transação (`BancoDados.gravar_em_transacao`), para que gravações em várias tabelas
fiquem numa transação só (FSD 11.4).
"""

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

SITUACAO_ATIVA = "ativa"
SITUACAO_DESATIVADA = "desativada"
SITUACAO_EXCLUIDA = "excluida"

PIN_INUTILIZADO = "!excluida"
"""Valor que substitui o hash do PIN de uma conta excluída: nunca confere (FSD 11.2)."""


@dataclass(frozen=True, slots=True)
class Conta:
    id: int
    uuid: str
    identidade_id: int
    nome: str
    nome_normalizado: str
    pin_hash: str
    situacao: str
    pin_temporario: bool
    erros_pin: int
    host_nome: str


@dataclass(frozen=True, slots=True)
class PastaDesativada:
    id: int
    nome: str


_SELECAO_CONTA = """
    SELECT c.id, c.uuid, c.identidade_id, c.nome, c.nome_normalizado, c.pin_hash, c.situacao,
           c.pin_temporario, c.erros_pin, i.host_nome
    FROM conta AS c JOIN identidade AS i ON i.id = c.identidade_id
"""


def _conta(linha: Any) -> Conta | None:
    if linha is None:
        return None
    return Conta(
        id=int(linha[0]),
        uuid=str(linha[1]),
        identidade_id=int(linha[2]),
        nome=str(linha[3]),
        nome_normalizado=str(linha[4]),
        pin_hash=str(linha[5]),
        situacao=str(linha[6]),
        pin_temporario=bool(linha[7]),
        erros_pin=int(linha[8]),
        host_nome=str(linha[9]),
    )


# ---------------------------------------------------------------- consultas


def buscar_por_nome(conexao: sqlite3.Connection, nome_normalizado: str) -> Conta | None:
    """Conta não excluída com o nome normalizado (NFC + casefold, FSD 11.1)."""
    linha = conexao.execute(
        _SELECAO_CONTA + " WHERE c.nome_normalizado = ? AND c.situacao <> ?",
        (nome_normalizado, SITUACAO_EXCLUIDA),
    ).fetchone()
    return _conta(linha)


def buscar_por_id(conexao: sqlite3.Connection, conta_id: int) -> Conta | None:
    return _conta(conexao.execute(_SELECAO_CONTA + " WHERE c.id = ?", (conta_id,)).fetchone())


def nome_em_uso(
    conexao: sqlite3.Connection, nome_normalizado: str, *, exceto_conta_id: int | None = None
) -> bool:
    linha = conexao.execute(
        "SELECT 1 FROM conta WHERE nome_normalizado = ? AND situacao <> ? AND id IS NOT ?",
        (nome_normalizado, SITUACAO_EXCLUIDA, exceto_conta_id),
    ).fetchone()
    return linha is not None


def contar_pastas_nao_apagadas(conexao: sqlite3.Connection, conta_id: int) -> int:
    linha = conexao.execute(
        "SELECT COUNT(*) FROM pasta WHERE conta_dono_id = ? AND situacao <> 'apagada'",
        (conta_id,),
    ).fetchone()
    return int(linha[0])


# ---------------------------------------------------------------- cadastro


def inserir_identidade(
    conexao: sqlite3.Connection,
    *,
    instalacao_id: str,
    conta_uuid: str,
    host_nome: str,
    nome: str,
    agora: str,
) -> int:
    cursor = conexao.execute(
        """
        INSERT INTO identidade (
            instalacao_id, conta_uuid, host_nome, nome_atual, nome_anterior, criado_em,
            atualizado_em
        ) VALUES (?, ?, ?, ?, NULL, ?, ?)
        """,
        (instalacao_id, conta_uuid, host_nome, nome, agora, agora),
    )
    return _id_inserido(cursor)


def inserir_conta(
    conexao: sqlite3.Connection,
    *,
    uuid: str,
    identidade_id: int,
    nome: str,
    nome_normalizado: str,
    pin_hash: str,
    agora: str,
) -> int:
    cursor = conexao.execute(
        """
        INSERT INTO conta (
            uuid, identidade_id, nome, nome_normalizado, pin_hash, situacao, pin_temporario,
            erros_pin, criado_em, atualizado_em
        ) VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?, ?)
        """,
        (uuid, identidade_id, nome, nome_normalizado, pin_hash, SITUACAO_ATIVA, agora, agora),
    )
    return _id_inserido(cursor)


def _id_inserido(cursor: sqlite3.Cursor) -> int:
    if cursor.lastrowid is None:
        raise sqlite3.DatabaseError("inclusão sem identificador")
    return cursor.lastrowid


# ---------------------------------------------------------------- PIN e erros


def incrementar_erros_pin(conexao: sqlite3.Connection, conta_id: int, agora: str) -> int | None:
    """Soma um erro seguido de PIN numa conta ativa; devolve o total (`None` se não está ativa)."""
    linha = conexao.execute(
        """
        UPDATE conta SET erros_pin = erros_pin + 1, atualizado_em = ?
        WHERE id = ? AND situacao = ?
        RETURNING erros_pin
        """,
        (agora, conta_id, SITUACAO_ATIVA),
    ).fetchone()
    return None if linha is None else int(linha[0])


def zerar_erros_pin(conexao: sqlite3.Connection, conta_id: int, agora: str) -> None:
    conexao.execute(
        "UPDATE conta SET erros_pin = 0, atualizado_em = ? WHERE id = ? AND erros_pin <> 0",
        (agora, conta_id),
    )


def atualizar_pin(conexao: sqlite3.Connection, conta_id: int, pin_hash: str, agora: str) -> None:
    """Grava o novo hash, encerra a exigência de troca e zera os erros (FSD 13.3 e 13.6)."""
    conexao.execute(
        """
        UPDATE conta SET pin_hash = ?, pin_temporario = 0, erros_pin = 0, atualizado_em = ?
        WHERE id = ?
        """,
        (pin_hash, agora, conta_id),
    )


# ---------------------------------------------------------------- nome (FSD 13.5)


def atualizar_nome(
    conexao: sqlite3.Connection,
    conta: Conta,
    *,
    nome_novo: str,
    nome_normalizado: str,
    agora: str,
) -> None:
    """Atualiza conta e identidade juntas e guarda o histórico (FSD 11.2)."""
    conexao.execute(
        "UPDATE conta SET nome = ?, nome_normalizado = ?, atualizado_em = ? WHERE id = ?",
        (nome_novo, nome_normalizado, agora, conta.id),
    )
    conexao.execute(
        """
        UPDATE identidade SET nome_anterior = nome_atual, nome_atual = ?, atualizado_em = ?
        WHERE id = ?
        """,
        (nome_novo, agora, conta.identidade_id),
    )
    conexao.execute(
        """
        INSERT INTO identidade_nome_historico (identidade_id, nome_anterior, nome_novo, alterado_em)
        VALUES (?, ?, ?, ?)
        """,
        (conta.identidade_id, conta.nome, nome_novo, agora),
    )


# ---------------------------------------------------------------- bloqueio (FSD 13.4)


def desativar_conta(conexao: sqlite3.Connection, conta_id: int, agora: str) -> None:
    conexao.execute(
        "UPDATE conta SET situacao = ?, desativada_em = ?, atualizado_em = ? WHERE id = ?",
        (SITUACAO_DESATIVADA, agora, agora, conta_id),
    )


def desativar_pastas_por_bloqueio(
    conexao: sqlite3.Connection, conta_id: int, agora: str
) -> list[PastaDesativada]:
    """Pastas `ativa` ou `em_encerramento` da conta → `desativada` com marca de bloqueio."""
    linhas = conexao.execute(
        """
        UPDATE pasta
        SET situacao = 'desativada', desativada_por_bloqueio = 1, desativada_em = ?,
            atualizado_em = ?
        WHERE conta_dono_id = ? AND situacao IN ('ativa', 'em_encerramento')
        RETURNING id, nome
        """,
        (agora, agora, conta_id),
    ).fetchall()
    return sorted((PastaDesativada(int(i), str(n)) for i, n in linhas), key=lambda p: p.id)


def cancelar_encerramentos_programados(
    conexao: sqlite3.Connection, pasta_ids: Sequence[int], agora: str
) -> list[int]:
    """Encerramentos `programado` das pastas → `cancelado`; devolve as pastas afetadas."""
    canceladas: list[int] = []
    for pasta_id in pasta_ids:
        linha = conexao.execute(
            """
            UPDATE pasta_encerramento SET situacao = 'cancelado', atualizado_em = ?
            WHERE pasta_id = ? AND situacao = 'programado'
            RETURNING pasta_id
            """,
            (agora, pasta_id),
        ).fetchone()
        if linha is not None:
            canceladas.append(int(linha[0]))
    return canceladas


def suspender_acessos_cliente(conexao: sqlite3.Connection, conta_id: int, agora: str) -> int:
    """Acessos que reconectam (`ativo` e `desativada`, FSD 13.11) → `suspenso` (RN-06, 14.5)."""
    cursor = conexao.execute(
        """
        UPDATE cliente_acesso SET situacao = 'suspenso', atualizado_em = ?
        WHERE conta_id = ? AND situacao IN ('ativo', 'desativada')
        """,
        (agora, conta_id),
    )
    return cursor.rowcount


# ---------------------------------------------------------------- exclusão (FSD 13.7)


@dataclass(frozen=True, slots=True)
class DadosClienteApagados:
    acessos: int
    servidores_manuais: int
    edicoes_ativas: int


def apagar_dados_cliente(conexao: sqlite3.Connection, conta_id: int) -> DadosClienteApagados:
    """Edições ativas, acessos de cliente (as pendências caem em cascata) e servidores manuais."""
    edicoes = conexao.execute(
        "DELETE FROM cliente_edicao_ativa WHERE conta_id = ?", (conta_id,)
    ).rowcount
    acessos = conexao.execute("DELETE FROM cliente_acesso WHERE conta_id = ?", (conta_id,)).rowcount
    servidores = conexao.execute(
        "DELETE FROM cliente_servidor_manual WHERE conta_id = ?", (conta_id,)
    ).rowcount
    return DadosClienteApagados(acessos, servidores, edicoes)


def marcar_excluida(conexao: sqlite3.Connection, conta_id: int, agora: str) -> None:
    """A linha e a identidade permanecem para a auditoria (RN-09, FSD 11.2)."""
    conexao.execute(
        """
        UPDATE conta
        SET situacao = ?, pin_hash = ?, erros_pin = 0, pin_temporario = 0, excluida_em = ?,
            atualizado_em = ?
        WHERE id = ?
        """,
        (SITUACAO_EXCLUIDA, PIN_INUTILIZADO, agora, agora, conta_id),
    )
