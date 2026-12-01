"""Casos de uso das contas locais (FSD 6.2, 13.1 a 13.7, RN-01 a RN-10).

Esta é a única camada que decide o que é permitido com as contas. A `api/` só valida o formato do
corpo e delega. O hash Argon2id roda fora do laço (`HasherPin`), e as gravações em mais de uma
tabela ficam numa única transação (FSD 11.4).

Identidade das contas locais: até a Fase 11 não existe o certificado que define o identificador da
instalação. Por decisão do usuário (Fase 7), as identidades locais recebem o valor provisório
`INSTALACAO_LOCAL_PENDENTE`, trocado pelo identificador real numa transação quando a identidade da
instalação for gerada.
"""

import socket
import sqlite3
import time
import unicodedata
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import NoReturn

from drivelan.comum.contas import (
    MAXIMO_ERROS_PIN,
    MotivoSessaoEncerrada,
    mensagem_conta_bloqueada,
    mensagem_login_incorreto,
    mensagem_nome_em_uso,
    mensagem_pin_formato,
    mensagem_pin_igual_temporario,
    mensagem_pin_incorreto,
    mensagem_possui_pastas,
    nome_usuario_valido,
    pin_conta_valido,
    validar_nome_usuario,
)
from drivelan.comum.nomes import normalizar_para_comparacao
from drivelan.comum.protocolo import CodigoErro, agora_utc, formatar_data_iso
from drivelan.servico.dados.banco import BancoDados
from drivelan.servico.dados.repositorios import contas as repositorio
from drivelan.servico.plataforma import IdentidadeCliente
from drivelan.servico.regras import auditoria
from drivelan.servico.regras.auditoria import AcaoAuditoria, AtorAuditoria
from drivelan.servico.regras.credenciais import HasherPin
from drivelan.servico.regras.erros import ErroRegra
from drivelan.servico.regras.sessoes import DadosConta, GerenciadorSessoes, Sessao, SessaoInvalida

INSTALACAO_LOCAL_PENDENTE = "local-pendente"
"""`identidade.instalacao_id` das contas locais até a Fase 11 (decisão do usuário)."""

TEMPO_CONTADOR_FICTICIO = 15 * 60.0
"""Contador fictício de um nome inexistente descartado após 15 min sem tentativas (13.2)."""

LIMITE_CONTADORES_FICTICIOS = 10_000
"""Teto de nomes inexistentes acompanhados em memória (evita crescimento sem limite)."""

MOTIVO_CONTA_BLOQUEADA = "conta_bloqueada"
MOTIVO_POSSUI_PASTAS = "possui_pastas"
MOTIVO_PASTA_BLOQUEIO_CONTA = "bloqueio_conta"


@dataclass(frozen=True, slots=True)
class ContaCriada:
    uuid: str
    nome: str


@dataclass(frozen=True, slots=True)
class ResultadoLogin:
    token: str
    conta: DadosConta


def erro_conta_bloqueada() -> ErroRegra:
    return ErroRegra(
        CodigoErro.ACESSO_NEGADO, mensagem_conta_bloqueada(), motivo=MOTIVO_CONTA_BLOQUEADA
    )


def erro_formato_pin() -> ErroRegra:
    return ErroRegra(CodigoErro.REQUISICAO_INVALIDA, mensagem_pin_formato())


def erro_nome_em_uso() -> ErroRegra:
    return ErroRegra(CodigoErro.NOME_EXISTENTE, mensagem_nome_em_uso())


class ContadorFicticio:
    """Erros de login para nomes inexistentes, só em memória (fluxo 13.2).

    Nada vai para o banco nem para a auditoria, e nenhuma conta é bloqueada: o contador existe para
    que as respostas sejam iguais às de uma conta real. Reiniciar o serviço o descarta.
    """

    def __init__(self, relogio: Callable[[], float] = time.monotonic) -> None:
        self._relogio = relogio
        self._erros: dict[str, tuple[int, float]] = {}

    def __len__(self) -> int:
        return len(self._erros)

    def registrar_erro(self, chave: str) -> int:
        agora = self._relogio()
        self._descartar_vencidos(agora)
        erros, _ultimo = self._erros.pop(chave, (0, agora))
        erros = min(erros + 1, MAXIMO_ERROS_PIN)
        if len(self._erros) >= LIMITE_CONTADORES_FICTICIOS:
            mais_antigo = min(self._erros, key=lambda c: self._erros[c][1])
            del self._erros[mais_antigo]
        self._erros[chave] = (erros, agora)
        return erros

    def _descartar_vencidos(self, agora: float) -> None:
        vencidos = [
            chave
            for chave, (_erros, ultimo) in self._erros.items()
            if agora - ultimo >= TEMPO_CONTADOR_FICTICIO
        ]
        for chave in vencidos:
            del self._erros[chave]


def _bloquear_conta(conexao: sqlite3.Connection, conta: repositorio.Conta, agora: str) -> None:
    """Bloqueio após 5 erros (fluxo 13.4), dentro da transação de quem chama.

    As conexões de clientes das pastas e dos acessos (passos 3 e 4) passam a ser encerradas
    quando existirem (Fase 14); os arquivos nunca são tocados (passo 5).
    """
    repositorio.desativar_conta(conexao, conta.id, agora)
    pastas = repositorio.desativar_pastas_por_bloqueio(conexao, conta.id, agora)
    canceladas = repositorio.cancelar_encerramentos_programados(
        conexao, [p.id for p in pastas], agora
    )
    acessos = repositorio.suspender_acessos_cliente(conexao, conta.id, agora)
    auditoria.registrar(
        conexao,
        AcaoAuditoria.CONTA_BLOQUEADA,
        AtorAuditoria.SISTEMA,
        agora,
        identidade_id=conta.identidade_id,
        detalhes={"pastas_desativadas": len(pastas), "acessos_cliente_suspensos": acessos},
    )
    for pasta in pastas:
        if pasta.id in canceladas:
            auditoria.registrar(
                conexao,
                AcaoAuditoria.ENCERRAMENTO_CANCELADO,
                AtorAuditoria.SISTEMA,
                agora,
                pasta_id=pasta.id,
                pasta_nome=pasta.nome,
                detalhes={"motivo": MOTIVO_PASTA_BLOQUEIO_CONTA},
            )
        auditoria.registrar(
            conexao,
            AcaoAuditoria.PASTA_DESATIVADA,
            AtorAuditoria.SISTEMA,
            agora,
            pasta_id=pasta.id,
            pasta_nome=pasta.nome,
            detalhes={"motivo": MOTIVO_PASTA_BLOQUEIO_CONTA},
        )


class RegrasContas:
    def __init__(
        self,
        banco: BancoDados,
        hasher: HasherPin,
        sessoes: GerenciadorSessoes,
        *,
        agora: Callable[[], datetime] = agora_utc,
        relogio_monotonico: Callable[[], float] = time.monotonic,
        host: Callable[[], str] = socket.gethostname,
    ) -> None:
        self._banco = banco
        self._hasher = hasher
        self._sessoes = sessoes
        self._agora = agora
        self._host = host
        self._ficticio = ContadorFicticio(relogio_monotonico)

    def _agora_iso(self) -> str:
        return formatar_data_iso(self._agora())

    # ------------------------------------------------------------ validações de formato

    @staticmethod
    def _validar_nome(nome: str) -> str:
        try:
            return validar_nome_usuario(nome)
        except ValueError as erro:
            raise ErroRegra(CodigoErro.NOME_INVALIDO, str(erro)) from None

    @staticmethod
    def _exigir_formato_pin(pin: str | None) -> str:
        if pin is None or not pin_conta_valido(pin):
            raise erro_formato_pin()
        return pin

    # ------------------------------------------------------------ cadastro (13.1)

    async def cadastrar(self, nome: str, pin: str) -> ContaCriada:
        nome = self._validar_nome(nome)
        self._exigir_formato_pin(pin)
        normalizado = normalizar_para_comparacao(nome)
        if await self._banco.ler(lambda c: repositorio.nome_em_uso(c, normalizado)):
            raise erro_nome_em_uso()
        pin_hash = await self._hasher.gerar(pin)
        conta_uuid = str(uuid.uuid4())
        agora = self._agora_iso()
        host = self._host()

        def gravar(conexao: sqlite3.Connection) -> None:
            if repositorio.nome_em_uso(conexao, normalizado):
                raise erro_nome_em_uso()
            identidade_id = repositorio.inserir_identidade(
                conexao,
                instalacao_id=INSTALACAO_LOCAL_PENDENTE,
                conta_uuid=conta_uuid,
                host_nome=host,
                nome=nome,
                agora=agora,
            )
            repositorio.inserir_conta(
                conexao,
                uuid=conta_uuid,
                identidade_id=identidade_id,
                nome=nome,
                nome_normalizado=normalizado,
                pin_hash=pin_hash,
                agora=agora,
            )

        try:
            await self._banco.gravar_em_transacao(gravar)
        except sqlite3.IntegrityError:
            raise erro_nome_em_uso() from None  # outro cadastro com o mesmo nome no mesmo instante
        return ContaCriada(conta_uuid, nome)

    # ------------------------------------------------------------ login (13.2)

    async def entrar(self, nome: str, pin: str, cliente: IdentidadeCliente) -> ResultadoLogin:
        """Login. Nome inexistente recebe exatamente as mesmas respostas de uma conta real."""
        self._exigir_formato_pin(pin)
        normalizado = normalizar_para_comparacao(nome)
        conta: repositorio.Conta | None = None
        if nome_usuario_valido(unicodedata.normalize("NFC", nome)):
            conta = await self._banco.ler(lambda c: repositorio.buscar_por_nome(c, normalizado))
        if conta is None:
            await self._hasher.verificar_ficticio(pin)  # mesmo custo de um PIN errado (15.2)
            erros = self._ficticio.registrar_erro(normalizado)
            if erros >= MAXIMO_ERROS_PIN:
                raise erro_conta_bloqueada()
            restantes = MAXIMO_ERROS_PIN - erros
            raise ErroRegra(
                CodigoErro.PIN_INCORRETO,
                mensagem_login_incorreto(restantes),
                tentativas_restantes=restantes,
            )
        correto = await self._hasher.verificar(conta.pin_hash, pin)
        if conta.situacao != repositorio.SITUACAO_ATIVA:
            raise erro_conta_bloqueada()
        if not correto:
            await self._registrar_erro_pin(conta, login=True)
        await self._banco.escrever(
            lambda c: repositorio.zerar_erros_pin(c, conta.id, self._agora_iso())
        )
        dados = DadosConta(
            conta_id=conta.id,
            conta_uuid=conta.uuid,
            identidade_id=conta.identidade_id,
            nome=conta.nome,
            host=conta.host_nome,
            pin_temporario=conta.pin_temporario,
        )
        return ResultadoLogin(self._sessoes.criar(dados, cliente), dados)

    async def _registrar_erro_pin(self, conta: repositorio.Conta, *, login: bool) -> NoReturn:
        """Conta um erro de PIN; no 5º seguido executa o bloqueio (13.4). Sempre levanta."""
        agora = self._agora_iso()

        def gravar(conexao: sqlite3.Connection) -> int | None:
            erros = repositorio.incrementar_erros_pin(conexao, conta.id, agora)
            if erros is not None and erros >= MAXIMO_ERROS_PIN:
                _bloquear_conta(conexao, conta, agora)
            return erros

        erros = await self._banco.gravar_em_transacao(gravar)
        if erros is None or erros >= MAXIMO_ERROS_PIN:
            self._sessoes.encerrar_da_conta(conta.id, MotivoSessaoEncerrada.CONTA_BLOQUEADA)
            raise erro_conta_bloqueada()
        restantes = MAXIMO_ERROS_PIN - erros
        mensagem = (
            mensagem_login_incorreto(restantes) if login else mensagem_pin_incorreto(restantes)
        )
        raise ErroRegra(CodigoErro.PIN_INCORRETO, mensagem, tentativas_restantes=restantes)

    # ------------------------------------------------------------ sessão aberta

    async def _conta_da_sessao(self, sessao: Sessao) -> repositorio.Conta:
        """Conta ativa da sessão; se ela deixou de existir ou de estar ativa, a sessão acaba."""
        conta_id = sessao.conta.conta_id
        conta = await self._banco.ler(lambda c: repositorio.buscar_por_id(c, conta_id))
        if conta is None or conta.situacao != repositorio.SITUACAO_ATIVA:
            self._sessoes.encerrar(sessao, MotivoSessaoEncerrada.SAIU)
            raise SessaoInvalida()
        return conta

    async def _conferir_pin(self, conta: repositorio.Conta, pin: str) -> None:
        """PIN da conta já identificada; o erro conta para o bloqueio (12.4, 13.6 e 13.7)."""
        if not await self._hasher.verificar(conta.pin_hash, pin):
            await self._registrar_erro_pin(conta, login=False)
        if conta.erros_pin:
            await self._banco.escrever(
                lambda c: repositorio.zerar_erros_pin(c, conta.id, self._agora_iso())
            )

    async def desbloquear(self, sessao: Sessao, pin: str) -> None:
        """Confirma o PIN ao reabrir a janela com a sessão em segundo plano (12.4 e 15.3)."""
        self._exigir_formato_pin(pin)
        await self._conferir_pin(await self._conta_da_sessao(sessao), pin)

    def sair(self, sessao: Sessao) -> None:
        """ "Sair da conta" e "Entrar com outra conta" (15.2)."""
        self._sessoes.encerrar(sessao, MotivoSessaoEncerrada.SAIU)

    # ------------------------------------------------------------ PIN (13.3 e 13.6)

    async def trocar_pin(self, sessao: Sessao, pin_atual: str | None, pin_novo: str) -> None:
        """Troca normal (exige o PIN atual) ou obrigatória após o resgate (exige PIN diferente)."""
        self._exigir_formato_pin(pin_novo)
        conta = await self._conta_da_sessao(sessao)
        if conta.pin_temporario:
            if await self._hasher.verificar(conta.pin_hash, pin_novo):
                raise ErroRegra(CodigoErro.REQUISICAO_INVALIDA, mensagem_pin_igual_temporario())
        else:
            await self._conferir_pin(conta, self._exigir_formato_pin(pin_atual))
        novo_hash = await self._hasher.gerar(pin_novo)
        agora = self._agora_iso()

        def gravar(conexao: sqlite3.Connection) -> None:
            repositorio.atualizar_pin(conexao, conta.id, novo_hash, agora)
            auditoria.registrar(
                conexao,
                AcaoAuditoria.CONTA_PIN_TROCADO,
                AtorAuditoria.USUARIO,
                agora,
                identidade_id=conta.identidade_id,
                detalhes={"troca_obrigatoria": conta.pin_temporario},
            )

        await self._banco.gravar_em_transacao(gravar)
        self._sessoes.atualizar_conta(conta.id, pin_trocado=True)

    # ------------------------------------------------------------ nome (13.5)

    async def trocar_nome(self, sessao: Sessao, nome_novo: str) -> str:
        nome_novo = self._validar_nome(nome_novo)
        conta = await self._conta_da_sessao(sessao)
        if nome_novo == conta.nome:
            return conta.nome
        normalizado = normalizar_para_comparacao(nome_novo)
        agora = self._agora_iso()

        def gravar(conexao: sqlite3.Connection) -> None:
            if repositorio.nome_em_uso(conexao, normalizado, exceto_conta_id=conta.id):
                raise erro_nome_em_uso()
            atual = repositorio.buscar_por_id(conexao, conta.id) or conta
            repositorio.atualizar_nome(
                conexao, atual, nome_novo=nome_novo, nome_normalizado=normalizado, agora=agora
            )
            auditoria.registrar(
                conexao,
                AcaoAuditoria.CONTA_NOME_ALTERADO,
                AtorAuditoria.USUARIO,
                agora,
                identidade_id=atual.identidade_id,
                detalhes={"nome_anterior": atual.nome, "nome_novo": nome_novo},
            )

        try:
            await self._banco.gravar_em_transacao(gravar)
        except sqlite3.IntegrityError:
            raise erro_nome_em_uso() from None
        self._sessoes.atualizar_conta(conta.id, nome=nome_novo)
        return nome_novo

    # ------------------------------------------------------------ exclusão (13.7)

    async def excluir(self, sessao: Sessao, pin: str) -> None:
        """Exclui a própria conta, só sem pastas e com o PIN (RN-09).

        O aviso de saída aos servidores remotos de cada acesso de cliente (passo 3) entra com os
        acessos (Fases 14 e 24); por enquanto os acessos locais são apenas apagados.
        """
        self._exigir_formato_pin(pin)
        conta = await self._conta_da_sessao(sessao)
        possui_pastas = ErroRegra(
            CodigoErro.ACESSO_NEGADO, mensagem_possui_pastas(), motivo=MOTIVO_POSSUI_PASTAS
        )
        if await self._banco.ler(lambda c: repositorio.contar_pastas_nao_apagadas(c, conta.id)):
            raise possui_pastas
        await self._conferir_pin(conta, pin)
        agora = self._agora_iso()

        def gravar(conexao: sqlite3.Connection) -> None:
            if repositorio.contar_pastas_nao_apagadas(conexao, conta.id):
                raise possui_pastas
            apagados = repositorio.apagar_dados_cliente(conexao, conta.id)
            repositorio.marcar_excluida(conexao, conta.id, agora)
            auditoria.registrar(
                conexao,
                AcaoAuditoria.CONTA_EXCLUIDA,
                AtorAuditoria.USUARIO,
                agora,
                identidade_id=conta.identidade_id,
                detalhes={
                    "acessos_cliente_removidos": apagados.acessos,
                    "servidores_manuais_removidos": apagados.servidores_manuais,
                },
            )

        await self._banco.gravar_em_transacao(gravar)
        self._sessoes.encerrar_da_conta(conta.id, MotivoSessaoEncerrada.CONTA_EXCLUIDA)
