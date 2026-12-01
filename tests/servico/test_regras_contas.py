"""Regras de contas (FSD 13.1 a 13.7, RN-01 a RN-10, 14.4 e critérios de "Cadastro e login")."""

import json

import pytest
from tests.servico.conftest import AmbienteContas

from drivelan.comum.contas import (
    mensagem_conta_bloqueada,
    mensagem_login_incorreto,
    mensagem_nome_em_uso,
    mensagem_nome_invalido,
    mensagem_pin_formato,
    mensagem_pin_igual_temporario,
    mensagem_pin_incorreto,
    mensagem_possui_pastas,
    mensagem_sessao_terminou,
)
from drivelan.comum.protocolo import CodigoErro
from drivelan.servico.regras.contas import (
    INSTALACAO_LOCAL_PENDENTE,
    TEMPO_CONTADOR_FICTICIO,
    ContadorFicticio,
    ResultadoLogin,
)
from drivelan.servico.regras.erros import ErroRegra
from drivelan.servico.regras.sessoes import Sessao

AGORA = "2026-12-01T12:00:00.000Z"
PIN = "1234"


async def _cadastrar_e_entrar(
    amb: AmbienteContas, nome: str = "joao", pin: str = PIN, pid: int = 4242
) -> tuple[ResultadoLogin, Sessao]:
    await amb.contas.cadastrar(nome, pin)
    cliente = amb.cliente(pid)
    resultado = await amb.contas.entrar(nome, pin, cliente)
    return resultado, amb.sessoes.validar(resultado.token, cliente)


async def _erro(corrotina: object) -> ErroRegra:
    with pytest.raises(ErroRegra) as erro:
        await corrotina  # type: ignore[misc]
    return erro.value


def _conta(amb: AmbienteContas, nome: str = "joao") -> dict[str, object]:
    colunas = ["id", "situacao", "erros_pin", "pin_hash", "pin_temporario", "identidade_id"]
    linha = amb.consultar(
        "SELECT id, situacao, erros_pin, pin_hash, pin_temporario, identidade_id FROM conta "
        "WHERE nome = ?",
        nome,
    )[0]
    return dict(zip(colunas, linha, strict=True))


def _auditoria(amb: AmbienteContas) -> list[tuple[object, ...]]:
    return amb.consultar(
        "SELECT acao, ator_tipo, identidade_id, pasta_id, detalhes FROM auditoria ORDER BY id"
    )


# ---------------------------------------------------------------- cadastro (13.1)


@pytest.mark.asyncio
async def test_cadastro_cria_identidade_local_e_conta_ativa(
    ambiente_contas: AmbienteContas,
) -> None:
    amb = ambiente_contas
    criada = await amb.contas.cadastrar("João", PIN)
    assert criada.nome == "João"
    conta = amb.consultar(
        "SELECT c.nome, c.nome_normalizado, c.situacao, c.pin_temporario, c.erros_pin, "
        "i.instalacao_id, i.host_nome, i.nome_atual, i.nome_anterior, i.conta_uuid "
        "FROM conta c JOIN identidade i ON i.id = c.identidade_id"
    )
    assert conta == [
        (
            "João",
            "joão",
            "ativa",
            0,
            0,
            INSTALACAO_LOCAL_PENDENTE,
            "PC-TESTE",
            "João",
            None,
            criada.uuid,
        )
    ]
    # Cadastro não gera auditoria (13.1).
    assert _auditoria(amb) == []


@pytest.mark.asyncio
async def test_pin_guardado_so_como_hash(ambiente_contas: AmbienteContas) -> None:
    await ambiente_contas.contas.cadastrar("joao", "4821")
    pin_hash = str(_conta(ambiente_contas)["pin_hash"])
    assert pin_hash.startswith("$argon2id$")
    assert "4821" not in pin_hash


@pytest.mark.asyncio
@pytest.mark.parametrize("repetido", ["joao", "JOAO", "João"])
async def test_nome_repetido_sem_diferenciar_maiusculas(
    ambiente_contas: AmbienteContas, repetido: str
) -> None:
    await ambiente_contas.contas.cadastrar("joão" if repetido == "João" else "joao", PIN)
    erro = await _erro(ambiente_contas.contas.cadastrar(repetido, "9999"))
    assert erro.codigo is CodigoErro.NOME_EXISTENTE
    assert erro.erro.mensagem == mensagem_nome_em_uso()


@pytest.mark.asyncio
async def test_cadastro_recusa_formatos(ambiente_contas: AmbienteContas) -> None:
    erro = await _erro(ambiente_contas.contas.cadastrar("jo", PIN))
    assert erro.codigo is CodigoErro.NOME_INVALIDO
    assert erro.erro.mensagem == mensagem_nome_invalido()
    erro = await _erro(ambiente_contas.contas.cadastrar("joao", "12a4"))
    assert erro.codigo is CodigoErro.REQUISICAO_INVALIDA
    assert erro.erro.mensagem == mensagem_pin_formato()
    assert ambiente_contas.consultar("SELECT COUNT(*) FROM conta") == [(0,)]


# ---------------------------------------------------------------- login (13.2)


@pytest.mark.asyncio
async def test_login_correto_abre_sessao(ambiente_contas: AmbienteContas) -> None:
    resultado, sessao = await _cadastrar_e_entrar(ambiente_contas)
    assert resultado.conta.nome == "joao"
    assert resultado.conta.host == "PC-TESTE"
    assert resultado.conta.pin_temporario is False
    assert sessao.conta.conta_uuid == resultado.conta.conta_uuid
    assert len(resultado.token) >= 43  # 32 bytes em base64url


@pytest.mark.asyncio
async def test_login_por_nome_sem_diferenciar_maiusculas(ambiente_contas: AmbienteContas) -> None:
    await ambiente_contas.contas.cadastrar("Maria", PIN)
    resultado = await ambiente_contas.contas.entrar("MARIA", PIN, ambiente_contas.cliente())
    assert resultado.conta.nome == "Maria"


@pytest.mark.asyncio
async def test_erros_mostram_tentativas_restantes_e_acerto_zera(
    ambiente_contas: AmbienteContas,
) -> None:
    amb = ambiente_contas
    await amb.contas.cadastrar("joao", PIN)
    cliente = amb.cliente()
    for restantes in (4, 3, 2):
        erro = await _erro(amb.contas.entrar("joao", "0000", cliente))
        assert erro.codigo is CodigoErro.PIN_INCORRETO
        assert erro.erro.mensagem == mensagem_login_incorreto(restantes)
        assert erro.erro.dados == {"tentativas_restantes": restantes}
    assert _conta(amb)["erros_pin"] == 3
    await amb.contas.entrar("joao", PIN, cliente)
    assert _conta(amb)["erros_pin"] == 0
    erro = await _erro(amb.contas.entrar("joao", "0000", cliente))
    assert erro.erro.dados == {"tentativas_restantes": 4}


@pytest.mark.asyncio
async def test_quinto_erro_bloqueia_conta_pastas_e_acessos(ambiente_contas: AmbienteContas) -> None:
    amb = ambiente_contas
    resultado, _ = await _cadastrar_e_entrar(amb)
    conta = _conta(amb)
    conta_id = conta["id"]
    # Dados de fases futuras inseridos direto: duas pastas (uma em encerramento) e acessos.
    for indice, (nome, situacao) in enumerate(
        [("Financeiro", "ativa"), ("Aulas", "em_encerramento"), ("Velha", "apagada")], start=1
    ):
        amb.executar(
            "INSERT INTO pasta (uuid, conta_dono_id, nome, nome_normalizado, caminho, "
            "caminho_normalizado, so_dono, pin_hash, limite_bytes, situacao, criado_em, "
            "atualizado_em) VALUES (?, ?, ?, ?, ?, ?, '1000', 'x', 10, ?, ?, ?)",
            f"p{indice}",
            conta_id,
            nome,
            nome.casefold(),
            f"/d/{nome}",
            f"/d/{nome}",
            situacao,
            AGORA,
            AGORA,
        )
    amb.executar(
        "INSERT INTO pasta_encerramento (pasta_id, tipo, iniciado_em, termina_em, situacao, "
        "criado_em, atualizado_em) VALUES (2, 'apagar', ?, ?, 'programado', ?, ?)",
        AGORA,
        AGORA,
        AGORA,
        AGORA,
    )
    amb.executar(
        "INSERT INTO cliente_servidor_conhecido (instalacao_id, host_nome, local, "
        "primeiro_contato_em, ultimo_contato_em, criado_em, atualizado_em) "
        "VALUES ('abc', 'LAB-PC07', 0, ?, ?, ?, ?)",
        AGORA,
        AGORA,
        AGORA,
        AGORA,
    )
    for indice, situacao in enumerate(["ativo", "desativada", "revogado"], start=1):
        amb.executar(
            "INSERT INTO cliente_acesso (conta_id, servidor_conhecido_id, pasta_uuid, pasta_nome, "
            "dono_rotulo, token, situacao, concedido_em, criado_em, atualizado_em) "
            "VALUES (?, 1, ?, 'P', 'maria@LAB-PC07', 't', ?, ?, ?, ?)",
            conta_id,
            f"r{indice}",
            situacao,
            AGORA,
            AGORA,
            AGORA,
        )

    outro = amb.cliente(pid=9999)
    for _ in range(4):
        await _erro(amb.contas.entrar("joao", "0000", outro))
    erro = await _erro(amb.contas.entrar("joao", "0000", outro))
    assert erro.codigo is CodigoErro.ACESSO_NEGADO
    assert erro.erro.mensagem == mensagem_conta_bloqueada()
    assert erro.erro.dados == {"motivo": "conta_bloqueada"}

    assert _conta(amb)["situacao"] == "desativada"
    assert amb.consultar("SELECT situacao, desativada_por_bloqueio FROM pasta ORDER BY id") == [
        ("desativada", 1),
        ("desativada", 1),
        ("apagada", 0),
    ]
    assert amb.consultar("SELECT situacao FROM pasta_encerramento") == [("cancelado",)]
    assert amb.consultar("SELECT situacao FROM cliente_acesso ORDER BY id") == [
        ("suspenso",),
        ("suspenso",),
        ("revogado",),
    ]
    registros = _auditoria(amb)
    assert registros[0][:4] == ("conta_bloqueada", "sistema", conta["identidade_id"], None)
    assert json.loads(str(registros[0][4])) == {
        "acessos_cliente_suspensos": 2,
        "pastas_desativadas": 2,
    }
    acoes = [(acao, pasta) for acao, _ator, _ident, pasta, _det in registros[1:]]
    assert acoes == [
        ("pasta_desativada", 1),
        ("encerramento_cancelado", 2),
        ("pasta_desativada", 2),
    ]
    # A sessão aberta antes do bloqueio terminou e o app foi avisado (13.4, passo 6).
    assert len(amb.sessoes) == 0
    assert amb.notificacoes == [(amb.cliente(), "conta_bloqueada")]
    with pytest.raises(ErroRegra):
        amb.sessoes.validar(resultado.token, amb.cliente())


@pytest.mark.asyncio
async def test_conta_bloqueada_recusa_ate_o_pin_correto(ambiente_contas: AmbienteContas) -> None:
    amb = ambiente_contas
    await amb.contas.cadastrar("joao", PIN)
    for _ in range(5):
        await _erro(amb.contas.entrar("joao", "0000", amb.cliente()))
    erro = await _erro(amb.contas.entrar("joao", PIN, amb.cliente()))
    assert erro.erro.mensagem == mensagem_conta_bloqueada()
    assert len(amb.sessoes) == 0
    # Só um registro de bloqueio, mesmo com tentativas depois dele.
    assert [r[0] for r in _auditoria(amb)] == ["conta_bloqueada"]


@pytest.mark.asyncio
async def test_nome_inexistente_responde_igual_a_conta_real(
    ambiente_contas: AmbienteContas,
) -> None:
    amb = ambiente_contas
    await amb.contas.cadastrar("real", PIN)
    respostas: dict[str, list[tuple[str, str, dict[str, object]]]] = {"real": [], "fantasma": []}
    for nome in respostas:
        for _ in range(6):
            erro = await _erro(amb.contas.entrar(nome, "0000", amb.cliente()))
            respostas[nome].append((erro.codigo.value, erro.erro.mensagem, dict(erro.erro.dados)))
    assert respostas["real"] == respostas["fantasma"]
    assert respostas["fantasma"][4][1] == mensagem_conta_bloqueada()
    # Nada do nome inexistente vai para o banco ou para a auditoria.
    assert amb.consultar("SELECT COUNT(*) FROM conta") == [(1,)]
    assert [r[0] for r in _auditoria(amb)] == ["conta_bloqueada"]


@pytest.mark.asyncio
async def test_nome_fora_do_formato_tambem_usa_contador_ficticio(
    ambiente_contas: AmbienteContas,
) -> None:
    erro = await _erro(ambiente_contas.contas.entrar("a b@c", "0000", ambiente_contas.cliente()))
    assert erro.codigo is CodigoErro.PIN_INCORRETO
    assert erro.erro.mensagem == mensagem_login_incorreto(4)


@pytest.mark.asyncio
async def test_contador_ficticio_some_apos_15_minutos(ambiente_contas: AmbienteContas) -> None:
    amb = ambiente_contas
    for restantes in (4, 3):
        erro = await _erro(amb.contas.entrar("ninguem", "0000", amb.cliente()))
        assert erro.erro.dados == {"tentativas_restantes": restantes}
    amb.relogio.avancar(TEMPO_CONTADOR_FICTICIO)
    erro = await _erro(amb.contas.entrar("ninguem", "0000", amb.cliente()))
    assert erro.erro.dados == {"tentativas_restantes": 4}


def test_contador_ficticio_tem_limite_de_memoria(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("drivelan.servico.regras.contas.LIMITE_CONTADORES_FICTICIOS", 3)
    contador = ContadorFicticio(lambda: 0.0)
    for nome in ("a", "b", "c", "d"):
        contador.registrar_erro(nome)
    assert len(contador) == 3


@pytest.mark.asyncio
async def test_login_com_pin_fora_do_formato_nao_conta_erro(
    ambiente_contas: AmbienteContas,
) -> None:
    await ambiente_contas.contas.cadastrar("joao", PIN)
    erro = await _erro(ambiente_contas.contas.entrar("joao", "12", ambiente_contas.cliente()))
    assert erro.erro.mensagem == mensagem_pin_formato()
    assert _conta(ambiente_contas)["erros_pin"] == 0


# ---------------------------------------------------------------- sessão única (14.4)


@pytest.mark.asyncio
async def test_novo_login_encerra_a_sessao_anterior(ambiente_contas: AmbienteContas) -> None:
    amb = ambiente_contas
    primeiro, _ = await _cadastrar_e_entrar(amb, pid=100)
    segundo_cliente = amb.cliente(pid=200)
    segundo = await amb.contas.entrar("joao", PIN, segundo_cliente)
    assert amb.notificacoes == [(amb.cliente(pid=100), "outra_sessao")]
    with pytest.raises(ErroRegra):
        amb.sessoes.validar(primeiro.token, amb.cliente(pid=100))
    assert amb.sessoes.validar(segundo.token, segundo_cliente)


# ---------------------------------------------------------------- desbloqueio (12.4)


@pytest.mark.asyncio
async def test_desbloqueio_confere_pin_e_erros_contam(ambiente_contas: AmbienteContas) -> None:
    amb = ambiente_contas
    _, sessao = await _cadastrar_e_entrar(amb)
    await amb.contas.desbloquear(sessao, PIN)
    erro = await _erro(amb.contas.desbloquear(sessao, "0000"))
    assert erro.erro.mensagem == mensagem_pin_incorreto(4)
    for _ in range(3):
        await _erro(amb.contas.desbloquear(sessao, "0000"))
    erro = await _erro(amb.contas.desbloquear(sessao, "0000"))
    assert erro.erro.mensagem == mensagem_conta_bloqueada()
    assert _conta(amb)["situacao"] == "desativada"
    assert len(amb.sessoes) == 0


@pytest.mark.asyncio
async def test_sair_encerra_so_a_propria_sessao(ambiente_contas: AmbienteContas) -> None:
    amb = ambiente_contas
    resultado, sessao = await _cadastrar_e_entrar(amb)
    amb.contas.sair(sessao)
    with pytest.raises(ErroRegra) as erro:
        amb.sessoes.validar(resultado.token, amb.cliente())
    assert erro.value.erro.mensagem == mensagem_sessao_terminou()
    assert amb.notificacoes == []


# ---------------------------------------------------------------- PIN (13.3 e 13.6)


@pytest.mark.asyncio
async def test_troca_de_pin_exige_o_atual(ambiente_contas: AmbienteContas) -> None:
    amb = ambiente_contas
    _, sessao = await _cadastrar_e_entrar(amb)
    erro = await _erro(amb.contas.trocar_pin(sessao, None, "5678"))
    assert erro.erro.mensagem == mensagem_pin_formato()
    erro = await _erro(amb.contas.trocar_pin(sessao, "0000", "5678"))
    assert erro.erro.mensagem == mensagem_pin_incorreto(4)
    await amb.contas.trocar_pin(sessao, PIN, "5678")
    assert _conta(amb)["erros_pin"] == 0
    await _erro(amb.contas.entrar("joao", PIN, amb.cliente()))
    await amb.contas.entrar("joao", "5678", amb.cliente())
    trocas = [r for r in _auditoria(amb) if r[0] == "conta_pin_trocado"]
    assert len(trocas) == 1
    assert trocas[0][1] == "usuario"
    assert json.loads(str(trocas[0][4])) == {"troca_obrigatoria": False}


@pytest.mark.asyncio
async def test_pin_temporario_exige_troca_com_pin_diferente(
    ambiente_contas: AmbienteContas,
) -> None:
    amb = ambiente_contas
    await amb.contas.cadastrar("joao", PIN)
    # O resgate é da Fase 8: aqui o PIN temporário é marcado direto no banco.
    amb.executar("UPDATE conta SET pin_temporario = 1")
    resultado = await amb.contas.entrar("joao", PIN, amb.cliente())
    assert resultado.conta.pin_temporario is True
    sessao = amb.sessoes.validar(resultado.token, amb.cliente())
    erro = await _erro(amb.contas.trocar_pin(sessao, None, PIN))
    assert erro.erro.mensagem == mensagem_pin_igual_temporario()
    await amb.contas.trocar_pin(sessao, None, "2580")
    assert _conta(amb)["pin_temporario"] == 0
    assert sessao.conta.pin_temporario is False
    registro = next(r for r in _auditoria(amb) if r[0] == "conta_pin_trocado")
    assert json.loads(str(registro[4])) == {"troca_obrigatoria": True}


# ---------------------------------------------------------------- nome (13.5)


@pytest.mark.asyncio
async def test_troca_de_nome_atualiza_identidade_historico_e_auditoria(
    ambiente_contas: AmbienteContas,
) -> None:
    amb = ambiente_contas
    _, sessao = await _cadastrar_e_entrar(amb)
    assert await amb.contas.trocar_nome(sessao, "joao.silva") == "joao.silva"
    assert amb.consultar("SELECT nome, nome_normalizado FROM conta") == [
        ("joao.silva", "joao.silva")
    ]
    assert amb.consultar("SELECT nome_atual, nome_anterior FROM identidade") == [
        ("joao.silva", "joao")
    ]
    assert amb.consultar("SELECT nome_anterior, nome_novo FROM identidade_nome_historico") == [
        ("joao", "joao.silva")
    ]
    registro = _auditoria(amb)[-1]
    assert registro[:3] == ("conta_nome_alterado", "usuario", sessao.conta.identidade_id)
    assert json.loads(str(registro[4])) == {"nome_anterior": "joao", "nome_novo": "joao.silva"}
    assert sessao.conta.nome == "joao.silva"
    # O nome antigo fica livre e o novo passa a valer no login.
    await amb.contas.entrar("joao.silva", PIN, amb.cliente())


@pytest.mark.asyncio
async def test_troca_de_nome_recusa_nome_de_outra_conta(ambiente_contas: AmbienteContas) -> None:
    amb = ambiente_contas
    await amb.contas.cadastrar("maria", PIN)
    _, sessao = await _cadastrar_e_entrar(amb)
    erro = await _erro(amb.contas.trocar_nome(sessao, "MARIA"))
    assert erro.codigo is CodigoErro.NOME_EXISTENTE
    # Mudar só maiúsculas do próprio nome é permitido.
    assert await amb.contas.trocar_nome(sessao, "Joao") == "Joao"
    # O mesmo nome não gera auditoria.
    total = len(_auditoria(amb))
    await amb.contas.trocar_nome(sessao, "Joao")
    assert len(_auditoria(amb)) == total


# ---------------------------------------------------------------- exclusão (13.7)


@pytest.mark.asyncio
async def test_exclusao_recusada_com_pastas(ambiente_contas: AmbienteContas) -> None:
    amb = ambiente_contas
    _, sessao = await _cadastrar_e_entrar(amb)
    amb.executar(
        "INSERT INTO pasta (uuid, conta_dono_id, nome, nome_normalizado, caminho, "
        "caminho_normalizado, so_dono, pin_hash, limite_bytes, situacao, criado_em, "
        "atualizado_em) VALUES ('p', ?, 'P', 'p', '/p', '/p', '1000', 'x', 10, 'desativada', ?, ?)",
        sessao.conta.conta_id,
        AGORA,
        AGORA,
    )
    erro = await _erro(amb.contas.excluir(sessao, PIN))
    assert erro.codigo is CodigoErro.ACESSO_NEGADO
    assert erro.erro.mensagem == mensagem_possui_pastas()
    assert _conta(amb)["situacao"] == "ativa"


@pytest.mark.asyncio
async def test_exclusao_com_pin_errado_conta_tentativa(ambiente_contas: AmbienteContas) -> None:
    amb = ambiente_contas
    _, sessao = await _cadastrar_e_entrar(amb)
    erro = await _erro(amb.contas.excluir(sessao, "0000"))
    assert erro.erro.mensagem == mensagem_pin_incorreto(4)
    assert _conta(amb)["situacao"] == "ativa"


@pytest.mark.asyncio
async def test_exclusao_apaga_dados_de_cliente_e_preserva_identidade(
    ambiente_contas: AmbienteContas,
) -> None:
    amb = ambiente_contas
    resultado, sessao = await _cadastrar_e_entrar(amb)
    conta_id = sessao.conta.conta_id
    amb.executar(
        "INSERT INTO cliente_servidor_manual (conta_id, endereco, porta, criado_em, atualizado_em)"
        " VALUES (?, '192.168.0.9', 47820, ?, ?)",
        conta_id,
        AGORA,
        AGORA,
    )
    amb.executar(
        "INSERT INTO cliente_servidor_conhecido (instalacao_id, host_nome, local, "
        "primeiro_contato_em, ultimo_contato_em, criado_em, atualizado_em) "
        "VALUES ('abc', 'LAB-PC07', 0, ?, ?, ?, ?)",
        AGORA,
        AGORA,
        AGORA,
        AGORA,
    )
    amb.executar(
        "INSERT INTO cliente_acesso (conta_id, servidor_conhecido_id, pasta_uuid, pasta_nome, "
        "dono_rotulo, token, situacao, concedido_em, criado_em, atualizado_em) "
        "VALUES (?, 1, 'r', 'P', 'maria@LAB-PC07', 't', 'ativo', ?, ?, ?)",
        conta_id,
        AGORA,
        AGORA,
        AGORA,
    )
    amb.executar(
        "INSERT INTO cliente_alteracao_pendente (cliente_acesso_id, caminho_remoto, versao_base, "
        "arquivo_local, so_usuario, guardada_em, criado_em, atualizado_em) "
        "VALUES (1, 'a.txt', '1-1', '/tmp/a', '1000', ?, ?, ?)",
        AGORA,
        AGORA,
        AGORA,
    )
    await amb.contas.excluir(sessao, PIN)
    conta = _conta(amb)
    assert conta["situacao"] == "excluida"
    assert conta["pin_hash"] == "!excluida"
    assert conta["erros_pin"] == 0
    for tabela in ("cliente_servidor_manual", "cliente_acesso", "cliente_alteracao_pendente"):
        assert amb.consultar(f"SELECT COUNT(*) FROM {tabela}") == [(0,)]  # noqa: S608
    assert amb.consultar("SELECT COUNT(*) FROM identidade") == [(1,)]
    registro = _auditoria(amb)[-1]
    assert registro[:3] == ("conta_excluida", "usuario", conta["identidade_id"])
    with pytest.raises(ErroRegra):
        amb.sessoes.validar(resultado.token, amb.cliente())
    # A conta excluída não entra mais, e o nome pode ser reutilizado (RN-03).
    erro = await _erro(amb.contas.entrar("joao", PIN, amb.cliente()))
    assert erro.codigo is CodigoErro.PIN_INCORRETO
    await amb.contas.cadastrar("joao", "7777")
    await amb.contas.entrar("joao", "7777", amb.cliente())


@pytest.mark.asyncio
async def test_conta_que_deixou_de_estar_ativa_encerra_a_sessao(
    ambiente_contas: AmbienteContas,
) -> None:
    amb = ambiente_contas
    _, sessao = await _cadastrar_e_entrar(amb)
    amb.executar("UPDATE conta SET situacao = 'desativada'")
    erro = await _erro(amb.contas.trocar_nome(sessao, "outro"))
    assert erro.codigo is CodigoErro.SESSAO_INVALIDA
    assert len(amb.sessoes) == 0


# ---------------------------------------------------------------- segredos (FSD 24.5)


@pytest.mark.asyncio
async def test_pins_nunca_aparecem_no_banco_na_auditoria_nem_no_log(
    ambiente_contas: AmbienteContas,
) -> None:
    amb = ambiente_contas
    _, sessao = await _cadastrar_e_entrar(amb, pin="8642")
    for _ in range(2):
        await _erro(amb.contas.entrar("joao", "9753", amb.cliente()))
    await amb.contas.trocar_pin(sessao, "8642", "1357")
    await amb.contas.trocar_nome(sessao, "joao2")
    texto_auditoria = json.dumps(_auditoria(amb))
    texto_contas = json.dumps(amb.consultar("SELECT * FROM conta"))
    for pin in ("8642", "9753", "1357"):
        assert pin not in texto_auditoria
        assert pin not in texto_contas
        assert pin not in amb.texto_do_log()
