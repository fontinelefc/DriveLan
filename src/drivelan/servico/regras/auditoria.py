"""Registro de eventos na auditoria (FSD 9.3 e 17).

Nesta fase só a gravação existe, usada pelos eventos de conta. A consulta com escopo, filtros e
paginação chega na Fase 9, que reaproveita este módulo como serviço único de registro.

PINs, tokens, a chave e o conteúdo de arquivos **nunca** vão para a auditoria (FSD 17.2): uma chave
de `detalhes` com nome de segredo é recusada com erro de programação, antes de gravar.
"""

import json
import sqlite3
from collections.abc import Mapping
from enum import StrEnum

from drivelan.servico.dados.repositorios import auditoria as repositorio
from drivelan.servico.log_erros import chave_sensivel


class AcaoAuditoria(StrEnum):
    """Códigos da seção 17.2."""

    PASTA_CRIADA = "pasta_criada"
    ARQUIVO_CRIADO = "arquivo_criado"
    ARQUIVO_SUBSTITUIDO = "arquivo_substituido"
    SUBPASTA_CRIADA = "subpasta_criada"
    ARQUIVO_EDITADO = "arquivo_editado"
    ITEM_RENOMEADO = "item_renomeado"
    ITEM_MOVIDO = "item_movido"
    ITEM_EXCLUIDO = "item_excluido"
    ITEM_RESTAURADO = "item_restaurado"
    LIXEIRA_ESVAZIADA = "lixeira_esvaziada"
    LIXEIRA_ITEM_EXPIRADO = "lixeira_item_expirado"
    USUARIO_ENTROU = "usuario_entrou"
    USUARIO_SAIU = "usuario_saiu"
    USUARIO_DESCONECTADO = "usuario_desconectado"
    USUARIO_BLOQUEADO = "usuario_bloqueado"
    USUARIO_DESBLOQUEADO = "usuario_desbloqueado"
    PIN_PASTA_TROCADO = "pin_pasta_trocado"
    PIN_PASTA_BLOQUEIO_TEMPORARIO = "pin_pasta_bloqueio_temporario"
    CONFLITO_SALVAMENTO = "conflito_salvamento"
    EDICAO_LIBERADA_AUTOMATICA = "edicao_liberada_automatica"
    EDICAO_LIBERADA_MANUAL = "edicao_liberada_manual"
    ALTERACAO_PENDENTE_ENVIADA = "alteracao_pendente_enviada"
    ENCERRAMENTO_PROGRAMADO = "encerramento_programado"
    ENCERRAMENTO_ALTERADO = "encerramento_alterado"
    ENCERRAMENTO_CANCELADO = "encerramento_cancelado"
    PASTA_DESATIVADA = "pasta_desativada"
    PASTA_REATIVADA = "pasta_reativada"
    PASTA_APAGADA = "pasta_apagada"
    PASTA_ENVIADA_LIXEIRA_SO = "pasta_enviada_lixeira_so"
    CONTA_BLOQUEADA = "conta_bloqueada"
    CONTA_PIN_TROCADO = "conta_pin_trocado"
    CONTA_NOME_ALTERADO = "conta_nome_alterado"
    IDENTIDADE_NOME_ALTERADO = "identidade_nome_alterado"
    CONTA_EXCLUIDA = "conta_excluida"
    CONTA_REATIVADA = "conta_reativada"
    CHAVE_ADMIN_INCORRETA = "chave_admin_incorreta"
    CHAVE_ADMIN_BLOQUEIO = "chave_admin_bloqueio"
    ADMIN_ACESSO = "admin_acesso"
    ADMIN_PIN_TEMPORARIO = "admin_pin_temporario"
    ADMIN_LOGS_LIMPOS = "admin_logs_limpos"


class AtorAuditoria(StrEnum):
    """Tipos de ator da tabela `auditoria` (FSD 11.2)."""

    USUARIO = "usuario"
    ADMINISTRADOR = "administrador"
    SISTEMA = "sistema"
    COMPUTADOR = "computador"


def _conferir_sem_segredos(valor: object, caminho: str = "detalhes") -> None:
    if isinstance(valor, Mapping):
        for chave, interno in valor.items():
            if chave_sensivel(str(chave)):
                raise ValueError(f"{caminho}.{chave}: segredos não podem ir para a auditoria")
            _conferir_sem_segredos(interno, f"{caminho}.{chave}")
    elif isinstance(valor, list | tuple):
        for item in valor:
            _conferir_sem_segredos(item, caminho)


def registrar(
    conexao: sqlite3.Connection,
    acao: AcaoAuditoria,
    ator: AtorAuditoria,
    ocorrido_em: str,
    *,
    identidade_id: int | None = None,
    ator_rotulo: str | None = None,
    pasta_id: int | None = None,
    pasta_nome: str | None = None,
    alvo_caminho: str | None = None,
    alvo_caminho_novo: str | None = None,
    detalhes: Mapping[str, object] | None = None,
) -> int:
    """Grava um evento na transação em andamento de `conexao` e devolve o `id`."""
    if ator is AtorAuditoria.USUARIO and identidade_id is None:
        raise ValueError("evento de usuário exige a identidade")
    detalhes_json = None
    if detalhes:
        _conferir_sem_segredos(detalhes)
        detalhes_json = json.dumps(dict(detalhes), ensure_ascii=False, sort_keys=True)
    return repositorio.inserir(
        conexao,
        repositorio.NovoRegistroAuditoria(
            acao=acao.value,
            ator_tipo=ator.value,
            ocorrido_em=ocorrido_em,
            identidade_id=identidade_id,
            ator_rotulo=ator_rotulo,
            pasta_id=pasta_id,
            pasta_nome=pasta_nome,
            alvo_caminho=alvo_caminho,
            alvo_caminho_novo=alvo_caminho_novo,
            detalhes_json=detalhes_json,
        ),
    )
