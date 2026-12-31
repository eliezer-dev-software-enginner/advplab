# DECISIONS.md — Registro de Decisoes de Arquitetura

> Formato ADR: estado, contexto, decisao e consequencias. Novas decisoes estruturais devem ser registradas antes da implementacao.

---

## ADR-001 — Projeto separado do LivrePL

- **Data:** 21/09/2026
- **Estado:** Aceita
- **Contexto:** O harness precisa evoluir com simulacoes do framework Protheus sem aumentar o escopo do interpretador de linguagem pura.
- **Decisao:** Manter o AdvPL TestLab em repositorio e diretorio proprios, usando o LivrePL como dependencia local em diretorio irmao.
- **Consequencias:** O LivrePL original permanece intacto. A estrutura atual exige que `livrePL/` e `advpl-testlab/` tenham o mesmo diretorio pai.

## ADR-002 — Extensao por heranca e registro de builtins

- **Data:** 21/09/2026
- **Estado:** Aceita
- **Contexto:** Funcoes como `GetMV` pertencem ao framework Protheus, nao a sintaxe central do AdvPL.
- **Decisao:** Criar `FixtureInterpreter(Interpreter)` e estender `_build_builtins()` chamando primeiro `super()`.
- **Consequencias:** Lexer, parser, escopos e builtins originais sao reutilizados sem duplicacao. Sintaxe nova so sera introduzida quando um caso real exigir.

## ADR-003 — Parametro ausente em GetMV gera erro

- **Data:** 21/09/2026
- **Estado:** Aceita
- **Contexto:** Retornar `NIL` para parametro ausente pode esconder fixture incompleto e produzir falso positivo na regra de negocio.
- **Decisao:** `GetMV` gera `AdvPLRuntimeError` contendo o nome do parametro quando a chave nao existe.
- **Consequencias:** Testes falham cedo e com mensagem clara. Um valor default podera ser proposto futuramente como extensao explicita da assinatura.

## ADR-004 — Formato evolutivo de tabelas no fixture

- **Data:** 21/09/2026
- **Estado:** Substituida pela ADR-008
- **Contexto:** A forma inicial usa uma lista de registros, mas fases futuras podem precisar de metadados de campos, indices e ordem.
- **Decisao:** Aceitar tanto lista simples quanto objeto JSON por alias, preservando o formato inicial.
- **Consequencias:** Fixtures atuais nao precisam ser migrados. A semantica do objeto com metadados sera definida na Fase 2.

## ADR-005 — Nome AdvPL TestLab

- **Data:** 21/09/2026
- **Estado:** Aceita
- **Contexto:** O nome provisorio `livrepl-fixture-harness` era tecnico e pouco memoravel.
- **Decisao:** Adotar **AdvPL TestLab**, com diretorio e repositorio `advpl-testlab`.
- **Consequencias:** Codigo e documentacao usam o novo nome; o vinculo tecnico com o LivrePL continua descrito no README e no CONTEXT.

## ADR-006 — Fontes funcionais do desafio1 como corpus de evolucao

- **Data:** 21/09/2026
- **Estado:** Aceita
- **Contexto:** Exemplos artificiais confirmam infraestrutura, mas nao revelam todas as assinaturas, sintaxes e combinacoes usadas em customizacoes Protheus reais.
- **Decisao:** Usar `desafios-aprendizado/desafio1-solicitacao-compra` como corpus de referencia, isolando primeiro funcoes puras e depois avancando para aliases, navegacao e escrita.
- **Consequencias:** Cada builtin novo precisa estar ligado a um caso concreto. O corpus de origem nao e copiado integralmente nem alterado; trechos portaveis ficam em `examples/real-cases/` com origem documentada.

## ADR-007 — GetMV com default preserva modo estrito

- **Data:** 21/09/2026
- **Estado:** Aceita
- **Contexto:** `U_SolMailCfg()` usa a assinatura real `GetMV(cParam, lHelp, uDefault)`, enquanto a Fase 1 suportava somente um argumento e gerava erro para chaves ausentes.
- **Decisao:** Aceitar de um a tres argumentos. O terceiro argumento e retornado apenas quando o parametro nao existe; sem terceiro argumento, a ausencia continua gerando `AdvPLRuntimeError`. `lHelp` e aceito sem efeito de interface.
- **Consequencias:** Fixtures incompletos continuam falhando no modo estrito e fontes reais podem declarar defaults de texto, numero, logico ou valor calculado.

## ADR-008 — Colecoes JSON como listas de objetos nomeados

- **Data:** 21/09/2026
- **Estado:** Aceita
- **Contexto:** O formato inicial representava `parametros` e `tabelas` como objetos. Foi definido que ambas as colecoes devem ser listas e que cada tabela deve possuir um objeto proprio para registros e futuros metadados.
- **Decisao:** Novos fixtures usam `parametros: [{"NOME": valor}]` e `tabelas: [{"ALIAS": {"registros": []}}]`. Cada item declara exatamente um nome; duplicidades case-insensitive sao rejeitadas.
- **Consequencias:** A ordem declarada fica explicita e o objeto da tabela pode evoluir sem mudar a colecao. O carregador normaliza internamente para dicionarios e continua aceitando o formato antigo apenas para compatibilidade.

## Evidencias da entrega inicial

## ADR-009 — Executor hibrido para fontes reais

- **Data:** 21/09/2026
- **Estado:** Substituida pela ADR-013
- **Contexto:** `TRNSOL02.prw` combina linguagem AdvPL, SQL via `FWExecStatement`, alias dinamico e interface `FWBrowse`, recursos ainda nao compreendidos integralmente pelo LivrePL.
- **Decisao:** A CLI descobre a primeira `User Function` e usa o LivrePL para fontes dentro da cobertura atual. Quando encontra o padrao de consulta com `FWExecStatement` e `FWBrowse`, usa um adaptador headless guiado pelo proprio fonte e por `consultas` do fixture.
- **Consequencias:** O fonte original executa sem alteracao e sem Protheus. O adaptador nao representa ainda semantica arbitraria de todas as APIs; sua cobertura sera substituida incrementalmente por objetos, aliases e builtins genericos.

## ADR-010 — Fixture localizado junto ao projeto alvo

- **Data:** 21/09/2026
- **Estado:** Aceita
- **Contexto:** O comando deve funcionar no diretorio do `.prw`, sem exigir caminhos relativos ao repositorio do TestLab.
- **Decisao:** Procurar `advpl-testlab.json` no diretorio do fonte e, em seguida, nos diretorios pais. `--fixture` continua disponivel para sobrescrita explicita.
- **Consequencias:** Cada projeto AdvPL pode versionar sua propria simulacao. O fixture de `desafios-aprendizado` contem Z02 a Z06 e a consulta de aceite de `Z04CON`.

## ADR-011 — Confirmacoes identificadas por fonte e conteudo

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** `MsgYesNo` pode aparecer varias vezes no mesmo fonte e em fontes diferentes. Um unico retorno global nao identifica qual decisao esta sendo simulada e pode esconder cenarios incompletos.
- **Decisao:** Configurar confirmacoes em `especificidadesPrw`, usando `fonte`, `nome`, `conteudo` e `retorno`. O conteudo corresponde aos argumentos ja avaliados e formatados como chamada AdvPL. `MsgYesNo` exige retorno logico e nao produz texto.
- **Consequencias:** Cada decisao fica explicita e deterministica. Regras ausentes falham cedo. O retorno global anterior em `funcoes` permanece como fallback de compatibilidade.

## ADR-012 — Interface Protheus representada como efeito textual

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** Testes headless precisam observar mensagens e atravessar fontes com declaracoes de dialogo sem depender de SmartClient.
- **Decisao:** Representar `Define MSDialog`, `MsgAlert` e `MsgInfo` por linhas no terminal. Controles `@` e `Activate Dialog` sao no-op. Nenhuma janela e criada e nenhuma acao de botao e executada.
- **Consequencias:** Mensagens tornam-se verificaveis em testes. Fluxos que dependem de preenchimento ou clique em controles ainda precisam de simulacao propria.

## ADR-013 — TRNSOL02 sempre passa pelo interpretador

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** O adaptador inicial reconhecia `FWExecStatement` e `FWBrowse`, mas nao executava o corpo de `Z04CON`, `fAskFiltros` ou `fGerarExcel`.
- **Decisao:** Remover a deteccao especializada do executor. Todo fonte passa pelo preparo sintatico, parser e `FixtureInterpreter`. Integracoes externas sao objetos e builtins simulados: dialogos, statements, aliases, browse e arquivos virtuais.
- **Consequencias:** As tres funcoes de `TRNSOL02.prw` sao validadas e executadas nos cenarios automatizados. SQL, UI e sistema de arquivos continuam headless e deterministas.

## ADR-014 — Validacao de sintaxe independente da execucao

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** Executar somente a funcao de entrada nao oferece um comando explicito para conferir todas as funcoes de um fonte sem exigir fixture de runtime.
- **Decisao:** Disponibilizar `advpl-testlab -validate arquivo.prw`, usando o mesmo preparo e parser de `-run` sem executar nenhuma funcao.
- **Consequencias:** Sintaxe sem suporte falha antes da execucao e informa a linha. O `TRNSOL02.prw` valida tres funcoes.

## ADR-015 — Diagnostico usa coordenadas do fonte original

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** O pre-processador removia diretivas como `#include`, deslocando as linhas entregues ao parser. Alem disso, uma atribuicao incompleta era percebida somente no token `NEWLINE` seguinte.
- **Decisao:** Preservar uma linha vazia para cada diretiva removida e, quando o token inesperado for a quebra de linha, apontar a instrucao anterior. A CLI mostra tipo, mensagem, trecho, marcador, arquivo, linha e coluna, com ANSI vermelho apenas em terminais interativos.
- **Consequencias:** Um erro em `Local nI :=` na linha 31 passa a ser informado como `arquivo.prw:31`, mesmo com diretivas no inicio do fonte. `NO_COLOR` e saidas sem TTY continuam produzindo texto puro.

## ADR-016 — Validacao distingue identificador de literal Nil

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** O parser aceita corretamente qualquer identificador, mas `-validate` encerrava apos a analise sintatica. Assim, `Local oStmt := Nilo` era aceito e somente poderia falhar se a execucao alcancasse essa linha.
- **Decisao:** Executar uma analise semantica sobre a AST antes de `-validate` e `-run`. Leituras devem corresponder a parametro, declaracao local/estatica/privada/publica, variavel criada por atribuicao ou global simulada conhecida.
- **Consequencias:** `Nilo` gera `SemanticError` antes de qualquer execucao, com arquivo, linha e coluna. `Nil` continua literal. Atribuicoes sem declaracao continuam podendo criar `PRIVATE` implicitamente, conforme a semantica ja adotada pelo LivrePL.

## ADR-017 — Chamadas devem resolver para uma funcao conhecida

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** Uma chamada e sintaticamente valida independentemente do nome. Por isso, `GetAreaTESTE()` passava no parser e so falharia ao ser executada.
- **Decisao:** A analise semantica aceita apenas funcoes do fonte, built-ins do LivrePL/TestLab, classes instanciaveis ou funcoes simuladas em `funcoes` no fixture. `-validate` descobre o fixture do projeto e tambem respeita `--fixture` explicito.
- **Consequencias:** Erros de digitacao em nomes de funcao falham antes de qualquer efeito colateral. Integracoes externas ainda podem ser declaradas deterministicamente no JSON.

## ADR-018 — Dependencias locais explicitas e SMTP headless

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** Fontes AdvPL reais chamam `User Function` de outros `.prw`, mas o comentario nao padrao que registra essa relacao era apenas orientativo. `ENVEMAIL.prw` tambem depende de objetos SMTP que nao podem acessar rede durante testes.
- **Decisao:** Interpretar `//usePrw('arquivo.prw')` como metadado local recursivo, resolver o caminho relativo e carregar as funcoes referenciadas. Simular `TMailManager`/`TMailMessage` em memoria, com resultados controlados por `ambiente` e captura de mensagens sem credenciais.
- **Consequencias:** Pessoas, agentes e TestLab compartilham um mapa de dependencias direto. Chamadas `U_Nome()` resolvem uma `User Function Nome()` carregada. Testes de e-mail exercitam toda a logica sem conexao SMTP ou envio real.

## ADR-019 — NOTIFSOL usa aliases estaticos e argumentos de entrada deterministas

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** `NOTIFSOL.prw` depende de Z02/Z03, navegacao por indice, `While` direto e de um parametro `cEvento`, que nao podia ser informado pela CLI.
- **Decisao:** Adaptar aliases estaticos para o runtime em memoria, implementar navegacao de prefixo por `DbSeek` e expor `--args-json` como array de argumentos da funcao de entrada.
- **Consequencias:** Todos os eventos do fonte executam deterministicamente sem DBAccess ou SMTP. A busca simula a chave pela ordem dos campos do registro e nao substitui a definicao real de indices do Protheus.

## ADR-020 — TRNSOL01 usa indices declarados e transacoes em memoria

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** Os fluxos de `TRNSOL01.prw` precisam de ordem/chave Z03/Z05, bloqueios, rollback e formularios MVC sem AppServer.
- **Decisao:** Permitir `indices` por tabela no fixture, navegar Z04/Z05/Z06 em memoria, filtrar o grid pelo cabecalho corrente e criar adaptadores headless para MVC/dialogo. Uma falha `RECLOCK_ALIAS: false` permite exercitar rollback deterministico.
- **Consequencias:** Os fluxos de negocio podem ser testados sem efeitos externos; layout e callbacks de controles `@` nao sao executados/validados internamente, e os indices nao sao importados de SX2/SIX.

## ADR-021 — FAT006 usa contexto do ponto de entrada em fixture local

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** Os fontes FAT006 recebem `PARAMIXB` e buffers de tela do Protheus e consultam/gravam SC5 sem depender de uma sessao real.
- **Decisao:** Expor variaveis declaradas em `ambiente` como globais semanticas, adaptar indices de matriz e metodos de alias necessarios, e simular `ErrorBlock` apenas como armazenamento/restauracao do bloco.
- **Consequencias:** Os caminhos exercitados ficam reproduziveis em memoria; a semantica completa de erro, bloqueio concorrente e emissao fiscal continua fora do TestLab.

## ADR-022 — Um fixture por pasta de desafio

- **Data:** 22/09/2026
- **Estado:** Aceita
- **Contexto:** O desafio0 tinha JSON junto aos fontes; o desafio1 herdava um JSON da raiz do repositorio.
- **Decisao:** Mover o fixture do desafio1 para `desafio1-solicitacao-compra/advpl-testlab.json` e recomendar um fixture local por caso. A busca da CLI continua priorizando o diretorio do `.prw`.
- **Consequencias:** Os cenarios nao se misturam; caminhos explicitos dos testes e da documentacao foram atualizados, sem alterar o executor.

## ADR-023 — JSONC para fixtures comentados

- **Data:** 23/09/2026
- **Estado:** Aceita
- **Contexto:** Os cenarios reais precisam explicar escolhas de dados sem perder a legibilidade; JSON estrito nao permite comentarios.
- **Decisao:** Ler `.jsonc` com comentarios de linha/bloco e virgulas finais, mantendo `.json` estrito. A descoberta prefere `.jsonc` quando ambos estao no mesmo diretorio, sem mudar a prioridade do diretorio mais proximo.
- **Consequencias:** Os cenarios podem ser comentados sem dependencias externas; fixtures JSON antigos continuam funcionando.

## ADR-024 — Suite propria sem dependencias no corpus externo

- **Data:** 23/09/2026
- **Estado:** Aceita
- **Contexto:** Testes do TestLab liam `.prw` e fixtures do projeto `desafios-aprendizado`; testes de `TRNSOL02.prw` ficavam ignorados porque o fonte nao existe no corpus atual.
- **Decisao:** Manter testes unitarios e fixtures locais no TestLab; transferir os testes de integracao dos desafios para `desafios-aprendizado/tests` e retirar testes obsoletos que exigiam `TRNSOL02.prw`.
- **Consequencias:** A suite do TestLab roda independentemente do projeto dos desafios; as integracoes reais continuam testaveis no projeto que possui os fontes.

## ADR-025 — Perfil de nomes delegado ao LivrePL

- **Data:** 23/09/2026
- **Estado:** Aceita
- **Atualizacao:** o padrao mudou para `legacy10` em 31/12/2026 (ADR-083).
- **Contexto:** O limite historico de dez caracteres afeta a identidade de simbolos, nao apenas a camada simulada do Protheus.
- **Decisao:** Expor `--name-profile modern|legacy10` em validacao e execucao e delegar a politica ao LivrePL. A validacao semantica do TestLab usa a mesma chave normalizada, incluindo funcoes de fixture.
- **Consequencias:** Nao ha regras de truncamento independentes nos dois projetos; o padrao moderno preserva a compatibilidade existente.

## ADR-026 — PRIVATE na validacao semantica

- **Data:** 23/09/2026
- **Estado:** Aceita
- **Contexto:** Fontes MVC declaram `PRIVATE` na entrada e a consultam em funcoes auxiliares. A verificacao isolada por funcao acusa falso positivo e aponta a primeira ocorrencia do nome, nao a leitura.
- **Decisao:** Considerar nomes `PRIVATE` declarados em qualquer fonte carregado como potencialmente visiveis entre funcoes na analise estatica. Manter `LOCAL` restrito a sua funcao. A disponibilidade efetiva de `PRIVATE` continua sendo verificada em tempo de execucao pelo escopo dinamico do LivrePL. Usar a linha do no da AST para localizar erros semanticos.
- **Consequencias:** `-validate` nao garante que uma rota runtime tenha inicializado a `PRIVATE`; em compensacao, nao bloqueia codigo AdvPL valido com escopo dinamico.

## ADR-027 — Validacoes MVC ligadas ao fonte e a fixture

- **Data:** 23/09/2026
- **Estado:** Aceita
- **Contexto:** O browse headless nao executa automaticamente `MenuDef` ou `ModelDef`, entao `VIEWDEF` com nome de modulo inexistente e `SetPrimaryKey` com campo ausente podiam passar em `-run`.
- **Decisao:** Validar estaticamente acoes literais `VIEWDEF.<modulo>` de `ADD OPTION` contra as `User Function` carregadas, e campos literais de `SetPrimaryKey` contra o dicionario da fixture. Campos de chave calculados dinamicamente tambem serao verificados quando `SetPrimaryKey` for executado.
- **Consequencias:** `-validate` e `-run` falham cedo nesses erros, inclusive em funcoes MVC que a entrada nao chamou. A verificacao estatica nao pretende cobrir acoes ou chaves construidas dinamicamente.

## ADR-028 — Cenarios MVC nomeados com inclusao isolada

- **Data:** 23/09/2026
- **Estado:** Aceita
- **Contexto:** O browse headless nao exercitava o `bPost` de `MPFormModel`, e a validacao de inclusao precisava de entradas e expectativas reproduziveis.
- **Decisao:** Adicionar `cenariosMvc` a fixture JSONC e `--mvc-case` ao `-run`. Ao ativar o browse, chamar `ModelDef` no escopo da entrada, aplicar `dados` a um unico `AddFields`, executar o `bPost`, incluir somente em memoria quando ele aprovar e conferir `esperado.salvou`, `totalRegistros` e `registro` quando informados.
- **Consequencias:** Cada invocacao comeca dos registros originais. Nao ha escrita no fixture nem simulacao de UI, `ViewDef`, grid ou AppServer. Ausencia de `bPost`, modelo/campo desconhecido e divergencia de expectativa produzem falha explicita.

## ADR-029 — Validacao antecipada de IDs de submodelo MVC

- **Data:** 24/09/2026
- **Estado:** Aceita
- **Contexto:** `-run` sem cenario apenas abre o browse e nao chama `ModelDef`/`bPost`; um `GetValue('ZA1MASTE', ...)` incorreto passava, embora falhasse com `--mvc-case`.
- **Decisao:** Quando um fonte declara IDs literais em `AddFields`/`AddGrid`, conferir os primeiros argumentos literais de `GetValue` com dois argumentos contra esses IDs na analise semantica. Se houver declaracao de ID dinamico, nao presumir que o conjunto literal seja completo. Manter verificacao runtime para IDs dinamicos e fontes separados.
- **Consequencias:** `-validate` e `-run` apontam o typo na linha do `GetValue`, mesmo sem executar a pos-validacao. A analise estatica nao tenta inferir fluxos de dados nem IDs formados em tempo de execucao.

## ADR-030 — Ambiente headless e direcao para persistencia

- **Data:** 24/09/2026
- **Estado:** Aceita para ambiente; persistencia proposta, nao implementada
- **Contexto:** `EX1.prw` usa `PREPARE ENVIRONMENT`, inclui em ZA2 por `RecLock` e chama `Date()`, `xFilial()` e `Alert()`. O usuario tambem perguntou sobre guardar registros entre execucoes.
- **Decisao:** Adaptar os comandos de ambiente a builtins do TestLab, sem alterar o LivrePL. Empresa/filial vivem apenas no runtime; `Date()` le `DDATABASE` e `xFilial()` sem alias usa a area corrente. Para persistencia futura, preferir opt-in por arquivo de estado JSON separado, mantendo `advpl-testlab.jsonc` como fixture versionada imutavel.
- **Consequencias:** O EX1 executa e insere em memoria. Persistir diretamente em `registros` do JSONC nao e o padrao recomendado: alteraria a entrada do teste, seus comentarios/formatacao e a repetibilidade. A proposta de arquivo separado precisa definir carregamento, gravacao atomica, recuperacao de falhas e concorrencia antes de ser implementada.

## ADR-031 — Nome padrao do fixture `testlab.jsonc`

- **Data:** 24/09/2026
- **Estado:** Aceita
- **Contexto:** O nome `advpl-testlab.jsonc` repete o prefixo do projeto e o usuario pediu removê-lo.
- **Decisao:** Usar `testlab.jsonc` como nome canonico. Na descoberta automatica, preferir `testlab.jsonc` e `testlab.json` no diretorio mais proximo do fonte; manter `advpl-testlab.jsonc` e `advpl-testlab.json` como fallback legado.
- **Consequencias:** Fixtures versionados passam a usar o nome curto; comandos antigos com `--fixture` explicito continuam possiveis enquanto o arquivo existir. A compatibilidade de leitura nao implica manter copias duplicadas de fixtures.

## ADR-032 — Snapshot persistente opt-in em `state.json`

- **Data:** 24/09/2026
- **Estado:** Aceita
- **Contexto:** O usuario aprovou a separacao entre fixture e estado mutavel e escolheu o nome `state.json`. Inclusoes por `RecLock` e MVC1 devem sobreviver a outra execucao quando solicitadas.
- **Decisao:** `--persist` carrega `state.json` no diretorio da fixture, sobrepondo apenas os registros dos aliases declarados. Depois de execucao bem-sucedida, se os registros mudaram, grava snapshot versionado por arquivo temporario seguido de substituicao atomica. Sem a opcao, ignora o estado e preserva o comportamento deterministico anterior.
- **Consequencias:** `testlab.jsonc` nao muda; falha de parse/runtime ou expectativa MVC nao grava. Aliases desconhecidos e arquivo de estado invalido geram erro explicito. Gravacoes concorrentes no mesmo estado nao possuem lock nesta fase; executar em serie.

## ADR-033 — Primitivas ISAM em memoria

- **Data:** 24/09/2026
- **Estado:** Aceita
- **Contexto:** O usuario pediu suporte a navegacao, bloqueios, filtros, exclusao e commit para testar fontes AdvPL reais.
- **Decisao:** Implementar as chamadas sobre aliases do fixture, com recnos baseados em 1, exclusao logica e bloqueios locais ao interpretador. `DbOrderNickname(cApelido)` resolve `apelidosIndices` do fixture; `Select()` nao troca a area corrente. `DbCommit` e `DbCommitAll` nao gravam estado no meio da execucao; `--persist` continua fazendo snapshot somente apos sucesso.
- **Consequencias:** Os fluxos podem ser testados deterministicamente sem DBAccess. Nao se promete equivalencia de RDD, concorrencia, soft locks reais, SQL ou flush intermediario; essas limitacoes devem permanecer explicitas no README.

## ADR-034 — Numeracao deterministica de `GetSXENum`

- **Data:** 24/09/2026
- **Estado:** Aceita
- **Contexto:** `EX1.prw` passou a usar `GetSXENum("ZA2", "ZA2_COD")` e o fixture nao declara o tamanho do campo. Com `--persist`, o codigo precisa avancar entre execucoes.
- **Decisao:** Configurar `numeracao` por tabela e campo com `digitos` e `inicio`. Derivar o proximo codigo do maior valor numerico dos registros carregados, incluindo `state.json`, e reservar chamadas adicionais na mesma execucao.
- **Consequencias:** O caso de dois argumentos e deterministico e dispensa SXE/SXF. O simulador nao implementa reserva distribuida, `ConfirmSX8` ou `RollbackSX8`; sem registro salvo, o numero pode ser reutilizado na proxima execucao.

## ADR-036 — Ordem estrita de declaracoes no TestLab

- **Data:** 25/09/2026
- **Estado:** Aceita
- **Contexto:** O usuario quer detectar `LOCAL` declarado no meio da funcao e seguir a ordem `LOCAL`, `PRIVATE`, `PUBLIC`. A documentacao oficial da TOTVS informa que AdvPL nao exige declaracoes no inicio; portanto, a ordem solicitada e uma convencao de projeto, nao sintaxe universal.
- **Decisao:** Validar por funcao/metodo que `LOCAL`/`STATIC`, `PRIVATE` e `PUBLIC` aparecam nessa sequencia, somente antes do primeiro comando executavel. O LivrePL preserva a linha dos nos `VarDecl`, mas nao impoe essa restricao ao seu parser geral.
- **Consequencias:** `-validate` e `-run` do TestLab rejeitam declaracoes tardias ou invertidas com `SemanticError` localizado. Um teste de integracao com `LOCAL` tardio foi atualizado sem alterar a logica. Suítes: TestLab 94, LivrePL 55, desafios-aprendizado 33 casos aprovados. A CLI `-validate tests/fixtures/declaration_out_of_order.prw` retorna erro na linha 3, coluna 5.

- Teste de aceite da CLI: saida `000007`.
- Cinco testes automatizados executados e aprovados.
- Nove testes automatizados executados e aprovados apos incorporar os primeiros casos reais.
- Treze testes automatizados executados e aprovados apos migrar o schema JSON.
- Dezesseis testes automatizados executados e aprovados com o executor de `TRNSOL02.prw`.
- Trinta e tres testes automatizados executados e aprovados com o `TRNSOL02.prw` integral pelo interpretador.
- Dois testes de regressao adicionados para coordenadas e cor do diagnostico; a suite passa a ter trinta e cinco casos.
- Um teste semantico adicional eleva a suite para trinta e seis casos aprovados.
- Dois testes adicionais cobrem funcao inexistente e funcao simulada, totalizando trinta e oito casos aprovados.
- Seis testes adicionais cobrem `usePrw` e `ENVEMAIL`, totalizando quarenta e quatro casos.
- Quatro testes adicionais cobrem validacao, eventos e CLI do `NOTIFSOL`, totalizando quarenta e oito casos (nove ignorados sem o antigo `TRNSOL02`).
- Regressao do LivrePL aprovada com `exemplos/ola.prw`, `exemplos/todas-etapas.prw` e `interpreter.py`.

---

## ADR-038 — Validar funcoes de usuario referenciadas por menus

- **Data:** 25/09/2026
- **Contexto:** Remover `User Function Z04CAN()` do projeto real deixava `ADD OPTION ... ACTION 'U_Z04CAN'` sem destino, mas `-validate` aceitava o fonte porque a acao e uma string e a verificacao de menu cobria apenas `VIEWDEF.*`.
- **Decisao:** Verificar acoes literais `U_<nome>` e `U_<nome>()` de `ADD OPTION` contra `User Function` carregadas por fonte/`usePrw` ou declaradas explicitamente em `funcoes` do fixture. Exigir tipo `USER`, nao aceitar apenas `Static Function` homonima. Usar a politica de nomes moderna/legada e apontar a linha da acao.
- **Consequencias:** `-validate` e `-run` falham cedo para referencias quebradas, mesmo que o menu nao seja aberto na execucao headless. Acoes montadas dinamicamente continuam fora da verificacao estatica. O fonte alterado do usuario nao e restaurado pelo TestLab.

## ADR-039 — Respeitar escopo de funcoes estaticas no grafo usePrw

- **Data:** 25/09/2026
- **Contexto:** O executor ja percorria `//usePrw` recursivamente, mas `compile_sources` oferecia todas as funcoes carregadas como simbolos globais. Assim `TRNSOL01.prw` passava mesmo chamando `fMostraErros()` declarada como `Static Function` em `UTILS.prw`. A [documentacao TOTVS de FUNCTION](https://tdn.totvs.com/display/framework/FUNCTION) limita a visibilidade estatica ao mesmo `.prw`.
- **Decisao:** Na validacao de cada unidade, expor de outros fontes somente `Function` publica e `User Function`; manter `Static Function` visivel apenas no arquivo que a declara. Quando uma chamada encontra uma `Static` em outro arquivo, apontar o chamador e informar o arquivo de origem. Preservar a descoberta recursiva e o acesso a `PRIVATE` dinamica.
- **Consequencias:** A raiz falha ao validar uma dependencia com chamada estaticamente inacessivel, mesmo se sua entrada nao percorrer aquele ramo. Fontes existentes que dependiam do falso positivo precisam mover o auxiliar ao mesmo `.prw` ou expor uma interface publica explicita. O TestLab nao altera automaticamente os fontes do usuario.

## ADR-040 — Compilar o grafo usePrw por TDS-CLI, sob comando explicito

- **Data:** 27/09/2026
- **Contexto:** `-validate` percorre dependencias localmente, mas nao altera o RPO. O usuario precisava recompilar varios `.prw` com Ctrl+F9 no VS Code. A TOTVS oferece `advpls.exe cli` com `action=compile` e `programList`.
- **Decisao:** Adicionar `-compile` separado de `-run`/`-validate`, com ordem recursiva dependencias-primeiro, `--dry-run` e `--compile-order` para migracoes em RPO antigo. Exigir arquivo privado de autenticacao e pastas de include; usar script/lista temporarios CP1252 e o TDS-CLI oficial. Nao acessar configuracao secreta do VS Code nem remover objetos do RPO.
- **Consequencias:** A compilacao passa a ser possivel em uma unica chamada, sem tentar simular o compilador TOTVS. A integracao no AppServer real depende de configuracao/permissoes do usuario e ainda precisa de teste externo. Ver `fase-compilacao-rpo.md`.

## ADR-041 — Remover o suporte de depuracao DAP/VS Code

- **Data:** 27/09/2026
- **Estado:** Aceita
- **Contexto:** O depurador DAP e a extensao local do VS Code deixaram de ser necessarios ao fluxo do projeto.
- **Decisao:** Remover o adaptador DAP, o runtime de pausa, a extensao, as fixtures e testes exclusivos de depuracao, bem como a FAQ e a documentacao da fase.
- **Consequencias:** O TestLab mantem somente as interfaces suportadas de execucao, validacao e compilacao recursiva para RPO. Integracoes futuras de depuracao deverao ser propostas como nova fase, com implementacao e documentacao proprias.

## ADR-042 — `ConOut` como saida textual headless

- **Data:** 28/09/2026
- **Estado:** Aceita
- **Contexto:** `EX2.prw` usa `ConOut("Apagou")` depois da exclusao logica do registro, mas a validacao semantica rejeitava a chamada por nao haver builtin correspondente.
- **Decisao:** Registrar `ConOut` na camada do TestLab. A funcao exige um argumento, converte seu valor para texto, escreve uma linha no `stdout` e retorna `NIL`.
- **Consequencias:** Fontes que usam o log simples validam e executam sem AppServer. A simulacao nao reproduz console remoto, arquivo de log ou niveis de rastreamento do Protheus.

## ADR-043 — Colunas calculadas de SetFields no browse headless

- **Data:** 05/10/2026
- **Contexto:** Depois de corrigir no LivrePL a continuacao `; // comentario`, TRNSOL01 validava, mas sua entrada falhava em `FWMBrowse:SetFields`.
- **Decisao:** Aceitar arrays de colunas com titulo e code block; avaliar os blocos para cada registro e acrescentar as colunas calculadas a exibicao textual existente. Restaurar alias corrente e posicao mesmo quando o bloco falha.
- **Limites:** Metadados de tipo, mascara e dimensoes sao recebidos, mas nao reproduzem a formatacao da interface ou as regras de visibilidade SX3. Banco e envio SMTP continuam simulados.
- **Validacao:** Testes proprios verificam valores por registro, preservacao das colunas originais, restauracao de area e erro em definicoes invalidas. Passaram 107 testes do TestLab e 33 da suite de integracao (25 do desafio1), alem da entrada TRNSOL01 pela CLI. Os 60 testes e os tres exemplos de regressao do LivrePL tambem passaram.

## ADR-044 — Herdar utilitarios da linguagem e usar datas tipadas

- **Data:** 05/10/2026
- **Contexto:** Utilitarios como Date, Chr e AClone estavam definidos somente no TestLab; datas eram strings, sem ValType D nem aritmetica de datas.
- **Decisao:** Centralizar 21 utilitarios no LivrePL e remover as implementacoes puras duplicadas do TestLab. Conservar overrides do relogio e dos arquivos para os fixtures e da saida de Alert. Converter DDATABASE e campos D para AdvPLDate; persistir ISO/null em state.json e hidratar o tipo na reabertura.
- **Consequencias:** A simulacao usa os mesmos utilitarios do interpretador. Framework Protheus, RDD, MVC, SMTP, dialogos e dicionario continuam na camada do TestLab. Registros inspecionados diretamente em memoria agora contem valores de data; o fixture no disco permanece imutavel. Objetos de browse/statement usam a base AdvPLObject para ValType/FreeObj.
- **Validacao:** Testes novos verificam heranca sem sobrescritas, relogio determinista, tipo dos campos e persistencia de datas. A suite existente do desafio1 permanece coberta.
- **Resultado:** Passaram 110 testes do TestLab, 88 do LivrePL e 33 de integracao. TRNSOL01 validou 24 funcoes e executou o browse pela CLI.

*Ultima atualizacao: 05/10/2026*

## ADR-045 — AdvPLab e inicializacao de projetos

- **Data:** 09/10/2026
- **Contexto:** Simplificar o nome da ferramenta e iniciar a configuracao diretamente na pasta de um projeto AdvPL.
- **Decisao:** Renomear o pacote e a CLI principal para advplab; preservar advpl-testlab como alias. --init cria testlab.jsonc UTF-8 comentado, com as sete secoes canonicas vazias, por abertura exclusiva, sem sobrescrever arquivos existentes. Nomes de fixtures e pasta do checkout permanecem compativeis com os projetos irmaos.
- **Validacao:** 113 testes passaram, incluindo criacao no diretorio atual, leitura pelo Fixture, execucao de um PRW, preservacao de arquivo existente e rejeicao de opcoes incompativeis. Exemplo getmv executado pela CLI.

## ADR-046 — Gerar projeto MVC tipo 1

- **Data:** 22/10/2026
- **Decisao:** --mvc1 gera ALIASMVC.prw e testlab.jsonc na pasta atual; --table define um alias de tres caracteres (padrao ZA1). Fonte com browse, menu, modelo e view baseado no exemplo MVC1 existente; fixture com campos de exemplo e cenario incluir-registro. Nao inferir o dicionario SX3 real. Preservar arquivos existentes e remover apenas arquivos novos em caso de erro de escrita.
- **Validacao:** 118 testes aprovados, incluindo geracao customizada/padrao, validacao e inclusao com persistencia, fixture imutavel, conflitos, alias invalido e falha de gravacao. Sem alteracoes no interpretador LivrePL.

## ADR-047 — mock.json como arquivo padrao

- **Data:** 22/10/2026
- **Decisao:** Substituir o nome padrao por mock.json em --init, --mvc1, descoberta, mensagens, testes e documentacao atual. Gerar JSON estrito sem comentarios. Manter a leitura dos nomes antigos como fallback para projetos existentes e preservar o historico das ADRs anteriores. O fixture mais proximo prevalece; mock.json tem prioridade dentro da mesma pasta.
- **Validacao:** Geracao inicial e MVC1 lidas por json.loads; execucao e inclusao com persistencia verificadas; testes de prioridade local, diretorio mais proximo e fallback legado.

## ADR-048 — Fontes MVC1 em subdiretorio

- **Data:** 22/10/2026
- **Decisao:** --mvc1 cria Fontes/ALIASMVC.prw e mantem mock.json na raiz. Criar Fontes quando necessario e preservar seu conteudo existente. Mostrar caminhos relativos completos nas instrucoes da CLI. Em falha de escrita, remover apenas arquivos e diretorio criados pela geracao.
- **Validacao:** 121 testes aprovados, incluindo descoberta do mock na raiz, inclusao com persistencia, Fontes preexistente e conflito com arquivo chamado Fontes. CLI instalada gerou, validou e executou Fontes/ZA4MVC.prw com o cenario incluir-registro.

## ADR-049 — Comentarios no mock.json

- **Data:** 22/10/2026
- **Decisao:** Manter o nome mock.json e restaurar comentarios explicativos em --init e --mvc1. O carregador aceita JSONC para esse nome especifico e para .jsonc; os demais arquivos .json permanecem estritos. Esta decisao substitui a exigencia de JSON estrito da ADR-047 para mock.json.
- **Validacao:** 122 testes aprovados; comandos instalados geraram comentarios nos dois modos e executaram o cenario MVC1. Testes verificam comentarios, virgulas finais e rejeicao de comentarios nos demais .json.

## ADR-050 — Extensao mock.jsonc

- **Data:** 22/10/2026
- **Decisao:** O nome solicitado e mock.jsonc. Atualizar geracao, mensagens, testes e documentacao para essa extensao, preservando comentarios. Descoberta prioriza mock.jsonc e mantem mock.json e nomes anteriores como fallback. Substitui o nome definido nas ADRs 047 e 049.
- **Validacao:** Suite completa e comandos instalados de geracao e inclusao MVC1; prioridade de mock.jsonc sobre mock.json na mesma pasta.

## ADR-051 — README do projeto MVC1 gerado

- **Data:** 22/10/2026
- **Decisao:** Gerar README.md junto de mock.jsonc e Fontes/ALIASMVC.prw. Documentar tabela, estrutura, validacao, execucao, inclusao, persistencia, ajuste de campos e limites. Incluir README na verificacao de conflitos e na limpeza de arquivos novos em falhas de gravacao.
- **Validacao:** 124 testes aprovados, incluindo execucao dos comandos sem persistencia documentados no README, preservacao de README existente e rollback em falha de escrita do README. CLI instalada verificada com tabela ZA4.

## ADR-052 — Reutilizar sessao autenticada do VS Code

- **Data:** 27/10/2026
- **Decisao:** Tornar --tds-config opcional. Leitura de ~/.totvsls/servers.json, servidor conectado e token por ambiente; inicializar processo LSP e usar reconnect antes de compilation, conforme extensao oficial. Includes salvos por padrao. Separar token de sessao da autorizacao de compilacao e verificar ambiente devolvido. Nao gravar tokens/JSON nem desconectar a sessao do usuario. Preservar a alternativa INI. Corrigir descoberta do binario por plataforma.
- **Validacao:** 136 testes proprios aprovados, incluindo subprocesso LSP simulado e dry-run. Nenhuma compilacao real. Inicializacao LSP do advpls instalado validada com espera de 60s, sem AppServer; esperas menores de 10/15s expiravam. Reconexao e compilacao real permanecem pendentes e documentadas.

## ADR-053 — Preview textual do browse

- **Data:** 28/10/2026
- **Decisao:** --preview separado de -run renderiza o primeiro browse no terminal com os dados locais. Coletar titulo, acoes e colunas do runtime, completar metadados com o mock e parar a execucao apos Activate. Nao executar acoes ou comandos posteriores, nao persistir e nao conectar ao RPO. Manter o modo -run existente.
- **Validacao:** Suite propria com casos de preview, exemplo ficticio completo, fonte de controle-patrimonio com mock vazio e regressao basica do LivrePL. Nenhuma alteracao no projeto AdvPL do usuario ou no banco real.

## ADR-054 — Skill Monasteiro e higiene Git no projeto MVC1

- **Data:** 05/11/2026
- **Contexto:** Projetos novos precisam orientar agentes com os padroes AdvPL ja comprovados e evitar que artefatos binarios da extensao sejam versionados.
- **Decisao:** `--mvc1` gera `.agents/skills/monasteiro/SKILL.md`, `AGENTS.md` e `.gitignore` junto dos artefatos existentes. A skill cobre fonte/mock sincronizados, indices, `Posicione`, `SetFields`, dependencias `usePrw`, encoding, validacao, preview, cenarios e compilacao. O README gerado ensina a instalacao em `~/.codex/skills/monasteiro`. O `.gitignore` exclui `state.json`, `.vscode/.advpl/` e `.vscode/advpl/`, sem ignorar toda a pasta `.vscode`.
- **Consequencias:** O projeto funciona com a orientacao local mesmo sem instalacao global. Conflitos em qualquer arquivo novo interrompem a geracao antes da escrita; falhas removem apenas artefatos e diretorios criados pelo comando.

## ADR-055 — CI de pull request e skill do AdvPLab

- **Data:** 05/11/2026
- **Contexto:** A suite depende da base de linguagem do LivrePL, mas um runner limpo nao possui o checkout irmao existente na maquina de desenvolvimento. Agentes tambem precisam distinguir recursos da linguagem de simulacoes Protheus.
- **Decisao:** Pull requests fazem checkout explicito de AdvPLab e LivrePL, instalam ambos em modo editavel e executam a suite propria em Python 3.10 e 3.12. A skill `.agents/skills/advplab/SKILL.md` e `AGENTS.md` registram o limite arquitetural, o fluxo de validacao e a politica de documentacao.
- **Documentacao:** Mudancas novas atualizam `docs/`. O README permanece uma entrada publica e portatil; detalhes de implementacao, decisoes, caminhos locais, tokens e configuracao da maquina ficam fora dele.
- **Limite:** O CI nao conecta ao VS Code, TDS, AppServer ou RPO e nao comprova compilacao real.
- **Validacao local:** Skill aprovada pelo validador do Codex, workflow lido como YAML e 160 testes executados em ambiente virtual com instalacoes editaveis de AdvPLab e LivrePL.

## ADR-056 — Metadados locais nos mocks gerados

- **Data:** 05/11/2026
- **Contexto:** Projetos reais repetem valores de usuario, data, hora e diretorio para validar fontes sem conexao com o Protheus. Um mock novo com essas secoes vazias produz erros evitaveis, como funcao externa desconhecida ao usar `FwGetUserName`.
- **Decisao:** `--init` e `--mvc1` passam a gerar `FwGetUserName` em `funcoes` e `DDATABASE`, `TIME` e `CUSERLOCAL` em `ambiente`, com valores locais deterministas e substituiveis. A geracao nao le usuario autenticado, relogio, diretorios ou servidores da maquina.
- **Limite:** `UsrRetMail`, SMTP, respostas de dialogo, `PARAMIXB`, `AHEADER`, `ACOLS` e resultados de bloqueio permanecem fora do padrao porque sua forma ou resultado depende do fonte e do cenario.
- **Validacao:** Testes de `--init` executam um fonte que chama `FwGetUserName`; testes do scaffold MVC1 verificam os quatro valores gerados. A suite completa e a geracao real em diretorio temporario fecham a validacao.

## ADR-057 — Interface de argumentos compativel com o LivrePL

- **Data:** 06/11/2026
- **Contexto:** O LivrePL usa fonte e funcao como posicionais e oferece `--arg` textual, enquanto o AdvPLab exigia `--entry` e `--args-json`. O mesmo comando simples nao funcionava nas duas CLIs.
- **Decisao:** `advplab --run ARQUIVO.PRW FUNCAO --arg TEXTO` passa a aceitar funcao posicional e `--arg` repetivel. `--entry` e `--args-json` continuam suportados. Misturar as duas formas de entrada ou de argumentos produz erro explicito.
- **Compatibilidade:** O LivrePL aceita `--run` como alias opcional antes do caminho, preservando sua sintaxe posicional original. Ambos aceitam caminhos relativos em subdiretorios.
- **Validacao:** Testes executam `Fontes/Utils.prw` com `Soma --arg 2` nas duas CLIs, cobrem conflitos de opcoes no AdvPLab e verificam que o README dos projetos MVC1 novos explica as formas textual e JSON tipada.

## ADR-058 — Diagnostico da CLI global na skill Monasteiro

- **Data:** 06/11/2026
- **Contexto:** Uma suite executada pelo checkout pode passar enquanto o comando global no `PATH` ainda aponta para uma copia antiga instalada pelo pipx.
- **Decisao:** A skill Monasteiro gerada orienta a localizar `livrepl` e `advplab`, conferir o interpretador do script, reinstalar explicitamente o checkout correto em modo editavel quando necessario e repetir o comando original no diretorio do projeto.
- **Limite:** A orientacao nao presume caminhos absolutos nem atualiza instalacoes automaticamente. O agente deve identificar a origem antes de modificar o ambiente do usuario.
- **Validacao:** O teste do scaffold exige que a skill gerada contenha os comandos de diagnostico, reinstalacao pipx e repeticao do caso real.


## ADR-059 — Instalacao isolada com pipx sob PEP 668

- **Data:** 17/11/2026
- **Contexto:** Ubuntu e Debian recentes rejeitam `python -m pip install -e .` fora de ambiente virtual com `externally-managed-environment`.
- **Decisao:** A instalacao publica de LivrePL e AdvPLab usa `pipx install --editable .`; atualizacoes usam `pipx install --force --editable .`. `python -m pip install -e .` permanece somente dentro de uma venv ativa.
- **Seguranca:** Nao recomendar `sudo pip` nem `--break-system-packages`, evitando alterar o Python gerenciado pelo sistema operacional.
- **Validacao:** Teste documental exige pipx, a orientacao PEP 668 e a ausencia do comando pip editavel fora da secao de venv.
- **Correcao de integracao:** O caminho irmao do LivrePL e acrescentado ao fim de `sys.path`, preservando modulos homonimos do AdvPLab, como `diagnostics.py`; teste dedicado verifica a origem dos imports.


## ADR-060 — Mascote versionado no README

- **Data:** 17/11/2026
- **Contexto:** O usuario forneceu uma imagem para identificar visualmente o AdvPLab. O anexo original estava fora do repositorio e nao seria renderizado por leitores do GitHub.
- **Decisao:** Copiar o PNG sem alteracao para `docs/assets/advplab-mascot.png` e referencia-lo no topo do README com texto alternativo e largura de 320 pixels.
- **Validacao:** Conferir assinatura PNG, dimensoes, igualdade SHA-256 com o arquivo fornecido e existencia do caminho relativo usado pelo README.


## ADR-061 — Abertura publica do README sem fases internas

- **Data:** 17/11/2026
- **Contexto:** A abertura do README expunha fases de desenvolvimento, nomes do corpus e referencias a decisoes internas antes de explicar o produto atual.
- **Decisao:** Substituir `Estado atual` por `Recursos principais`, descritos como comportamentos observaveis. Historico, fases, corpus e migracoes permanecem somente em `docs/`.
- **Validacao:** Teste documental rejeita cabecalho `Estado atual`, marcadores `Fase N` e expressoes de marco interno na abertura publica.


## ADR-062 — Operacoes suportadas comentadas em cenariosMvc

- **Data:** 17/11/2026
- **Contexto:** Os mocks gerados nao explicavam quais valores eram validos em `cenariosMvc[].operacao`, levando a expectativa de alteracao ou exclusao ainda nao implementadas.
- **Decisao:** `--init` passa a gerar `cenariosMvc: []` e ambos os geradores adicionam o comentario `Operacoes suportadas no campo "operacao": "incluir"`. README e skill Monasteiro repetem o limite observavel.
- **Validacao:** Testes verificam a secao e o comentario nos dois JSONC gerados, alem da orientacao na skill distribuida.

## ADR-063 — SuperGetMV sobre os parametros do fixture

- **Data:** 26/11/2026
- **Contexto:** O agente do DGB Knowledge Hub gerou `SuperGetMV("MV_ZDESC", .F., 0)` e o AdvPLab respondeu `Função 'SuperGetMV' não encontrada`; o agente trocou por `GetMV` só para conseguir testar.
- **Decisao:** `SuperGetMV(cParam, lHelp, uPadrao, cFilial)` le a mesma secao `parametros` do `GetMV`. Sem o parametro, devolve `uPadrao` (inclusive `NIL` explicito); sem `uPadrao`, `AdvPLRuntimeError` com o nome da funcao, mantendo a decisao do `GetMV` de nao esconder fixture incompleto. `lHelp` (logico ou NIL) e `cFilial` (texto ou NIL) sao validados e ignorados: o fixture nao separa parametros por filial e o modo headless nao exibe help.
- **Relacionado:** o comando `Default`, usado no mesmo fonte, foi implementado no LivrePL (linguagem). No AdvPLab ele segue a regra de declaracoes antes dos comandos.
- **Validacao:** `SuperGetMVTests` em `tests/test_getmv.py` (leitura, padrao, ausencia sem padrao, argumentos invalidos, fonte `ZDESCONTO` com `Default`) e CLI com mock com e sem `MV_ZDESC`.


## ADR-064 — APIs REST TLPP e cliente FWRest simulados na fronteira do fonte

- **Data:** 26/11/2026
- **Contexto:** O Eliezer pediu suporte a testar codigo de API, citando o GAP013 (rotas `@Post` com `oRest` e cliente `FWRest`). O AdvPLab tratava `@Post(...)` como controle de tela e nao conhecia `oRest`, `JsonObject`, `Try/Catch` nem `FWRest`.
- **Decisao:** Sintaxe e `JsonObject` ficam no LivrePL (linguagem e classe nativa do AppServer). O AdvPLab simula so o que o Protheus/AppServer fornece ao fonte: `oRest` por requisicao (`cenariosApi`, rota escolhida pela anotacao e pelo caminho) e `FWRest` com respostas declaradas (`respostasHttp`). Nao ha servidor HTTP nem rede. A semantica segue o TDN: `setResponse` concatena, `setFault` forca 500, `FWRest` aceita 200-201 (200-299 com `SetLegacySuccess(.F.)`), `SetChkStatus(.F.)` devolve `.T.` com qualquer resposta, `GetHTTPCode` e texto. Chamada `FWRest` sem resposta configurada e erro, para nao esconder mock incompleto.
- **Consequencias:** `-validate` passa a aceitar `.tlpp` com anotacoes e a rejeitar rotas duplicadas. `WSRESTFUL`, `HttpGet`/`HttpPost`, autenticacao e configuracao do servidor continuam fora.
- **Validacao:** `tests/test_rest_api.py` (servidor, cliente, mocks e gerador) e os fontes reais do GAP013 em diretorio temporario.

## ADR-065 — Passagem por referencia preservada e `If (` no inicio da linha

- **Data:** 26/11/2026
- **Contexto:** O adaptador de linhas removia o `@` dos argumentos, herdado de quando o LivrePL nao suportava referencia; `U_G13Valid(..., @aErros, @oEntrada)` perdia o objeto preenchido. Tambem trocava todo `If(` por `IIf(`, quebrando `If (n := x) > 0`.
- **Decisao:** Manter o `@` (o LivrePL ja propaga a alteracao) e so converter `If(` em `IIf(` quando ha codigo antes dele na linha. Funcoes nativas simuladas continuam recusando argumentos `@`.
- **Validacao:** suite completa sem regressao e testes de referencia entre funcoes de usuario e de `If` com atribuicao.

## ADR-066 — JSON e referencias em `funcoes` do mock

- **Data:** 26/11/2026
- **Contexto:** Rotinas de API devolvem status e preenchem objetos por referencia (`U_UGAP013P(oEnvio, @aErros, @oPedido)`); o mock so devolvia um valor fixo.
- **Decisao:** Valor objeto em `funcoes` vira `JsonObject`. A forma `{"retorno": x, "referencias": {"N": y}}` (somente essas chaves) grava `y` no argumento N, que precisa ter sido passado com `@`; caso contrario, erro explicito.
- **Validacao:** testes de retorno JSON, referencia preenchida e referencia sem `@`.

## ADR-067 — Gerador `--api`

- **Data:** 26/11/2026
- **Contexto:** O Eliezer pediu uma opcao para gerar codigo de API, como o `--mvc1`.
- **Decisao:** `--api [--table ALIAS]` gera uma API REST TLPP com CRUD da tabela (GET lista, GET/PUT/DELETE por codigo, POST) com respostas JSON e erros 400/404/409, um cliente `FWRest` e um mock com oito cenarios e uma resposta HTTP. Reaproveita AGENTS, `.gitignore` e a skill Monasteiro, que ganhou a secao de APIs. Mesmas regras do `--mvc1`: sem sobrescrever, sem opcoes de execucao, remocao do que foi criado em falha.
- **Nome:** a opcao nasceu como `--api1`; no mesmo dia o Eliezer pediu o nome `--api`, que ficou como o unico aceito.
- **Validacao:** projeto gerado valida (11 funcoes), passa 8/8 cenarios com `--api-all`, o cliente devolve 1 registro e a persistencia encadeia inclusao e listagem.

## ADR-068 — `--init` preenche o mock a partir dos fontes da pasta

- **Data:** 26/11/2026
- **Contexto:** O `--init` criava um modelo fixo com as secoes vazias. O Eliezer pediu que o mock gerado venha com o maximo de dados por padrao. No GAP013, montar o mock a mao exigiu localizar tabelas, campos, `U_` de outros arquivos, `PARAMIXB`, dialogos e chamadas `FWRest`.
- **Decisao:** `mock_scan.py` le os fontes da pasta e subpastas (ate 500, sem pastas ocultas, `.venv`, `node_modules`, `build` e `dist`) e o `--init` grava um mock com parametros, tabelas, campos e registro modelo, funcoes que faltam, ambiente, dialogos, `MsgYesNo`, cenarios de API e respostas HTTP. Sem fontes, o modelo antigo continua igual.
- **Leitura textual:** expressoes regulares sobre o fonte sem comentarios, nao o parser do LivrePL, para tambem cobrir fontes que o AdvPLab ainda nao interpreta (BeginSql, MSExecAuto). Uma funcao so e listada se nao estiver nos fontes carregados com aquele fonte (ele e o grafo `//usePrw`) nem nos builtins do AdvPLab, comparados diretamente com o runtime. Funcoes chamadas dentro de `ALIAS->(...)`, que o AdvPLab simula nesse contexto, ficam de fora.
- **Valores modelo:** texto vazio, zero para campos de quantidade e valor, `null` para retornos, `.T.` para `MsgYesNo` e para o botao de confirmar. Assim o mock valida e executa os fontes de imediato, e os comentarios indicam o que ajustar. Tipos de campo sao estimados pelo nome (`N` ou `C`).
- **Validacao:** com o mock gerado e sem ajuste, cinco dos sete fontes do GAP013 validam (os outros dois param em `BeginSql`), os dois cenarios de API e os pontos de entrada executam, e `G13TExec(1)` faz o POST simulado. O mock gerado carrega nas 31 pastas de fontes do workspace. Tres testes em `tests/test_mock_scan.py`.

## ADR-069 — SQL executado sobre as tabelas do mock

- **Data:** 26/11/2026
- **Contexto:** O Eliezer pediu a validacao integral do GAP013 sem alterar o codigo. `UGAP013C`, `UGAP013P` e `UGAP013F` usam `BeginSql` e `TCGenQry`, e a gravacao do pedido so se confirma por uma consulta seguinte.
- **Decisao:** executar o SQL num SQLite em memoria montado a cada consulta com o estado atual das tabelas do mock, em vez de exigir resultados prontos por consulta. O bloco `BeginSql` vira uma chamada interna na adaptacao de linhas (numeros de linha mantidos); `%exp%` e `%xfilial%` viram parametros vinculados; colunas texto usam `COLLATE RTRIM` (comparacao do SQL Server com espacos a direita); datas vao como `AAAAMMDD`.
- **Alternativa descartada:** `consultas` com registros prontos por consulta: nao testa o `WHERE` e exige prever o resultado de cada consulta, inclusive as que dependem de gravacoes da propria execucao.
- **Limite:** dialeto do SQLite com adaptacoes pontuais de T-SQL; funcoes de um banco especifico geram erro com a consulta.

## ADR-070 — MATA410 simulada no `MSExecAuto`

- **Data:** 26/11/2026
- **Decisao:** `MSExecAuto` avalia o bloco; `MATA410` grava SC5/SC6 em memoria (3, 4 com `LINPOS`/`AUTDELETA`, 5), confere dicionario e cadastros presentes no mock, preenche `C6_CF` pela TES (6 no lugar de 5 entre UFs diferentes) e, na recusa, liga `lMsErroAuto` e preenche `GetAutoGRLog`. `funcoes` com `{"MATA410": {"erro": [...]}}` forca a recusa. Gatilhos e calculo fiscal ficam fora e estao documentados.

## ADR-071 — Dicionario e campos caractere com tamanho

- **Data:** 26/11/2026
- **Decisao:** `campos` aceita `tamanho` e `decimais`; `TamSX3`, `AvKey` e `DbStruct` os usam (`TamSX3` sem tamanho falha dizendo o que declarar). O campo caractere lido do alias vem completado com espacos ate o tamanho, como no banco: o GAP013 grava `Left(cMotivo, Len(SC5->C5_XMOTVLF))`, que dava texto vazio com o valor curto do mock. `xFilial` passou a procurar `C5_FILIAL` (prefixo sem o S) e aceita `compartilhamento` C/E. Indice 1 padrao para tabelas comuns quando o mock nao declara `indices`.

## ADR-072 — User Functions carregadas da pasta do projeto

- **Data:** 26/11/2026
- **Contexto:** No Protheus todos os fontes estao no RPO; o GAP013 chama `U_UGAP013C`, `U_UGAP013P` e `U_UGAP013F` de outros arquivos sem `//usePrw`, e `usePrw` nao aceita `.tlpp`.
- **Decisao:** `-run` e `-validate` procuram as `U_` ausentes nos fontes da pasta do projeto (a do mock, com subpastas, ate 500 fontes) e carregam os arquivos que as definem, informando em `[PROJETO]`. Uma `U_` em `funcoes` prevalece sobre o fonte; `Static Function` continua restrita ao arquivo. O `--init` deixou de listar essas `U_` em `funcoes`.

## ADR-073 — `ALIAS->(expr)` avaliado inteiro no alias

- **Data:** 26/11/2026
- **Contexto:** `UFATE007` usa `(cAlias)->(FieldGet(FieldPos(aMapa[n][1])))`. O adaptador so aceitava um metodo sem argumentos no alias dinamico, e no alias fixo avaliava os argumentos na area corrente.
- **Decisao:** `ALIAS->(expr)` e `(cAlias)->(expr)` viram `TestLabInAlias(alias, {|| expr})`: o bloco roda com o alias selecionado e a area anterior volta (salvo quando a propria expressao fecha o alias corrente). O recorte usa parenteses balanceados, nao expressao regular. Funcoes de area que so existiam nesse caminho viraram builtins sobre a area corrente.

## ADR-074 — `R_E_C_N_O_` estavel e chave de indice com tamanho

- **Data:** 26/11/2026
- **Decisao:** o numero do registro fica num mapa do alias (fora do registro, para nao aparecer nos dados nem no `state.json`), refeito na copia do snapshot de transacao. `RecNo`/`DbGoTo` e as travas de `RecLock` usam esse numero, que nao muda com `DbSetOrder`. `DbSeek` e a ordenacao montam a chave como o banco (caractere completado ate `tamanho`): `UFATE07C` busca com `PadR` e nao encontrava nada com os valores curtos do mock.

## ADR-075 — Transacao como bloco da linguagem

- **Data:** 26/11/2026
- **Contexto:** `UFATE007` faz `DisarmTransaction()` + `Break` dentro de `Begin Transaction`. O advplab trocava cada linha por uma chamada solta; o `Break` subia como erro.
- **Decisao:** o LivrePL reconhece `BEGIN TRANSACTION ... END TRANSACTION` como bloco (o comando do Protheus abre um `BEGIN SEQUENCE`): `Break` vai para depois do fim, e ganchos `begin_transaction`/`end_transaction`/`abort_transaction` ficam vazios na linguagem. O advplab os implementa: transacoes aninhadas, snapshot na mais externa, desfazimento por `DisarmTransaction` ou por erro, `InTransact` e `FwInTTSBreak`.

## ADR-076 — `--serve`: rotas REST numa porta local

- **Data:** 26/11/2026
- **Contexto:** O Eliezer pediu para rodar a API em localhost e fazer requisicoes as rotas com o servidor no ar.
- **Decisao:** `http.server` da biblioteca padrao, um unico interpretador e requisicoes atendidas uma por vez (o interpretador nao e paralelo). As tabelas ficam em memoria entre requisicoes, que e o que permite testar sequencias (incluir, consultar, alterar); `--persist` grava `state.json` apos cada requisicao. A execucao da rota reaproveita `dispatch` do `--api-case`. Prefixo `/rest` por padrao (o do `appserver.ini`), 404/405 com `Allow`, erro AdvPL vira 500 sem derrubar o servidor. Depois de cada requisicao: pilha de chamadas restaurada, transacoes abertas desfeitas e travas criadas na requisicao liberadas, como no fim da thread do AppServer. Escuta em `127.0.0.1` por padrao.
- **Fora por enquanto:** autenticacao, TLS, CORS e paralelismo; `FWRest` dos fontes continua usando `respostasHttp`.
- **Validacao:** `tests/test_rest_server.py` (5, um deles com porta HTTP real) e o GAP013 via `curl`.

## ADR-077 — Sintaxe de fontes Protheus reais e linhas originais nos diagnosticos

- **Data:** 02/12/2026
- **Contexto:** Os fontes do importador NFCom e do IRRF da Hughes nao passavam do parser:
  `Static` no topo do arquivo, `TryException`, `aResCarga[nStatus]++` e `#DEFINE ST_OK 1 // ...`.
  O `--init` tambem nao declarava `oMainWnd`, usado como janela-mae do `MSDialog`.
- **Decisao:** A sintaxe foi implementada no LivrePL (commit `d89bb2b`), dono da linguagem. O
  `preprocess` do LivrePL passou a deixar vazias as linhas das diretivas; por isso o
  `prepare_source` daqui deixou de inserir linhas para compensar. `compile_sources` repassa
  `Program.file_statics` por fonte ao interpretador, e a validacao semantica considera os
  `Static` de arquivo declarados em todas as funcoes do fonte. `OMAINWND` entra no `ambiente`
  do `--init` com `null`: sem interface, basta existir.
- **Validacao:** `tests/test_protheus_sources.py` (init, validate, run e linha do erro);
  `UHGCOMFG.PRW` e `UHGJOB01.PRW` validam sem alteracao; os 22 testes do runner do Hub passam.

## ADR-078 — Arquivos do servidor em memoria e XmlParser

- **Data:** 02/12/2026
- **Contexto:** O job do importador NFCom da Hughes (`UHGJOB01` + `UHGCOMFG`) le XMLs de uma
  pasta do servidor, interpreta com `XmlParser`, grava SDS/SDT/ZNC e move cada arquivo para
  `lidos` ou `erro`. `Directory` devolvia Nil e nada disso era testavel.
- **Decisao:** Secao opcional `arquivos` no mock (`caminho` + `conteudo` ou `arquivo` relativo
  ao mock, e `pasta`), carregada num sistema de arquivos em memoria (`virtual_files.py`) que
  substitui o dicionario antigo do `FCreate`. As funcoes falham onde o servidor falharia
  (pasta de destino inexistente) para o teste nao esconder o `FWMakeDir` esquecido; o `FCreate`
  continua criando a pasta, para nao quebrar mocks existentes. Ao fim do `-run`, as mudancas
  sao listadas em `[ARQUIVO]`. `XmlParser` (`xml_runtime.py`) usa o `ElementTree` da biblioteca
  padrao e monta objetos `XMLNODE` com `_NOME`, `TEXT`, `REALNAME` e `TYPE`; namespace e
  descartado. Grava `@cErro` gracas a marca `accepts_references` do LivrePL (`1c86d77`).
  `FWLoadSM0` preenche so as posicoes conferidas (1, 2 e 18, a mesma do `SM0_CGC` usada pelos
  fontes padrao e pelo da Hughes); o resto fica vazio em vez de inventado.
- **Validacao:** `tests/test_files_and_xml.py` (4); o `UHGJOB01` original processou um XML de
  NFCom valido (SDS, SDT com produto da SA5 e pedido da SC7, movido para `lidos`) e um invalido
  (movido para `erro`, `.log` e registro na ZNC).

## ADR-079 — Telas com objetos roteirizadas pelo mock

- **Data:** 02/12/2026
- **Contexto:** A tela `NFCOMA01` (monitor do importador NFCom) e montada com `MSDialog():New`,
  `FWLayer`, tres `TWBrowse`, `TSay`/`TBitmap` clicaveis e um `TMultiGet`; le os arquivos com
  `FOpen`/`FSeek`/`FRead`. Nenhum desses objetos existia, e o adaptador antigo trocava o
  `TMultiGet():New` por um no-op que devolvia Nil.
- **Decisao:** `ui_runtime.py` cria objetos nativos que guardam pai, titulo, grade e blocos de
  evento e aceitam qualquer metodo de layout sem efeito. O `Activate` imprime o estado e executa
  `acoes` do dialogo (`selecionar`, `duploClique`, `clicar`), identificando a grade pelo titulo
  da janela do `FWLayer` e o clique pelo texto do `TSay`. A saida e texto, para o agente e para
  testes: nao ha desenho. O adaptador do `TMultiGet` foi removido. `FOpen`/`FSeek`/`FRead`
  usam o sistema de arquivos em memoria do ADR-078; `FRead` grava `@cBuffer`. `FileIO.ch` usa
  os valores classicos do Clipper; `CONTROL_ALIGN_*` recebeu numeros sequenciais nao
  conferidos, porque os includes do pacote da TOTVS estao compactados e abri-los seria
  engenharia reversa (fora do escopo, `AI_RULES.md`); conferidos depois no ADR-080. O `--init`
passou a ler mensagens de
  `MsgYesNo` com `+ CRLF +`.
- **Validacao:** `tests/test_ui_objects.py` (3); a `NFCOMA01` original rodou com arquivos nas tres
  pastas: log e XML no memo, reprocessamento chamando o `U_UHGJOB01` e grades atualizadas.

## ADR-080 — Constantes conferidas nos includes da TOTVS

- **Data:** 02/12/2026
- **Contexto:** O ADR-079 deixou `CONTROL_ALIGN_*` com valores nao conferidos, porque os
  includes da TOTVS vem compactados (cabecalho `#zip` e fluxo zlib). O Eliezer autorizou a
  leitura desses includes, registrada como excecao em `AI_RULES.md`.
- **Decisao:** Valores conferidos nos includes do workspace: `fileio.ch` confirma os `FO_*`/
  `FS_*` ja usados; `prconst.ch` confirma `CONTROL_ALIGN_NONE` 0 a `CENTER` 6; `colors.ch` da
  as cores `CLR_*`, agora declaradas. `fwcommand.ch` mostrou que o `FWLoadSM0` tem 24 posicoes
  (`SM0_SIZEARRAY`), nao 22; a simulacao passou a 24 e preenche tambem nome, nome reduzido,
  recno e nome comercial. Os includes foram lidos em memoria; nenhuma copia descompactada
  entra no repositorio.
- **Validacao:** `tests/test_files_and_xml.py` confere tamanho e posicoes do `FWLoadSM0` e as
  constantes.

## ADR-081 — Tabelas comuns preenchidas em todo mock gerado

- **Data:** 10/12/2026
- **Contexto:** Num exercicio (consulta de pedido de venda), o mock do `--init` foi gerado antes
  de o fonte usar a SC5 e veio com `"tabelas": []`; mesmo regerado, as tabelas viriam sem
  registros, e o aluno teria de montar pedido, itens e cliente a mao para testar um `MsSeek`.
  O Eliezer pediu que os projetos gerados ja tragam as tabelas comuns preenchidas.
- **Decisao:**
  - Catalogo em `common_tables.py`: SM0, SA1, SA2, SB1, SE4, SF4, SC5, SC6, SF2 e SD2, com
    `tipo`, `tamanho`, `decimais` e `titulo` nos campos e registros ligados entre si (cliente
    e produto do pedido existem; a nota do pedido faturado existe; um pedido so na filial 02).
  - Sempre incluidas, nao so quando o fonte usa a tabela: o exercicio cresce (SA1 por
    `Posicione`, SF2 depois) sem precisar regerar o mock.
  - Cadastros com `"compartilhamento": "C"` e filial em branco; movimentos com `"E"`. Sem
    isso, o `xFilial` devolveria a filial do primeiro registro e o pedido da filial 02 seria
    achado na 01.
  - Campos lidos no fonte e ausentes do catalogo entram nos registros em branco/zero. No
    `--mvc1`/`--api`, a tabela do projeto prevalece sobre a comum de mesmo alias.
- **Validacao:** `tests/test_mock_scan.py` (consulta real: `MsSeek` + `PadR(TamSX3)`, laco na
  SC6, `Posicione` na SA1, nota na SF2, filial 01 e 02) e `tests/test_mvc1_scaffold.py`
  (tabelas no `--mvc1`, `--table SA1` sem repetir). Suite: 245 testes.
- **Fora daqui:** `Str(n, nTam, nDec)` ignorava largura e decimais (`Str(7898, 12, 2)` dava
  `7898`); corrigido no LivrePL no mesmo dia.

## ADR-082 — Aviso de nome cortado no perfil legacy10

- **Data:** 31/12/2026
- **Estado:** Aceita
- **Contexto:** Com `--name-profile legacy10`, `User Function printOlaABC12345` rodava sem
  nenhum sinal de que o simbolo passa a ser `U_PRINTOLA`. So a colisao entre dois nomes
  aparecia, e o usuario nao percebia que tinha passado do limite.
- **Decisao:** `executor.warn_truncated_names` emite um `[AVISO]` por funcao cortada, com
  arquivo, linha e simbolo resultante, em `-run`, `--preview`, `-validate`, `--api-case`,
  `--api-all` (uma vez) e `--serve`. O corte vem do `NamePolicy` do LivrePL. O aviso sai em
  stderr e nao altera o codigo de saida: no Protheus o corte tambem nao e erro.
- **Fora daqui:** variaveis, classes e metodos nao geram aviso; o `modern` continua sem avisos.
- **Validacao:** `tests/test_name_profiles.py` (aviso, limite exato, comentario e `modern`).

## ADR-083 — `legacy10` como perfil de nomes padrao

- **Data:** 31/12/2026
- **Estado:** Aceita (substitui o padrao `modern` definido junto do `--name-profile`)
- **Contexto:** O Eliezer pediu o `legacy10` como padrao: em `.prw` o Protheus corta os nomes,
  e o aviso so ajuda se aparecer sem opcao extra.
- **Decisao:**
  - `executor.default_name_profile`: `modern` quando o fonte de entrada e `.tlpp`, que aceita
    nomes longos; `legacy10` nos demais. No `--serve`, basta um fonte `.tlpp` para usar `modern`.
    `--name-profile` prevalece. As funcoes em memoria (`run_source`) continuam em `modern`.
  - Constantes de include e nomes longos de `ambiente` sao resolvidos pelo nome completo: no
    Protheus as constantes sao `#define`, e cortadas todas as `CONTROL_ALIGN_*` colidiriam.
  - Atributos nativos longos (`oError:Description`) foram corrigidos no LivrePL.
- **Consequencias:** `.prw` com funcoes, classes, metodos ou variaveis que colidem em dez
  caracteres passam a falhar por padrao; `--name-profile modern` volta ao comportamento antigo.
- **Limite:** o perfil e um so por execucao; um `.prw` que carrega um `.tlpp` corta os nomes dos dois.
- **Validacao:** `tests/test_name_profiles.py`, suite completa e comparacao dos dois perfis nos
  fontes locais.

## ADR-084 — Erro para User Function sem o include que a define

- **Data:** 31/12/2026
- **Estado:** Aceita
- **Contexto:** Um `.prw` com o `#Include "protheus.ch"` comentado rodava, porque o LivrePL
  reconhece `User Function` na gramatica. No Protheus o comando e um `#xtranslate` do
  `protheus.ch` (`USER Function <cNome> => Function U_<cNome>`). O Eliezer pediu erro.
- **Decisao:**
  - Os includes aceitos foram levantados nos `.ch` da TOTVS: `protheus.ch`, `rwmake.ch` e
    `sigawin.ch` definem o comando; `totvs.ch`, `prtopdef.ch`, `protdef.ch`, `axsdef.ch`,
    `prbtvdef.ch` e `prctrdef.ch` os incluem. Includes na pasta do fonte sao seguidos.
  - A regra fica no AdvPLab, na carga de arquivos; o LivrePL continua aceitando o comando.
  - `.tlpp` fica de fora: os `.th` do TLPP nao definem o comando, que e nativo.
- **Limite:** `CRLF`, `Default` e outros comandos do `protheus.ch` ainda sao aceitos sem include
  em fontes que so tem `Function`/`Static Function`. O erro nao foi conferido num AppServer.
- **Validacao:** `tests/test_required_include.py`; fontes de teste e exemplos sem include corrigidos.

## ADR-085 — Include principal obrigatorio em todo `.prw`

- **Data:** 31/12/2026
- **Estado:** Aceita (amplia a ADR-084)
- **Contexto:** Com a ADR-084, um fonte so com `Static Function` que usasse `CRLF` ou `Default`
  sem include ainda rodava aqui e podia falhar no Protheus. O Eliezer pediu que o include seja
  obrigatorio.
- **Decisao:** `require_main_include` exige um dos includes da ADR-084 em todo fonte que nao seja
  `.tlpp`. Para `Function`/`Static Function` puras e uma convencao do AdvPLab, nao uma regra do
  compilador.
- **Validacao:** `tests/test_required_include.py`; fontes de teste sem include corrigidos.
