"""Fixtures compartilhadas dos testes do serviço."""

import io
import shutil
import tempfile
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest
import pytest_asyncio

from drivelan.servico.dados.banco import BancoDados
from drivelan.servico.log_erros import LogErros
from drivelan.servico.plataforma import IdentidadeCliente
from drivelan.servico.regras.contas import RegrasContas
from drivelan.servico.regras.credenciais import HasherPin, ParametrosArgon2
from drivelan.servico.regras.sessoes import GerenciadorSessoes


@pytest.fixture
def pasta_curta() -> Iterator[Path]:
    """Pasta temporária de caminho curto, para caber no limite do socket Unix (108 bytes)."""
    caminho = Path(tempfile.mkdtemp(prefix="dl-"))
    try:
        yield caminho
    finally:
        shutil.rmtree(caminho, ignore_errors=True)


# ---------------------------------------------------------------- contas e sessões (Fase 7)

PARAMETROS_RAPIDOS = ParametrosArgon2(iteracoes=1, memoria_kib=8, paralelismo=1)
"""Argon2 de custo baixo para os testes (os de produção são conferidos em test_credenciais)."""


@dataclass
class Relogio:
    """Relógio monotônico controlado pelo teste."""

    agora: float = 1_000.0

    def __call__(self) -> float:
        return self.agora

    def avancar(self, segundos: float) -> None:
        self.agora += segundos


@dataclass
class AmbienteContas:
    banco: BancoDados
    log: LogErros
    pasta_logs: Path
    sessoes: GerenciadorSessoes
    contas: RegrasContas
    relogio: Relogio
    processos_vivos: set[IdentidadeCliente] = field(default_factory=set)
    eventos_abertos: set[IdentidadeCliente] = field(default_factory=set)
    notificacoes: list[tuple[IdentidadeCliente, str]] = field(default_factory=list)

    def cliente(self, pid: int = 4242, usuario_so: str = "1000") -> IdentidadeCliente:
        identidade = IdentidadeCliente(usuario_so, pid, 123.0)
        self.processos_vivos.add(identidade)
        self.eventos_abertos.add(identidade)
        return identidade

    def texto_do_log(self) -> str:
        return "".join(p.read_text(encoding="utf-8") for p in self.pasta_logs.rglob("*.log"))

    def consultar(self, sql: str, *parametros: object) -> list[tuple[object, ...]]:
        return self.banco.ler_sincrono(lambda c: c.execute(sql, parametros).fetchall())

    def executar(self, sql: str, *parametros: object) -> None:
        self.banco.escrever_sincrono(lambda c: c.execute(sql, parametros))


@pytest_asyncio.fixture
async def ambiente_contas(tmp_path: Path) -> AsyncIterator[AmbienteContas]:
    log = LogErros(tmp_path / "logs", saida_erro=io.StringIO())
    banco = BancoDados.abrir(tmp_path / "dados" / "drivelan.db", log)
    relogio = Relogio()
    processos: set[IdentidadeCliente] = set()
    eventos: set[IdentidadeCliente] = set()
    sessoes = GerenciadorSessoes(log, relogio=relogio, processo_existe=processos.__contains__)
    contas = RegrasContas(
        banco,
        HasherPin(PARAMETROS_RAPIDOS),
        sessoes,
        relogio_monotonico=relogio,
        host=lambda: "PC-TESTE",
    )
    ambiente = AmbienteContas(
        banco, log, tmp_path / "logs", sessoes, contas, relogio, processos, eventos
    )
    sessoes.ligar_eventos(
        eventos.__contains__,
        lambda cliente, motivo: ambiente.notificacoes.append((cliente, motivo.value)),
    )
    try:
        yield ambiente
    finally:
        banco.fechar()
