# TODO.md — Roadmap e Status do AdvPL TestLab

> Status: `[ ]` pendente · `[~]` em andamento · `[x]` concluido.
> Atualizar este arquivo ao final de cada tarefa.

---

## Foco atual

- [ ] Integração com o agente do DGB Knowledge Hub (modelo de 26/11/2026, no repositório
  `dgb-knowledge-ai`, arquivo `docs/advplab.md`): um runner em sandbox executa `-validate`/`-run`
  com fontes e mock gerados pelo agente, e o agente pode estender o AdvPLab na hora
  (commit com teste obrigatório e suíte completa). Um publicador do servidor faz push em
  `agente/<data>-<motivo>` e abre PR para a `main`. Pendências deste repositório: revisar
  esses PRs (código e documentação em `docs/`); avaliar uma saída estruturada (`--json`)
  para o agente ler os diagnósticos sem depender do texto.
- [x] Lacunas achadas no primeiro teste real do agente: `SuperGetMV` simulado aqui
  (ADR-063) e comando `Default` implementado no LivrePL (26/11/2026).
- [x] `GetNewPar(cParam, uPadrao)` (FAT010, 26/11/2026).
- [x] APIs REST TLPP (`--api-case`, `--api-all`, `cenariosApi`), cliente `FWRest`
  (`respostasHttp`), mocks com JSON e referencias e gerador `--api` (26/11/2026, ADR-064 a 067).
- [ ] REST ADVPL classico (`WSRESTFUL`/`WSMETHOD` com `::SetResponse`, `::GetContent`) e
  `HttpGet`/`HttpPost`/`HttpQuote`, quando aparecerem num caso real.
- [x] SQL embutido (`BeginSql`), `TCGenQry`, `MPSysOpenQuery` e `TCSetField` sobre as
  tabelas do mock; `MSExecAuto` com a MATA410; dicionario (`TamSX3`, `AvKey`, `DbStruct`);
  `U_` de outros fontes da pasta; GAP013 validado de ponta a ponta (26/11/2026, ADR-069 a 072).
- [ ] Outras rotinas automaticas (MATA010, MATA030, MATA103...) quando aparecerem num caso real.
- [ ] `TCQuery` (comando) e `%Order:%` no `BeginSql`.
- [x] `Str(n, nTam, nDec)` com largura, decimais e alinhamento do AdvPL — corrigido no LivrePL
      em 10/12/2026.
- [x] FAT010 validada de ponta a ponta: expressoes em alias, `R_E_C_N_O_`, chave de indice
  com tamanho, transacao com `Break`, funcoes de area e dicionario (26/11/2026, ADR-073 a 075).
- [ ] `DbAppend`, `DbRecall` e `Alias(n)` por numero de area.
- [x] `--serve`: rotas REST numa porta HTTP local com estado em memoria (26/11/2026, ADR-076).
- [ ] `--serve`: autenticacao Basic opcional e CORS para front-end em outra origem, quando pedidos.
- [x] Runner do DGB Knowledge Hub (`dgb-knowledge-ai/runner`): `cenario_api` em
  `/executar` e secoes de API no guia de `/modelo-mock` (26/11/2026).
- [x] `ALIAS->(FWGetArea())` e `ALIAS->(FWRestArea(a))`, usados pelos pontos de entrada
  `M410PVNF` e `M460MARK` do GAP013 (26/11/2026).
- [x] `--init` le os fontes da pasta e preenche o mock (parametros, tabelas e campos, funcoes
  externas, ambiente, dialogos, MsgYesNo, rotas REST e FWRest) (26/11/2026, ADR-068).
- [ ] Runner do DGB Knowledge Hub: `/modelo-mock` montar o mock a partir dos arquivos
  enviados (o leitor do `--init`), para o agente partir dele.
- [ ] `Alias()` sem argumento, para devolver o alias corrente.
- [x] Fontes da Hughes (importador NFCom, IRRF): `Static` de arquivo, `TryException`, `++`/`--`
  e `#define` com comentario no LivrePL; linhas originais nos diagnosticos; `oMainWnd` no
  `--init` (02/12/2026, ADR-077). `UHGCOMFG.PRW` e `UHGJOB01.PRW` validam sem alteracao.
- [x] Importador NFCom (`UHGJOB01`) de ponta a ponta: secao `arquivos` com sistema de arquivos
  em memoria, `XmlParser`/`XmlChildEx`, `FWLoadSM0`, `FWxFilial`, `FWTamSX3`; `ASort`, `IsDigit`,
  `IsAlpha` e `DecodeUTF8` no LivrePL (02/12/2026, ADR-078).
- [x] Tela `NFCOMA01` roteirizada: objetos de tela headless com `acoes` no dialogo, `FOpen`/
  `FSeek`/`FRead`, `FWAlert*`, `FindFunction`, constantes de `FileIO.ch` e `CONTROL_ALIGN_*`
  (02/12/2026, ADR-079). No LivrePL: `IIf` em curto-circuito e `PCount` em blocos.
- [x] `CONTROL_ALIGN_*`, `CLR_*` e o layout de 24 posicoes do `FWLoadSM0` conferidos nos
  includes da TOTVS (`prconst.ch`, `colors.ch`, `fwcommand.ch`) (02/12/2026, ADR-080).
- [ ] `--init`: `DT_DESCFOR` sai numerico porque `_NUMERIC_FIELD` trata `DESC*` como desconto.
- [ ] Projeto Registro de Reclamacao: macro `&(...)` (`CFTESP04`), array com elemento vazio
  no `TWBrowse():New` (`CFTESP01`) e "Chamada invalida" no `CFTESP05`.

- [x] Comentar `cenariosMvc` nos JSONC de `--init` e `--mvc1`, listando `"incluir"` como unica operacao atualmente suportada (17/11/2026).

- [x] Remover fases e historico de implementacao da abertura do README, apresentando apenas recursos publicos atuais (17/11/2026).

- [x] Versionar o mascote fornecido em `docs/assets` e usar a identidade visual no README principal (17/11/2026).

- [x] Substituir a instalacao global via pip por pipx, documentar PEP 668, atualizacao editavel e alternativa com venv (17/11/2026).

- [x] Documentar no README gerado por `--mvc1` a execucao de funcao posicional com `--arg` e a alternativa tipada `--args-json` (06/11/2026).

- [x] Ensinar na skill Monasteiro a diagnosticar executaveis globais desatualizados no PATH, atualizar instalacoes pipx editaveis e repetir o comando original (06/11/2026).

- [x] Alinhar a execucao simples com o LivrePL, aceitando fonte em subdiretorio, funcao posicional e `--arg` textual repetivel (06/11/2026).

- [x] Incluir `FwGetUserName`, `DDATABASE`, `TIME` e `CUSERLOCAL` como metadados locais deterministas nos mocks gerados por `--init` e `--mvc1`, documentando os metadados excluidos por dependerem do projeto (05/11/2026).

- [x] Adicionar workflow de pull request autocontido, skill propria do AdvPLab e politica de documentacao que separa README publico de detalhes tecnicos e locais (05/11/2026).

- [x] Embutir a skill `monasteiro`, `AGENTS.md` e `.gitignore` nos projetos MVC1 novos, com instalacao documentada e exclusao dos artefatos `.vscode/.advpl/` e `.vscode/advpl/` (05/11/2026).

- [ ] Avaliar geração opcional de colunas calculadas no browse, já disponível no Protheus Mega Brain; proposta e critérios em [proposta-geracao-colunas-browse.md](proposta-geracao-colunas-browse.md) (05/11/2026).

- [x] Atualizar identidade e pastas do README para AdvPLab/advplab, preservando URL real do remoto e nomes legados de fixtures apenas como compatibilidade (05/11/2026).

- [x] Documentar instalação conjunta com os dois git clones, destino livrePL explícito e instalação editável do AdvPLab (05/11/2026).

- [x] Adicionar --preview do browse no terminal com titulo, acoes, colunas e dados do mock (28/10/2026).

- [x] Implementar compilacao usando sessao salva do VS Code com testes de protocolo e configuracao (27/10/2026).
- [x] Validar inicializacao LSP local com a espera padrao de 60s.
- [x] Validar reconexao/compilacao real com token no Linux: usuario confirmou ZA4MVC.prw recompilado no RPO sem --tds-config (28/10/2026).

- [x] Gerar README.md contextualizado no projeto MVC1 (22/10/2026).

- [x] Restaurar comentarios explicativos no mock.jsonc gerado e aceitar sua leitura como JSONC (22/10/2026).

- [x] Gerar fontes MVC1 no subdiretorio Fontes e manter mock.jsonc na raiz (22/10/2026).

- [x] Padronizar geracao e descoberta em mock.jsonc com JSON estrito (22/10/2026).

- [x] Gerar MVC1 com --mvc1 e --table opcional, fonte e fixture testaveis (22/10/2026).

- [x] Renomear pacote/CLI para advplab e criar mock.jsonc com --init (09/10/2026).

- [x] Centralizar utilitarios gerais no LivrePL, preservar overrides de ambiente e persistir datas tipadas (05/10/2026).

### desafio0-Fat006

- [x] Validar os quatro fontes reais na ordem das dependencias.
- [x] Executar consolidacao, preview, montagem da NF-e e gravacao simulada na SC5.
- [x] Cobrir nota de entrada e falha de bloqueio sem persistencia.
- [x] Garantir em teste que fixtures versionados dos desafios declarem todas as sete secoes, mesmo vazias.
- [ ] Integrar ou comparar resultados com AppServer/DBAccess/emissor NF-e reais.

### TRNSOL01 headless

- [x] Suportar `SetFields` com colunas calculadas e preservar area/posicao na renderizacao (05/10/2026).
- [x] Implementar `Posicione` sobre aliases e indices do fixture para colunas calculadas do browse (05/11/2026).

- [x] Validar o fonte real e as dependencias locais.
- [x] Executar browse, menu, modelo/view, envio, aprovacao, rejeicao, processamento e cancelamento.
- [x] Cobrir erro de item, transacao com rollback e grid filtrado pela solicitacao corrente.
- [x] Configurar indices Z03/Z05, dialogo, confirmacoes e parametros no fixture real.
- [ ] Validar callbacks de controles `@` internamente e integrar com AppServer/DBAccess/SMTP reais.

Estado: fluxos de negocio cobertos em memoria; integracao Protheus permanece externa ao TestLab.

### TRNSOL02 integral pelo interpretador

- [x] Validar as tres funcoes do arquivo pelo lexer e parser.
- [x] Remover o adaptador especializado de `executor.py`.
- [x] Executar `Z04CON()` pelo `FixtureInterpreter`.
- [x] Executar `fAskFiltros()` com dialogo configurado no fixture.
- [x] Simular `FWExecStatement`, parametros e abertura de alias.
- [x] Implementar navegacao e leitura do alias temporario.
- [x] Simular `FWBrowse` com descricao, colunas e legendas.
- [x] Executar `fGerarExcel()` com arquivo virtual.
- [x] Cobrir cancelamento, consulta vazia, browse e exportacao.
- [x] Adicionar o comando `-validate`.
- [x] Rejeitar leituras de identificadores nao declarados em `-validate` e `-run`.
- [x] Rejeitar chamadas de funcoes inexistentes e aceitar funcoes simuladas no fixture.
- [x] Carregar dependencias locais declaradas por `//usePrw('arquivo.prw')`.
- [x] Validar o grafo `usePrw` respeitando escopo de `Static Function` por arquivo; raiz deve falhar se um dependente chamar auxiliar estatico de outro `.prw`.
- [x] Validar e executar `ENVEMAIL.prw` com SMTP e envio simulados em memoria.
- [x] Validar e executar integralmente `NOTIFSOL.prw` nos eventos ENVIO, APROVACAO, REJEICAO e PROCESSAMENTO.
- [x] Aceitar argumentos da funcao de entrada pela CLI com `--args-json`.

Status: `[x]` — concluido em 22/09/2026.

### Executor de `.prw` — primeiro caso completo

- [x] Criar a CLI `advpl-testlab -run arquivo.prw`.
- [x] Descobrir automaticamente a primeira `User Function`.
- [x] Descobrir `mock.jsonc` no projeto alvo, com fallback para os nomes antigos.
- [x] Criar fixture de Z04, Z05 e Z06 em `desafios-aprendizado/desafio1-solicitacao-compra`.
- [x] Executar `TRNSOL02.prw` sem alterar o fonte.
- [x] Simular `FWExecStatement` e renderizar `FWBrowse` no terminal.
- [x] Cobrir o fluxo com testes automatizados.

Status: `[x]` — primeiro corte concluido em 21/09/2026.

### Fase 2 — Leitura basica de tabela

- [x] Definir o objeto de runtime de alias e registro corrente para consultas temporarias.
- [x] Normalizar aliases e campos como case-insensitive.
- [ ] Implementar abertura de alias simulado por `DBUseArea` ou adaptacao minima equivalente.
- [ ] Implementar leitura do primeiro registro por `FieldGet` antes de introduzir sintaxe nova.
- [ ] Definir o comportamento de tabela vazia e alias inexistente.
- [ ] Criar fixture, `.prw` de aceite e testes automatizados.
- [ ] Documentar desenho, codigo, saida real e fora de escopo em `docs/fase-2-*.md`.

Status: `[ ]`

## Concluido

### UI headless e MsgYesNo deterministico

- [x] Adaptar `Define MSDialog` para saida textual sem SmartClient.
- [x] Ignorar controles `@ ...` e `Activate Dialog` sem executar UI.
- [x] Implementar `MsgAlert` e `MsgInfo` como texto no terminal.
- [x] Implementar `MsgYesNo` sem saida textual.
- [x] Resolver `MsgYesNo` por fonte e conteudo em `especificidadesPrw`.
- [x] Preservar o retorno global legado em `funcoes`.
- [x] Falhar quando nao houver resposta deterministica.
- [x] Cobrir fontes e chamadas multiplas com testes automatizados.

Status: `[x]` — concluido em 22/09/2026.

### Fase 1b — Casos reais do desafio1

- [x] Mapear `TRNSOL01.prw`, `TRNSOL02.prw`, `ENVEMAIL.prw` e `NOTIFSOL.prw`.
- [x] Isolar `U_SolMailCfg()` como primeiro caso real portavel.
- [x] Estender `GetMV` para aceitar `lHelp` e `uDefault`.
- [x] Preservar o erro de parametro ausente quando nao houver default.
- [x] Isolar `TextoHtml()` como segundo caso real portavel.
- [x] Implementar `StrTran` e `Chr` na camada do TestLab.
- [x] Verificar o ciclo TDD e ampliar a suite para nove testes.

Status: `[x]` — concluido em 21/09/2026.

### Schema JSON canonico

- [x] Migrar `parametros` de objeto para lista de objetos com uma chave.
- [x] Migrar `tabelas` de objeto para lista de aliases.
- [x] Representar cada alias como objeto com `registros`.
- [x] Rejeitar parametros e aliases duplicados sem diferenciar maiusculas/minusculas.
- [x] Preservar leitura do formato legado.
- [x] Atualizar fixtures, testes e documentacao.

Status: `[x]` — concluido em 21/09/2026.

### Fase 0 — Levantamento

- [x] Mapear APIs prioritarias do framework Protheus.
- [x] Escolher camada separada sobre o LivrePL.
- [x] Evitar alteracoes prematuras no lexer/parser.
- [x] Documentar arquitetura inicial.

Status: `[x]` — concluido em 21/09/2026.

### Fase 1 — GetMV lendo JSON

- [x] Criar carregador e validador de fixture.
- [x] Injetar `Fixture` no construtor de `FixtureInterpreter`.
- [x] Registrar `GetMV` como builtin adicional.
- [x] Normalizar nomes de parametros de forma case-insensitive.
- [x] Gerar erro claro para parametro ausente.
- [x] Criar CLI, exemplo e fixture de aceite.
- [x] Executar cinco testes automatizados com sucesso.
- [x] Verificar saida ponta a ponta `000007`.
- [x] Executar regressao basica do LivrePL.

Status: `[x]` — concluido em 21/09/2026.

## Roadmap posterior

### Fase 3 — Navegacao e busca

- [x] Implementar `DBSeek` sobre registros do fixture.
- [x] Implementar `DbSkip`.
- [x] Implementar `Eof()` e `Deleted()`; `Bof()` permanece pendente.
- [x] Validar `While` percorrendo tabela completa.
- [x] Usar `TabelaItensEmail()` de `NOTIFSOL.prw` como caso de aceite real.

### Fase 4 — Escrita simulada

- [ ] Implementar `RecLock` e desbloqueio em memoria.
- [ ] Implementar atribuicao de campo no registro corrente.
- [x] Definir `MsgAlert` como saida textual e implementar `ConOut` como log no terminal sem UI.
- [ ] Garantir que o fixture de entrada no disco nao seja alterado involuntariamente.
- [x] Confirmar por teste que cenarios MVC nao alteram a fixture de origem.

### Fase 5 — Casos de teste declarativos

- [ ] Definir fixture de entrada e resultado esperado no mesmo caso de teste.
- [x] Definir casos MVC nomeados com entrada e expectativa de inclusao.
- [ ] Comparar retorno de funcao.
- [ ] Comparar saida capturada.
- [ ] Comparar estado final das tabelas simuladas.
- [x] Comparar `totalRegistros` final nos cenarios MVC de inclusao.
- [ ] Produzir relatorio claro de divergencias.

## Pendencias tecnicas continuas

- [x] Integrar compilacao real opt-in via TDS-CLI com plano recursivo `//usePrw`, `--dry-run`, ordem explicita e credenciais fora do repositorio (27/09/2026).
- [x] Testar `-compile` contra AppServer/RPO: usuario confirmou compilacao real de ZA4MVC.prw via sessao do VS Code no Linux (28/10/2026). A alternativa INI permanece coberta apenas por testes locais.
- [x] Validar a convencao estrita de ordem de declaracoes (`LOCAL`/`STATIC`, `PRIVATE`, `PUBLIC`) no inicio de cada rotina, com erro localizado.
- [x] Expor perfil de nomes moderno ou legado na validacao e execucao, usando a politica do LivrePL.
- [x] Separar a suite propria dos testes de integracao que leem `desafios-aprendizado`.
- [x] Aceitar fixtures `.jsonc` comentados e manter leitura de `.json` estrito.
- [x] Validar referencias a `PRIVATE` em funcoes auxiliares sem promover `LOCAL` a global, e apontar a linha efetiva de nomes ausentes.
- [x] Rejeitar `VIEWDEF.<modulo>` desconhecido e campos ausentes em `SetPrimaryKey`, mesmo quando menu/modelo MVC nao sao executados pelo browse headless.
- [x] Rejeitar `ADD OPTION ACTION 'U_<nome>'` sem `User Function` carregada, inclusive quando o menu nao e executado; reproduz a remocao de `Z04CAN` em `TRNSOL01.prw`.
- [x] Rejeitar IDs literais desconhecidos em `GetValue` quando `AddFields`/`AddGrid` declaram os submodelos no mesmo fonte.
- [x] Interpretar `PREPARE ENVIRONMENT`/`RESET ENVIRONMENT` para o EX1 com empresa/filial simuladas.
- [x] Implementar `--persist` opcional em `state.json`, com gravacao atomica, recarga e testes de falha/MVC1.
- [x] Cobrir as primitivas ISAM solicitadas em memoria, incluindo filtros, bloqueios, navegacao, exclusao logica e apelidos de indice.
- [x] Simular `GetSXENum(cAlias, cCampo)` com regra de numeracao por campo e continuidade via `state.json`.
- [x] Documentar no README um bloco copiavel com as chaves comuns de `ambiente` e distinguir globais especificas de cada fonte.
- [x] Remover suporte de depuracao DAP/VS Code e seus artefatos, mantendo CLI de execucao, validacao e compilacao RPO (27/09/2026).
- [ ] Avaliar reservas confirmadas/canceladas por `ConfirmSX8` e `RollbackSX8` sem fingir equivalencia ao servidor de numeracao.
- [ ] Refinar a fidelidade de `SoftLock`, RDDs e commits intermediarios para cenarios que dependam do DBAccess real.
- [ ] Definir bloqueio de concorrencia para gravacoes simultaneas no mesmo `state.json`.
- [ ] Avaliar empacotamento ou configuracao explicita do caminho do LivrePL sem quebrar o uso atual por diretorios irmaos.
- [ ] Generalizar objetos `FWExecStatement`/`FWBrowse` no runtime, removendo a deteccao especializada quando houver cobertura equivalente.
- [ ] Aplicar filtros da consulta simulada sobre Z04/Z05 em vez de usar resultados precomputados.
- [x] Adicionar CI de pull request com checkout explicito do LivrePL e matriz Python 3.10/3.12 (05/11/2026).
- [x] Definir politica permanente para manter README publico e registrar implementacao, decisoes e conteudo local em docs (05/11/2026).
- [ ] Cobrir validacoes antecipadas de `U_EnviarEmailSolicitacao()` com `At` e `Left`, sem simular SMTP.

---

*Ultima atualizacao: 22/09/2026*

- [x] Limitar cabecalhos do preview a 12 caracteres sem alterar mock ou dados; 11 testes de preview e comando instalado validados (28/10/2026).

- [x] Mover informacoes tecnicas para cima do browse e remover avisos entre blocos; 12 testes de preview e comando instalado validados (28/10/2026).

- [x] Ajustar botoes do preview para Incluir, Alterar, Visualizar e Outras Ações; 13 testes e comando instalado validados (28/10/2026).

- [x] Adicionar -legendas/--legendas ao gerador MVC1 com status no mock, AddLegend e BrwLegenda; suite completa com 151 testes aprovada (28/10/2026).

- [x] Orientar sobre possivel sessao ativa no Protheus e reconexao pelo VS Code quando nao ha conexao salva valida; testes de sessao aprovados (28/10/2026).

- [x] Avisar no perfil `legacy10` quando o nome da funcao passa do limite (31/12/2026, ADR-082).

- [x] `legacy10` como perfil padrao em `.prw`; `.tlpp` continua em `modern` (31/12/2026, ADR-083).

- [x] Erro para `User Function` em `.prw` sem `protheus.ch`/`totvs.ch` (31/12/2026, ADR-084).

- [x] Include principal obrigatorio em todo `.prw` (31/12/2026, ADR-085).
