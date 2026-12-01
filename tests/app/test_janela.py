"""Testes da janela principal e dos componentes das Fases 6 e 7 (FSD 12.1 e 12.2)."""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from drivelan.app.componentes.barra_lateral import (
    LARGURA_EXPANDIDA,
    LARGURA_RECOLHIDA,
    BarraLateral,
    itens_principais,
    itens_rodape,
)
from drivelan.app.componentes.barra_titulo import ALTURA_BARRA, LARGURA_BOTAO
from drivelan.app.componentes.botao_glifo import Glifo
from drivelan.app.componentes.estados_lista import (
    EstadoCarregando,
    EstadoErro,
    EstadoServicoIndisponivel,
    EstadoVazio,
)
from drivelan.app.componentes.moldura_janela import bordas_na_posicao, cursor_das_bordas
from drivelan.app.estilo import aplicar_estilo
from drivelan.app.recursos import arquivo_estilo, carregar_fontes
from drivelan.app.telas.janela_principal import JanelaPrincipal, Tela

TEXTO_INDISPONIVEL = (
    "O serviço do DriveLan não está respondendo. Aguarde alguns instantes ou reinicie o computador."
)


@pytest.fixture
def janela(qtbot: QtBot, qapp: QApplication) -> Iterator[JanelaPrincipal]:
    carregar_fontes()
    aplicar_estilo(qapp, arquivo_estilo())
    instancia = JanelaPrincipal()
    qtbot.addWidget(instancia)
    instancia.show()
    qtbot.waitExposed(instancia)
    yield instancia
    qapp.setStyleSheet("")


def test_tamanhos_minimo_e_inicial(janela: JanelaPrincipal) -> None:
    assert (janela.minimumWidth(), janela.minimumHeight()) == (800, 600)
    assert (janela.width(), janela.height()) == (1200, 800)
    assert janela.windowFlags() & Qt.WindowType.FramelessWindowHint


def test_barra_de_titulo_de_38px_e_botoes_46x38(janela: JanelaPrincipal) -> None:
    barra = janela.barra_titulo
    assert barra.height() == ALTURA_BARRA == 38
    for botao in (barra.botao_minimizar, barra.botao_maximizar, barra.botao_fechar):
        assert (botao.width(), botao.height()) == (LARGURA_BOTAO, ALTURA_BARRA) == (46, 38)
    assert barra.rotulo.text() == "DriveLan"


def test_cores_do_glifo_vem_da_qss(janela: JanelaPrincipal) -> None:
    fechar = janela.barra_titulo.botao_fechar
    assert fechar.corGlifo == QColor("#A3A8D6")  # @texto-suave
    assert fechar.corGlifoHover == QColor("#F1F3FF")  # @texto


def test_maximizar_restaurar_e_glifo(qtbot: QtBot, janela: JanelaPrincipal) -> None:
    barra = janela.barra_titulo
    barra.botao_maximizar.click()
    qtbot.waitUntil(janela.isMaximized)
    assert barra.botao_maximizar.glifo is Glifo.RESTAURAR
    assert barra.botao_maximizar.toolTip() == "Restaurar"
    barra.botao_maximizar.click()
    qtbot.waitUntil(lambda: not janela.isMaximized())
    assert barra.botao_maximizar.glifo is Glifo.MAXIMIZAR


def test_fechar_fecha_a_janela(qtbot: QtBot, janela: JanelaPrincipal) -> None:
    janela.barra_titulo.botao_fechar.click()
    qtbot.waitUntil(lambda: not janela.isVisible())


def test_arrastar_pela_barra_chama_start_system_move(
    qtbot: QtBot, janela: JanelaPrincipal, monkeypatch: pytest.MonkeyPatch
) -> None:
    chamadas: list[str] = []
    janela_qt = janela.windowHandle()
    monkeypatch.setattr(janela_qt, "startSystemMove", lambda: chamadas.append("mover") or True)
    qtbot.mousePress(janela.barra_titulo, Qt.MouseButton.LeftButton, pos=QPoint(100, 10))
    assert chamadas == ["mover"]
    # Sobre os botões não arrasta.
    assert not janela.barra_titulo.area_de_arrasto(janela.barra_titulo.width() - 10)


def test_clique_duplo_na_barra_maximiza(qtbot: QtBot, janela: JanelaPrincipal) -> None:
    qtbot.mouseDClick(janela.barra_titulo, Qt.MouseButton.LeftButton, pos=QPoint(100, 10))
    qtbot.waitUntil(janela.isMaximized)


def test_telas_e_estrutura(janela: JanelaPrincipal) -> None:
    assert janela.tela_atual is Tela.CARREGANDO
    assert not janela.barra_lateral.isVisible()
    janela.mostrar_servico_indisponivel()
    assert janela.tela_atual is Tela.SERVICO_INDISPONIVEL
    assert janela.servico_indisponivel.texto.text() == TEXTO_INDISPONIVEL
    # Telas de autenticação ocupam a área toda; as da conta mostram a barra lateral.
    janela.mostrar_login()
    assert janela.tela_atual is Tela.LOGIN
    assert not janela.barra_lateral.isVisible()
    janela.mostrar_inicio("joao", "pc-01")
    assert janela.tela_atual is Tela.INICIO
    assert janela.barra_lateral.isVisible()
    assert janela.painel_inicio.conta.text() == "Conta: joao"
    assert janela.painel_inicio.computador.text() == "Computador: pc-01"
    assert janela.barra_lateral.botao("inicio").property("atual") is True
    janela.mostrar_configuracoes_usuario("joao")
    assert janela.tela_atual is Tela.CONFIGURACOES_USUARIO
    assert janela.configuracoes_usuario.nome.text() == "joao"
    assert janela.barra_lateral.botao("configuracoes_usuario").property("atual") is True
    assert janela.painel_direito.width() == 320 and not janela.painel_direito.isVisible()


def test_itens_ativos_na_janela_sao_inicio_e_configuracoes_de_usuario(
    janela: JanelaPrincipal,
) -> None:
    ativos = {
        item.chave
        for item in [*itens_principais(), *itens_rodape()]
        if janela.barra_lateral.botao(item.chave).isEnabled()
    }
    assert ativos == {"inicio", "configuracoes_usuario"}


def test_fechar_pode_so_ocultar(qtbot: QtBot, janela: JanelaPrincipal) -> None:
    fechadas: list[bool] = []
    janela.fechada_de_vez.connect(lambda: fechadas.append(True))
    janela.definir_ao_fechar(lambda: True)
    janela.barra_titulo.botao_fechar.click()
    qtbot.waitUntil(lambda: not janela.isVisible())
    assert fechadas == []
    janela.show()
    janela.definir_ao_fechar(lambda: False)
    janela.close()
    assert fechadas == [True]


def test_barra_lateral_itens_da_secao_12_2_desativados(qtbot: QtBot) -> None:
    barra = BarraLateral()
    qtbot.addWidget(barra)
    assert [i.texto for i in itens_principais()] == [
        "Início",
        "Minhas pastas",
        "Pastas que acesso",
        "Pastas da rede",
        "Transferências",
    ]
    assert [i.texto for i in itens_rodape()] == [
        "Configurações de usuário",
        "Configurações do app",
    ]
    for item in [*itens_principais(), *itens_rodape()]:
        assert not barra.botao(item.chave).isEnabled()


def test_barra_lateral_recolhe_e_expande(qtbot: QtBot) -> None:
    barra = BarraLateral()
    qtbot.addWidget(barra)
    assert barra.width() == LARGURA_EXPANDIDA == 240
    barra.botao_recolher.click()
    assert barra.recolhida and barra.width() == LARGURA_RECOLHIDA == 64
    assert barra.botao("inicio").text() == "I" and barra.botao("inicio").toolTip() == "Início"
    assert barra.botao_recolher.toolTip() == "Expandir menu"
    barra.botao_recolher.click()
    assert barra.width() == 240 and barra.botao("inicio").text() == "Início"


def test_janela_estreita_recolhe_e_volta_a_preferencia(
    qtbot: QtBot, janela: JanelaPrincipal
) -> None:
    janela.mostrar_inicio("joao", "pc")
    janela.resize(900, 700)
    qtbot.waitUntil(lambda: janela.barra_lateral.width() == 64)
    assert not janela.barra_lateral.botao_recolher.isEnabled()
    janela.resize(1200, 800)
    qtbot.waitUntil(lambda: janela.barra_lateral.width() == 240)


def test_trazer_para_frente_restaura_minimizada(qtbot: QtBot, janela: JanelaPrincipal) -> None:
    janela.showMinimized()
    janela.trazer_para_frente()
    qtbot.waitUntil(lambda: not janela.isMinimized())


@pytest.mark.parametrize(
    ("posicao", "bordas"),
    [
        (QPoint(2, 300), Qt.Edge.LeftEdge),
        (QPoint(997, 300), Qt.Edge.RightEdge),
        (QPoint(500, 1), Qt.Edge.TopEdge),
        (QPoint(500, 798), Qt.Edge.BottomEdge),
        (QPoint(1, 1), Qt.Edge.LeftEdge | Qt.Edge.TopEdge),
        (QPoint(999, 799), Qt.Edge.RightEdge | Qt.Edge.BottomEdge),
        (QPoint(500, 300), Qt.Edge(0)),
    ],
)
def test_bordas_de_redimensionamento(posicao: QPoint, bordas: Qt.Edge) -> None:
    assert bordas_na_posicao(1000, 800, posicao) == bordas


def test_cursores_das_bordas() -> None:
    assert cursor_das_bordas(Qt.Edge.LeftEdge) is Qt.CursorShape.SizeHorCursor
    assert cursor_das_bordas(Qt.Edge.TopEdge) is Qt.CursorShape.SizeVerCursor
    canto = Qt.Edge.LeftEdge | Qt.Edge.TopEdge
    assert cursor_das_bordas(canto) is Qt.CursorShape.SizeFDiagCursor
    assert cursor_das_bordas(Qt.Edge(0)) is None


def test_estados_de_lista(qtbot: QtBot) -> None:
    carregando = EstadoCarregando()
    vazio = EstadoVazio("Você ainda não criou pastas.", "Criar pasta")
    erro = EstadoErro("Falhou.")
    indisponivel = EstadoServicoIndisponivel()
    for widget in (carregando, vazio, erro, indisponivel):
        qtbot.addWidget(widget)
    assert carregando.texto.text() == "Carregando…"
    assert indisponivel.texto.text() == TEXTO_INDISPONIVEL
    assert erro.botao.text() == "Tentar novamente"
    with qtbot.waitSignal(erro.tentar_novamente, timeout=1000):
        erro.botao.click()
    assert vazio.botao_acao is not None
    with qtbot.waitSignal(vazio.acao_pedida, timeout=1000):
        vazio.botao_acao.click()
    assert EstadoVazio("Sem ação.").botao_acao is None
