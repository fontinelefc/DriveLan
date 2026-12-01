"""Ponte entre Qt e asyncio (classe `PonteAssincrona`, FSD 5.4).

O app mantém um laço `asyncio` numa thread própria. Os controllers enviam corrotinas para essa
thread com `executar` e recebem o resultado por sinais Qt, entregues **na thread da interface**:
a janela nunca espera rede nem disco (FSD 1.6 e 3.4).

Como os sinais chegam na thread da interface: o resultado sai do laço por um sinal interno da
`TarefaPonte`, que é um `QObject` criado na thread da interface. Como o emissor (thread do laço)
é outra thread, a conexão é enfileirada, e o slot `_entregar` roda na thread da interface. Só então
os sinais públicos são emitidos; assim, mesmo uma função comum (lambda) conectada a eles roda na
thread certa.

O `ClienteCanalLocal` (aiohttp) é criado e usado só dentro do laço; cada corrotina o recebe como
argumento.
"""

import asyncio
import concurrent.futures
import contextlib
import threading
from collections.abc import Callable, Coroutine
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot

from drivelan.comum.canal_local import ClienteCanalLocal, ErroCanalLocal, ServicoIndisponivel

type FabricaCorrotina = Callable[[ClienteCanalLocal], Coroutine[Any, Any, object]]

FALHAS_ESPERADAS: tuple[type[BaseException], ...] = (ServicoIndisponivel, ErroCanalLocal)
"""Falhas tratadas pelos controllers; as demais também vão para `erro_inesperado` (log do app)."""

TEMPO_ENCERRAMENTO = 5.0


class TarefaPonte(QObject):
    """Uma corrotina enviada ao laço. Emite `concluida(resultado)` ou `falhou(excecao)`.

    Uma tarefa cancelada não emite nada.
    """

    concluida = Signal(object)
    falhou = Signal(object)
    _terminou = Signal(object, object)  # (resultado, exceção), emitido pela thread do laço

    def __init__(self, ao_terminar: Callable[["TarefaPonte", BaseException | None], None]) -> None:
        super().__init__()
        self._ao_terminar = ao_terminar
        self._futuro: concurrent.futures.Future[object] | None = None
        self._terminou.connect(self._entregar)

    def _vincular(self, futuro: concurrent.futures.Future[object]) -> None:
        self._futuro = futuro
        futuro.add_done_callback(self._ao_concluir_no_laco)

    @property
    def terminada(self) -> bool:
        return self._futuro is not None and self._futuro.done()

    def cancelar(self) -> None:
        if self._futuro is not None:
            self._futuro.cancel()

    def _ao_concluir_no_laco(self, futuro: concurrent.futures.Future[object]) -> None:
        if futuro.cancelled():
            self._terminou.emit(None, asyncio.CancelledError())
            return
        excecao = futuro.exception()
        self._terminou.emit(None if excecao else futuro.result(), excecao)

    @Slot(object, object)
    def _entregar(self, resultado: object, excecao: BaseException | None) -> None:
        self._ao_terminar(self, excecao)
        if isinstance(excecao, asyncio.CancelledError):
            return
        if excecao is not None:
            self.falhou.emit(excecao)
        else:
            self.concluida.emit(resultado)


class PonteAssincrona(QObject):
    """Laço `asyncio` em thread própria, com resultados e eventos entregues por sinais Qt."""

    evento_recebido = Signal(object)
    """Mensagem publicada pelo laço (ex.: evento do WebSocket local), na thread da interface."""
    erro_inesperado = Signal(object)
    """Exceção fora de `FALHAS_ESPERADAS` numa tarefa (vai para o log do app, FSD 19.1.1)."""
    _publicado = Signal(object)

    def __init__(self, endereco_servico: str, *, tempo_limite: float | None = None) -> None:
        super().__init__()
        self._endereco = endereco_servico
        self._tempo_limite = tempo_limite
        self._laco = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._rodar_laco, name="drivelan-ponte", daemon=True)
        self._cliente: ClienteCanalLocal | None = None
        self._pendentes: set[TarefaPonte] = set()
        self._encerrada = False
        self._publicado.connect(self.evento_recebido)
        self._thread.start()

    @property
    def endereco_servico(self) -> str:
        return self._endereco

    @property
    def thread_do_laco(self) -> threading.Thread:
        return self._thread

    @property
    def tarefas_pendentes(self) -> int:
        return len(self._pendentes)

    def _rodar_laco(self) -> None:
        asyncio.set_event_loop(self._laco)
        self._laco.run_forever()

    # ------------------------------------------------------------ uso pelos controllers

    def executar(self, fabrica: FabricaCorrotina) -> TarefaPonte:
        """Agenda `fabrica(cliente)` no laço e devolve a tarefa (chame da thread da interface)."""
        if self._encerrada:
            raise RuntimeError("ponte encerrada")
        tarefa = TarefaPonte(self._ao_terminar)
        self._pendentes.add(tarefa)  # referência forte até a entrega
        tarefa._vincular(asyncio.run_coroutine_threadsafe(self._chamar(fabrica), self._laco))
        return tarefa

    def publicar(self, mensagem: object) -> None:
        """Entrega `mensagem` em `evento_recebido`. Pode ser chamada de qualquer thread."""
        self._publicado.emit(mensagem)

    async def _chamar(self, fabrica: FabricaCorrotina) -> object:
        return await fabrica(await self._obter_cliente())

    async def _obter_cliente(self) -> ClienteCanalLocal:
        """Cliente único do canal local, aberto na primeira tarefa (dentro do laço)."""
        if self._cliente is None:
            opcoes = {} if self._tempo_limite is None else {"tempo_limite": self._tempo_limite}
            self._cliente = await ClienteCanalLocal(self._endereco, **opcoes).__aenter__()
        return self._cliente

    def _ao_terminar(self, tarefa: TarefaPonte, excecao: BaseException | None) -> None:
        self._pendentes.discard(tarefa)
        if excecao is not None and not isinstance(
            excecao, (*FALHAS_ESPERADAS, asyncio.CancelledError)
        ):
            self.erro_inesperado.emit(excecao)

    # ------------------------------------------------------------ encerramento

    def encerrar(self) -> None:
        """Cancela as tarefas, fecha o cliente, para o laço e espera a thread. Idempotente."""
        if self._encerrada:
            return
        self._encerrada = True
        with contextlib.suppress(concurrent.futures.TimeoutError, RuntimeError):
            asyncio.run_coroutine_threadsafe(self._desligar(), self._laco).result(
                TEMPO_ENCERRAMENTO
            )
        self._laco.call_soon_threadsafe(self._laco.stop)
        self._thread.join(TEMPO_ENCERRAMENTO)
        if not self._thread.is_alive():
            self._laco.close()
        self._pendentes.clear()

    async def _desligar(self) -> None:
        atual = asyncio.current_task()
        tarefas = [t for t in asyncio.all_tasks() if t is not atual]
        for tarefa in tarefas:
            tarefa.cancel()
        await asyncio.gather(*tarefas, return_exceptions=True)
        if self._cliente is not None:
            await self._cliente.fechar()
            self._cliente = None
