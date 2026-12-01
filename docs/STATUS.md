# Status do projeto DriveLan

**Última atualização:** 01/12/2026 — Fase 7 (contas e sessão)
**Fase atual:** Fase 7 concluída no Fedora (testes automatizados, integração com o serviço real e
capturas offscreen); falta o roteiro manual numa tela real (abaixo). A Fase 5 continua com o
**critério de saída da seção 15.5.1 pendente na VM Windows 11** (adiado pelo usuário em
28/11/2026), e a parte Windows da barra de título da Fase 6 também espera a VM.

## Estado atual

A base do repositório está pronta: Python 3.12.16 gerenciado pelo uv, dependências da seção 3.2
do FSD instaladas e fixadas no `uv.lock`, estrutura de pastas e módulos-esqueleto da seção 5.5,
ferramentas de qualidade configuradas e passando, licença GPLv3, fontes embutidas, logo oficial,
folha QSS com os tokens oficiais e documentação viva.

Na Fase 2 foi implementado o código compartilhado em `src/drivelan/comum/` (RN-68, caminhos
do protocolo, diretórios por plataforma, protocolo e i18n). Na Fase 3, a leitura e gravação do
`drivelan.toml` (`servico/configuracao.py`) e o log de erros com contingência e retenção
(`servico/log_erros.py`). Na Fase 4, o banco SQLite (`servico/dados/banco.py`), o executor de
migrations (`servico/dados/migracoes.py`) e a `0001_inicial.sql` completa. Na Fase 5, o
`drivelan-service` passou a subir de verdade (`--console`, `--dados`, `--migrar`), na ordem da
seção 6.1, com agendador e canal local seguro (socket Unix com `SO_PEERCRED`; named pipe próprio no
Windows, ainda não executado numa VM). Na Fase 6, o app (`drivelan`) passou a abrir de verdade:
janela sem moldura com barra de título própria, folha QSS com tokens, fontes embutidas, instância
única, ponte assíncrona Qt ↔ asyncio, tela "serviço indisponível" com nova tentativa a cada 5 s e
envio de erros ao log do serviço (com contingência local). Na Fase 7, as contas locais e a sessão:
cadastro, login (com nome inexistente indistinguível), bloqueio após 5 erros, desbloqueio ao
reabrir a janela, troca obrigatória do PIN temporário, troca de nome e de PIN, exclusão da conta,
sessão em memória vinculada ao usuário do SO e ao processo, e as telas com PIN segmentado.

Validação da Fase 1 (17/11/2026):

- `uv run ruff check .` → sem problemas
- `uv run ruff format --check .` → 54 arquivos formatados
- `uv run mypy` (estrito) → sem problemas em 47 arquivos
- `uv run pytest` → 39 testes passando
- Qt carrega em modo offscreen e registra as famílias Inter e JetBrains Mono embutidas

Versões principais fixadas: PySide6 6.8.3, aiohttp 3.14.5, zeroconf 0.154.0, cryptography 50.0.2,
argon2-cffi 25.1.0, psutil 7.2.2, watchdog 7.1.0, Send2Trash 2.2.0, tomli-w 1.2.0.

## Fases

| # | Fase | Situação |
|---|---|---|
| 1 | Preparação do repositório | ✅ Concluída |
| 2 | Módulos comuns | ✅ Concluída |
| 3 | Configuração e log de erros | ✅ Concluída |
| 4 | Banco e migrations | ✅ Concluída |
| 5 | Serviço mínimo (com critério de saída da seção 15.5.1) | 🟡 Concluída no Linux; critério 15.5.1 pendente na VM (adiado pelo usuário) |
| 6 | App mínimo | ✅ Concluída no Fedora (parte Windows da barra de título pendente na VM) |
| 7 | Contas e sessão | ✅ Concluída no Fedora (roteiro manual numa tela real a fazer pelo usuário) |
| 8 | Administrador | Pendente |
| 9 | Auditoria | Pendente |
| 10 | Rede local | Pendente |
| 11 | Identidade e TLS | Pendente |
| 12 | Descoberta | Pendente |
| 13 | Criação e gestão básica de pastas | Pendente |
| 14 | Entrada de clientes | Pendente |
| 15 | Navegação e operações | Pendente |
| 16 | Transferências | Pendente |
| 17 | Arrastar e soltar | Pendente |
| 18 | Lixeira | Pendente |
| 19 | Gestão de usuários | Pendente |
| 20 | Encerramento | Pendente |
| 21 | Edição | Pendente |
| 22 | Servidor offline | Pendente |
| 23 | Notificações e bandeja | Pendente |
| 24 | Sair da pasta | Pendente |
| 25 | Revisão de segurança | Pendente |
| 26 | Revisão de qualidade | Pendente |
| 27 | Empacotamento e instalador | Pendente |
| 28 | Piloto em laboratório | Pendente |

O checklist detalhado de cada fase está em `docs/PLANO.md`; marque os itens lá e resuma aqui.

## Checklist da Fase 1 — Preparação do repositório ✅

- [x] `pyproject.toml` (metadados, dependências, pontos de entrada, ruff, mypy, pytest)
- [x] `uv.lock` e `.python-version` (3.12)
- [x] Estrutura e módulos-esqueleto da seção 5.5
- [x] ruff, mypy e pytest passando
- [x] `LICENSE` (GPLv3 oficial)
- [x] Fontes Inter (Regular, Medium, SemiBold, Bold) e JetBrains Mono (Regular, Medium, Bold) com OFL
- [x] Logo oficial em `recursos/icones/drivelan-logo.jpg`
- [x] `recursos/estilo/drivelan.qss` com o bloco TOKENS da paleta do FSD 12.1
- [x] `recursos/traducoes/drivelan_pt_BR.ts`
- [x] `.gitignore` e repositório Git inicializado (branch `main`, sem commits)
- [x] `README.md`, `CLAUDE.md`, `docs/PLANO.md`, `docs/STATUS.md`, `docs/ERROS.md`

## Checklist da Fase 2 — Módulos comuns ✅ (24/11/2026)

- [x] `comum/nomes.py`: RN-68 completa (caracteres proibidos e de controle, nomes reservados com
  ou sem extensão, ponto ou espaço no final, vazio, `.`/`..`, `.drivelan` na raiz, 255 caracteres
  após NFC), comparação NFC + `casefold`, motivos traduzíveis para "Nome inválido: <motivo>."
- [x] Nome adaptado na cópia conforme o SO de destino (FSD 21.9), nomes de duplicidade
  `nome (N).ext` e de conflito `nome (conflito usuario N).ext` (FSD 21.8), com limite de 255
- [x] `comum/caminhos.py`: `CaminhoProtocolo`, formato do FSD 21.4 item 1, `validar_caminho_novo`
  (NFC, RN-68, 1.024 caracteres) e conversão de/para caminhos do SO
- [x] `comum/diretorios.py`: locais da seção 5.6 (Windows e Linux), modo de desenvolvimento
  `--dados <pasta>` (tudo dentro da pasta; socket `<pasta>/local.sock` ou, se o caminho passar de
  100 bytes, `$XDG_RUNTIME_DIR/drivelan-dev-<hash>.sock`; pipe `drivelan-servico-dev-<hash>` no
  Windows), pasta do usuário e `criar_diretorio_privado` (0700)
- [x] `comum/protocolo.py`: constantes (versão, prefixos, porta, cabeçalhos, limites), `CodigoErro`
  com status HTTP da tabela 23.6, mensagens fixas do FSD, mensagem de erro interno com código,
  `ErroProtocolo`, `TipoEvento`/`MensagemEvento` (23.5) e datas ISO UTC com milissegundos
- [x] `comum/i18n.py`: `QT_TRANSLATE_NOOP`, `traduzir`, `formatar`, `instalar_tradutor` (sem Qt)
- [x] Testes em `tests/comum/` (289 casos novos; Unicode, maiúsculas, reservados, `..`, `\`,
  letras de unidade, caminhos de Windows calculados no Linux)

Arquivos principais: `src/drivelan/comum/{nomes,caminhos,diretorios,protocolo,i18n}.py`,
`tests/comum/test_*.py`, `pyproject.toml` (ruff passa a ignorar `N818`, porque as exceções usam
nomes em português, como `NomeInvalido`).

Validação da Fase 2 (24/11/2026):

- `uv run ruff check .` → sem problemas
- `uv run ruff format --check .` → 63 arquivos formatados
- `uv run mypy` (estrito) → sem problemas em 47 arquivos
- `uv run pytest` → 328 testes passando
- `pyside6-lupdate` (no scratchpad, sem alterar o `.ts`) → extrai os 17 textos marcados nos
  contextos `Nomes` e `Protocolo`

Decisões desta fase:

- Os textos dos motivos de nome inválido não estão no FSD; foram propostos no plano e aprovados
  pelo usuário.
- O formato do caminho (`validar_caminho_protocolo`) não aplica NFC, para manter localizáveis os
  itens já existentes com nomes fora da regra; a NFC entra em `validar_caminho_novo` (criar ou
  renomear).
- Ficaram para as próximas fases: os itens 2 a 6 da seção 21.4 no servidor (Fase 15), o código de
  log de 8 caracteres (Fase 3), o cliente do canal local (Fase 5) e o nome de pasta compartilhada
  de 1 a 64 caracteres (Fase 13).

## Checklist da Fase 3 — Configuração e log de erros ✅ (24/11/2026)

- [x] `servico/configuracao.py`: `Configuracao` com os padrões da seção 20.2, `carregar_configuracao`
  (ausente → criado com o modelo comentado do FSD, em modo 0600 e pasta 0700; ilegível → padrões,
  `AVISO` e nunca sobrescrito; valor inválido → padrão da chave e `AVISO`, sem repetir o valor),
  validação de `log.ativo` (booleano), `rede.porta` (inteiro 1024–65535, recusando `true`) e
  `rede.interface` (texto sem caracteres de controle)
- [x] `gravar_valores` e `gravar_atomico`: temporário na mesma pasta (0600), `fsync`, `os.replace`,
  `fsync` da pasta; preserva as demais chaves e seções; recusa arquivo ilegível
  (`ConfiguracaoIlegivel`); em falha o original fica intacto e o temporário é removido
- [x] `MonitorConfiguracao`: carga inicial e verificação do `mtime` no máximo a cada 60 s, aplicando
  `log.ativo` ao log e registrando os avisos (o agendador que chama `verificar` é da Fase 5)
- [x] `servico/log_erros.py`: `LogErros` com linhas no formato da seção 19.1.2 (hora local com fuso
  e milissegundos), níveis `ERRO`/`CRITICO`/`AVISO`, pilha indentada, escape de quebras de linha e
  `|`, arquivo `<logs>/AAAA-MM/AAAA-MM-DD.log` escolhido pela data do evento (rotação diária),
  modos 0600/0700 e trava para uso por várias threads
- [x] Liga/desliga (`definir_ativo`); desligado não grava nem guarda nada
- [x] Contingência: buffer de 500 eventos, saída de erro padrão, nova tentativa após 60 s ou por
  `tentar_novamente()`, despejo em ordem no arquivo de cada dia, sem duplicar em falha parcial;
  `estado_contingencia()` para o aviso da aba Logs de erros (Fase 8)
- [x] `erro_inesperado` gera e devolve o código de 8 hexadecimais maiúsculos (para
  `mensagem_erro_interno`), gravado no contexto `codigo=`
- [x] Segredos: valores de chaves de contexto com `pin`, `token`, `chave`, `senha`, `sessao`,
  `segredo` ou `conteudo` no nome viram `[omitido]`; a pilha não inclui variáveis locais
- [x] `aplicar_retencao(pasta, hoje)`: apaga só arquivos no padrão do log com data anterior a 3 meses
  (fim de mês ajustado) e remove pastas de mês vazias
- [x] Sem `.env`; nenhuma dependência nova

Arquivos principais: `src/drivelan/servico/configuracao.py`, `src/drivelan/servico/log_erros.py`,
`tests/servico/test_configuracao.py`, `tests/servico/test_log_erros.py`, `docs/PLANO.md`.

Validação da Fase 3 (24/11/2026):

- `uv run ruff check .` → sem problemas
- `uv run ruff format --check .` → 65 arquivos formatados
- `uv run mypy` (estrito) → sem problemas em 47 arquivos
- `uv run pytest` → 420 testes passando (92 novos em `tests/servico/`)
- Teste manual em `.dev/fase3` (apagado depois): arquivo criado com os padrões, erro inesperado com
  código e `pin=[omitido]`, `AVISO` para porta inválida e para arquivo ilegível, que foi preservado

Decisões desta fase:

- O arquivo criado do zero usa o modelo comentado da seção 20.2; gravações posteriores pelo
  `tomli-w` preservam as chaves, mas não os comentários (limitação da biblioteca).
- A verificação de que a placa de `rede.interface` existe fica para a Fase 10 (rede local); nesta
  fase o valor só é validado como texto.
- Textos dos avisos de configuração e da mensagem de contingência na saída de erro não estão no
  FSD; são mensagens técnicas do log (não aparecem ao usuário).
- Ficaram para as próximas fases: chamada periódica do monitor, da contingência e da retenção pelo
  agendador e a ordem de inicialização (Fase 5); a contingência do app em `log-contingencia/` e a
  rota `POST /local/v1/app/erros` (Fases 5 e 6, com o canal local); a aba Logs de erros (Fase 8).

## Checklist da Fase 4 — Banco e migrations ✅ (27/11/2026)

- [x] `dados/banco.py`: `abrir_conexao` com os PRAGMAs da seção 11.1 (`foreign_keys`, `WAL`,
  `synchronous = NORMAL`, `busy_timeout = 5000`) em toda conexão, controle explícito de transação
  e conexão somente leitura (`mode=ro`); pasta de dados 0700 e arquivo do banco 0600
- [x] `transacao`: `BEGIN IMMEDIATE` → `COMMIT`, `ROLLBACK` em qualquer exceção
- [x] `BancoDados`: **uma única conexão de escrita numa thread dedicada** e uma segunda conexão
  somente leitura em outra thread; `abrir` executa as migrations antes de liberar o banco; API
  assíncrona (`escrever`, `gravar_em_transacao`, `ler`) e síncrona (`*_sincrono`); `fechar`
  idempotente
- [x] `dados/migracoes.py`: leitura com `importlib.resources`, nomes `NNNN_descricao.sql` em
  ordem numérica, checksum SHA-256, conferência das já aplicadas (`MigracaoAlterada`,
  `MigracaoDesconhecida`: `ERRO` no log e nada é executado), cópia `drivelan.db.antes-NNNN` pela API
  de backup do SQLite (0600, só as 3 mais recentes), uma transação por migration com o registro
  em `schema_migracoes` na mesma transação (`FalhaMigracao` desfaz só a que falhou)
- [x] `0001_inicial.sql`: as 19 tabelas da seção 11.2 com campos, `CHECK`, chaves e ações
  (`CASCADE`/`RESTRICT`), 31 índices (8 parciais, inclusive `(ocorrido_em DESC, id DESC)`), FTS5
  `auditoria_busca` com `trigram` (conteúdo externo) e gatilhos de inclusão e exclusão; linha
  única de `admin_controle`
- [x] Alternativa sem `trigram`: o bloco FTS fica entre marcadores e é pulado quando
  `suporta_trigram` é falso; `busca_fts_disponivel` indica se a consulta usa FTS ou `LIKE`
- [x] Testes: execução duplicada, migration alterada e desconhecida, cópia de segurança e
  retenção de 3 cópias, falha no meio, divisão de comandos, banco sem `trigram`, conjunto exato
  de tabelas e índices, `CHECK`s, índices únicos parciais, FKs e busca FTS (inclusive cascata)

Arquivos principais: `src/drivelan/servico/dados/banco.py`, `src/drivelan/servico/dados/migracoes.py`,
`src/drivelan/servico/dados/migracoes/0001_inicial.sql` (o `.gitkeep` da pasta foi removido),
`tests/servico/test_banco.py`, `tests/servico/test_migracoes.py`,
`tests/servico/test_esquema_0001.py`, `docs/PLANO.md`.

Validação da Fase 4 (27/11/2026):

- `uv run ruff check .` → sem problemas
- `uv run ruff format --check .` → 68 arquivos formatados
- `uv run mypy` (estrito) → sem problemas em 47 arquivos
- `uv run pytest` → 492 testes passando (72 novos)
- Teste manual em `.dev/fase4` (apagado depois): banco criado do zero com 24 tabelas (19 + FTS e
  suas tabelas internas) e 31 índices; segunda abertura não reaplicou nada; arquivo com modo 0600
- `uv build --wheel` (no scratchpad): o `0001_inicial.sql` vai no pacote
- SQLite do ambiente: 3.53.1, com FTS5 e `trigram`

Decisões desta fase (aprovadas no plano):

- `schema_migracoes` é criada pela própria `0001`; sem ela o banco é novo e tudo está pendente.
- Banco novo não recebe cópia de segurança (não há dados); banco já migrado sempre recebe antes
  da primeira pendente, uma cópia por execução.
- `CHECK`s derivados do texto do FSD, sem campos novos: indicadores 0/1, contadores `>= 0`,
  `erros_no_ciclo` de 0 a 4, `motivo_remocao` na lista do FSD, `detalhes` em JSON válido, ator
  `usuario` exige identidade, portas de 1 a 65535.
- A linha de `instalacao` não é criada pela migration (depende do certificado e da chave, Fases 8
  e 11). A consulta de auditoria com FTS ou `LIKE` é da Fase 9; o comando `--migrar` e a nova
  tentativa a cada 30 s, da Fase 5.

## Checklist da Fase 5 — Serviço mínimo 🟡 (27/11/2026)

- [x] `servico/__main__.py`: `--console` (primeiro plano, log também no terminal), `--dados <pasta>`
  e `--migrar` (aplica as migrations e sai; sem `--dados` exige root/administrador, FSD 24.8)
- [x] `servico/inicializacao.py`: as 10 etapas da seção 6.1 em ordem (1 log, 2 configuração,
  3 banco, 8 canal local e 10 agendador implementadas; 4, 5, 6, 7 e 9 aparecem como marcadores das
  Fases 11, 20, 13, 11 e 12); etapas impeditivas (3 e 8) tentam de novo a cada 30 s sem encerrar;
  a parada interrompe a espera; fechamento na ordem agendador → canal → banco
- [x] Laço `asyncio`, pool de 4 threads de disco (executor padrão do laço), `SIGTERM`/`SIGINT` no
  Linux e Ctrl+C no Windows
- [x] `tarefas/agendador.py`: tarefas "a cada N s" e "diariamente às HH:MM" (com execução na
  inicialização); funções síncronas no pool de disco; falha registrada no log sem derrubar nada
- [x] `tarefas/basicas.py`: verificação do `drivelan.toml` (60 s), nova tentativa da contingência do
  log (60 s) e retenção dos logs (03:00 e na inicialização)
- [x] Canal local no Linux (`plataforma/linux.py`): `SO_PEERCRED` (UID e PID) e horário de criação
  do processo; socket antigo removido só se for socket e ninguém responder; outra instância →
  `CanalEmUso`; socket 0666 em produção (`/run/drivelan` 0755) e 0600 em desenvolvimento
- [x] Canal local no Windows (`plataforma/windows_pipe.py` e `windows.py`): `CreateNamedPipe` com
  `PIPE_ACCESS_DUPLEX | FILE_FLAG_OVERLAPPED` (e `FILE_FLAG_FIRST_PIPE_INSTANCE` na primeira),
  `PIPE_REJECT_REMOTE_CLIENTS`, SDDL da seção 15.5.1, instâncias ilimitadas com uma sempre
  aguardando, PID por `GetNamedPipeClientProcessId` e SID pelo token **antes** de qualquer pedido,
  transporte do proactor atendido pelo `aiohttp.web.Server` — **escrito e compilado, mas ainda não
  executado** (não há Windows neste ambiente)
- [x] `api/local/`: middlewares de identidade (uma vez por conexão; sem identidade → 403
  `acesso_negado` e log) e de erros 23.6 (404 `nao_encontrado`; 405, corpo malformado ou > 64 KB →
  400 `requisicao_invalida`; exceção → 500 `erro_interno` com `codigo_log`, sem detalhes técnicos);
  `GET /local/v1/estado`; `GET /local/v1/eventos` (WebSocket mínimo, ping de 30 s, só identidade do
  SO); JSON em UTF-8
- [x] Diagnóstico só em `--console`: uma linha por conexão (`usuario_so` e `pid`) na saída do
  terminal, nunca no arquivo de log (decisão do usuário)
- [x] `comum/canal_local.py`: `UnixConnector`/`NamedPipeConnector`, `ClienteCanalLocal`
  (`obter_estado`, `abrir_eventos`, `pedir_json`), `ErroCanalLocal` (formato 23.6) e
  `ServicoIndisponivel`
- [x] `LogErros` ganhou o parâmetro `espelho` (log também no terminal em `--console`)
- [x] Duas instâncias com `--dados` e `rede.porta` diferentes rodando juntas (teste de integração)
- [ ] **Critério de saída da seção 15.5.1 numa VM Windows 11 com o serviço como LocalSystem**
  (roteiro abaixo) — pendência do usuário. **Adiado por decisão do usuário em 28/11/2026**: sem
  VM Windows no computador de desenvolvimento, a Fase 6 seguiu antes; o usuário fará o roteiro
  assim que possível e enviará os resultados para registro. O critério continua obrigatório (se
  falhar, o pipe é corrigido antes de seguir, sem trocar por TCP local)

Arquivos principais: `src/drivelan/servico/{__main__,inicializacao,log_erros}.py`,
`src/drivelan/servico/api/local/{aplicacao,estado,eventos,servidor}.py`,
`src/drivelan/servico/tarefas/{agendador,basicas}.py`,
`src/drivelan/servico/plataforma/{__init__,linux,windows,windows_pipe}.py`,
`src/drivelan/comum/{canal_local,protocolo}.py`, `pyproject.toml`, `uv.lock`, testes em
`tests/servico/`, `tests/comum/`, `tests/integracao/` e `tests/test_estrutura.py`, `docs/PLANO.md`,
`docs/ERROS.md`.

Validação da Fase 5 no Fedora (27/11/2026):

- `uv run ruff check .` → sem problemas
- `uv run ruff format --check .` → 83 arquivos formatados
- `uv run mypy` (estrito) → sem problemas em 53 arquivos (os módulos do Windows não são analisados
  no Linux)
- `uv run pytest` → 562 testes passando (70 novos) e 5 pulados (os do Windows); repetido 3 vezes
  sem falhas
- Teste manual em `.dev/` (apagado depois): `--console` sobe e mostra o socket; `curl
  --unix-socket` em `/local/v1/estado` devolve `pronto: true`, aparece a linha de diagnóstico com o
  UID e o PID, rota inexistente → 404 e `POST` no estado → 400, ambos no formato 23.6; duas
  instâncias em pastas diferentes sobem juntas; uma terceira na mesma pasta registra a falha
  impeditiva da etapa 8 e espera 30 s; `SIGTERM` encerra e remove o socket; `--migrar --dados`
  sai com 0 e `--migrar` sem root sai com 2

Decisões desta fase (aprovadas no plano):

- Sem `--console`, o processo roda em primeiro plano (como o systemd espera). O registro como
  serviço do Windows e a unidade systemd ficam para a Fase 27. Na VM, o LocalSystem é obtido por
  uma tarefa agendada como SYSTEM.
- `--migrar` com `--dados` (desenvolvimento) não exige administrador.
- `usuario_so` usa o formato de `so_dono`/`so_usuario`: o UID em texto (Linux) ou o SID (Windows).
- Mensagem dos códigos sem texto próprio no FSD (`nao_encontrado`, `requisicao_invalida`): a
  genérica da seção 19.1.4 (`mensagem_generica()` em `comum/protocolo.py`).
- `aiohttp` passou a exigir `>=3.14` (uso de `web.RequestKey`; versão fixada continua 3.14.5).
  Nenhuma dependência nova.
- Ficaram para as próximas fases: `POST /local/v1/app/erros` e a contingência do app (Fase 6);
  sessões de conta e o fim da sessão pelo WebSocket fechado > 60 s (Fase 7).

### Roteiro do critério 15.5.1 na VM Windows 11 (a fazer pelo usuário)

Pré-requisitos: VM Windows 11 em rede ponte; Git e uv instalados; uma conta de **usuário comum**
(sem administrador) e uma de administrador; o serviço "Servidor" (LanmanServer) ativo, para o teste
pelo caminho de rede.

1. Como usuário comum, clonar o repositório (ex.: `C:\DriveLan`), rodar `uv sync` e depois
   `uv run pytest tests/integracao/test_canal_local_windows.py -v`. Esperado: 5 testes passando
   (HTTP e WebSocket pelo pipe, SID e PID identificados, caminho de rede recusado, segunda
   instância do pipe recusada).
2. Num terminal de **administrador**, subir o serviço como LocalSystem com uma tarefa agendada:

   ```bat
   mkdir C:\DriveLanDev
   schtasks /create /tn DriveLanFase5 /sc once /st 00:00 /ru SYSTEM /f /tr "cmd /c C:\DriveLan\.venv\Scripts\drivelan-service.exe --console --dados C:\DriveLanDev > C:\DriveLanDev-console.txt 2>&1"
   schtasks /run /tn DriveLanFase5
   ```

   Conferir em `C:\DriveLanDev-console.txt` as linhas `canal local em \\.\pipe\drivelan-servico-dev-...`
   e `pronto.`.
3. Como **usuário comum**, em `C:\DriveLan`:

   ```bat
   set DRIVELAN_TESTE_PIPE_DADOS=C:\DriveLanDev
   uv run pytest tests/integracao/test_canal_local_windows.py -v -s
   ```

   Esperado: HTTP e WebSocket passam; o teste mostra "SID deste processo: S-1-5-21-... | PID: N".
   Em `C:\DriveLanDev-console.txt` deve aparecer `conexão local aceita | usuario_so=<mesmo SID>
   pid=<PID>` (o PID é o do processo `python` do pytest, mostrado na linha do teste); o teste do
   caminho de rede precisa passar (acesso recusado).
4. Outro computador: de uma segunda máquina da rede, tentar abrir
   `\\<nome-da-VM>\pipe\drivelan-servico-dev-<hash>` (ex.: no PowerShell de outro Windows,
   `[System.IO.File]::Open("\\<VM>\pipe\<nome>", "Open")`, ou no Fedora `smbclient //<VM>/IPC$ -U
   <usuario>` seguido de `open <nome>`). Esperado: recusado.
5. Parar e remover: `schtasks /end /tn DriveLanFase5` e `schtasks /delete /tn DriveLanFase5 /f`;
   apagar `C:\DriveLanDev` e `C:\DriveLanDev-console.txt`.

Se algum passo falhar, guarde a saída e o arquivo do console e abra um chat para corrigir antes da
Fase 6. Pelo FSD, o pipe não pode ser trocado por TCP local sem revisar o FSD. Se o problema for o
transporte do proactor, a alternativa prevista é a ponte com uma thread por conexão.

## Checklist da Fase 6 — App mínimo ✅ (28/11/2026)

- [x] `app/__main__.py`: `drivelan [--servico-local <caminho>]` (sem a opção, usa o canal local de
  produção da seção 5.6); partida: Qt → tradutor (`QCoreApplication.translate` em `comum/i18n`) →
  instância única → fontes → QSS → ícone → ponte → log do app → janela e controller
- [x] `app/instancia_unica.py`: `QLocalServer` `drivelan-app-<UID ou SID>` com `UserAccessOption`;
  no Linux dentro de `$XDG_RUNTIME_DIR` (pasta 0700, ninguém ocupa o nome antes em `/tmp`); a
  segunda instância envia `mostrar` e sai com 0; servidor órfão de uma queda é removido;
  com `--servico-local`, sufixo `-dev-<hash>` para dois apps de desenvolvimento (decisão do plano)
- [x] `app/recursos.py`: fontes de `recursos/fontes/` com `QFontDatabase.addApplicationFont`
  (Inter 14 px como padrão) e ícone da janela a partir da logo oficial
- [x] `app/estilo.py`: carregador da QSS (lê `TOKENS … FIM-TOKENS`, troca `@token`, erro em token
  desconhecido); único lugar que chama `setStyleSheet`
- [x] `recursos/estilo/drivelan.qss`: regras de base, dica, barra de título (fechar com hover
  `@status-erro`), botões primário (gradiente 135°), secundário e fantasma, barra lateral, cartão,
  texto mono, estados de lista e alerta de erro — só com tokens
- [x] `componentes/barra_titulo.py` + `componentes/botao_glifo.py`: barra de 38 px, botões 46 × 38
  com glifos desenhados e cores vindas da QSS (`qproperty-corGlifo`), arrasto por
  `startSystemMove`, clique duplo maximiza/restaura
- [x] `componentes/moldura_janela.py`: bordas de 6 px com cursor e `startSystemResize`
- [x] `app/janela_windows.py`: `WM_NCHITTEST` (`HTCAPTION`, `HTMAXBUTTON` para Snap Layouts, bordas),
  `WM_NCCALCSIZE` e cantos arredondados por `DwmSetWindowAttribute` — **escrito e verificado com
  `py_compile` e `mypy --platform win32`, mas não executado** (sem Windows)
- [x] `componentes/barra_lateral.py`: 240 px, recolhível para 64 px pelo botão de menu e sozinha
  abaixo de 960 px de largura; itens da seção 12.2, todos desativados nesta fase
- [x] `componentes/estados_lista.py`: carregando, vazio (com ação opcional), erro ("Tentar
  novamente") e serviço indisponível (texto exato da 12.2)
- [x] `telas/janela_principal.py`: 1200 × 800, mínimo 800 × 600, área central com as telas
  carregando / serviço indisponível / conectado e painel direito de 320 px (oculto)
- [x] `telas/painel_conectado.py`: painel provisório "Conectado ao serviço do DriveLan" com versão e
  computador (decisão do usuário; a Fase 7 troca pelo login)
- [x] `ponte_assincrona.py`: `PonteAssincrona` (laço em thread própria, `ClienteCanalLocal` criado
  no laço, resultados e eventos entregues por sinais na thread da interface, cancelamento,
  `erro_inesperado`, `encerrar` idempotente)
- [x] `controladores/controlador_conexao.py`: `GET /local/v1/estado` → WebSocket de eventos (só
  identidade do SO) → conectado; falha, `pronto: false` ou WebSocket fechado → indisponível e nova
  tentativa a cada 5 s; mensagens de evento viram `evento_recebido`
- [x] `log_app.py`: `sys.excepthook`, `threading.excepthook` e falhas inesperadas da ponte →
  `POST /local/v1/app/erros`; serviço fora do ar → `log-contingencia/AAAA-MM-DD.log` (JSON Lines,
  pasta 0700, arquivo 0600, sempre fora da thread da interface), enviado e apagado quando o canal
  volta (arquivo renomeado para `.enviando` durante o envio)
- [x] Serviço: `POST /local/v1/app/erros` (sessão SO; 1 a 100 registros; nível `ERRO`/`CRITICO`;
  limites de tamanho; código de 8 hexadecimais; hora original preservada, futura vira agora;
  qualquer item inválido → 400) gravando com origem `app`, `usuario_so`, `pid`, `modulo`, `codigo`
- [x] `LogErros.registrar` ganhou `momento` e `pilha_texto`; `gerar_codigo_log` mudou para
  `comum/protocolo.py` (o app também gera o código), com `codigo_log_valido`
- [x] `recursos/traducoes/drivelan_pt_BR.ts` atualizado com `pyside6-lupdate` (37 textos)

Arquivos principais: `src/drivelan/app/{__main__,recursos,estilo,ponte_assincrona,instancia_unica,
log_app,janela_windows}.py`, `src/drivelan/app/componentes/{botao_glifo,barra_titulo,moldura_janela,
barra_lateral,estados_lista}.py`, `src/drivelan/app/telas/{janela_principal,painel_conectado}.py`,
`src/drivelan/app/controladores/controlador_conexao.py`, `src/drivelan/servico/api/local/app_erros.py`,
`src/drivelan/servico/api/local/aplicacao.py`, `src/drivelan/servico/log_erros.py`,
`src/drivelan/comum/protocolo.py`, `recursos/estilo/drivelan.qss`,
`recursos/traducoes/drivelan_pt_BR.ts`, `pyproject.toml` (ruff: nomes de métodos do Qt e `E402` em
`janela_windows.py`), testes em `tests/app/` (novos), `tests/servico/`, `tests/comum/`,
`tests/integracao/test_app_servico.py` e `tests/test_estrutura.py`, `docs/PLANO.md`,
`docs/ERROS.md`, `docs/INSUMOS.md`. Removido `tests/app/.gitkeep` (a pasta agora tem testes).

Validação da Fase 6 no Fedora (28/11/2026):

- `uv run ruff check .` → sem problemas
- `uv run ruff format --check .` → 106 arquivos formatados
- `uv run mypy` (estrito) → sem problemas em 67 arquivos
- `uv run pytest` → 662 testes passando e 5 pulados (os do Windows); repetido 3 vezes sem falhas
- Capturas offscreen conferidas: janela conectada (1200 px e 900 px com a barra recolhida),
  carregando e serviço indisponível
- Teste de fumaça com os executáveis reais: `drivelan-service --console --dados .dev/f6` +
  `drivelan --servico-local <socket>` (offscreen); a segunda instância saiu com 0 e a primeira
  recebeu o pedido "mostrar"; o serviço registrou a conexão do app e removeu o socket ao parar
- **Não verificado aqui** (sem tela interativa nem Windows): arrasto, redimensionamento e
  maximizar de verdade no Wayland e no X11 — passos no roteiro manual abaixo — e toda a parte
  Windows (`janela_windows.py`)

Decisões desta fase (aprovadas no plano):

- Com o serviço conectado, a janela mostra a estrutura (barra lateral com itens desativados) e o
  painel provisório; carregando e serviço indisponível ocupam a área toda, sem barra lateral.
- Textos novos fora do FSD: "DriveLan" (título), "Conectado ao serviço do DriveLan", "Versão
  {versao} · {host}", "Minimizar", "Maximizar", "Restaurar", "Fechar", "Recolher menu", "Expandir
  menu" e a ajuda de `--servico-local`.
- Sem ícones SVG definidos ainda: recolhida, a barra lateral mostra a inicial de cada item (o nome
  fica na dica). Os ícones entram quando as telas de cada item forem construídas.
- `recursos/` é localizado a partir da raiz do repositório; o empacotamento (Fase 27) ajusta o
  local no pacote instalado.
- Sem bandeja nesta fase (Fase 23): fechar a janela encerra o app.
- Erro recusado pelo serviço (400) não volta para a contingência (seria recusado de novo); vai
  para a saída de erro padrão.
- Nenhuma dependência nova.

### Roteiro manual da Fase 6 no Fedora (a fazer pelo usuário)

0. Descobrir o endereço do canal local de desenvolvimento (fica em `$XDG_RUNTIME_DIR` quando o
   caminho da pasta passa de 100 bytes, como neste repositório):

   ```bash
   SOCK=$(uv run python -c "from pathlib import Path; from drivelan.comum.diretorios import diretorios_servico; print(diretorios_servico(Path('.dev/f6')).canal_local)")
   echo "$SOCK"
   ```

1. Terminal 1: `uv run drivelan --servico-local "$SOCK"` (o serviço ainda não está no ar).
   Esperado: janela escura sem moldura, com "O serviço do DriveLan não está respondendo…"; a
   janela continua respondendo (arraste, redimensione).
2. Terminal 2: `uv run drivelan-service --console --dados .dev/f6`. Esperado: em até 5 s, a janela
   mostra a barra lateral e o cartão "Conectado ao serviço do DriveLan · Versão … · <computador>".
3. Ctrl+C no terminal 2 → a janela volta a "serviço indisponível"; suba o serviço de novo →
   reconecta sozinha.
4. Terminal 3: repita os passos 0 e 1 → o comando termina na hora e a janela já aberta vem
   para a frente.
5. Na janela: arraste pela barra de título, clique duplo nela (maximiza/restaura), use os três
   botões (fechar fica vermelho com o mouse em cima), redimensione pelas bordas e cantos,
   estreite a janela abaixo de ~960 px (a barra lateral recolhe) e use o botão ☰.
6. Repita os passos 1, 2 e 5 com `QT_QPA_PLATFORM=xcb` (X11) além do padrão (Wayland).
7. Ao terminar: feche a janela, pare o serviço e apague `.dev/f6`.

## Checklist da Fase 7 — Contas e sessão ✅ (01/12/2026)

- [x] `comum/contas.py`: formato do nome (NFC; 3 a 32; letras Unicode, dígitos, `.`, `-`, `_`) e
  do PIN (4 dígitos ASCII), textos do FSD (12.3, 12.4, 14.2, 14.4, 15.7 e "PIN incorreto.
  Tentativas restantes: N." da 12.7, reaproveitado no desbloqueio, na troca de PIN e na exclusão),
  `MotivoSessaoEncerrada` e o evento local `sessao_encerrada`
- [x] `servico/regras/credenciais.py`: `HasherPin` Argon2id (64 MiB, 3 iterações, paralelismo 1,
  sal de 16 bytes) no pool de threads; hash fictício calculado na inicialização
- [x] `servico/regras/sessoes.py`: token de 32 bytes (base64url), só o SHA-256 em memória; sessão
  vinculada à conta, ao UID/SID e ao processo (PID + horário de criação); token de outro usuário
  ou processo → `401 sessao_invalida` e linha no log (sem o token); uma sessão por conta e por
  processo; fim pelo processo terminado ou pelo WebSocket de eventos do processo fechado > 60 s
  (tarefa a cada 10 s); `sessao_encerrada` enviada ao processo (`outra_sessao`, `conta_bloqueada`,
  `expirada`)
- [x] `servico/regras/contas.py`: cadastro (identidade + conta numa transação), login (contador
  fictício em memória por 15 min para nomes inexistentes, mesmas respostas e mesmo custo de
  Argon2), bloqueio no 5º erro numa transação (conta, pastas `desativada_por_bloqueio`,
  encerramentos cancelados, `cliente_acesso` → `suspenso`, auditoria `conta_bloqueada`,
  `pasta_desativada` e `encerramento_cancelado`) e fim das sessões; desbloqueio; troca de PIN
  (obrigatória sem o atual e diferente do temporário; normal com o atual); troca de nome (conta,
  identidade, histórico, `conta_nome_alterado`); exclusão (sem pastas, com PIN; apaga acessos de
  cliente, pendências, edições ativas e servidores manuais; `pin_hash` inutilizado; identidade
  preservada; `conta_excluida`)
- [x] `servico/regras/auditoria.py` + `dados/repositorios/auditoria.py`: códigos da 17.2 e
  gravação simples, recusando `detalhes` com chaves de segredo; `dados/repositorios/contas.py`
- [x] `servico/api/local/sessao.py` e `conta.py`: `POST /contas`, `POST /sessao`,
  `POST /sessao/desbloquear`, `DELETE /sessao`, `PUT /conta/pin`, `PUT /conta/nome`,
  `DELETE /conta`; `exigir_sessao` (cabeçalho `X-DriveLan-Sessao`); com PIN temporário pendente,
  só a troca de PIN e a saída (`403 acesso_negado` nas demais); `ErroRegra` no formato 23.6
- [x] `RegistroEventos` guarda a identidade completa do processo, avisa o gerenciador de sessões na
  abertura e no fechamento e envia eventos ao processo
- [x] App: `componentes/pin_segmentado.py` (48 × 56, oculto, só dígitos, colar, Backspace, erro e
  tremor), `componentes/formulario.py`, `componentes/dialogo_modal.py` (fundo `@fundo-modal`, sem
  `backdrop-filter`); telas de login, cadastro, troca obrigatória, desbloqueio, Configurações de
  usuário (12.12), diálogo "Excluir conta" e Início provisório (conta e computador)
- [x] `controladores/controlador_sessao.py`: validação de formato antes do envio, mensagens do
  serviço nas telas, botão desativado durante o envio, tremor do PIN em erro; `401` ou queda do
  serviço → login com "Sua sessão terminou. Entre novamente."; `sessao_encerrada` → login com o
  texto do motivo; fechar com sessão oculta a janela e reabrir exige o PIN
- [x] `controlador_conexao.py` passa a emitir `conectado(estado)` e `desconectado`; a barra
  lateral ativa Início e Configurações de usuário e destaca o item atual
- [x] QSS: campos, PIN segmentado, cartões de autenticação e de modal, links, botão de perigo,
  mensagens, barras de rolagem e item atual da barra lateral — só tokens
- [x] `recursos/traducoes/drivelan_pt_BR.ts` atualizado com `pyside6-lupdate -no-obsolete`
  (85 textos; saíram os 2 do painel provisório)
- [x] Removido `app/telas/painel_conectado.py` (painel provisório da Fase 6, substituído pelo login)

Arquivos principais: `src/drivelan/comum/{contas,canal_local}.py`,
`src/drivelan/servico/regras/{contas,sessoes,credenciais,auditoria,erros}.py`,
`src/drivelan/servico/dados/repositorios/{contas,auditoria}.py`,
`src/drivelan/servico/api/local/{aplicacao,sessao,conta,eventos}.py`,
`src/drivelan/servico/{inicializacao.py,plataforma/__init__.py}`,
`src/drivelan/app/{__main__.py,modelos/sessao_local.py}`,
`src/drivelan/app/controladores/{controlador_sessao,controlador_conexao}.py`,
`src/drivelan/app/componentes/{pin_segmentado,formulario,dialogo_modal,barra_lateral}.py`,
`src/drivelan/app/telas/{janela_principal,tela_autenticacao,tela_login,tela_cadastro,
tela_troca_pin,tela_desbloqueio,tela_configuracoes_usuario,dialogo_excluir_conta,painel_inicio}.py`,
`recursos/estilo/drivelan.qss`, `recursos/traducoes/drivelan_pt_BR.ts`, testes novos em
`tests/comum/test_contas.py`, `tests/servico/test_{credenciais,sessoes,regras_contas,
auditoria_registro,api_contas}.py`, `tests/app/test_{pin_segmentado,controlador_sessao}.py`,
`tests/integracao/test_contas_servico.py` e ajustes em `tests/app/`, `tests/servico/conftest.py`
e `tests/integracao/test_app_servico.py`; `docs/PLANO.md`, `docs/ERROS.md`, `docs/INSUMOS.md`.

Validação da Fase 7 no Fedora (01/12/2026):

- `uv run ruff check .` → sem problemas
- `uv run ruff format --check .` → 137 arquivos formatados
- `uv run mypy` (estrito) → sem problemas em 89 arquivos
- `uv run pytest` → 796 testes passando e 5 pulados (os do Windows); repetido 3 vezes sem falhas
- Integração com o `drivelan-service` real (Argon2 de produção): ciclo completo da conta pelo canal
  local; dois processos na mesma conta (o primeiro recebe `sessao_encerrada` / `outra_sessao`);
  fluxo do app (cadastro → login → troca de nome → sair → erro de PIN → login → serviço parado →
  "Sua sessão terminou")
- Capturas offscreen conferidas (1200 × 800 e 800 × 600): login com erro, login com sucesso do
  cadastro, cadastro, troca obrigatória, desbloqueio, Início, Configurações de usuário e o diálogo
  de exclusão
- Teste de fumaça com os executáveis reais (`.dev/f7`, apagado depois): o app conectou, a segunda
  instância saiu com 0, nenhum erro no log do serviço
- **Não verificado aqui** (sem tela interativa): digitação real no PIN segmentado, foco e tremor
  numa sessão Wayland/X11 — roteiro manual abaixo

Decisões desta fase (aprovadas no plano):

- Identidades das contas locais com `instalacao_id = "local-pendente"` até a Fase 11, que troca o
  valor pelo identificador real numa transação (sem migration nova). **A Fase 11 precisa fazer
  essa troca** (e o `--regenerar-identidade` também).
- Com sessão ativa, fechar oculta a janela; rodar `drivelan` de novo (instância única) reabre no
  desbloqueio. Sem sessão, fechar encerra o app. O app usa `setQuitOnLastWindowClosed(False)` e sai
  pelo sinal `fechada_de_vez` da janela. A bandeja e o modo sem bandeja ficam para a Fase 23.
- Uma queda do serviço encerra a sessão no app (as sessões vivem só na memória do serviço): ao
  reconectar, login com "Sua sessão terminou. Entre novamente.".
- Erros sem código próprio na 23.6: nome inválido → `nome_invalido`; nome em uso →
  `nome_existente` (409); PIN fora do formato e PIN igual ao temporário → `requisicao_invalida`;
  conta bloqueada e "Você ainda é dono de pastas…" → `acesso_negado` com `dados.motivo`
  (`conta_bloqueada` / `possui_pastas`). Nenhum código novo.
- Login com nome fora do formato (ex.: com espaço) segue o caminho do nome inexistente (contador
  fictício), sem revelar nada; PIN fora do formato não conta tentativa.
- Uma sessão por processo do app, além de uma por conta: o mesmo processo entrando em outra conta
  encerra a anterior sem aviso.
- O aviso de saída aos servidores remotos na exclusão (13.7, passo 3) e o fechamento das conexões
  de clientes no bloqueio (13.4, passos 3 e 4) entram com os acessos (Fases 14 e 24); o SQL da
  exclusão e do bloqueio já trata `pasta`, `pasta_encerramento` e `cliente_*` (testado com linhas
  inseridas direto no banco).
- A auditoria grava `conta_nome_alterado` com o nome anterior e o novo; a exibição
  `nome_atual@host (nome_anterior)` é da consulta (Fase 9).
- Textos novos fora do FSD: "Entrar no DriveLan", "Troque seu PIN temporário", "Desbloquear",
  "Conta: {nome}", "Computador: {host}", "Alterar nome", "Alterar PIN", "Nome alterado.",
  "PIN alterado.", "Digite seu PIN para excluir a conta. Esta ação não pode ser desfeita." e
  "Dígito {n} do PIN" (nome acessível das caixas). O rótulo do PIN no login e no desbloqueio usa o
  texto do cadastro, "PIN (4 dígitos)".
- O PIN segmentado não tem o anel de brilho de 3 px do DESIGN.md (a QSS não tem `box-shadow`): o
  foco usa borda de 2 px `@terciaria`. O modal não usa `QGraphicsDropShadowEffect` (exigiria cor no
  código).
- Nenhuma dependência nova.

### Roteiro manual da Fase 7 no Fedora (a fazer pelo usuário)

0. Endereço do canal local de desenvolvimento:

   ```bash
   SOCK=$(uv run python -c "from pathlib import Path; from drivelan.comum.diretorios import diretorios_servico; print(diretorios_servico(Path('.dev/f7')).canal_local)")
   ```

1. Terminal 1: `uv run drivelan-service --console --dados .dev/f7`. Terminal 2:
   `uv run drivelan --servico-local "$SOCK"`. Esperado: tela "Entrar no DriveLan".
2. "Criar conta": teste `jo` (nome inválido), PINs diferentes ("Os PINs não conferem.") e depois
   `joao` com PIN `1234`. Esperado: volta ao login com "Conta criada com sucesso. Faça login para
   continuar." e o nome preenchido. Tente criar `JOAO` → "Este nome já está em uso neste computador."
3. Login com PIN errado: "Nome de usuário ou PIN incorreto. Tentativas restantes: 4." e o PIN
   treme. Repita com um nome que não existe (ex.: `ninguem`): as mensagens são as mesmas.
4. Login correto → Início ("Conta: joao", "Computador: …") com a barra lateral.
5. Configurações de usuário: troque o nome para `joao.silva` ("Nome alterado.") e o PIN para `5678`
   ("PIN alterado."); PIN atual errado mostra as tentativas restantes.
6. Feche a janela (X): ela some, mas o app continua. No terminal 3, rode o comando do passo 1 do
   app de novo: a janela volta na tela "Desbloquear" com o nome da conta; entre com o PIN.
7. "Entrar com outra conta" (no desbloqueio) ou "Sair da conta" (nas configurações) → login.
8. Outra sessão: com o app logado como `joao.silva` (PIN `5678`), rode num terminal:

   ```bash
   uv run python - "$SOCK" <<'FIM'
   import asyncio, sys
   from drivelan.comum.canal_local import ClienteCanalLocal

   async def principal():
       async with ClienteCanalLocal(sys.argv[1]) as cliente:
           await cliente.pedir_json("POST", "sessao", json={"nome": "joao.silva", "pin": "5678"})
           print("login feito em outro processo")

   asyncio.run(principal())
   FIM
   ```

   Esperado: o app volta ao login com "Sua conta foi aberta em outra sessão deste computador."
9. PIN temporário (o resgate é da Fase 8): com o app no login, marque a conta direto no banco de
   desenvolvimento e entre com o PIN atual:

   ```bash
   uv run python - <<'FIM'
   import sqlite3
   conexao = sqlite3.connect(".dev/f7/drivelan.db")
   conexao.execute("UPDATE conta SET pin_temporario = 1 WHERE nome = 'joao.silva'")
   conexao.commit()
   FIM
   ```

   Esperado: "Troque seu PIN temporário"; o mesmo PIN → "Escolha um PIN diferente do
   temporário."; outro PIN → Início.
10. Bloqueio: 5 PINs errados → "Conta bloqueada após 5 tentativas incorretas. Procure o
    Administrador do Aplicativo para redefinir seu PIN."; o PIN certo continua recusado.
11. Crie outra conta e exclua-a em Configurações de usuário → "Excluir minha conta" (PIN errado
    mostra as tentativas; PIN certo volta ao login).
12. Pare o serviço (Ctrl+C) com o app logado e suba de novo: o app mostra o login com "Sua sessão
    terminou. Entre novamente."
13. Repita alguns passos com `QT_QPA_PLATFORM=xcb` (X11). Ao terminar, feche o app, pare o serviço e
    apague `.dev/f7`.

## Versionamento

O versionamento (commit e push) é feito pelo próprio usuário. Commit da Fase 1 registrado:
`c94c021 initial commit for DriveLAN project`. Commit da Fase 2:
`ea4b280 Coding started - Phase 2: common modules` (14 arquivos), enviado ao GitHub
(`main` sincronizado com `origin/main`, conferido em 24/11/2026).

Fase 3 (24/11/2026, branch `develop`): entrega pronta para versionar, conferida com `git status`,
sem segredos, banco ou logs. Arquivos: `src/drivelan/servico/configuracao.py`,
`src/drivelan/servico/log_erros.py`, `tests/servico/test_configuracao.py`,
`tests/servico/test_log_erros.py`, `docs/PLANO.md`, `docs/STATUS.md` e `docs/ERROS.md`.
Mensagem sugerida: `Fase 3: configuração (drivelan.toml) e log de erros com contingência e
retenção`. Registrada pelo usuário como `7c27480 Config (drivelan.toml) and error logs`.

Fase 4 (27/11/2026, branch `develop`): entrega pronta para versionar, conferida com `git status`,
sem banco, cópias ou logs. Arquivos: `src/drivelan/servico/dados/banco.py`,
`src/drivelan/servico/dados/migracoes.py`, `src/drivelan/servico/dados/migracoes/0001_inicial.sql`,
remoção de `src/drivelan/servico/dados/migracoes/.gitkeep`, `tests/servico/test_banco.py`,
`tests/servico/test_migracoes.py`, `tests/servico/test_esquema_0001.py`, `docs/PLANO.md`,
`docs/STATUS.md` e `docs/ERROS.md`. Mensagem sugerida:
`Fase 4: banco SQLite e migrations (0001_inicial completa)`. Registrada pelo usuário como
`272ebbd SQLite database and migrations (0001_initial completed)`.

Fase 5 (27/11/2026, branch `develop`): entrega pronta para versionar, conferida com `git status`,
sem banco, logs, sockets ou `.dev/`. Arquivos alterados e novos listados no checklist da Fase 5.
Mensagem sugerida: `Fase 5: serviço mínimo e canal local seguro (Linux validado; pipe do Windows
aguardando VM)`. Registrada pelo usuário como `9b31a05 Phase 5: Minimum viable service and secure
local channel (validated Linux; Windows pipe awaiting VM)`.

Fase 6 (28/11/2026, branch `develop`): entrega pronta para versionar, conferida com `git status`,
sem banco, logs, sockets, contingência ou `.dev/`. Arquivos alterados e novos listados no
checklist da Fase 6. Mensagem sugerida: `Fase 6: app mínimo (janela, QSS, ponte assíncrona,
instância única, serviço indisponível e erros do app)`. Registrada pelo usuário como
`9d4ac52 Minimal app (window, QSS, asynchronous bridge, single instance,unavaliable service and app
errors)`.

Fase 7 (01/12/2026, branch `develop`): entrega pronta para versionar, conferida com `git status`,
sem banco, logs, sockets, tokens ou `.dev/`. Arquivos alterados, novos e removido
(`app/telas/painel_conectado.py`, já preparado com `git rm`) listados no checklist da Fase 7.
Mensagem sugerida: `Fase 7: contas e sessão (cadastro, login, bloqueio, desbloqueio, troca de nome
e PIN, exclusão e telas com PIN segmentado)`.

## Observações e pendências conhecidas

- O uv foi instalado no usuário (pasta `.local/bin` da home). Se o comando `uv` não for
  encontrado no terminal, adicione essa pasta ao `PATH` do shell.
- A adaptação da logo para os formatos de cada uso (`.ico`, ícone `.desktop`, bandeja) fica para a
  Fase 6 (ícone da janela) e a Fase 27 (instalador), conforme `docs/INSUMOS.md`.
- O Windows ainda não foi preparado como ambiente de teste (VM Windows 11 em modo ponte). Ele é
  obrigatório para fechar a Fase 5 (roteiro do critério 15.5.1 acima) e para conferir a barra de
  título da Fase 6 no Windows 11 (Snap Layouts no botão maximizar, encaixe nas bordas,
  redimensionamento, cantos arredondados; `app/janela_windows.py`). O usuário decidiu seguir sem a
  VM por enquanto e enviará os resultados assim que possível.
- O `pyside6-lupdate` reescreve o `.ts` sem o comentário de cabeçalho que existia na Fase 1.

## Próximo passo recomendado

1. Versionar a Fase 7 (mensagem sugerida na seção Versionamento) e fazer `git push`.
2. Rodar o roteiro manual da Fase 7 no Fedora (Wayland e X11) e, se ainda não feito, o da Fase 6.
3. Quando tiver a VM Windows 11: executar o **roteiro do critério 15.5.1** (Fase 5) e conferir a
   barra de título no Windows 11; enviar os resultados para registro. Se algo falhar, corrigir
   antes de avançar (registrar em `docs/ERROS.md`).
4. Iniciar a **Fase 8 — Administrador** num chat novo: `--definir-chave`, Shift + F12 em todas as
   janelas (inclusive no login), janela terminal 520 × 220, bloqueio crescente RN-58, sessão de
   administrador e as abas Logs de erros, Resgate de usuários (PIN temporário que reativa conta,
   pastas e acessos) e a estrutura de Auditoria das pastas.
