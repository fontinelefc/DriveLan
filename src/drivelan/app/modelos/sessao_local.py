"""Sessão de conta do app, só em memória (FSD 15.5: "O app guarda tokens apenas em memória")."""

from dataclasses import dataclass, replace
from typing import Self


@dataclass(frozen=True, slots=True)
class SessaoLocal:
    token: str
    conta_uuid: str
    nome: str
    host: str
    pin_temporario: bool

    @property
    def rotulo(self) -> str:
        """`nome@host` (RN-02)."""
        return f"{self.nome}@{self.host}"

    @classmethod
    def de_login(cls, resposta: object) -> Self:
        """Lê a resposta de `POST /local/v1/sessao`; levanta `ValueError` fora do formato."""
        if not isinstance(resposta, dict):
            raise ValueError("resposta do login deve ser um objeto")
        conta = resposta.get("conta")
        token = resposta.get("sessao")
        temporario = resposta.get("pin_temporario")
        if not isinstance(conta, dict) or not isinstance(token, str):
            raise ValueError("resposta do login fora do formato")
        if not isinstance(temporario, bool):
            raise ValueError("resposta do login fora do formato")
        uuid, nome, host = conta.get("uuid"), conta.get("nome"), conta.get("host")
        if not (isinstance(uuid, str) and isinstance(nome, str) and isinstance(host, str)):
            raise ValueError("conta fora do formato")
        return cls(token, uuid, nome, host, temporario)

    def com_nome(self, nome: str) -> Self:
        return replace(self, nome=nome)

    def sem_pin_temporario(self) -> Self:
        return replace(self, pin_temporario=False)
