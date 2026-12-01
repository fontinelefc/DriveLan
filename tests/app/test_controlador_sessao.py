"""Controller de sessão (FSD 12.3, 12.4, 12.12, 13.1–13.7, 15.3 e 15.7) contra o serviço falso."""

from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from pytestqt.qtbot import QtBot
from tests.app.conftest import ServicoFalso, erro_protocolo

from drivelan.app.controladores.controlador_conexao import ControladorConexao, SituacaoConexao
from drivelan.app.controladores.controlador_sessao import ControladorSessao
from drivelan.app.ponte_assincrona import PonteAssincrona
from drivelan.app.telas.janela_principal import JanelaPrincipal, Tela
from drivelan.comum.contas import (
    mensagem_conta_bloqueada,
    mensagem_conta_criada,
    mensagem_login_incorreto,
    mensagem_nome_invalido,
    mensagem_outra_sessao,
    mensagem_pin_formato,
    mensagem_pins_nao_conferem,
    mensagem_possui_pastas,
    mensagem_sessao_terminou,
)
from drivelan.comum.protocolo import MensagemEvento

TEMPO = 5000
LOGIN_OK = {
    "sessao": "token-de-teste",
    "conta": {"uuid": "u-1", "nome": "joao", "host": "PC-TESTE"},
    "pin_temporario": False,
}


@dataclass
class Montagem:
    servico: ServicoFalso
    janela: JanelaPrincipal
    conexao: ControladorConexao
    sessao: ControladorSessao


@pytest.fixture
def montagem(qtbot: QtBot, servico_falso: ServicoFalso) -> Iterator[Montagem]:
    servico_falso.iniciar()
    ponte = PonteAssincrona(servico_falso.endereco, tempo_limite=2)
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    conexao = ControladorConexao(ponte, janela, intervalo_ms=100)
    sessao = ControladorSessao(ponte, janela)
    conexao.conectado.connect(sessao.ao_conectar)
    conexao.desconectado.connect(sessao.ao_desconectar)
    conexao.iniciar()
    qtbot.waitUntil(lambda: janela.tela_atual is Tela.LOGIN, timeout=TEMPO)
    try:
        yield Montagem(servico_falso, janela, conexao, sessao)
    finally:
        conexao.parar()
        ponte.encerrar()


def _entrar(qtbot: QtBot, m: Montagem, resposta: dict[str, object] = LOGIN_OK) -> None:
    m.servico.responder("POST", "sessao", 200, resposta)
    m.sessao.entrar("joao", "1234")
    qtbot.waitUntil(lambda: m.sessao.sessao is not None, timeout=TEMPO)


# ---------------------------------------------------------------- login (13.2)


def test_login_correto_mostra_o_inicio(qtbot: QtBot, montagem: Montagem) -> None:
    _entrar(qtbot, montagem)
    assert montagem.janela.tela_atual is Tela.INICIO
    assert montagem.janela.painel_inicio.conta.text() == "Conta: joao"
    (pedido,) = montagem.servico.pedidos_para("POST", "sessao")
    assert pedido.corpo == {"nome": "joao", "pin": "1234"}
    assert pedido.sessao is None


def test_login_errado_mostra_tentativas_e_treme(qtbot: QtBot, montagem: Montagem) -> None:
    tela = montagem.janela.tela_login
    montagem.servico.responder(
        "POST",
        "sessao",
        401,
        erro_protocolo("pin_incorreto", mensagem_login_incorreto(3), tentativas_restantes=3),
    )
    tela.nome.setText("joao")
    tela.pin.definir_valor("0000")
    tela.botao_principal.click()
    qtbot.waitUntil(lambda: tela.mensagem.text() == mensagem_login_incorreto(3), timeout=TEMPO)
    assert tela.pin.em_erro
    assert tela.pin.valor() == ""
    assert tela.botao_principal.isEnabled()
    assert montagem.sessao.sessao is None


def test_conta_bloqueada_no_login(qtbot: QtBot, montagem: Montagem) -> None:
    tela = montagem.janela.tela_login
    montagem.servico.responder(
        "POST",
        "sessao",
        403,
        erro_protocolo("acesso_negado", mensagem_conta_bloqueada(), motivo="conta_bloqueada"),
    )
    montagem.sessao.entrar("joao", "0000")
    qtbot.waitUntil(lambda: tela.mensagem.text() == mensagem_conta_bloqueada(), timeout=TEMPO)


def test_pin_fora_do_formato_nem_chega_ao_servico(qtbot: QtBot, montagem: Montagem) -> None:
    montagem.sessao.entrar("joao", "12")
    assert montagem.janela.tela_login.mensagem.text() == mensagem_pin_formato()
    qtbot.wait(100)
    assert montagem.servico.pedidos_para("POST", "sessao") == []


# ---------------------------------------------------------------- cadastro (13.1)


def test_cadastro_valida_antes_e_volta_ao_login(qtbot: QtBot, montagem: Montagem) -> None:
    janela = montagem.janela
    janela.tela_login.botao_criar_conta.click()
    assert janela.tela_atual is Tela.CADASTRO
    montagem.sessao.cadastrar("a b", "1234", "1234")
    assert janela.tela_cadastro.mensagem.text() == mensagem_nome_invalido()
    montagem.sessao.cadastrar("joao", "1234", "4321")
    assert janela.tela_cadastro.mensagem.text() == mensagem_pins_nao_conferem()
    assert montagem.servico.pedidos_para("POST", "contas") == []

    montagem.servico.responder(
        "POST", "contas", 201, {"conta": {"uuid": "u", "nome": "joao"}, "mensagem": "ok"}
    )
    montagem.sessao.cadastrar("joao", "1234", "1234")
    qtbot.waitUntil(lambda: janela.tela_atual is Tela.LOGIN, timeout=TEMPO)
    assert janela.tela_login.nome.text() == "joao"
    assert janela.tela_login.mensagem.text() == "ok"
    assert janela.tela_login.mensagem.tipo == "sucesso"
    assert mensagem_conta_criada()  # texto do FSD usado quando o serviço não manda a mensagem


def test_cadastro_com_nome_em_uso(qtbot: QtBot, montagem: Montagem) -> None:
    tela = montagem.janela.tela_cadastro
    montagem.janela.mostrar_cadastro()
    texto = "Este nome já está em uso neste computador."
    montagem.servico.responder("POST", "contas", 409, erro_protocolo("nome_existente", texto))
    montagem.sessao.cadastrar("joao", "1234", "1234")
    qtbot.waitUntil(lambda: tela.mensagem.text() == texto, timeout=TEMPO)
    assert montagem.janela.tela_atual is Tela.CADASTRO


# ---------------------------------------------------------------- PIN temporário (13.3)


def test_pin_temporario_exige_troca_antes_do_inicio(qtbot: QtBot, montagem: Montagem) -> None:
    _entrar(qtbot, montagem, {**LOGIN_OK, "pin_temporario": True})
    janela = montagem.janela
    assert janela.tela_atual is Tela.TROCA_PIN
    assert not janela.barra_lateral.isVisible()
    montagem.sessao.navegar("inicio")
    assert janela.tela_atual is Tela.TROCA_PIN
    montagem.servico.responder("PUT", "conta/pin", 200, {"ok": True})
    montagem.sessao.trocar_pin_obrigatorio("5678", "5678")
    qtbot.waitUntil(lambda: janela.tela_atual is Tela.INICIO, timeout=TEMPO)
    (pedido,) = montagem.servico.pedidos_para("PUT", "conta/pin")
    assert pedido.corpo == {"pin_novo": "5678"}
    assert pedido.sessao == "token-de-teste"


# ---------------------------------------------------------------- sessão (15.3, 15.7, 14.4)


def test_401_volta_ao_login_com_sessao_terminou(qtbot: QtBot, montagem: Montagem) -> None:
    _entrar(qtbot, montagem)
    montagem.janela.mostrar_configuracoes_usuario("joao")
    montagem.servico.responder(
        "PUT", "conta/nome", 401, erro_protocolo("sessao_invalida", "Sua sessão terminou.")
    )
    montagem.sessao.trocar_nome("joao.silva")
    qtbot.waitUntil(lambda: montagem.janela.tela_atual is Tela.LOGIN, timeout=TEMPO)
    assert montagem.janela.tela_login.mensagem.text() == mensagem_sessao_terminou()
    assert montagem.sessao.sessao is None


def test_evento_sessao_encerrada_por_outra_sessao(qtbot: QtBot, montagem: Montagem) -> None:
    _entrar(qtbot, montagem)
    montagem.servico.enviar_evento(
        MensagemEvento.criar("sessao_encerrada", {"motivo": "outra_sessao"}).para_json()
    )
    qtbot.waitUntil(lambda: montagem.janela.tela_atual is Tela.LOGIN, timeout=TEMPO)
    assert montagem.janela.tela_login.mensagem.text() == mensagem_outra_sessao()
    assert montagem.janela.tela_login.nome.text() == "joao"


def test_fechar_com_sessao_oculta_e_reabrir_pede_pin(qtbot: QtBot, montagem: Montagem) -> None:
    janela = montagem.janela
    janela.show()
    _entrar(qtbot, montagem)
    janela.barra_titulo.botao_fechar.click()
    qtbot.waitUntil(lambda: not janela.isVisible(), timeout=TEMPO)
    assert montagem.sessao.sessao is not None
    montagem.sessao.mostrar_janela()
    assert janela.isVisible()
    assert janela.tela_atual is Tela.DESBLOQUEIO
    assert janela.tela_desbloqueio.nome_conta.text() == "joao"
    montagem.sessao.navegar("inicio")  # sem o PIN, a navegação não sai do desbloqueio
    assert janela.tela_atual is Tela.DESBLOQUEIO

    montagem.servico.responder(
        "POST",
        "sessao/desbloquear",
        401,
        erro_protocolo("pin_incorreto", "PIN incorreto. Tentativas restantes: 4."),
    )
    montagem.sessao.desbloquear("0000")
    qtbot.waitUntil(lambda: janela.tela_desbloqueio.pin.em_erro, timeout=TEMPO)
    assert janela.tela_atual is Tela.DESBLOQUEIO
    assert montagem.sessao.sessao is not None

    montagem.servico.responder("POST", "sessao/desbloquear", 200, {"ok": True})
    montagem.sessao.desbloquear("1234")
    qtbot.waitUntil(lambda: janela.tela_atual is Tela.INICIO, timeout=TEMPO)


def test_fechar_sem_sessao_encerra(qtbot: QtBot, montagem: Montagem) -> None:
    fechadas: list[bool] = []
    montagem.janela.fechada_de_vez.connect(lambda: fechadas.append(True))
    montagem.janela.show()
    montagem.janela.close()
    assert fechadas == [True]


def test_entrar_com_outra_conta_encerra_a_sessao(qtbot: QtBot, montagem: Montagem) -> None:
    _entrar(qtbot, montagem)
    montagem.servico.responder("DELETE", "sessao", 200, {"ok": True})
    montagem.janela.tela_desbloqueio.botao_outra_conta.click()
    assert montagem.janela.tela_atual is Tela.LOGIN
    assert montagem.sessao.sessao is None
    qtbot.waitUntil(lambda: bool(montagem.servico.pedidos_para("DELETE", "sessao")), timeout=TEMPO)
    assert montagem.servico.pedidos_para("DELETE", "sessao")[0].sessao == "token-de-teste"


def test_queda_do_servico_encerra_a_sessao_do_app(qtbot: QtBot, montagem: Montagem) -> None:
    _entrar(qtbot, montagem)
    montagem.servico.parar()
    qtbot.waitUntil(
        lambda: montagem.conexao.situacao is SituacaoConexao.INDISPONIVEL, timeout=TEMPO
    )
    assert montagem.sessao.sessao is None
    montagem.servico.iniciar()
    qtbot.waitUntil(lambda: montagem.janela.tela_atual is Tela.LOGIN, timeout=TEMPO)
    assert montagem.janela.tela_login.mensagem.text() == mensagem_sessao_terminou()


# ---------------------------------------------------------------- configurações (12.12)


def test_trocar_nome_e_pin(qtbot: QtBot, montagem: Montagem) -> None:
    _entrar(qtbot, montagem)
    montagem.janela.barra_lateral.botao("configuracoes_usuario").click()
    tela = montagem.janela.configuracoes_usuario
    assert montagem.janela.tela_atual is Tela.CONFIGURACOES_USUARIO

    montagem.servico.responder(
        "PUT", "conta/nome", 200, {"conta": {"uuid": "u-1", "nome": "joao.silva", "host": "PC"}}
    )
    montagem.sessao.trocar_nome("joao.silva")
    qtbot.waitUntil(lambda: tela.mensagem_nome.text() == "Nome alterado.", timeout=TEMPO)
    sessao_atual = montagem.sessao.sessao
    assert sessao_atual is not None and sessao_atual.nome == "joao.silva"

    montagem.sessao.trocar_pin("1234", "5678", "8765")
    assert tela.mensagem_pin.text() == mensagem_pins_nao_conferem()
    montagem.servico.responder("PUT", "conta/pin", 200, {"ok": True})
    montagem.sessao.trocar_pin("1234", "5678", "5678")
    qtbot.waitUntil(lambda: tela.mensagem_pin.text() == "PIN alterado.", timeout=TEMPO)
    (pedido,) = montagem.servico.pedidos_para("PUT", "conta/pin")
    assert pedido.corpo == {"pin_atual": "1234", "pin_novo": "5678"}


def test_pin_errado_que_bloqueia_a_conta_volta_ao_login(qtbot: QtBot, montagem: Montagem) -> None:
    _entrar(qtbot, montagem)
    montagem.janela.mostrar_configuracoes_usuario("joao")
    montagem.servico.responder(
        "PUT",
        "conta/pin",
        403,
        erro_protocolo("acesso_negado", mensagem_conta_bloqueada(), motivo="conta_bloqueada"),
    )
    montagem.sessao.trocar_pin("0000", "5678", "5678")
    qtbot.waitUntil(lambda: montagem.janela.tela_atual is Tela.LOGIN, timeout=TEMPO)
    assert montagem.janela.tela_login.mensagem.text() == mensagem_conta_bloqueada()


def test_excluir_conta(qtbot: QtBot, montagem: Montagem) -> None:
    _entrar(qtbot, montagem)
    janela = montagem.janela
    janela.show()
    janela.mostrar_configuracoes_usuario("joao")
    janela.configuracoes_usuario.botao_excluir.click()
    dialogo = janela.dialogo_excluir_conta
    assert dialogo.isVisible()
    montagem.servico.responder(
        "DELETE",
        "conta",
        403,
        erro_protocolo("acesso_negado", mensagem_possui_pastas(), motivo="possui_pastas"),
    )
    montagem.sessao.excluir_conta("1234")
    qtbot.waitUntil(lambda: dialogo.mensagem.text() == mensagem_possui_pastas(), timeout=TEMPO)
    assert montagem.sessao.sessao is not None

    montagem.servico.responder("DELETE", "conta", 200, {"ok": True})
    montagem.sessao.excluir_conta("1234")
    qtbot.waitUntil(lambda: janela.tela_atual is Tela.LOGIN, timeout=TEMPO)
    assert not dialogo.isVisible()
    assert montagem.sessao.sessao is None
    pedidos = montagem.servico.pedidos_para("DELETE", "conta")
    assert pedidos[-1].corpo == {"pin": "1234"}
