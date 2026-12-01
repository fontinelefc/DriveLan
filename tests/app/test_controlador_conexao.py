"""Testes do controller de conexão: indisponível ↔ conectado, nova tentativa e eventos."""

from collections.abc import Iterator

import pytest
from pytestqt.qtbot import QtBot
from tests.app.conftest import ServicoFalso, evento_de_teste

from drivelan.app.controladores.controlador_conexao import (
    INTERVALO_NOVA_TENTATIVA_MS,
    ControladorConexao,
    SituacaoConexao,
)
from drivelan.app.ponte_assincrona import PonteAssincrona
from drivelan.app.telas.janela_principal import JanelaPrincipal, Tela
from drivelan.comum.canal_local import EstadoServico
from drivelan.comum.protocolo import MensagemEvento

INTERVALO_TESTE_MS = 100


@pytest.fixture
def montagem(
    qtbot: QtBot, servico_falso: ServicoFalso
) -> Iterator[tuple[ControladorConexao, JanelaPrincipal, PonteAssincrona]]:
    ponte = PonteAssincrona(servico_falso.endereco, tempo_limite=2)
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    controlador = ControladorConexao(ponte, janela, intervalo_ms=INTERVALO_TESTE_MS)
    try:
        yield controlador, janela, ponte
    finally:
        controlador.parar()
        ponte.encerrar()


def test_intervalo_padrao_de_5_segundos() -> None:
    assert INTERVALO_NOVA_TENTATIVA_MS == 5_000


def test_sem_servico_mostra_indisponivel_e_tenta_de_novo(
    qtbot: QtBot, montagem: tuple[ControladorConexao, JanelaPrincipal, PonteAssincrona]
) -> None:
    controlador, janela, _ = montagem
    situacoes: list[str] = []
    controlador.situacao_mudou.connect(situacoes.append)
    controlador.iniciar()
    qtbot.waitUntil(lambda: situacoes.count("indisponivel") >= 2, timeout=5000)
    assert janela.tela_atual is Tela.SERVICO_INDISPONIVEL
    assert controlador.situacao is SituacaoConexao.INDISPONIVEL


def test_conecta_quando_o_servico_aparece_e_volta_a_indisponivel_quando_cai(
    qtbot: QtBot,
    servico_falso: ServicoFalso,
    montagem: tuple[ControladorConexao, JanelaPrincipal, PonteAssincrona],
) -> None:
    controlador, janela, _ = montagem
    controlador.iniciar()
    qtbot.waitUntil(lambda: controlador.situacao is SituacaoConexao.INDISPONIVEL, timeout=5000)
    servico_falso.iniciar()
    estados: list[object] = []
    quedas: list[bool] = []
    controlador.conectado.connect(estados.append)
    controlador.desconectado.connect(lambda: quedas.append(True))
    qtbot.waitUntil(lambda: controlador.situacao is SituacaoConexao.CONECTADO, timeout=5000)
    qtbot.waitUntil(lambda: bool(estados), timeout=3000)
    assert isinstance(estados[0], EstadoServico) and estados[0].host == "pc-teste"
    qtbot.waitUntil(lambda: servico_falso.conexoes_eventos == 1, timeout=3000)

    servico_falso.parar()
    qtbot.waitUntil(lambda: controlador.situacao is SituacaoConexao.INDISPONIVEL, timeout=5000)
    assert janela.tela_atual is Tela.SERVICO_INDISPONIVEL
    assert quedas == [True]

    servico_falso.iniciar()
    qtbot.waitUntil(lambda: controlador.situacao is SituacaoConexao.CONECTADO, timeout=5000)


def test_servico_iniciando_conta_como_indisponivel(
    qtbot: QtBot,
    servico_falso: ServicoFalso,
    montagem: tuple[ControladorConexao, JanelaPrincipal, PonteAssincrona],
) -> None:
    controlador, _, _ = montagem
    servico_falso.pronto = False
    servico_falso.iniciar()
    controlador.iniciar()
    qtbot.waitUntil(lambda: controlador.situacao is SituacaoConexao.INDISPONIVEL, timeout=5000)
    servico_falso.pronto = True
    qtbot.waitUntil(lambda: controlador.situacao is SituacaoConexao.CONECTADO, timeout=5000)


def test_eventos_do_websocket_viram_sinal(
    qtbot: QtBot,
    servico_falso: ServicoFalso,
    montagem: tuple[ControladorConexao, JanelaPrincipal, PonteAssincrona],
) -> None:
    controlador, _, ponte = montagem
    servico_falso.iniciar()
    controlador.iniciar()
    qtbot.waitUntil(lambda: servico_falso.conexoes_eventos == 1, timeout=5000)
    recebidos: list[object] = []
    ponte.evento_recebido.connect(recebidos.append)
    servico_falso.enviar_evento({"formato": "inválido"})  # ignorado
    servico_falso.enviar_evento(evento_de_teste())
    qtbot.waitUntil(lambda: bool(recebidos), timeout=3000)
    assert len(recebidos) == 1
    assert isinstance(recebidos[0], MensagemEvento) and recebidos[0].tipo == "teste"
    assert controlador.situacao is SituacaoConexao.CONECTADO


def test_websocket_continua_aberto_alem_do_tempo_limite_dos_pedidos(
    qtbot: QtBot,
    servico_falso: ServicoFalso,
    montagem: tuple[ControladorConexao, JanelaPrincipal, PonteAssincrona],
) -> None:
    # A ponte usa tempo limite de 2 s nos pedidos; o WebSocket não pode cair por causa dele.
    controlador, _, _ = montagem
    servico_falso.iniciar()
    controlador.iniciar()
    qtbot.waitUntil(lambda: controlador.situacao is SituacaoConexao.CONECTADO, timeout=5000)
    qtbot.wait(3000)
    assert controlador.situacao is SituacaoConexao.CONECTADO
    assert servico_falso.conexoes_eventos == 1


def test_parar_interrompe_novas_tentativas(
    qtbot: QtBot, montagem: tuple[ControladorConexao, JanelaPrincipal, PonteAssincrona]
) -> None:
    controlador, _, _ = montagem
    situacoes: list[str] = []
    controlador.situacao_mudou.connect(situacoes.append)
    controlador.iniciar()
    qtbot.waitUntil(lambda: bool(situacoes), timeout=5000)
    controlador.parar()
    quantidade = len(situacoes)
    qtbot.wait(INTERVALO_TESTE_MS * 4)
    assert len(situacoes) == quantidade
