"""O app conversando com o `drivelan-service` real (subprocesso): conexão, queda e erros do app."""

import io
import os
import signal
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from drivelan.app.controladores.controlador_conexao import ControladorConexao, SituacaoConexao
from drivelan.app.controladores.controlador_sessao import ControladorSessao
from drivelan.app.log_app import Contingencia, LogApp
from drivelan.app.ponte_assincrona import PonteAssincrona
from drivelan.app.telas.janela_principal import JanelaPrincipal, Tela
from drivelan.comum.contas import (
    mensagem_conta_criada,
    mensagem_login_incorreto,
    mensagem_sessao_terminou,
)
from drivelan.comum.diretorios import diretorios_servico

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="sinais e socket Unix (Linux)")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TEMPO_LIMITE_MS = 20_000


class Servico:
    def __init__(self, dados: Path) -> None:
        self.dados = dados
        self.diretorios = diretorios_servico(dados)
        self.processo: subprocess.Popen[str] | None = None

    def iniciar(self) -> None:
        self.processo = subprocess.Popen(  # noqa: S603 — comando fixo do próprio projeto
            [sys.executable, "-m", "drivelan.servico", "--console", "--dados", str(self.dados)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def parar(self) -> None:
        if self.processo is not None and self.processo.poll() is None:
            self.processo.send_signal(signal.SIGTERM)
            self.processo.wait(20)
        self.processo = None

    def texto_do_log(self) -> str:
        arquivos = self.diretorios.logs.rglob("*.log")
        return "".join(a.read_text(encoding="utf-8") for a in arquivos)


@pytest.fixture
def servico(pasta_curta: Path) -> Iterator[Servico]:
    instancia = Servico(pasta_curta / "s")
    try:
        yield instancia
    finally:
        if instancia.processo is not None and instancia.processo.poll() is None:
            instancia.processo.kill()
            instancia.processo.wait()


def test_app_conecta_perde_e_reconecta_ao_servico_real(
    qtbot: QtBot, servico: Servico, pasta_curta: Path
) -> None:
    ponte = PonteAssincrona(servico.diretorios.canal_local, tempo_limite=2)
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    contingencia = Contingencia(pasta_curta / "log-contingencia")
    log = LogApp(ponte, contingencia, saida=io.StringIO())
    controlador = ControladorConexao(ponte, janela, log, intervalo_ms=200)
    sessao = ControladorSessao(ponte, janela)
    controlador.conectado.connect(sessao.ao_conectar)
    controlador.desconectado.connect(sessao.ao_desconectar)
    try:
        controlador.iniciar()
        qtbot.waitUntil(lambda: janela.tela_atual is Tela.SERVICO_INDISPONIVEL)

        # Erro do app com o serviço parado: vai para a contingência local.
        with qtbot.waitSignal(log.registro_tratado, timeout=TEMPO_LIMITE_MS):
            codigo = log.registrar_excecao(RuntimeError("falha de integração"))
        assert any(contingencia.pasta.iterdir())

        servico.iniciar()
        qtbot.waitUntil(
            lambda: controlador.situacao is SituacaoConexao.CONECTADO, timeout=TEMPO_LIMITE_MS
        )
        assert janela.tela_atual is Tela.LOGIN
        # Ao conectar, a contingência é enviada e gravada no log do serviço com a origem `app`.
        qtbot.waitUntil(lambda: codigo in servico.texto_do_log(), timeout=TEMPO_LIMITE_MS)
        assert f" | ERRO | app | Erro inesperado no app | usuario_so={os.getuid()}" in (
            servico.texto_do_log()
        )
        qtbot.waitUntil(lambda: not any(contingencia.pasta.iterdir()), timeout=TEMPO_LIMITE_MS)

        servico.parar()
        qtbot.waitUntil(
            lambda: controlador.situacao is SituacaoConexao.INDISPONIVEL, timeout=TEMPO_LIMITE_MS
        )
        servico.iniciar()
        qtbot.waitUntil(
            lambda: controlador.situacao is SituacaoConexao.CONECTADO, timeout=TEMPO_LIMITE_MS
        )
    finally:
        controlador.parar()
        ponte.encerrar()
        servico.parar()


def test_app_cadastra_entra_troca_nome_e_sai_com_o_servico_real(
    qtbot: QtBot, servico: Servico
) -> None:
    ponte = PonteAssincrona(servico.diretorios.canal_local, tempo_limite=10)
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    controlador = ControladorConexao(ponte, janela, intervalo_ms=200)
    sessao = ControladorSessao(ponte, janela)
    controlador.conectado.connect(sessao.ao_conectar)
    controlador.desconectado.connect(sessao.ao_desconectar)
    try:
        servico.iniciar()
        controlador.iniciar()
        qtbot.waitUntil(lambda: janela.tela_atual is Tela.LOGIN, timeout=TEMPO_LIMITE_MS)

        janela.mostrar_cadastro()
        sessao.cadastrar("Ana", "1357", "1357")
        qtbot.waitUntil(
            lambda: janela.tela_login.mensagem.text() == mensagem_conta_criada(),
            timeout=TEMPO_LIMITE_MS,
        )
        assert janela.tela_login.nome.text() == "Ana"

        sessao.entrar("ana", "1357")
        qtbot.waitUntil(lambda: janela.tela_atual is Tela.INICIO, timeout=TEMPO_LIMITE_MS)
        assert janela.painel_inicio.conta.text() == "Conta: Ana"

        janela.mostrar_configuracoes_usuario("Ana")
        sessao.trocar_nome("ana.souza")
        qtbot.waitUntil(
            lambda: janela.configuracoes_usuario.mensagem_nome.text() == "Nome alterado.",
            timeout=TEMPO_LIMITE_MS,
        )

        sessao.sair()
        assert janela.tela_atual is Tela.LOGIN
        sessao.entrar("ana.souza", "0000")
        qtbot.waitUntil(
            lambda: janela.tela_login.mensagem.text() == mensagem_login_incorreto(4),
            timeout=TEMPO_LIMITE_MS,
        )
        sessao.entrar("ana.souza", "1357")
        qtbot.waitUntil(lambda: janela.tela_atual is Tela.INICIO, timeout=TEMPO_LIMITE_MS)

        # Parar o serviço derruba a sessão; ao voltar, o app pede login de novo (FSD 15.7).
        servico.parar()
        qtbot.waitUntil(
            lambda: controlador.situacao is SituacaoConexao.INDISPONIVEL, timeout=TEMPO_LIMITE_MS
        )
        servico.iniciar()
        qtbot.waitUntil(
            lambda: janela.tela_login.mensagem.text() == mensagem_sessao_terminou(),
            timeout=TEMPO_LIMITE_MS,
        )
    finally:
        controlador.parar()
        ponte.encerrar()
        servico.parar()
