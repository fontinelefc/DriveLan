"""Ponto de entrada do app `drivelan` (FSD 4.1, 5.2 e 5.5).

Ordem da partida: aplicação Qt → tradutor → instância única (se já houver uma, ela é trazida
para frente e este processo sai) → fontes embutidas → folha QSS → ponte assíncrona → log do app
→ janela e controller.

Desenvolvimento: `drivelan --servico-local <caminho>` aponta o app para o socket (ou pipe) de um
`drivelan-service --console --dados <pasta>`. Sem a opção, usa o canal local de produção da seção
5.6. Nesta fase não há bandeja (Fase 23): fechar a janela encerra o app.
"""

import argparse
import sys
from collections.abc import Sequence

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from drivelan.app.controladores.controlador_conexao import ControladorConexao
from drivelan.app.estilo import aplicar_estilo
from drivelan.app.instancia_unica import InstanciaUnica, nome_instancia
from drivelan.app.log_app import Contingencia, LogApp, instalar_ganchos
from drivelan.app.ponte_assincrona import PonteAssincrona
from drivelan.app.recursos import aplicar_fonte_padrao, arquivo_estilo, carregar_fontes, icone_app
from drivelan.app.telas.janela_principal import JanelaPrincipal
from drivelan.comum.diretorios import diretorios_servico, diretorios_usuario
from drivelan.comum.i18n import instalar_tradutor

NOME_APLICACAO = "DriveLan"


def analisar_argumentos(argumentos: Sequence[str] | None = None) -> argparse.Namespace:
    analisador = argparse.ArgumentParser(prog="drivelan", description="DriveLan")
    analisador.add_argument(
        "--servico-local",
        metavar="CAMINHO",
        help="caminho do socket ou pipe do serviço de desenvolvimento",
    )
    return analisador.parse_args(argumentos)


def _traduzir(contexto: str, texto: str) -> str:
    return QCoreApplication.translate(contexto, texto)


def main(argumentos: Sequence[str] | None = None) -> int:
    opcoes = analisar_argumentos(argumentos)
    existente = QApplication.instance()
    aplicacao = existente if isinstance(existente, QApplication) else QApplication(sys.argv[:1])
    aplicacao.setApplicationName(NOME_APLICACAO)
    instalar_tradutor(_traduzir)

    instancia = InstanciaUnica(nome_instancia(opcoes.servico_local))
    if not instancia.iniciar():
        return 0  # a instância existente traz a janela para frente (FSD 5.2)

    carregar_fontes()
    aplicar_fonte_padrao(aplicacao)
    aplicar_estilo(aplicacao, arquivo_estilo())
    aplicacao.setWindowIcon(icone_app())

    endereco = opcoes.servico_local or diretorios_servico().canal_local
    ponte = PonteAssincrona(endereco)
    log = LogApp(ponte, Contingencia(diretorios_usuario().log_contingencia))
    instalar_ganchos(log)

    janela = JanelaPrincipal()
    instancia.mostrar_janela.connect(janela.trazer_para_frente)
    controlador = ControladorConexao(ponte, janela, log)
    janela.show()
    controlador.iniciar()
    try:
        return aplicacao.exec()
    finally:
        controlador.parar()
        ponte.encerrar()
        instancia.parar()


if __name__ == "__main__":
    sys.exit(main())
