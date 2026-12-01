"""Formato do nome de usuário e do PIN da conta e textos do FSD (14.2, 12.3 e 15.7)."""

import unicodedata

import pytest

from drivelan.comum.contas import (
    MotivoSessaoEncerrada,
    mensagem_conta_bloqueada,
    mensagem_login_incorreto,
    mensagem_nome_invalido,
    mensagem_outra_sessao,
    mensagem_pin_incorreto,
    mensagem_sessao_encerrada,
    mensagem_sessao_terminou,
    nome_usuario_valido,
    pin_conta_valido,
    validar_nome_usuario,
)


@pytest.mark.parametrize(
    "nome",
    ["ana", "joao.silva", "maria-clara", "jose_2", "João", "Ñandú", "a" * 32, "Δέλτα", "李雷雷"],
)
def test_nomes_validos(nome: str) -> None:
    assert validar_nome_usuario(nome) == unicodedata.normalize("NFC", nome)


@pytest.mark.parametrize(
    "nome",
    [
        "",
        "ab",
        "a" * 33,
        "joao silva",
        " joao",
        "joao@pc",
        "joao!",
        "jo/ao",
        "joão\t",
        "emoji😀",
        "x​y",
    ],
)
def test_nomes_invalidos_com_a_mensagem_do_fsd(nome: str) -> None:
    with pytest.raises(ValueError) as erro:
        validar_nome_usuario(nome)
    assert str(erro.value) == mensagem_nome_invalido()
    assert str(erro.value) == (
        "Use de 3 a 32 caracteres: letras, números, ponto, hífen ou sublinhado."
    )


def test_nome_e_normalizado_em_nfc_antes_de_contar() -> None:
    decomposto = unicodedata.normalize("NFD", "Joã")  # 4 pontos de código em NFD, 3 em NFC
    assert len(decomposto) == 4
    assert validar_nome_usuario(decomposto) == "Joã"
    assert nome_usuario_valido("Joã")


@pytest.mark.parametrize("pin", ["0000", "1234", "9876"])
def test_pin_valido(pin: str) -> None:
    assert pin_conta_valido(pin)


@pytest.mark.parametrize("pin", ["", "123", "12345", "12a4", "١٢٣٤", " 123", "12 4", "+123"])
def test_pin_invalido(pin: str) -> None:
    assert not pin_conta_valido(pin)


def test_textos_do_fsd() -> None:
    assert mensagem_login_incorreto(3) == (
        "Nome de usuário ou PIN incorreto. Tentativas restantes: 3."
    )
    assert mensagem_pin_incorreto(1) == "PIN incorreto. Tentativas restantes: 1."
    assert mensagem_conta_bloqueada() == (
        "Conta bloqueada após 5 tentativas incorretas. Procure o Administrador do Aplicativo "
        "para redefinir seu PIN."
    )


def test_mensagem_de_sessao_encerrada_por_motivo() -> None:
    assert mensagem_sessao_encerrada(MotivoSessaoEncerrada.OUTRA_SESSAO) == mensagem_outra_sessao()
    assert mensagem_sessao_encerrada(MotivoSessaoEncerrada.CONTA_BLOQUEADA) == (
        mensagem_conta_bloqueada()
    )
    assert mensagem_sessao_encerrada(MotivoSessaoEncerrada.EXPIRADA) == mensagem_sessao_terminou()
    assert mensagem_sessao_encerrada(MotivoSessaoEncerrada.SAIU) is None
    assert mensagem_sessao_encerrada(MotivoSessaoEncerrada.CONTA_EXCLUIDA) is None
