"""Sessões locais (FSD 15.3 e 15.5): vínculo com usuário do SO e processo, expiração e avisos."""

import io
from pathlib import Path

import pytest
from tests.servico.conftest import Relogio

from drivelan.comum.protocolo import CodigoErro
from drivelan.servico.log_erros import LogErros
from drivelan.servico.plataforma import IdentidadeCliente
from drivelan.servico.regras.sessoes import (
    TEMPO_MAXIMO_SEM_EVENTOS,
    DadosConta,
    GerenciadorSessoes,
    SessaoInvalida,
    gerar_token,
)

APP = IdentidadeCliente("1000", 100, 50.0)
OUTRO_PROCESSO = IdentidadeCliente("1000", 200, 60.0)
PID_REAPROVEITADO = IdentidadeCliente("1000", 100, 99.0)
OUTRO_USUARIO = IdentidadeCliente("1001", 100, 50.0)


def _conta(conta_id: int = 1, nome: str = "joao") -> DadosConta:
    return DadosConta(conta_id, f"uuid-{conta_id}", conta_id, nome, "PC", pin_temporario=False)


class Ambiente:
    def __init__(self, pasta: Path) -> None:
        self.pasta_logs = pasta / "logs"
        self.relogio = Relogio()
        self.vivos: set[IdentidadeCliente] = {APP, OUTRO_PROCESSO}
        self.com_eventos: set[IdentidadeCliente] = {APP, OUTRO_PROCESSO}
        self.avisos: list[tuple[IdentidadeCliente, str]] = []
        self.sessoes = GerenciadorSessoes(
            LogErros(self.pasta_logs, saida_erro=io.StringIO()),
            relogio=self.relogio,
            processo_existe=self.vivos.__contains__,
        )
        self.sessoes.ligar_eventos(
            self.com_eventos.__contains__, lambda c, m: self.avisos.append((c, m.value))
        )

    def log(self) -> str:
        return "".join(p.read_text(encoding="utf-8") for p in self.pasta_logs.rglob("*.log"))


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def test_token_de_32_bytes_em_base64url() -> None:
    token = gerar_token()
    assert len(token) == 43
    assert set(token) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")
    assert gerar_token() != token


def test_token_so_vale_para_o_mesmo_usuario_e_processo(amb: Ambiente) -> None:
    token = amb.sessoes.criar(_conta(), APP)
    assert amb.sessoes.validar(token, APP).conta.nome == "joao"
    for intruso in (OUTRO_PROCESSO, PID_REAPROVEITADO, OUTRO_USUARIO):
        with pytest.raises(SessaoInvalida) as erro:
            amb.sessoes.validar(token, intruso)
        assert erro.value.codigo is CodigoErro.SESSAO_INVALIDA
    texto = amb.log()
    assert texto.count("Sessão local apresentada por outro usuário do SO ou processo") == 3
    assert token not in texto
    # A tentativa de outro processo não derruba a sessão legítima.
    assert amb.sessoes.validar(token, APP)


@pytest.mark.parametrize("token", [None, "", "inexistente"])
def test_token_ausente_ou_desconhecido(amb: Ambiente, token: str | None) -> None:
    with pytest.raises(SessaoInvalida):
        amb.sessoes.validar(token, APP)


def test_servico_guarda_so_o_hash_do_token(amb: Ambiente) -> None:
    token = amb.sessoes.criar(_conta(), APP)
    assert token not in amb.sessoes._por_hash
    assert all(token not in repr(s) for s in amb.sessoes._por_hash.values())


def test_uma_sessao_por_conta_e_por_processo(amb: Ambiente) -> None:
    primeiro = amb.sessoes.criar(_conta(1), APP)
    amb.sessoes.criar(_conta(1), OUTRO_PROCESSO)
    assert amb.avisos == [(APP, "outra_sessao")]
    with pytest.raises(SessaoInvalida):
        amb.sessoes.validar(primeiro, APP)
    # O mesmo processo entrando em outra conta encerra a dele, sem aviso.
    amb.sessoes.criar(_conta(2, "maria"), OUTRO_PROCESSO)
    assert len(amb.sessoes) == 1
    assert amb.avisos == [(APP, "outra_sessao")]


def test_websocket_fechado_por_mais_de_60_segundos(amb: Ambiente) -> None:
    token = amb.sessoes.criar(_conta(), APP)
    amb.com_eventos.discard(APP)
    amb.sessoes.ao_fechar_eventos(APP)
    amb.relogio.avancar(TEMPO_MAXIMO_SEM_EVENTOS)
    assert amb.sessoes.verificar_expiradas() == 0
    amb.relogio.avancar(1)
    assert amb.sessoes.verificar_expiradas() == 1
    assert amb.avisos == [(APP, "expirada")]
    with pytest.raises(SessaoInvalida):
        amb.sessoes.validar(token, APP)


def test_websocket_reaberto_renova_a_sessao(amb: Ambiente) -> None:
    token = amb.sessoes.criar(_conta(), APP)
    amb.com_eventos.discard(APP)
    amb.sessoes.ao_fechar_eventos(APP)
    amb.relogio.avancar(50)
    amb.com_eventos.add(APP)
    amb.sessoes.ao_abrir_eventos(APP)
    amb.relogio.avancar(50)
    assert amb.sessoes.verificar_expiradas() == 0
    assert amb.sessoes.validar(token, APP)


def test_login_sem_websocket_conta_o_prazo_desde_o_login(amb: Ambiente) -> None:
    amb.com_eventos.clear()
    amb.sessoes.criar(_conta(), APP)
    amb.relogio.avancar(TEMPO_MAXIMO_SEM_EVENTOS + 1)
    assert amb.sessoes.verificar_expiradas() == 1


def test_processo_terminado_encerra_a_sessao(amb: Ambiente) -> None:
    amb.sessoes.criar(_conta(), APP)
    amb.vivos.discard(APP)
    assert amb.sessoes.verificar_expiradas() == 1
    assert len(amb.sessoes) == 0
    assert amb.avisos == []  # o processo já não existe


def test_atualizar_dados_da_conta(amb: Ambiente) -> None:
    conta = DadosConta(1, "u", 1, "joao", "PC", pin_temporario=True)
    token = amb.sessoes.criar(conta, APP)
    amb.sessoes.atualizar_conta(1, nome="joao.silva")
    sessao = amb.sessoes.validar(token, APP)
    assert (sessao.conta.nome, sessao.conta.pin_temporario) == ("joao.silva", True)
    amb.sessoes.atualizar_conta(1, pin_trocado=True)
    assert sessao.conta.pin_temporario is False
