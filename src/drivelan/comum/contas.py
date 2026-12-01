"""Regras de formato e textos das contas locais, usados pelo app e pelo serviço (FSD 12.3 e 14.2).

O app valida o formato antes de enviar (resposta imediata ao usuário) e o serviço valida de novo,
porque a interface nunca é a única barreira (FSD 14.2 e 24.1). Unicidade, PIN correto e bloqueios
são decididos só pelo serviço (`servico/regras/contas.py`).
"""

import unicodedata
from enum import StrEnum

from drivelan.comum.i18n import QT_TRANSLATE_NOOP, formatar, traduzir

CONTEXTO = "Contas"

TAMANHO_MINIMO_NOME = 3
TAMANHO_MAXIMO_NOME = 32
"""Nome de usuário: de 3 a 32 caracteres (FSD 14.2 e 27, item 3)."""

TAMANHO_PIN_CONTA = 4
"""PIN da conta e PIN temporário: exatamente 4 dígitos (FSD 14.2)."""

MAXIMO_ERROS_PIN = 5
"""Erros seguidos de PIN que bloqueiam a conta (RN-06)."""

SIMBOLOS_PERMITIDOS = frozenset(".-_")

TIPO_EVENTO_SESSAO_ENCERRADA = "sessao_encerrada"
"""Evento do WebSocket local que avisa o app do fim da sua sessão (FSD 23.8)."""


class MotivoSessaoEncerrada(StrEnum):
    """Por que uma sessão local terminou (FSD 15.3 e 15.5)."""

    OUTRA_SESSAO = "outra_sessao"
    CONTA_BLOQUEADA = "conta_bloqueada"
    CONTA_EXCLUIDA = "conta_excluida"
    SAIU = "saiu"
    EXPIRADA = "expirada"


# ------------------------------------------------------------------ textos do FSD

_NOME_INVALIDO = QT_TRANSLATE_NOOP(
    "Contas", "Use de 3 a 32 caracteres: letras, números, ponto, hífen ou sublinhado."
)
_NOME_EM_USO = QT_TRANSLATE_NOOP("Contas", "Este nome já está em uso neste computador.")
_PIN_FORMATO = QT_TRANSLATE_NOOP("Contas", "O PIN deve ter exatamente 4 números.")
_PINS_NAO_CONFEREM = QT_TRANSLATE_NOOP("Contas", "Os PINs não conferem.")
_CONTA_CRIADA = QT_TRANSLATE_NOOP("Contas", "Conta criada com sucesso. Faça login para continuar.")
_LOGIN_INCORRETO = QT_TRANSLATE_NOOP(
    "Contas", "Nome de usuário ou PIN incorreto. Tentativas restantes: {n}."
)
_PIN_INCORRETO = QT_TRANSLATE_NOOP("Contas", "PIN incorreto. Tentativas restantes: {n}.")
_CONTA_BLOQUEADA = QT_TRANSLATE_NOOP(
    "Contas",
    "Conta bloqueada após 5 tentativas incorretas. Procure o Administrador do Aplicativo para "
    "redefinir seu PIN.",
)
_PIN_IGUAL_TEMPORARIO = QT_TRANSLATE_NOOP("Contas", "Escolha um PIN diferente do temporário.")
_SESSAO_TERMINOU = QT_TRANSLATE_NOOP("Contas", "Sua sessão terminou. Entre novamente.")
_OUTRA_SESSAO = QT_TRANSLATE_NOOP(
    "Contas", "Sua conta foi aberta em outra sessão deste computador."
)
_POSSUI_PASTAS = QT_TRANSLATE_NOOP(
    "Contas", "Você ainda é dono de pastas. Apague-as antes de excluir a conta."
)


def mensagem_nome_invalido() -> str:
    return traduzir(CONTEXTO, _NOME_INVALIDO)


def mensagem_nome_em_uso() -> str:
    return traduzir(CONTEXTO, _NOME_EM_USO)


def mensagem_pin_formato() -> str:
    return traduzir(CONTEXTO, _PIN_FORMATO)


def mensagem_pins_nao_conferem() -> str:
    return traduzir(CONTEXTO, _PINS_NAO_CONFEREM)


def mensagem_conta_criada() -> str:
    return traduzir(CONTEXTO, _CONTA_CRIADA)


def mensagem_login_incorreto(tentativas_restantes: int) -> str:
    """Erro de login (FSD 12.3), igual para conta real e nome inexistente (fluxo 13.2)."""
    return formatar(CONTEXTO, _LOGIN_INCORRETO, n=tentativas_restantes)


def mensagem_pin_incorreto(tentativas_restantes: int) -> str:
    """Erro de PIN com a conta já identificada: desbloqueio, troca de PIN e exclusão."""
    return formatar(CONTEXTO, _PIN_INCORRETO, n=tentativas_restantes)


def mensagem_conta_bloqueada() -> str:
    return traduzir(CONTEXTO, _CONTA_BLOQUEADA)


def mensagem_pin_igual_temporario() -> str:
    return traduzir(CONTEXTO, _PIN_IGUAL_TEMPORARIO)


def mensagem_sessao_terminou() -> str:
    return traduzir(CONTEXTO, _SESSAO_TERMINOU)


def mensagem_outra_sessao() -> str:
    return traduzir(CONTEXTO, _OUTRA_SESSAO)


def mensagem_possui_pastas() -> str:
    return traduzir(CONTEXTO, _POSSUI_PASTAS)


def mensagem_sessao_encerrada(motivo: MotivoSessaoEncerrada) -> str | None:
    """Texto mostrado no login quando o serviço encerra a sessão; `None` se o próprio app pediu."""
    if motivo is MotivoSessaoEncerrada.OUTRA_SESSAO:
        return mensagem_outra_sessao()
    if motivo is MotivoSessaoEncerrada.CONTA_BLOQUEADA:
        return mensagem_conta_bloqueada()
    if motivo is MotivoSessaoEncerrada.EXPIRADA:
        return mensagem_sessao_terminou()
    return None


# ------------------------------------------------------------------ validação (FSD 14.2)


def _caractere_permitido(caractere: str) -> bool:
    """Letras (inclusive acentuadas), números, ponto, hífen e sublinhado."""
    categoria = unicodedata.category(caractere)
    return categoria.startswith("L") or categoria == "Nd" or caractere in SIMBOLOS_PERMITIDOS


def nome_usuario_valido(nome: str) -> bool:
    """Indica se `nome` (já em NFC) segue o formato do nome de usuário."""
    return TAMANHO_MINIMO_NOME <= len(nome) <= TAMANHO_MAXIMO_NOME and all(
        _caractere_permitido(c) for c in nome
    )


def validar_nome_usuario(nome: str) -> str:
    """Devolve o nome em Unicode NFC ou levanta `ValueError` com a mensagem do FSD 14.2.

    Espaços e `@` ficam de fora pela própria lista de caracteres permitidos.
    """
    normalizado = unicodedata.normalize("NFC", nome)
    if not nome_usuario_valido(normalizado):
        raise ValueError(mensagem_nome_invalido())
    return normalizado


def pin_conta_valido(pin: str) -> bool:
    """Exatamente 4 dígitos de 0 a 9 (só ASCII)."""
    return len(pin) == TAMANHO_PIN_CONTA and all(c in "0123456789" for c in pin)
