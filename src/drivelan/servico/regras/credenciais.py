"""Hash Argon2id dos PINs (e, na Fase 8, da chave de segurança), FSD 15.1.

Parâmetros fixos: memória de 64 MiB, 3 iterações, paralelismo 1 e sal aleatório de 16 bytes, no
formato codificado padrão do argon2-cffi. O cálculo é pesado de propósito e roda **fora do laço
`asyncio`**, no pool de threads do serviço (FSD 5.3 e 15.1).

Para o login com nome inexistente responder no mesmo tempo que um PIN errado, existe um hash
fictício, calculado uma vez, que é verificado no lugar do hash de uma conta real (FSD 15.2).
"""

import asyncio
import secrets
from dataclasses import dataclass

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError


@dataclass(frozen=True, slots=True)
class ParametrosArgon2:
    iteracoes: int = 3
    memoria_kib: int = 64 * 1024
    paralelismo: int = 1
    tamanho_sal: int = 16
    tamanho_hash: int = 32


PARAMETROS_PRODUCAO = ParametrosArgon2()
"""Valores da seção 15.1. Os testes podem usar parâmetros mais leves."""


class HasherPin:
    """Gera e verifica hashes Argon2id sem bloquear o laço principal."""

    def __init__(self, parametros: ParametrosArgon2 = PARAMETROS_PRODUCAO) -> None:
        self.parametros = parametros
        self._hasher = PasswordHasher(
            time_cost=parametros.iteracoes,
            memory_cost=parametros.memoria_kib,
            parallelism=parametros.paralelismo,
            hash_len=parametros.tamanho_hash,
            salt_len=parametros.tamanho_sal,
            type=Type.ID,
        )
        self._hash_ficticio: str | None = None
        self._trava_ficticio = asyncio.Lock()

    # ------------------------------------------------------------ síncrono (pool de threads)

    def gerar_sincrono(self, segredo: str) -> str:
        return self._hasher.hash(segredo)

    def verificar_sincrono(self, hash_codificado: str, segredo: str) -> bool:
        """`True` só se o segredo confere; hash inválido ou inutilizado conta como erro."""
        try:
            return self._hasher.verify(hash_codificado, segredo)
        except (VerificationError, InvalidHashError):
            return False

    # ------------------------------------------------------------ assíncrono

    async def gerar(self, segredo: str) -> str:
        return await asyncio.get_running_loop().run_in_executor(None, self.gerar_sincrono, segredo)

    async def verificar(self, hash_codificado: str, segredo: str) -> bool:
        return await asyncio.get_running_loop().run_in_executor(
            None, self.verificar_sincrono, hash_codificado, segredo
        )

    async def preparar(self) -> None:
        """Calcula o hash fictício (na inicialização, para o primeiro uso não demorar o dobro)."""
        async with self._trava_ficticio:
            if self._hash_ficticio is None:
                self._hash_ficticio = await self.gerar(secrets.token_hex(16))

    async def verificar_ficticio(self, segredo: str) -> None:
        """Gasta o mesmo tempo de uma verificação real; o resultado é sempre ignorado."""
        await self.preparar()
        if self._hash_ficticio is not None:
            await self.verificar(self._hash_ficticio, segredo)
