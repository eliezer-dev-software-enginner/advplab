# CONTEXT.md — Contexto do AdvPL TestLab

> Memoria central do projeto. Em uma nova sessao, ler junto com `AI_RULES.md`, `TODO.md`, `DECISIONS.md` e `PROMPT.md`.

---

## Indice de documentacao

| Arquivo | Funcao |
|---|---|
| `docs/AI_RULES.md` | Regras obrigatorias de trabalho |
| `docs/CONTEXT.md` | Arquitetura, arquivos, execucao e estado atual |
| `docs/TODO.md` | Roadmap e pendencias por fase |
| `docs/DECISIONS.md` | Decisoes de arquitetura em formato ADR |
| `docs/metadados-padrao-mock.md` | Metadados locais incluidos nos mocks novos e criterios de selecao |
| `docs/PROMPT.md` | Objetivo mestre e roteiro de bootstrap |
| `docs/contributing.md` | Pull requests, skill do projeto e politica de documentacao |
| `docs/fase-0-levantamento.md` | Levantamento e desenho inicial |
| `docs/fase-1-getmv.md` | Implementacao e evidencia do `GetMV` |
| `docs/fase-1b-casos-reais.md` | Casos reais `U_SolMailCfg` e `TextoHtml` |
| `docs/corpus-desafio1-context-map.md` | Mapa dos fontes funcionais usados como corpus |
| `docs/fase-ui-headless.md` | Mensagens, dialogos sem UI e respostas deterministicas |
| `docs/fase-trnsol02-integral.md` | Validacao e execucao integral do primeiro fonte real |
| `docs/fix-private-semantics.md` | Escopo dinamico de `PRIVATE` e localizacao de erros semanticos |
| `docs/fase-mvc-validacao.md` | Validacao de acoes de menu e chaves primarias MVC |
| `docs/fase-conout.md` | Saida de log headless com `ConOut` |

## O que e o projeto

O AdvPLab executa codigo AdvPL com um ambiente Protheus simulado por fixtures JSON. Ele permite testar logica de negocio isolada sem AppServer, licenca, banco de dados ou interface do Protheus.

O projeto nao e um fork do LivrePL. Ele vive em repositorio proprio e usa o LivrePL como dependencia local, mantendo os dois diretorios como irmaos:

```text
protheus/
|-- livrePL/
`-- advpl-testlab/
```

## Arquitetura

```text
arquivo .prw
    |
    v
executor (descoberta de entrada e fixture)
    |
    v
preparo de sintaxe Protheus suportada
    |
    v
parser + FixtureInterpreter do LivrePL
    |-- objetos, aliases e arquivos virtuais
    `-- integracoes Protheus simuladas
             |
             v
          Fixture JSON
```

`FixtureInterpreter` herda de `Interpreter` e estende `_build_builtins()`. A decisao evita mudancas no lexer, parser e runtime central quando o recurso pode ser expresso como funcao de framework.

O browse headless aceita `SetFields` com colunas calculadas por code blocks. A exibicao textual avalia cada bloco no registro correspondente, conserva as colunas existentes e restaura alias/posicao. Mascara e visibilidade SX3 nao sao simuladas (ADR-043).

`Posicione(cAlias, nOrdem, cChave, cCampo)` participa da validacao e da execucao headless. Ele pesquisa os registros pela ordem declarada em `indices`, restaura a area corrente e permite que colunas calculadas resolvam descricoes em tabelas simuladas como a SB1. Nao consulta o dicionario nem o banco real.

Os utilitarios gerais sao herdados do LivrePL (ADR-044). Date/Time e arquivos possuem overrides deterministas. DDATABASE e campos D usam AdvPLDate em memoria; o estado persistido serializa datas como ISO/null e restaura o tipo na leitura.

O adaptador de comandos suporta `PREPARE ENVIRONMENT EMPRESA ... FILIAL ...` e `RESET ENVIRONMENT` com estado local ao runtime. No EX1 de banco, `Date()` consulta `DDATABASE` deterministico e `xFilial()` pode usar a area corrente. `--persist` carrega e salva os registros em `state.json`, separado do fixture imutavel `mock.jsonc`; inclui escritas por `RecLock` e MVC1. Sem a opcao, tudo continua somente em memoria (ADR-032).

Na validacao semantica, nomes `PRIVATE` declarados nos fontes carregados sao considerados potencialmente visiveis entre funcoes; `LOCAL` continua restrito a sua funcao. A disponibilidade efetiva de `PRIVATE` e resolvida no runtime pela pilha dinamica. Erros de identificador usam a linha da AST para apontar a leitura que falhou.

O TestLab valida uma convencao estrita de declaracoes por funcao/metodo: `LOCAL`/`STATIC`, `PRIVATE`, `PUBLIC`, sempre antes de comandos executaveis. O LivrePL apenas anota a linha de `VarDecl`; a restricao nao altera a gramatica base, pois a documentacao TOTVS permite declaracoes fora do inicio.

Fontes MVC recebem verificacao adicional: `ADD OPTION` com `VIEWDEF.<modulo>` ou `U_<nome>` literal deve apontar para uma `User Function` carregada; respostas explicitas em `funcoes` tambem atendem acoes `U_`. `SetPrimaryKey` literal deve usar campos da fixture. O runtime tambem verifica chaves calculadas dinamicamente quando o metodo e chamado.

IDs literais de `GetValue('SUBMODELO', 'CAMPO')` tambem sao comparados aos IDs declarados por `AddFields`/`AddGrid` no mesmo fonte, antes da execucao. Isso detecta typos no `bPost` mesmo quando o browse nao aciona um cenario MVC. IDs dinamicos continuam sujeitos a verificacao runtime. Ver ADR-029.

## Arquivos do projeto

| Caminho | Responsabilidade |
|---|---|
| `fixture_runtime.py` | Carrega/valida fixtures, integra o LivrePL e registra builtins simulados |
| `semantic.py` | Valida identificadores e chamadas contra simbolos e funcoes conhecidas |
| `executor.py` | Descobre entrada/fixture, valida e executa pelo interpretador |
| `main.py` | CLI `advplab --init`, `--mvc1`, `--api`, `-run` (com `--mvc-case`, `--api-case`, `--api-all`) e `-validate` |
| `rest_server.py` | `--serve`: rotas REST numa porta HTTP local, estado em memoria entre requisicoes |
| `sql_runtime.py` | `BeginSql`, `TCGenQry`, `MPSysOpenQuery`: SQL executado num SQLite em memoria com as tabelas do mock |
| `execauto_runtime.py` | `MSExecAuto` com a MATA410 gravando SC5/SC6 em memoria |
| `mock_scan.py` | Le os fontes da pasta e monta o `mock.jsonc` do `--init` ja preenchido |
| `common_tables.py` | Tabelas comuns (SM0, SA1, SB1, SC5, SC6...) com registros de exemplo para todo mock gerado |
| `scaffold.py` | Gera projetos MVC1 e de API, README, AGENTS, `.gitignore` e a skill `monasteiro` |
| `rest_runtime.py` | Rotas REST TLPP (anotacoes + `oRest`), `cenariosApi`, cliente `FWRest` e `respostasHttp` |
| `pyproject.toml` | Empacotamento e comando instalavel |
| `examples/getmv.prw` | Exemplo de codigo AdvPL real usando `GetMV` |
| `examples/ui-headless.prw` | Exemplo executavel de dialogo e mensagens sem UI |
| `examples/real-cases/sol_mail_cfg.prw` | Funcoes isoladas de `NOTIFSOL.prw` |
| `fixtures/getmv.json` | Fixture de exemplo com parametros e tabelas |
| `fixtures/sol_mail_cfg.json` | Parametros SMTP para o primeiro caso real |
| `tests/test_getmv.py` | Testes unitarios e ponta a ponta da Fase 1 |
| `desafios-aprendizado/tests/test_real_cases.py` | Testes de integracao do desafio1-solicitacao-compra, fora da suite propria do TestLab |
| `docs/` | Memoria permanente e documentos de fase |

## Pull requests e skill do projeto

O workflow `.github/workflows/pull-request.yml` cria checkouts irmaos limpos de AdvPLab e LivrePL e executa a suite propria em Python 3.10 e 3.12. Isso evita depender do checkout, ambiente virtual, token ou configuracao do computador do autor. Integracoes reais com TDS, AppServer e RPO permanecem fora do CI.

A skill `.agents/skills/advplab/SKILL.md` orienta agentes sobre o limite arquitetural com o LivrePL, fixtures, validacao e documentacao. `AGENTS.md` torna essas regras descobriveis no repositorio. Instrucoes de instalacao e contribuicao ficam em `docs/contributing.md`.

Mudancas novas atualizam `docs/CONTEXT.md`, `docs/DECISIONS.md`, `docs/TODO.md` e documentos especificos conforme o impacto. O README fica reservado a informacao publica e portatil de instalacao, uso e comportamento observavel; detalhes de implementacao e conteudo local da maquina nao devem ser adicionados a ele.

## Formato atual do fixture

```json
{
  "parametros": [
    {
      "MV_ADMIN": "000007"
    }
  ],
  "tabelas": [
    {
      "SB1": {
        "registros": []
      }
    }
  ]
}
```

- `parametros`: lista em que cada objeto declara exatamente um parametro consultado por `GetMV` e `SuperGetMV`.
- `tabelas`: lista em que cada objeto declara exatamente um alias; o valor do alias possui `registros` e pode receber metadados.
- `funcoes`: respostas configuradas para chamadas externas em modo headless.
- `consultas`: conjuntos de registros devolvidos por consultas simuladas, indexados pela funcao de entrada.
- `especificidadesPrw`: respostas de funcoes identificadas por fonte, nome e conteudo da chamada.
- `dialogos`: estado final de variaveis aplicado por dialogos headless.
- `ambiente`: valores deterministas como `CUSERLOCAL` e `TIME`.
- `cenariosApi`: requisicoes (metodo, caminho, cabecalhos, query, corpo) enviadas as rotas anotadas por `--api-case`/`--api-all`, com `esperado` (status, corpo parcial, cabecalhos).
- `respostasHttp`: respostas do cliente `FWRest` por metodo e url (status e corpo, ou `erro`), com `requisicaoEsperada` opcional.
- Em `funcoes`, valores objeto viram `JsonObject`; `{"retorno": x, "referencias": {"N": y}}` grava `y` no argumento `@` de posicao N.
- Chaves de parametros e aliases sao normalizadas para maiusculas.
- O formato legado baseado em objetos continua aceito apenas para compatibilidade de leitura.

## Funcionalidade entregue

### Fase 0 — Levantamento

- Mapeamento incremental de `GetMV`, aliases, navegacao, escrita e efeitos de interface.
- Arquitetura por camada externa e heranca definida.

### Fase 1 — GetMV

- Leitura de fixture JSON.
- `GetMV(cParam)` registrado como builtin.
- Erro explicito para parametro ausente ou argumento invalido.
- CLI e exemplo ponta a ponta.
- Cinco testes automatizados aprovados.

### Fase 1b — Casos reais do desafio1

- `GetMV(cParam, lHelp, uDefault)` com fallback tipado.
- `StrTran` e `Chr` registrados na camada do TestLab.
- `U_SolMailCfg()` executado com configuracoes presentes e defaults ausentes.
- `TextoHtml()` executado com escape HTML e quebra de linha.
- Corpus real mapeado para orientar as fases seguintes.
- Suite ampliada para treze testes automatizados apos a migracao do schema JSON.

### Executor integral do TRNSOL02

- CLI instalavel com `advplab -run arquivo.prw`.
- Descoberta automatica da primeira `User Function` e de `mock.jsonc` nos diretorios pais, com fallback para o nome antigo.
- `--name-profile modern|legacy10` seleciona a politica de nomes do LivrePL tanto em `-validate` quanto em `-run`; `legacy10` e o padrao, exceto quando o fonte de entrada e `.tlpp` (`modern`). No `legacy10`, nomes de funcao acima do limite geram `[AVISO]` em stderr, sem mudar o codigo de saida (ADR-082).
- Validacao das tres funcoes do fonte por `-validate`.
- Execucao de `Z04CON`, `fAskFiltros` e `fGerarExcel` pelo interpretador.
- Runtime de `FWExecStatement`, alias dinamico, navegacao e `FWBrowse`.
- Exportacao HTML simulada em arquivo virtual.
- Cenarios de cancelamento, consulta vazia, browse e exportacao confirmada.
- Fixture real em `desafios-aprendizado/desafio1-solicitacao-compra/testlab.jsonc`, com metadados e registros de Z02 a Z06. Cada desafio mantem seu fixture ao lado dos fontes.
- Trinta e tres testes automatizados aprovados.

### UI headless e confirmacoes deterministicas

- `Define MSDialog` produz uma linha `[MSDIALOG]` com o titulo; controles `@` e `Activate Dialog` nao abrem interface.
- `MsgAlert` e `MsgInfo` produzem texto no terminal e retornam `NIL`.
- `ConOut` escreve uma mensagem no terminal e retorna `NIL`, sem AppServer ou SmartClient.
- `MsgYesNo` nao produz texto e resolve `true` ou `false` por `fonte` + `nome` + `conteudo` em `especificidadesPrw`.
- Ausencia de resposta deterministica para `MsgYesNo` gera erro explicito.
- O retorno global legado em `funcoes` permanece aceito como fallback.
- A entrega inicial de UI headless foi incorporada à suíte atual de trinta e três testes automatizados.

### Diagnosticos de sintaxe

- Diretivas removidas pelo pre-processador preservam sua posicao por meio de linhas vazias.
- Um `NEWLINE` inesperado apos expressao incompleta aponta a linha da instrucao, nao a linha vazia seguinte.
- A CLI exibe trecho, marcador, caminho, linha e coluna; em terminal interativo, o erro aparece em vermelho.
- `NO_COLOR` desativa ANSI e saidas sem TTY permanecem em texto puro.
- Cinco testes dedicados cobrem sintaxe, coordenadas, cor, identificadores e funcoes inexistentes, alem de funcoes simuladas; a suite possui trinta e oito casos. Se o corpus externo `TRNSOL02.prw` estiver propositalmente invalido, os nove testes de integracao que dependem dele falham como esperado ate o fonte ser corrigido.
- `Local oStmt := Nilo` falha como `SemanticError`, enquanto `Nil` permanece um literal valido.
- `GetAreaTESTE()` falha antes da execucao; funcoes declaradas em `funcoes` no fixture continuam permitidas.

### Dependencias `usePrw` e ENVEMAIL

- `//usePrw('arquivo.prw')` declara uma dependencia local relativa ao fonte atual.
- O executor carrega o grafo recursivamente, rejeita arquivo ausente/fora da raiz e valida todos os fontes alcancados, incluindo chamadas `U_Nome()`. Funcoes `Static` de um `.prw` nao ficam visiveis em outro; `Function` publica e `User Function` (via `U_`) podem servir de interface entre fontes. Chamadas a `Static` de outro arquivo recebem erro com o nome do arquivo que a declara.
- O `ENVEMAIL.prw` real passa por lexer, parser, validacao semantica e execucao automatizada de suas validacoes de entrada.
- `TMailManager`/`TMailMessage` sao simulados em memoria; `Send()` nunca acessa a rede e os dados nao sensiveis do envio ficam em `sent_emails`.
- Resultados SMTP podem ser controlados por `MAIL_INIT_RESULT`, `MAIL_TIMEOUT_RESULT`, `MAIL_CONNECT_RESULT`, `MAIL_AUTH_RESULT`, `MAIL_SEND_RESULT` e `MAIL_ERROR_MESSAGE` em `ambiente`.
- Seis testes adicionais cobrem dependencias locais, referencia ausente, validacoes do `ENVEMAIL`, sucesso headless e erro de envio; a suite passa a ter quarenta e quatro casos.

### NOTIFSOL integral

- O corpus real fica em `desafios-aprendizado/desafio1-solicitacao-compra/NOTIFSOL.prw`.
- Aliases estaticos Z02/Z03, `While`, `DbSeek`, `DbSkip`, `Eof`, `Deleted`, `Transform`, `DToC` e `MsgStop` possuem runtime headless.
- Os eventos ENVIO, APROVACAO, REJEICAO e PROCESSAMENTO montam o HTML original e capturam o e-mail em memoria; evento desconhecido retorna falso.
- A CLI aceita argumentos da entrada por `--args-json`, por exemplo `["ENVIO"]`.
- A execucao tambem aceita a forma compativel com o LivrePL `advplab --run Fontes/Utils.prw Soma --arg 2`: funcao posicional e `--arg` textual repetivel. A forma explicita `--entry`/`--args-json` permanece disponivel; os pares nao podem ser misturados.
- Os testes do corpus real pertencem agora a `desafios-aprendizado/tests`; a suite propria do TestLab nao precisa de fontes desse outro projeto. Os testes legados de `TRNSOL02.prw`, ausente no corpus atual, foram retirados da descoberta automatica.

### TRNSOL01 headless

- O mesmo corpus contem `TRNSOL01.prw`; `//usePrw` carrega `NOTIFSOL` e `ENVEMAIL`.
- Fluxos de menu, aprovacao, rejeicao, processamento e cancelamento sao interpretados com Z04/Z05/Z06 em memoria.
- `indices` no fixture definem a ordenacao/chave de `DbSetOrder`/`DbSeek`; transacoes copiam o estado das tabelas para rollback.
- MVC e dialogos sao adaptadores headless; callbacks de controles `@` nao sao validados internamente. Nenhuma integracao real com AppServer, DBAccess ou SMTP ocorre.

### desafio0-Fat006 headless

- O fixture local `desafios-aprendizado/desafio0-Fat006/testlab.jsonc` fornece SC5, area M, `PARAMIXB`, `aHeader` e `aCols`.
- `UFATE003.prw` declara dependencia direta de `U_MSGDANFE.prw`; `A410CONS` e `PE01NFESEFAZ` sao independentes.
- O runtime suporta busca `AScan` com bloco, indice bidimensional adaptado, metadados de alias e escrita com RecLock em memoria. `ErrorBlock` e simplificado e nao representa AppServer.

## Como executar

```powershell
python main.py -run examples/getmv.prw --fixture fixtures/getmv.json --entry ex
```

Saida esperada e verificada:

```text
000007
```

Testes:

```powershell
python -m unittest discover -s tests -v
```

## Estado atual

- `cenariosMvc` em JSONC aceita atualmente somente `operacao: "incluir"`; `--mvc-case` permite exercitar inclusao simples de `MPFormModel`, incluindo `bPost` e comparacao de `salvou`/`totalRegistros`, sem persistir no fixture. Os dois cenarios reais de `ZA1MVC.prw` foram executados: preco negativo rejeitado (1 registro) e valido aprovado (2 registros em memoria). Ver `fase-mvc-cenarios.md` e ADR-028.

- Fases 0, 1 e 1b concluidas.
- O `TRNSOL02.prw` e validado integralmente e executado pelo interpretador com fronteiras Protheus simuladas.
- A proxima entrega e generalizar a cobertura adquirida para os demais fontes do corpus.
- Nao ha dependencias Python externas.
- O repositorio Git foi inicializado na branch `main`.

## Fora do escopo

- Banco de dados real ou DBAccess.
- Simulacao de AppServer, licenciamento e SmartClient. A compilacao real e opcional e delegada ao TDS-CLI oficial; ver `fase-compilacao-rpo.md`.
- MVC completo e telas do framework. REST e simulado so na fronteira do fonte (`oRest`, `FWRest`); servidor HTTP, autenticacao e `appserver.ini` ficam fora.
- Persistencia de escrita no fixture nesta fase.
- Engenharia reversa de componentes TOTVS.

---

*Ultima atualizacao: 28/09/2026*

## Nome e inicializacao (09/10/2026)

O pacote e o comando principal se chamam `advplab`. `advpl-testlab` permanece como alias de compatibilidade; a pasta local do checkout conserva o nome antigo para preservar os caminhos dos projetos irmaos. `advplab --init` cria mock.jsonc com comentarios na pasta atual, com as sete secoes canonicas e valores locais deterministas para `FwGetUserName`, `DDATABASE`, `TIME` e `CUSERLOCAL`, e recusa sobrescrever um arquivo existente.

## Gerador MVC1 (22/10/2026)

`scaffold.py` gera um fonte MVC tipo 1 em Fontes/ e mock.jsonc na pasta atual com `advplab --mvc1 [--table ZA4]` (padrao ZA1). Usa campos de exemplo, sete secoes canonicas, os mesmos metadados locais de `--init` e cenario de inclusao. Recusa conflitos antes de escrever; escrita exclusiva e limpeza de arquivos novos em caso de falha. Nao consulta SX3 ou cria tabelas no Protheus.

O gerador MVC1 tambem cria README.md na raiz com estrutura, comandos, ajustes de campos, persistencia e limites da simulacao. README existente bloqueia a geracao sem sobrescrever conteudo.

A skill Monasteiro gerada tambem cobre divergencias entre o checkout testado e uma CLI global antiga: localizar os executaveis no `PATH`, conferir seu interpretador, atualizar a instalacao pipx em modo editavel e repetir o comando original no projeto alvo.

## Compilacao pela sessao salva (27/10/2026)

Sem --tds-config, -compile le ~/.totvsls/servers.json e usa tds_session.py para iniciar o LS, reconectar com token e compilar. Includes do servidor/globais por padrao; --include substitui. Alternativa INI preservada. Descoberta de binario agora usa linux/mac/windows. Sem gravacao do JSON nem senha. Handshake LSP local validado com timeout de 60s; reconexao e compilacao real pendentes. Ver fase-compilacao-rpo.md.

## Preview textual do browse (28/10/2026)

--preview executa a entrada no simulador ate o primeiro browse e mostra titulo, acoes, colunas e ate 20 registros do mock no terminal. browse_preview.py renderiza; FixtureInterpreter captura e interrompe a execucao apos Activate. Sem persistencia ou cenario MVC. Nao reproduz ViewDef ou UI grafica; ver fase-preview-browse.md.

## Instalacao sob PEP 668 (17/11/2026)

No Linux, a instalacao publica usa pipx em modo editavel para isolar LivrePL e AdvPLab do Python gerenciado pelo sistema. `python -m pip install -e .` fica restrito a uma venv ativa. O README proibe `--break-system-packages` e documenta atualizacao com `pipx install --force --editable .`.

## APIs REST e gerador `--api` (26/11/2026)

Pedido do Eliezer: testar codigo de API (o projeto GAP013 usa REST TLPP no servidor e `FWRest`
no cliente) e gerar codigo de API como o `--mvc1`.

- Linguagem (LivrePL): anotacoes `@Verbo(...)` presas a `FunctionDecl.annotations`,
  `Try/Catch/Finally/EndTry`, `JsonObject`, atribuicao em expressao, blocos com varias
  expressoes que gravam nas variaveis de quem os criou, `Break` como comando, palavra
  reservada como nome de metodo (`oDlg:End()`), `PCount`, `Encode64`/`Decode64`.
- AdvPLab: `rest_runtime.py` localiza a rota pela anotacao e pelo caminho (`:id`/`{id}`),
  cria `oRest` com os dados do cenario e confere `esperado`. Fora de cenario, `oRest` e um
  objeto que explica o uso de `--api-case`. `-validate` rejeita rota duplicada, rota sem
  caminho e anotacao em `Static Function`. `FWRest` le `respostasHttp` e falha quando
  falta resposta. `IsBlind()` e `.T.` durante cenarios de API.
- O adaptador de linhas deixou de apagar o `@` de passagem por referencia (o LivrePL ja
  propaga) e so troca `If(` por `IIf(` quando o `If` nao inicia a linha.
- Tambem entraram `Processa`/`ProcRegua`/`IncProc`, `FWGetArea`/`FWRestArea` (tambem dentro
  de alias, como `SC5->(FWGetArea())`), `FWUUIDV4`,
  `Aviso`, e `xFilial` passou a cair no `cFilAnt` do `ambiente` antes do padrao `"01"`.
- `--api [--table ZA4]` gera `Fontes/<T>API.tlpp` (GET lista, GET/PUT/DELETE por codigo,
  POST), `Fontes/<T>CLI.prw` (cliente `FWRest`), mock com oito cenarios e uma resposta
  HTTP, README, AGENTS, `.gitignore` e a skill Monasteiro (agora com secao de APIs).

Validado com os fontes reais do GAP013 (fora deste repositorio, so em diretorio temporario):
`UGAP013W.tlpp` passa nos quatro cenarios (sem tenant 400, JSON invalido 400, validacao 200,
gravacao 201 com `U_UGAP013C`/`U_UGAP013P` simulados, o segundo preenchendo `@oPedido`), e
`U_G13TExec(1)` do `PE_MA410MNU.prw` faz o POST pelo `FWRest`, confere cabecalho e corpo
enviados e mostra a mensagem final. Os pontos de entrada `PE_M410PVNF.prw` e
`PE_M460MARK.prw` rodam com `U_UGAP013F` simulado, `PARAMIXB` no `ambiente` e registros de
`SC5`/`SC9`: devolvem `.F.` com o bloqueio fiscal e `.T.` com a aprovacao.
Desde a validacao integral (ver abaixo), os sete fontes rodam.

## `--init` preenchido a partir dos fontes (26/11/2026)

`advplab --init` le os `.prw`/`.prx`/`.tlpp` da pasta e subpastas (`mock_scan.py`) e grava
o mock com parametros, tabelas (campos lidos, campo de filial e um registro modelo),
funcoes que faltam (com `referencias` para argumentos `@`), ambiente, dialogos,
`MsgYesNo`, cenarios de API e respostas `FWRest`, com comentarios de origem. Sem fontes,
o modelo continua o de antes. A leitura e textual. Com o mock gerado e sem ajuste, cinco dos sete
fontes do GAP013 validam e executam. Ver ADR-068.

## GAP013 validado de ponta a ponta (26/11/2026)

Sem alterar os fontes do GAP013 (hash conferido), os sete fontes validam e executam numa
copia com mock de cadastros (SA1, SB1, SF4, SE4, SM0), regras FISA170 (F21-F24, F2B) e
pedidos (SC5, SC6, SC9):

- `UGAP013W.tlpp` com `UGAP013C`/`UGAP013P` reais: 10 cenarios (tenant ausente, JSON
  invalido, validacao ok, cliente bloqueado, CEP e UF divergentes, inclusao 201 pela
  MATA410 simulada, alteracao 200, alteracao com liberacao na SC9 409, mesma revisao com
  dados diferentes 409) e a recusa da MATA410 (422);
- `PE_M410PVNF` + `UGAP013F`: pedido fora do GAP013 (.T.), com regra fiscal SP->RJ
  (.T., status 1) e sem regra (.F., status 2 e motivo gravado);
- `PE_M460MARK`: marcas que aprovam, bloqueiam, nao selecionam nada e invertidas;
- `PE_MA410MNU`: menu, `G13Testes` e `G13TExec(1|2)` com resposta 201 e 422.

Foi preciso: SQL sobre as tabelas do mock (`sql_runtime.py`), MATA410 (`execauto_runtime.py`),
dicionario com tamanho, padding de campos caractere, `xFilial` corrigido (prefixo sem S),
`RecLock`/`FWGetArea` dentro de alias, `U_` carregadas da pasta e, no LivrePL, `^` e `SHA256`.
Os pontos de entrada rodaram por um fonte de teste que posiciona o SC5 e declara `ParamIXB`,
como o Protheus faz antes de chama-los.

## FAT010 validada de ponta a ponta (26/11/2026)

Sem alterar os fontes da FAT010 (`MATUCOMP.prw`, `UFATE007.prw`, `UFATE008.prw`; hash
conferido), numa copia com mock de NFCom (SF2, SD2, SA1, SB1, SC6, SFX com `X3_CBOX`):

- `MATUCOMP` -> `UFATE007`: nota simples, substitutiva com chave 62 valida e aviso de
  classificacao, tipo de servico invalido, conflito com complemento existente (o item ja
  gravado e desfeito por `DisarmTransaction` + `Break`), digito verificador errado, NF-e
  ignorada, motivo sem substituicao e nota inexistente; dentro da transacao do faturamento,
  a partir da MATA920 (sai) e na exclusao (sai);
- `UFATE008`: reprocessa desde `MV_XF010I` (2 processadas, 4 com erro, NF-e e nota anterior
  a data ignoradas) e recusa parametro mal formatado, data invalida, data futura e chamada
  dentro de transacao.

Foi preciso: `ALIAS->(expr)` avaliado inteiro no alias, `R_E_C_N_O_` estavel, `DbSeek`
com chave completada, `IndexKey` real, transacao como bloco com `Break` (LivrePL), funcoes
de area, `GetSX3Cache`/`X3Obrigat`/`GetNewPar`/`FWIsInCallStack` e, no LivrePL, `StrTokArr`.
Observacao levada ao Eliezer: dentro da transacao do faturamento, um erro num item posterior
deixa gravado o complemento do item anterior (o codigo devolve o erro sem desarmar a
transacao do chamador, como documenta).

## Servidor REST local (26/11/2026)

`advplab --serve [FONTE_OU_PASTA] [--port 8080] [--host 127.0.0.1] [--prefix /rest]
[--persist]` publica as rotas dos fontes (`rest_server.py`) com um unico interpretador:
as tabelas do mock ficam em memoria entre requisicoes. Testado com o GAP013 via `curl`:
validacao 200, inclusao 201 (pedido 000401), reenvio 200 `existente`, revisao 2 200
`atualizado`, sem tenant 400, 404, 405 com `Allow`, fora do prefixo 404; com `--persist`,
o servidor reiniciado reconhece o pedido gravado antes.

## Tabelas comuns no mock gerado (10/12/2026)

`common_tables.py` tem SM0, SA1, SA2, SB1, SE4, SF4, SC5, SC6, SF2 e SD2 com registros de
exemplo coerentes (pedido 000001 com tres itens, 000002 faturado, 000003 so na filial 02).
`mock_scan.table_items` poe essas tabelas em todo mock do `--init` (com ou sem fontes) e
`append_common_tables` as acrescenta ao `--mvc1`/`--api`. Ver ADR-081.


## Include principal obrigatorio (31/12/2026)

`executor.require_main_include` recusa todo `.prw` que nao carregue o `protheus.ch`, direto ou
por outro include. Vale para todos os fontes carregados do disco. Ver ADR-084 e ADR-085.
