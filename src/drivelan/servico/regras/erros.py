"""Erro de regra de negócio no formato do protocolo (FSD 23.6).

As regras decidem o que é permitido e levantam `ErroRegra` com o código, a mensagem para o usuário
e os dados complementares (ex.: `tentativas_restantes`). A camada `api/` só converte em resposta.
"""

from typing import Any

from drivelan.comum.protocolo import CodigoErro, ErroProtocolo, mensagem_ou_generica


class ErroRegra(Exception):
    """Ação recusada por uma regra de negócio."""

    def __init__(self, codigo: CodigoErro, mensagem: str | None = None, **dados: Any) -> None:
        super().__init__(codigo.value)
        self.erro = ErroProtocolo(
            codigo, mensagem if mensagem is not None else mensagem_ou_generica(codigo), dados
        )

    @property
    def codigo(self) -> CodigoErro:
        return self.erro.codigo
