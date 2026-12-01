"""Cadastro, login, desbloqueio, troca de PIN e de nome, exclusão e saída da conta (FSD 12.3,
12.4, 12.12, 13.1 a 13.7 e 15.3).

O controller recebe as ações das telas, valida o formato com `comum/contas` (resposta imediata),
chama o serviço pela `PonteAssincrona` e decide o que a janela mostra (FSD 5.4). Quem decide se o
PIN confere, se o nome está em uso e quando a conta bloqueia é sempre o serviço.

Ciclo da sessão no app:

- o token fica só em memória (`SessaoLocal`, FSD 15.5);
- fechar a janela com sessão ativa só a oculta; reabrir (`mostrar_janela`, pedido da instância
  única) exige o PIN na tela de desbloqueio (FSD 15.3, decisão do usuário na Fase 7);
- `401 sessao_invalida` em qualquer rota ou queda do serviço (as sessões vivem só na memória do
  serviço) → login com "Sua sessão terminou. Entre novamente." (FSD 15.7);
- evento `sessao_encerrada` → login com o texto do motivo (ex.: "Sua conta foi aberta em outra
  sessão deste computador.", FSD 14.4).
"""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal

from drivelan.app.componentes.formulario import TipoMensagem
from drivelan.app.modelos.sessao_local import SessaoLocal
from drivelan.app.ponte_assincrona import PonteAssincrona, TarefaPonte
from drivelan.app.telas.janela_principal import (
    ITEM_CONFIGURACOES_USUARIO,
    ITEM_INICIO,
    JanelaPrincipal,
)
from drivelan.comum.canal_local import (
    ClienteCanalLocal,
    ErroCanalLocal,
    EstadoServico,
    cabecalhos_sessao,
)
from drivelan.comum.contas import (
    TIPO_EVENTO_SESSAO_ENCERRADA,
    MotivoSessaoEncerrada,
    mensagem_conta_bloqueada,
    mensagem_conta_criada,
    mensagem_pin_formato,
    mensagem_pins_nao_conferem,
    mensagem_sessao_encerrada,
    mensagem_sessao_terminou,
    pin_conta_valido,
    validar_nome_usuario,
)
from drivelan.comum.protocolo import CodigoErro, ErroProtocolo, MensagemEvento, mensagem_generica

MOTIVO_CONTA_BLOQUEADA = "conta_bloqueada"

type AoErro = Callable[[str, ErroProtocolo | None], None]
"""Mostra a mensagem no formulário de origem (com o erro do protocolo, se houver)."""


def _texto(objeto: object, *chaves: str) -> str | None:
    """`objeto[chave1][chave2]...` se for texto, senão `None`."""
    for chave in chaves:
        if not isinstance(objeto, dict):
            return None
        objeto = objeto.get(chave)
    return objeto if isinstance(objeto, str) else None


def _conta_bloqueada(erro: ErroProtocolo) -> bool:
    motivo = erro.dados.get("motivo")
    return erro.codigo is CodigoErro.ACESSO_NEGADO and motivo == MOTIVO_CONTA_BLOQUEADA


class ControladorSessao(QObject):
    sessao_mudou = Signal()
    """A sessão começou, terminou ou mudou de dados (nome, PIN temporário)."""

    def __init__(self, ponte: PonteAssincrona, janela: JanelaPrincipal) -> None:
        super().__init__()
        self._ponte = ponte
        self._janela = janela
        self._sessao: SessaoLocal | None = None
        self._host = ""
        self._conectado = False
        self._exige_desbloqueio = False
        self._sessao_perdida = False
        self._ligar_telas()
        ponte.evento_recebido.connect(self._ao_receber_evento)
        janela.definir_ao_fechar(self._ocultar_ao_fechar)

    def _ligar_telas(self) -> None:
        janela = self._janela
        janela.tela_login.entrar_pedido.connect(self.entrar)
        janela.tela_login.criar_conta_pedida.connect(janela.mostrar_cadastro)
        janela.tela_cadastro.criar_pedido.connect(self.cadastrar)
        janela.tela_cadastro.voltar_pedido.connect(lambda: janela.mostrar_login())
        janela.tela_troca_pin.trocar_pedido.connect(self.trocar_pin_obrigatorio)
        janela.tela_desbloqueio.desbloquear_pedido.connect(self.desbloquear)
        janela.tela_desbloqueio.outra_conta_pedida.connect(self.sair)
        janela.configuracoes_usuario.salvar_nome_pedido.connect(self.trocar_nome)
        janela.configuracoes_usuario.salvar_pin_pedido.connect(self.trocar_pin)
        janela.configuracoes_usuario.excluir_conta_pedida.connect(
            janela.dialogo_excluir_conta.abrir
        )
        janela.configuracoes_usuario.sair_pedido.connect(self.sair)
        janela.dialogo_excluir_conta.confirmar_pedido.connect(self.excluir_conta)
        janela.barra_lateral.item_escolhido.connect(self.navegar)

    # ------------------------------------------------------------ estado

    @property
    def sessao(self) -> SessaoLocal | None:
        return self._sessao

    @property
    def exige_desbloqueio(self) -> bool:
        return self._exige_desbloqueio

    def _definir_sessao(self, sessao: SessaoLocal | None) -> None:
        self._sessao = sessao
        if sessao is None:
            self._exige_desbloqueio = False
        self.sessao_mudou.emit()

    def _encerrar_local(
        self, mensagem: str | None = None, tipo: TipoMensagem = TipoMensagem.ERRO
    ) -> None:
        """Esquece a sessão e volta ao login (o serviço já a encerrou ou vai encerrar)."""
        nome = self._sessao.nome if self._sessao is not None else None
        self._definir_sessao(None)
        self._janela.mostrar_login(mensagem, tipo, nome=nome)

    def _mostrar_conta(self) -> None:
        sessao = self._sessao
        if sessao is None:
            self._janela.mostrar_login()
        elif sessao.pin_temporario:
            self._janela.mostrar_troca_pin()
        else:
            self._janela.mostrar_inicio(sessao.nome, sessao.host)

    # ------------------------------------------------------------ conexão e janela

    def ao_conectar(self, estado: EstadoServico) -> None:
        self._conectado = True
        self._host = estado.host
        if self._sessao_perdida:
            self._sessao_perdida = False
            self._janela.mostrar_login(mensagem_sessao_terminou())
        else:
            self._janela.mostrar_login()

    def ao_desconectar(self) -> None:
        """As sessões vivem só na memória do serviço: uma queda encerra a do app (FSD 15.1)."""
        self._conectado = False
        if self._sessao is not None:
            self._sessao_perdida = True
            self._definir_sessao(None)

    def _ocultar_ao_fechar(self) -> bool:
        """Com sessão, fechar só oculta a janela e reabrir exige o PIN (FSD 15.3)."""
        if self._sessao is None:
            return False
        self._exige_desbloqueio = True
        return True

    def mostrar_janela(self) -> None:
        """Pedido "mostrar" da instância única (FSD 5.2): desbloqueio, se houver sessão oculta."""
        if self._sessao is not None and self._exige_desbloqueio:
            self._janela.mostrar_desbloqueio(self._sessao.nome)
        self._janela.trazer_para_frente()

    def navegar(self, chave: str) -> None:
        sessao = self._sessao
        if sessao is None or sessao.pin_temporario or self._exige_desbloqueio:
            return
        if chave == ITEM_INICIO:
            self._janela.mostrar_inicio(sessao.nome, sessao.host)
        elif chave == ITEM_CONFIGURACOES_USUARIO:
            self._janela.mostrar_configuracoes_usuario(sessao.nome)

    def _ao_receber_evento(self, evento: object) -> None:
        if not isinstance(evento, MensagemEvento) or evento.tipo != TIPO_EVENTO_SESSAO_ENCERRADA:
            return
        if self._sessao is None:
            return
        try:
            motivo = MotivoSessaoEncerrada(str(evento.dados.get("motivo")))
        except ValueError:
            motivo = MotivoSessaoEncerrada.EXPIRADA
        self._encerrar_local(mensagem_sessao_encerrada(motivo))

    # ------------------------------------------------------------ chamadas ao serviço

    def _chamar(
        self, metodo: str, rota: str, corpo: dict[str, Any] | None = None, *, sessao: bool = True
    ) -> TarefaPonte:
        token = self._sessao.token if sessao and self._sessao is not None else None

        async def chamada(cliente: ClienteCanalLocal) -> object:
            opcoes: dict[str, Any] = {}
            if corpo is not None:
                opcoes["json"] = corpo
            if token is not None:
                opcoes["headers"] = cabecalhos_sessao(token)
            return await cliente.pedir_json(metodo, rota, **opcoes)

        return self._ponte.executar(chamada)

    def _tratar_falha(self, falha: object, ao_erro: AoErro) -> None:
        """Sessão encerrada vai ao login; os demais erros vão para o formulário de origem."""
        erro = falha.erro if isinstance(falha, ErroCanalLocal) else None
        if erro is None:
            ao_erro(mensagem_generica(), None)
        elif erro.codigo is CodigoErro.SESSAO_INVALIDA:
            self._encerrar_local(mensagem_sessao_terminou())
        elif _conta_bloqueada(erro):
            self._encerrar_local(mensagem_conta_bloqueada())
        else:
            ao_erro(erro.mensagem, erro)

    # ------------------------------------------------------------ cadastro (13.1)

    def cadastrar(self, nome: str, pin: str, confirmacao: str) -> None:
        tela = self._janela.tela_cadastro
        try:
            nome = validar_nome_usuario(nome)
        except ValueError as erro:
            tela.definir_mensagem(str(erro))
            return
        if not pin_conta_valido(pin):
            tela.definir_mensagem(mensagem_pin_formato())
            tela.sinalizar_erro_pin()
            return
        if pin != confirmacao:
            tela.definir_mensagem(mensagem_pins_nao_conferem())
            tela.sinalizar_erro_pin()
            return
        tela.definir_mensagem(None)
        tela.definir_ocupado(True)
        tarefa = self._chamar("POST", "contas", {"nome": nome, "pin": pin}, sessao=False)

        def concluir(resposta: object) -> None:
            mensagem = _texto(resposta, "mensagem") or mensagem_conta_criada()
            self._janela.mostrar_login(mensagem, TipoMensagem.SUCESSO, nome=nome)

        def falhar(falha: object) -> None:
            tela.definir_ocupado(False)
            erro = falha.erro if isinstance(falha, ErroCanalLocal) else None
            tela.definir_mensagem(erro.mensagem if erro is not None else mensagem_generica())

        tarefa.concluida.connect(concluir)
        tarefa.falhou.connect(falhar)

    # ------------------------------------------------------------ login (13.2)

    def entrar(self, nome: str, pin: str) -> None:
        tela = self._janela.tela_login
        if not pin_conta_valido(pin):
            tela.definir_mensagem(mensagem_pin_formato())
            tela.sinalizar_erro_pin()
            return
        tela.definir_mensagem(None)
        tela.definir_ocupado(True)
        tarefa = self._chamar("POST", "sessao", {"nome": nome, "pin": pin}, sessao=False)

        def concluir(resposta: object) -> None:
            tela.definir_ocupado(False)
            try:
                sessao = SessaoLocal.de_login(resposta)
            except ValueError:
                tela.definir_mensagem(mensagem_generica())
                return
            self._exige_desbloqueio = False
            self._definir_sessao(sessao)
            self._mostrar_conta()

        def falhar(falha: object) -> None:
            tela.definir_ocupado(False)
            erro = falha.erro if isinstance(falha, ErroCanalLocal) else None
            tela.definir_mensagem(erro.mensagem if erro is not None else mensagem_generica())
            if erro is not None and (
                erro.codigo is CodigoErro.PIN_INCORRETO or _conta_bloqueada(erro)
            ):
                tela.sinalizar_erro_pin()

        tarefa.concluida.connect(concluir)
        tarefa.falhou.connect(falhar)

    # ------------------------------------------------------------ desbloqueio (12.4)

    def desbloquear(self, pin: str) -> None:
        tela = self._janela.tela_desbloqueio
        if self._sessao is None:
            self._janela.mostrar_login()
            return
        if not pin_conta_valido(pin):
            tela.definir_mensagem(mensagem_pin_formato())
            tela.sinalizar_erro_pin()
            return
        tela.definir_mensagem(None)
        tela.definir_ocupado(True)
        tarefa = self._chamar("POST", "sessao/desbloquear", {"pin": pin})

        def concluir(_resposta: object) -> None:
            tela.definir_ocupado(False)
            self._exige_desbloqueio = False
            self._mostrar_conta()

        def ao_erro(mensagem: str, erro: ErroProtocolo | None) -> None:
            tela.definir_mensagem(mensagem)
            if erro is not None and erro.codigo is CodigoErro.PIN_INCORRETO:
                tela.sinalizar_erro_pin()

        def falhar(falha: object) -> None:
            tela.definir_ocupado(False)
            self._tratar_falha(falha, ao_erro)

        tarefa.concluida.connect(concluir)
        tarefa.falhou.connect(falhar)

    def sair(self) -> None:
        """ "Sair da conta" e "Entrar com outra conta" (FSD 15.2): volta ao login na hora."""
        if self._sessao is not None:
            self._chamar("DELETE", "sessao")  # o resultado não muda nada no app
        self._encerrar_local()

    # ------------------------------------------------------------ PIN (13.3 e 13.6)

    def trocar_pin_obrigatorio(self, novo: str, confirmacao: str) -> None:
        tela = self._janela.tela_troca_pin
        if not pin_conta_valido(novo):
            tela.definir_mensagem(mensagem_pin_formato())
            tela.sinalizar_erro_pin()
            return
        if novo != confirmacao:
            tela.definir_mensagem(mensagem_pins_nao_conferem())
            tela.sinalizar_erro_pin()
            return
        tela.definir_mensagem(None)
        tela.definir_ocupado(True)
        tarefa = self._chamar("PUT", "conta/pin", {"pin_novo": novo})

        def concluir(_resposta: object) -> None:
            tela.definir_ocupado(False)
            if self._sessao is not None:
                self._definir_sessao(self._sessao.sem_pin_temporario())
                self._mostrar_conta()

        def ao_erro(mensagem: str, _erro: ErroProtocolo | None) -> None:
            tela.definir_mensagem(mensagem)
            tela.sinalizar_erro_pin()

        def falhar(falha: object) -> None:
            tela.definir_ocupado(False)
            self._tratar_falha(falha, ao_erro)

        tarefa.concluida.connect(concluir)
        tarefa.falhou.connect(falhar)

    def trocar_pin(self, atual: str, novo: str, confirmacao: str) -> None:
        tela = self._janela.configuracoes_usuario
        if not (pin_conta_valido(atual) and pin_conta_valido(novo)):
            tela.definir_mensagem_pin(mensagem_pin_formato())
            tela.sinalizar_erro_pin()
            return
        if novo != confirmacao:
            tela.definir_mensagem_pin(mensagem_pins_nao_conferem())
            tela.sinalizar_erro_pin()
            return
        tela.definir_mensagem_pin(None)
        tela.definir_ocupado(True)
        tarefa = self._chamar("PUT", "conta/pin", {"pin_atual": atual, "pin_novo": novo})

        def concluir(_resposta: object) -> None:
            tela.definir_ocupado(False)
            tela.limpar_pins()
            tela.definir_mensagem_pin(self.tr("PIN alterado."), TipoMensagem.SUCESSO)

        def ao_erro(mensagem: str, erro: ErroProtocolo | None) -> None:
            tela.definir_mensagem_pin(mensagem)
            if erro is not None and erro.codigo is CodigoErro.PIN_INCORRETO:
                tela.sinalizar_erro_pin()

        def falhar(falha: object) -> None:
            tela.definir_ocupado(False)
            self._tratar_falha(falha, ao_erro)

        tarefa.concluida.connect(concluir)
        tarefa.falhou.connect(falhar)

    # ------------------------------------------------------------ nome (13.5)

    def trocar_nome(self, nome: str) -> None:
        tela = self._janela.configuracoes_usuario
        try:
            nome = validar_nome_usuario(nome)
        except ValueError as erro:
            tela.definir_mensagem_nome(str(erro))
            return
        tela.definir_mensagem_nome(None)
        tela.definir_ocupado(True)
        tarefa = self._chamar("PUT", "conta/nome", {"nome": nome})

        def concluir(resposta: object) -> None:
            tela.definir_ocupado(False)
            if self._sessao is None:
                return
            novo = _texto(resposta, "conta", "nome") or nome
            self._definir_sessao(self._sessao.com_nome(novo))
            tela.nome.setText(novo)
            tela.definir_mensagem_nome(self.tr("Nome alterado."), TipoMensagem.SUCESSO)

        def falhar(falha: object) -> None:
            tela.definir_ocupado(False)
            self._tratar_falha(falha, lambda mensagem, _erro: tela.definir_mensagem_nome(mensagem))

        tarefa.concluida.connect(concluir)
        tarefa.falhou.connect(falhar)

    # ------------------------------------------------------------ exclusão (13.7)

    def excluir_conta(self, pin: str) -> None:
        dialogo = self._janela.dialogo_excluir_conta
        if not pin_conta_valido(pin):
            dialogo.definir_mensagem(mensagem_pin_formato())
            dialogo.sinalizar_erro_pin()
            return
        dialogo.definir_mensagem(None)
        dialogo.definir_ocupado(True)
        tarefa = self._chamar("DELETE", "conta", {"pin": pin})

        def concluir(_resposta: object) -> None:
            dialogo.fechar()
            self._encerrar_local()

        def ao_erro(mensagem: str, erro: ErroProtocolo | None) -> None:
            dialogo.definir_mensagem(mensagem)
            if erro is not None and erro.codigo is CodigoErro.PIN_INCORRETO:
                dialogo.sinalizar_erro_pin()

        def falhar(falha: object) -> None:
            dialogo.definir_ocupado(False)
            self._tratar_falha(falha, ao_erro)

        tarefa.concluida.connect(concluir)
        tarefa.falhou.connect(falhar)
