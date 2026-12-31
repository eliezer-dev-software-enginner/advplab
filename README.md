# AdvPLab

<p align="center">
  <img src="docs/assets/advplab-mascot.png" alt="Mascote do AdvPLab com uma chave de fenda" width="320">
</p>

Ambiente de simulacao e testes para executar arquivos AdvPL reais com dados de fixtures JSON ou JSONC, sem AppServer, licenca ou banco de dados.

O AdvPLab usa o LivrePL como base da linguagem e acrescenta simulacoes locais de APIs e comportamentos do Protheus. Os testes headless nao exigem AppServer, SmartClient, licenca ou banco de dados.

## Recursos principais

- Executa e valida fontes `.prw` pelo terminal, com selecao da `User Function` de entrada.
- Descobre `mock.jsonc` no projeto e permite informar outro fixture com `--fixture`.
- Simula parametros, tabelas, funcoes, ambiente, dialogos e consultas com dados deterministas.
- Valida identificadores, chamadas, dependencias `//usePrw`, metadados MVC e campos declarados.
- Gera projetos MVC tipo 1 com fonte, mock, README, `.gitignore` e skill Monasteiro.
- Testa APIs REST em TLPP (`@Get`, `@Post`, `@Put`, `@Patch`, `@Delete` com `oRest`) enviando requisicoes do mock, e clientes `FWRest` com respostas simuladas, sem rede.
- Gera projetos de API REST (`--api`) com rotas CRUD, cliente `FWRest`, cenarios de sucesso e erro e skill Monasteiro.
- Mostra uma pre-visualizacao textual de browses e colunas calculadas.
- Executa cenarios MVC locais e pode persistir registros em `state.json` quando solicitado.
- Recompila fontes no RPO de forma opcional usando a sessao Protheus conectada no VS Code.

## Estrutura

```text
advplab/
|-- fixture_runtime.py
|-- semantic.py
|-- executor.py
|-- rest_runtime.py
|-- main.py
|-- pyproject.toml
|-- examples/getmv.prw
|-- examples/ui-headless.prw
|-- examples/real-cases/sol_mail_cfg.prw
|-- fixtures/getmv.json
|-- fixtures/ui-headless.json
|-- fixtures/sol_mail_cfg.json
|-- tests/test_getmv.py
|-- tests/test_jsonc.py
`-- docs/
```

O diretorio deve permanecer como irmao de `livrePL`:

```text
protheus/
|-- livrePL/
`-- advplab/
```

## Pré-requisitos

- Git disponível no terminal para baixar os dois repositórios.
- Python 3.10 ou mais recente disponível no terminal.
- O repositório `livrePL` em um diretório irmão deste projeto.
- Para executar um fonte, um arquivo `mock.jsonc` no projeto testado, ou seu caminho informado por `--fixture`. `--init` cria um fixture inicial; os exemplos deste repositório usam os arquivos em `fixtures/`.

Estrutura esperada:

```text
protheus/
|-- livrePL/
|-- advplab/
`-- meu-projeto-advpl/
    |-- mock.jsonc
    `-- rotina.prw
```

Não são necessários AppServer, SmartClient, licença Protheus ou banco de dados para os casos simulados.

## Instalar a CLI

Na pasta onde deseja guardar os projetos, baixe os dois repositórios como pastas irmãs:

```bash
git clone https://github.com/eliezer-dev-software-enginner/LivrePL.git livrePL
git clone https://github.com/eliezer-dev-software-enginner/advpl-testlab.git advplab
```

O nome do projeto, da pasta de destino e do comando é `advplab`. O endereço Git acima mantém o nome histórico do repositório remoto; o clone é salvo explicitamente em `advplab`. O destino `livrePL` mantém o nome esperado pelo runtime, inclusive em sistemas que diferenciam maiúsculas e minúsculas.

### Linux: instalar com pipx

Ubuntu e Debian recentes protegem o Python do sistema pela PEP 668. Instale aplicações Python com `pipx`; não use `sudo pip` nem `--break-system-packages`:

```bash
sudo apt update
sudo apt install pipx
pipx ensurepath
```

Abra um terminal novo e instale os dois comandos em modo editável:

```bash
cd livrePL
pipx install --editable .
cd ../advplab
pipx install --editable .
```

Se os repositórios já estiverem baixados, execute somente os dois comandos `pipx install` nas respectivas pastas. Para atualizar uma instalação existente após alterar ou baixar código novo, use:

```bash
pipx install --force --editable .
```

### Windows

No PowerShell, instale o pipx e abra um terminal novo depois de ajustar o PATH:

```powershell
py -m pip install --user pipx
py -m pipx ensurepath
```

Depois, nas pastas `livrePL` e `advplab`, execute `pipx install --editable .` como no fluxo acima.

### Alternativa para desenvolvimento com venv

Se não quiser instalar um comando global, crie um ambiente virtual dentro do checkout:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

Nesse caso, o comando fica disponível somente enquanto o ambiente virtual estiver ativado. O runtime do AdvPLab localiza os módulos do LivrePL no diretório irmão `../livrePL`; mantenha os dois repositórios nessa estrutura.

Depois, a partir do diretorio de qualquer fonte:

```powershell
advplab -run TRNSOL02.prw
```

Para conferir a instalação com os arquivos distribuídos neste repositório, execute na raiz do AdvPLab:

```powershell
advplab -run examples/getmv.prw --fixture fixtures/getmv.json
```

Esse exemplo lê `MV_ADMIN` e imprime `000007`. Os fontes `TRNSOL02.prw`, `TRNSOL01.prw`, `EX1.prw` e `ZA1MVC.prw` usados em outras seções são exemplos de projetos AdvPL externos; não estão incluídos neste repositório e exigem os respectivos fontes e fixtures.

O executor procura `mock.jsonc` no diretorio do `.prw` e nos diretorios pais. O fixture do diretorio mais proximo prevalece; no mesmo diretorio, `mock.jsonc` tem prioridade. Os nomes antigos `mock.json`, `testlab.jsonc`, `testlab.json`, `advpl-testlab.jsonc` e `advpl-testlab.json` continuam aceitos como fallback para projetos existentes. Tambem e possivel usar `--fixture caminho.jsonc`, `--entry NomeDaFuncao` e `--args-json '[...]'`.

`PREPARE ENVIRONMENT EMPRESA ... FILIAL ...` e `RESET ENVIRONMENT` sao simulados sem abrir AppServer. O corte atual aceita valores literais ou variaveis para empresa/filial; `Date()` usa `DDATABASE` de `ambiente` (formato `AAAA-MM-DD`), `xFilial()` sem argumento usa o alias corrente, `Alert()` escreve `[ALERTA]` no terminal e `ConOut()` escreve sua mensagem sem UI. Sem `--persist`, a escrita via `RecLock` continua apenas em memoria; veja [fase-ex1-ambiente](docs/fase-ex1-ambiente.md).

### Iniciar a configuracao de um projeto

Abra o terminal na pasta do seu projeto AdvPL e execute:

```powershell
advplab --init
```

O comando cria `mock.jsonc` na pasta atual com todas as secoes comentadas. Quando a pasta (ou suas subpastas) tem fontes `.prw`, `.prx` ou `.tlpp`, o `--init` le esses fontes e ja preenche o mock com o que eles usam:

| Secao | O que entra |
|---|---|
| `parametros` | cada `GetMV`/`SuperGetMV`/`GetNewPar`, com o valor padrao do fonte quando ele e literal |
| `tabelas` | as tabelas comuns com dados de exemplo (abaixo) e cada outro alias usado (`SC5->`, `xFilial("SC5")`, `RetSqlName`, `DbSelectArea`, `%table:%`, `TamSX3("C5_NUM")`), com os campos lidos, o campo de filial e um registro modelo |
| `funcoes` | funcoes chamadas que nao estao nos fontes da pasta nem no AdvPLab (as `U_` de outros fontes da pasta sao carregadas, como no RPO); argumentos passados com `@` viram `referencias`; `Aviso` recebe o botao 1 |
| `ambiente` | `cEmpAnt`, `cFilAnt`, `dDataBase` e as variaveis publicas lidas (`ParamIXB`, `Inclui`, `Altera`, `aRotina`, `__cUserId`, `oMainWnd`, `MV_PAR01`...) |
| `dialogos` | cada `DEFINE MSDIALOG`, com as variaveis de `MSGET`/`COMBOBOX`/`CHECKBOX` e a do botao de confirmar |
| `especificidadesPrw` | cada `MsgYesNo` com texto literal, respondendo `.T.` |
| `cenariosApi` | uma requisicao por rota `@Get`/`@Post`/... (`:id` vira `1`) |
| `respostasHttp` | cada `FWRest():New(url)` com `SetPath` e verbo usados |

```text
[OK] Lidos 7 fonte(s): 0 parametro(s), 9 tabela(s), 17 funcao(oes) sem simulacao, 1 dialogo(s), 2 rota(s) REST, 1 chamada(s) FWRest
```

A leitura e textual e tambem funciona em fontes que o AdvPLab ainda nao executa. Os valores sao modelos (texto vazio, zero, `null`): o mock valida os fontes de imediato, mas ajuste os dados ao caso testado. Comentarios no arquivo dizem de onde veio cada item. Sem fontes na pasta, o mock vem com as secoes vazias e valores locais de exemplo para `FwGetUserName`, `DDATABASE`, `TIME` e `CUSERLOCAL`. Esses valores sao deterministas e nao consultam o usuario, relogio ou diretorio do Protheus real. Pastas ocultas, `.venv`, `node_modules`, `build` e `dist` sao ignoradas. Depois, execute:

```powershell
advplab -run rotina.prw
```

#### Tabelas comuns com dados de exemplo

Todo mock gerado (`--init`, com ou sem fontes, `--mvc1` e `--api`) ja traz estas tabelas
preenchidas, com dados coerentes entre si (`common_tables.py`):

| Tabela | Registros |
|---|---|
| `SM0` | empresa 01, filiais 01 (matriz) e 02 |
| `SA1` | clientes 000001 a 000003, loja 01 (000003 bloqueado) |
| `SA2` | fornecedores 000001 e 000002 |
| `SB1` | produtos PA0001 a PA0003 e o servico SV0001 |
| `SE4` | condicoes 001 (a vista) e 002 (30/60) |
| `SF4` | TES 001 (entrada) e 501 (saida) |
| `SC5`/`SC6` | pedido 000001 em aberto com tres itens (total 7.898,00), 000002 faturado e 000003 so na filial 02 |
| `SF2`/`SD2` | nota 000000001 serie 1 do pedido 000002 |

Os campos trazem `tipo`, `tamanho`, `decimais` e `titulo` (para `TamSX3`, `PadR` e browse);
datas em `AAAA-MM-DD`. Cadastros sao compartilhados (`"compartilhamento": "C"`, filial em
branco) e movimentos exclusivos (`"E"`), entao `xFilial` responde como no Protheus. Um campo
lido no fonte que nao esta na tabela comum entra em branco (ou zero) em todos os registros.
No `--mvc1`/`--api` com `--table` de uma tabela comum, vale a tabela do projeto. Apague ou
ajuste os registros a vontade: o mock e seu.

Se `mock.jsonc` ja existir, `--init` informa o erro e preserva seu conteudo. O comando da CLI é `advplab`. Para atualizar uma instalacao existente, execute `pipx install --force --editable .` na pasta deste repositorio.

### Criar um projeto MVC tipo 1

Na pasta em que deseja criar os arquivos, execute:

```bash
advplab --mvc1 --table ZA4
```

Cria o subdiretorio `Fontes` automaticamente, se necessario. Gera `Fontes/ZA4MVC.prw` com browse, MenuDef, ModelDef e ViewDef; `mock.jsonc` com a tabela simulada, o cenario `incluir-registro` e os mesmos valores locais de exemplo de `--init`; `README.md`; `AGENTS.md`; `.gitignore`; e a skill `.agents/skills/monasteiro/SKILL.md`. A skill orienta agentes sobre fontes, fixtures, MVC, browse, validacao local e compilacao, com padroes extraidos dos projetos usados como corpus pelo AdvPLab. O README gerado ensina a copia-la para `~/.codex/skills/monasteiro`. `--table` e opcional: `advplab --mvc1` usa ZA1. Aliases devem ter tres caracteres alfanumericos e comecar com letra; minusculas sao convertidas para maiusculas.

```bash
advplab -validate Fontes/ZA4MVC.prw
advplab -run Fontes/ZA4MVC.prw
advplab -run Fontes/ZA4MVC.prw --mvc-case incluir-registro
```

Os campos `ZA4_FILIAL`, `ZA4_COD` e `ZA4_DESC` sao exemplos. Ajuste os campos do fixture e a chave primaria do fonte ao dicionario real. O gerador nao consulta SX3 nem cria tabelas no Protheus. O menu gerado inclui visualizar, incluir, alterar e excluir; o teste local automatizado cobre inclusao, sem reproduzir a interface MVC.

O `.gitignore` gerado ignora `state.json` e os artefatos binarios/metadados criados em `.vscode/.advpl/` e `.vscode/advpl/`, preservando arquivos de configuracao como `.vscode/settings.json` para decisao do projeto.

Se o fonte, `mock.jsonc`, `README.md`, `AGENTS.md`, `.gitignore` ou a skill `monasteiro` ja existir no destino, o comando recusa a geracao e preserva os arquivos. Use uma pasta vazia; nao combine `--mvc1` com `--init` ou opcoes de execucao.

### Criar uma API REST (`--api`)

Na pasta em que deseja criar os arquivos, execute:

```bash
advplab --api --table ZA4
```

Gera `Fontes/ZA4API.tlpp` com cinco rotas TLPP sobre a tabela (`GET /api/za4`,
`GET /api/za4/:codigo`, `POST /api/za4`, `PUT /api/za4/:codigo` e
`DELETE /api/za4/:codigo`), `Fontes/ZA4CLI.prw` com um cliente `FWRest` que consome a
listagem, `mock.jsonc` com a tabela, oito cenarios em `cenariosApi` (sucesso, 400, 404 e
409) e a resposta simulada do cliente em `respostasHttp`, alem de `README.md`, `AGENTS.md`,
`.gitignore` e a skill Monasteiro. `--table` e opcional (padrao ZA1) e segue as mesmas
regras do `--mvc1`; arquivos existentes nunca sao sobrescritos.

```bash
advplab -validate Fontes/ZA4API.tlpp
advplab -run Fontes/ZA4API.tlpp --api-all
advplab -run Fontes/ZA4API.tlpp --api-case incluir
advplab -run Fontes/ZA4CLI.prw
```

Os campos `ZA4_FILIAL`, `ZA4_COD` e `ZA4_DESC`, o indice 1 e o `#Define TAM_COD` sao
exemplos: ajuste-os ao SX3 e ao SIX reais.

### Cenarios de API REST

Rotas TLPP sao funcoes anotadas, como no AppServer:

```advpl
#Include "tlpp-core.th"
#Include "tlpp-rest.th"

@Get("/api/clientes/:id")
User Function CliGet()
    Local oParams := oRest:getPathParamsRequest()
    Local oResp   := JsonObject():New()

    oResp["id"] := oParams["id"]
    oRest:setKeyHeaderResponse("Content-Type", "application/json")
    oRest:setResponse(oResp:ToJson())
Return .T.
```

Cada item de `cenariosApi` descreve uma requisicao e, opcionalmente, o que se espera dela:

```jsonc
"cenariosApi": [
  {
    "nome": "consultar",
    "metodo": "GET",                       // GET, POST, PUT, PATCH ou DELETE
    "caminho": "/api/clientes/42?campos=nome",
    "cabecalhos": {"tenantId": "01,010001"},
    "query": {"pagina": "1"},              // somado a query do caminho
    "corpo": {"nome": "Ana"},              // objeto/array viram JSON; texto vai como esta
    "esperado": {
      "status": 200,
      "corpo": {"id": "42"},               // confere so as chaves informadas
      "cabecalhos": {"Content-Type": "application/json"}
    }
  }
]
```

```bash
advplab -run Fontes/Clientes.tlpp --api-case consultar
advplab -run Fontes/Clientes.tlpp --api-all
```

O AdvPLab escolhe a funcao pela anotacao cujo verbo e caminho atendem a requisicao
(`:id` e `{id}` viram path params), cria `oRest` com os dados do cenario, executa a funcao
e mostra status, cabecalhos e corpo. Diferencas em `esperado` encerram com erro e listam
cada divergencia. `esperado.corpo` como texto compara a resposta inteira; listas precisam ter
o mesmo tamanho. `--api-all` roda todos os cenarios, cada um com o mock original, e falha se
algum falhar. Com `--api-case NOME --persist`, as gravacoes vao para `state.json`.

`oRest` segue o TDN: `getBodyRequest()` devolve o texto bruto; `getHeaderRequest()`,
`getQueryRequest()` e `getPathParamsRequest()` devolvem `JsonObject`; `getMethodRequest()`
devolve o verbo; `setResponse()` concatena; `setStatusCode()` troca o status (padrao 200);
`setFault()` troca o corpo e forca 500; `setKeyHeaderResponse()` acrescenta e
`updateKeyHeaderResponse()`/`setHeaderResponse()` substituem cabecalhos;
`resetResponse()` limpa corpo e status e `resetMessageResponse()` limpa so o corpo. Fora de
um cenario de API, usar `oRest` gera erro explicando como executar a rota.

### SQL embutido e consultas

`BeginSql ... EndSql`, `DbUseArea(..., TCGenQry(,,cQuery), cAlias, ...)` e
`MPSysOpenQuery(cQuery, cAlias)` executam o SQL de verdade sobre as `tabelas` do mock,
num SQLite em memoria montado a cada consulta com o estado atual (inclusive o que a
execucao gravou com `RecLock` ou `MSExecAuto`). O `WHERE`, os `JOIN`s e os `EXISTS` do
fonte sao testados com os dados do mock, sem resultados prontos:

```advpl
BeginSql Alias cAlias
    column C5_XREV as Numeric(6,0)
    SELECT C5_NUM, C5_XREV, D_E_L_E_T_ AS EXCLUIDO
      FROM %table:SC5% SC5
     WHERE SC5.C5_FILIAL = %xfilial:SC5%
       AND SC5.C5_XSOLIC = %exp:cSolicId%
       AND SC5.%notDel%
EndSql
```

- `%table:SC5%` e `RetSqlName("SC5")` viram a tabela `SC5`; `%xfilial:%` e `%exp:%` sao
  parametros vinculados, avaliados no AdvPL; `%notDel%` vira `D_E_L_E_T_ = ' '`;
- cada tabela ganha `D_E_L_E_T_` (`"*"` nos registros excluidos) e `R_E_C_N_O_`;
- texto compara ignorando espacos a direita, como o SQL Server: um valor gravado com
  `PadR` casa com um literal curto; datas vao ao banco como `AAAAMMDD`;
- `column X as Date|Numeric(t,d)|Logical` e `TCSetField` convertem o resultado;
- e o dialeto do SQLite, com `TOP n`, `ISNULL`, `LEN` e `WITH (NOLOCK)` adaptados. Uma
  coluna ou tabela que falta no mock gera erro dizendo o que declarar.

### Dicionario: `TamSX3`, `AvKey`, `DbStruct`

`campos` da tabela aceita `tamanho` e `decimais`. Com eles, `TamSX3("C6_VALOR")` devolve
`{14, 2, "N"}`, `AvKey(cValor, "C5_NUM")` completa com espacos, `DbStruct()` traz tipo,
tamanho e decimais, e o campo caractere lido do alias vem com o tamanho do dicionario
(como no banco). Um campo declarado e ausente no registro devolve o vazio do tipo.
`"compartilhamento": "C"` na tabela faz `xFilial` devolver a filial em branco; `"E"`
devolve `cFilAnt`. Sem `indices`, SA1, SA2, SB1, SC5, SC6, SC9, SE4, SF2 e SF4 usam o
indice 1 padrao do Protheus no `DbSeek`.

### `MSExecAuto` com a MATA410

`MSExecAuto({|a, b, c| MATA410(a, b, c)}, aCab, aItens, nOpc)` grava o pedido nas tabelas
do mock, para que o SQL e o `DbSeek` seguintes o encontrem:

- 3 inclui (numeracao seguinte de `C5_NUM` na filial), 4 altera (itens com
  `{"LINPOS", "C6_ITEM", cItem}` alteram o existente e `{"AUTDELETA", "S", Nil}` o
  excluem), 5 exclui;
- confere o dicionario (`campos` de SC5/SC6) e os cadastros presentes no mock: cliente
  (SA1), produto (SB1), TES (SF4), condicao (SE4); `C6_CF` vem de `F4_CF`, com 6 no
  lugar do 5 quando a UF do cliente difere da UF da filial (`SM0`);
- recusa: `lMsErroAuto` fica `.T.` e `GetAutoGRLog()` devolve as mensagens. Para forcar
  uma recusa: `"funcoes": [{"MATA410": {"erro": ["mensagem"]}}]`;
- `Begin Transaction`/`DisarmTransaction()` desfazem a gravacao.

Gatilhos, calculos fiscais e as demais validacoes da MATA410 real nao sao reproduzidos.

### User Functions de outros fontes da pasta

No Protheus todos os fontes estao no RPO. Aqui, quando o fonte chama uma `U_` que nao
esta nele nem no grafo `//usePrw`, o AdvPLab procura a definicao nos fontes da pasta do
projeto (a do `mock.jsonc`, com subpastas) e a carrega:

```text
[PROJETO] User Functions carregadas da pasta: UGAP013C.prw, UGAP013P.tlpp
```

Uma `U_` simulada em `funcoes` prevalece sobre o fonte. `Static Function` continua
restrita ao proprio arquivo.

### Outras funcoes do Protheus

`FWSM0Util():GetSM0Data(cEmp, cFil, {"M0_ESTENT"})` le a tabela `SM0` do mock;
`LockByName`/`UnLockByName` controlam travas por nome na execucao; `FunName`/`SetFunName`;
`FWNoAccent`; `SHA256` e `StrTokArr` (no LivrePL); `GetNewPar(cParametro, xPadrao)`.

- **Dicionario:** `GetSX3Cache(cCampo, "X3_CBOX")` le os atributos de `campos` (`tipo`,
  `tamanho`, `decimais`, `titulo`, `cbox`, `picture`, `obrigatorio`...); campo inexistente
  devolve Nil. `X3Obrigat(cCampo)` le `"obrigatorio": true`.
- **Pilha de chamadas:** `FWIsInCallStack("MATA460")` olha as funcoes em execucao e a lista
  `"PILHACHAMADAS": ["MATA460"]` do `ambiente`, para simular a rotina do Protheus que
  chamou o fonte.

### Areas de trabalho

- `ALIAS->(expr)` e `(cAlias)->(expr)` avaliam a expressao inteira com o alias selecionado
  e voltam a area anterior, como no AdvPL: `(cAlias)->(FieldGet(FieldPos(cCampo)))` le o
  campo de `cAlias`.
- Cada registro tem `R_E_C_N_O_` fixo (guardado fora dos dados): `RecNo()` e `DbGoTo()`
  continuam valendo depois de `DbSetOrder`; `DbSetOrder(0)` volta a ordem de inclusao.
- `DbSeek` compara a chave do indice como o banco: caractere completado ate o `tamanho`,
  data `AAAAMMDD` e numero alinhado a direita. `IndexKey(n)` devolve a expressao do indice
  (`"B1_FILIAL+B1_COD"`); SD2 (1 e 3) e SF2 ganharam indices padrao.
- `Deleted`, `RecNo`, `DbFilter`, `DbClearFilter`, `FieldPut` (exige `RecLock`), `Bof`,
  `LastRec`/`RecCount`, `FCount`, `FieldName`, `Alias` e `IndexOrd`. `RecLock` aceita os
  cinco argumentos (`lSoft`, `lMulti`, `lHelp` sao aceitos e ignorados).

### Transacoes

`Begin Transaction ... End Transaction` e um bloco (LivrePL), como o comando do Protheus
(`BEGIN SEQUENCE` por dentro): `Break` salta para depois do `End Transaction`. As tabelas
voltam ao estado do inicio da transacao mais externa com `DisarmTransaction()` ou quando um
erro atravessa o bloco. Transacoes aninhadas sao aceitas. `InTransact()` informa se ha
transacao aberta e `FwInTTSBreak()` se ela foi desarmada.

### Servidor REST local (`--serve`)

`advplab --serve` publica as rotas REST dos fontes numa porta HTTP local, como o servico
REST do AppServer, para testar com `curl`, Postman ou um front-end:

```bash
advplab --serve                       # fontes com rotas da pasta atual
advplab --serve Fontes/Clientes.tlpp --port 9000
curl -X POST http://127.0.0.1:8080/rest/gap013/pedidos -H "tenantId: 01,010001" -d @pedido.json
```

```text
[SERVE] http://127.0.0.1:8080/rest (Ctrl+C encerra)
  POST   /rest/gap013/pedidos -> U_UGAP013W()
  POST   /rest/gap013/pedidos/validar -> U_G13Check()
[EXECAUTO] MATA410 inclusao: pedido de venda 000401 (1 item(ns))
[SERVE] POST /rest/gap013/pedidos -> U_UGAP013W() -> 201 (71 ms)
```

- As rotas saem de `@Get`/`@Post`/`@Put`/`@Patch`/`@Delete`, com o prefixo `--prefix`
  (padrao `/rest`, como no `appserver.ini`; `--prefix ""` desliga). Rota inexistente: 404;
  metodo nao atendido no caminho: 405 com `Allow`.
- As tabelas do mock ficam em memoria enquanto o servidor estiver no ar: o que um POST
  grava, o GET seguinte enxerga. Reiniciar volta ao mock; com `--persist`, o estado vai
  para `state.json` depois de cada requisicao e o proximo servidor parte dele.
- Erro AdvPL na rota: HTTP 500 com `{"code": 500, "message": ...}`, o erro no terminal e
  o servidor continua. Depois de cada requisicao, transacoes abertas sao desfeitas e as
  travas (`RecLock`, `LockByName`) criadas nela sao liberadas, como no fim da thread do
  AppServer.
- Sem `Content-Type` definido pela rota, a resposta vai como `application/json` quando o
  corpo e JSON e `text/plain` nos demais casos; o texto vai em UTF-8.
- Ctrl+C ou SIGTERM encerram o servidor.
- Escuta em `127.0.0.1` (`--host` muda); sem autenticacao, TLS ou CORS. As requisicoes
  sao atendidas uma por vez. Um cliente `FWRest` dentro dos fontes continua usando
  `respostasHttp` do mock.

### Clientes `FWRest` e funcoes simuladas com JSON

O AdvPLab nao acessa a rede. Cada chamada `FWRest` precisa de uma resposta em `respostasHttp`:

```jsonc
"respostasHttp": [
  {
    "metodo": "POST",                      // GET, POST, PUT ou DELETE
    "url": "https://servidor:8400/rest/gap013/pedidos",
    "status": 201,                         // ou "erro": "Connection refused"
    "corpo": {"pedidos": [{"pedido": "000123"}]},
    "requisicaoEsperada": {                // opcional: confere o que o fonte enviou
      "cabecalhos": {"tenantId": "01,010001"},
      "corpo": {"projeto_id": "P1"}
    }
  }
]
```

A url e comparada com host e path (`SetPath`); a query so e comparada quando a url do mock
tiver `?`. Como no TDN, `Get`/`Post`/`Put`/`Delete` devolvem `.T.` com HTTP 200-201
(200-299 depois de `SetLegacySuccess(.F.)`); com `SetChkStatus(.F.)`, devolvem `.T.` sempre
que houve resposta e `GetResult()` traz o corpo de erro. `GetHTTPCode()` devolve texto.
Uma chamada sem resposta configurada interrompe a execucao indicando metodo e url.

Em `funcoes`, um valor objeto e devolvido como `JsonObject`. A forma
`{"retorno": valor, "referencias": {"2": valor}}` tambem grava valores nos argumentos
passados com `@`, util para simular rotinas que devolvem status e preenchem um objeto:

```jsonc
"funcoes": [
  {"U_UGAP013P": {"retorno": 201, "referencias": {"3": {"pedido": "000123", "situacao": "criado"}}}}
]
```

### `ambiente`: bloco pronto para `mock.jsonc`

Copie a propriedade abaixo para a raiz do seu fixture e ajuste os valores. Este bloco reune todas as chaves de ambiente com significado proprio no runtime atual; as de e-mail so afetam fontes que usam `TMailManager`/`TMailMessage`. `0` significa sucesso simulado nesses resultados.

```jsonc
"ambiente": [
  {"DDATABASE": "2026-09-25"},
  {"TIME": "12:34:56"},
  {"CUSERLOCAL": "C:\\testlab"},
  {"MODEL_OPERATION": 2},
  {"MAIL_INIT_RESULT": 0},
  {"MAIL_TIMEOUT_RESULT": 0},
  {"MAIL_CONNECT_RESULT": 0},
  {"MAIL_AUTH_RESULT": 0},
  {"MAIL_SEND_RESULT": 0},
  {"MAIL_ERROR_MESSAGE": "Falha SMTP simulada"}
]
```

`DDATABASE` alimenta `Date()`/`dDataBase`; `TIME` alimenta `Time()`; `CUSERLOCAL` e um caminho simulado, nao um diretorio criado pelo AdvPLab. `MODEL_OPERATION` controla `GetOperation()` fora de `--mvc-case` (padrao `2`; durante um cenario de inclusao, o AdvPLab usa `3`). Altere um resultado `MAIL_*_RESULT` para um numero diferente de zero para simular falha; `MAIL_ERROR_MESSAGE` e usado quando o fonte chama `GetErrorString()`.

Ha ainda entradas que dependem do fonte, sem valor universal para copiar: `RECLOCK_<ALIAS>` (por exemplo, `{"RECLOCK_ZA2": false}`) faz `RecLock`/`DbRLock` falhar nesse alias; sem a entrada, o bloqueio e permitido. `PARAMIXB`, `AHEADER` e `ACOLS` podem ser declarados como valores/arrays globais, mas precisam ter a estrutura e os indices esperados pelo `.prw` testado. Outros nomes em `ambiente` tambem viram globais do interpretador; isso nao cria automaticamente uma funcao ou uma integracao Protheus. Parametros lidos por `GetMV` pertencem a `parametros`, nao a `ambiente`.

```text
-run ARQUIVO.PRW       fonte AdvPL alvo da execução ou simulação
--fixture ARQUIVO.JSONC fixture específico; aceita também .json
--entry FUNCAO         entrada; opcional, usa a primeira User Function
FUNCAO                 alternativa posicional a --entry, depois do fonte
--arg TEXTO            argumento textual; pode repetir
--args-json ARRAY       argumentos da entrada como array JSON
--name-profile PERFIL    legacy10 (padrao, 10 caracteres historicos) ou modern (padrao em .tlpp)
--mvc-case NOME          executa cenario MVC de inclusao definido no fixture
--persist                carrega e salva registros no state.json ao lado da fixture
```

Para comandos simples compativeis com o LivrePL, a funcao pode vir logo depois do fonte e `--arg` pode ser repetido:

```bash
advplab --run Fontes/Utils.prw Soma --arg 2 --arg 3
```

Use `--args-json` quando precisar preservar tipos JSON, como numeros, booleanos ou arrays. Nao misture `--arg` com `--args-json`, nem a funcao posicional com `--entry`.

### Persistencia opcional em `state.json`

```powershell
advplab -run EX1.prw --persist
advplab -run EX1.prw --persist
```

O primeiro comando parte dos `registros` de `mock.jsonc` se ainda nao houver `state.json`. Cada execucao seguinte com `--persist` carrega o estado anterior; apos uma execucao bem-sucedida que alterou registros, o AdvPLab substitui `state.json` por um snapshot JSON. O arquivo fica no mesmo diretorio da fixture descoberta (ou informada por `--fixture`) e e ignorado pelo Git nos projetos deste workspace. O arquivo de mock nunca e reescrito. Sem `--persist`, a execucao ignora `state.json` e usa apenas a fixture. Estado invalido ou alias nao declarado causa erro sem sobrescrita; erro de execucao ou divergencia de expectativa MVC tambem nao grava. Nao execute duas gravacoes simultaneas no mesmo `state.json`: bloqueio de concorrencia ainda nao esta implementado.

Para MVC1, use `advplab -run ZA1MVC.prw --mvc-case incluir-livro-valido --persist`. Uma inclusao aprovada fica disponivel para o proximo `-run ... --persist`; uma inclusao rejeitada nao cria nem altera o estado. Expectativas absolutas como `totalRegistros: 2` continuam sendo verificadas contra o estado carregado, portanto repetir o mesmo caso de inclusao pode falhar por ja existir um registro anterior. Para voltar ao ponto inicial, guarde ou remova conscientemente o `state.json`; isso nao altera o JSONC.

Para `GetSXENum(cAlias, cCampo)`, declare a regra na tabela do fixture: `"numeracao": {"ZA2_COD": {"digitos": 6, "inicio": 1}}`. O runtime verifica que o campo existe, calcula o maior codigo numerico dos registros carregados e reserva o proximo valor preenchido com zeros. Chamadas repetidas na mesma execucao nao repetem numero; com `--persist`, os registros de `state.json` entram no calculo da execucao seguinte. Registros sem codigo sao ignorados; valores nao numericos, estouro de largura e ausencia da regra geram erro explicito. Isto simula o caso de dois argumentos, nao o servico SXE/SXF/License Server nem a semantica completa de `ConfirmSX8`/`RollbackSX8`.

### Cenarios de inclusao MVC

Defina `cenariosMvc` no `mock.jsonc` e selecione um cenario por nome:

Atualmente, o campo `operacao` aceita apenas `"incluir"`. Outras operacoes sao rejeitadas com erro explicito.

```jsonc
"cenariosMvc": [
  {
    "nome": "incluir-preco-negativo",
    "operacao": "incluir",
    "dados": {"ZA1MASTER": {"ZA1_COD": "000002", "ZA1_PRECO": -10}},
    "esperado": {"salvou": false, "totalRegistros": 1}
  }
]
```

```powershell
advplab -run ZA1MVC.prw --mvc-case incluir-preco-negativo
```

O `Activate()` do browse chama `ModelDef` no escopo ativo da entrada, preenche o modelo com `dados`, executa o bloco de pos-validacao (`bPost`) e compara `salvou` e, se declarados, `totalRegistros` e `registro` (ultimo registro completo). Uma inclusao aprovada acrescenta o registro ao runtime e, com `--persist`, ao `state.json`; o JSONC nao e alterado. Erro de expectativa retorna codigo `1`. A primeira versao aceita um unico `AddFields`/alias no `MPFormModel`, com campos `C` e `N` declarados na fixture; nao simula a UI, `ViewDef`, persistencia Protheus ou outras operacoes MVC. Sem `--mvc-case`, `-run` conserva o browse headless anterior.

O perfil de nomes e passado ao LivrePL na validacao e na execucao. O padrao e `legacy10`, que segue o limite historico de dez caracteres e detecta colisoes de nomes; quando o fonte informado e `.tlpp`, que aceita nomes longos, o padrao e `modern`. Para usar nomes completos num `.prw`, passe `--name-profile modern`. O perfil legado tambem considera `U_` mais oito caracteres para `User Function`. Quando um nome de funcao passa do limite, ele mostra um `[AVISO]` com o nome cortado e continua.

### Dependencias locais com `usePrw`

Um fonte pode declarar dependencias locais pela convencao:

```advpl
//usePrw('ENVEMAIL.prw')
//usePrw('NOTIFSOL.prw')
```

Cada declaracao deve ocupar sua propria linha. O caminho e relativo ao arquivo que contem o comentario, deve terminar em `.prw` e permanecer dentro do diretorio do fonte principal. O AdvPLab carrega as dependencias recursivamente, evita duplicacao/ciclos e gera erro claro quando o arquivo nao existe.

As funcoes dos arquivos carregados participam da validacao semantica e da execucao. Uma `User Function EnviarEmailSolicitacao()` pode ser chamada por outro fonte como `U_EnviarEmailSolicitacao()`, conforme a convencao do AdvPL. `Static Function` fica restrita ao proprio fonte, conforme a [documentacao da TOTVS](https://tdn.totvs.com/display/framework/FUNCTION). O AdvPLab ainda aceita `Function` publica entre fontes na simulacao, mas o compilador Protheus usado em `desafio1-solicitacao-compra` rejeitou `Function` simples no fonte customizado; para auxiliares compartilhados nesse ambiente, use `User Function` e chamadas `U_...`. O comentario `//usePrw` e inofensivo para o compilador Protheus e serve como mapa para pessoas, AdvPLab e compilacao recursiva.

### Preview do browse no terminal

Na pasta do projeto:

```bash
advplab --preview Fontes/ZA4MVC.prw
```

Mostra o titulo do browse, as acoes de `aRotina`/`MenuDef`, colunas e ate 20 registros do mock. Usa `--fixture caminho/mock.jsonc` para escolher os dados. Datas aparecem em DD/MM/AAAA e numeros seguem os decimais declarados. Colunas largas sao divididas em grupos para caber no terminal.

O preview usa os dados locais; nao consulta a tabela do Protheus. Se o mock estiver vazio, exibe cabecalhos e a mensagem de tabela vazia. O comando executa a entrada no ambiente simulado ate o primeiro Activate do browse, sem executar as acoes do menu nem os comandos posteriores a esse browse. Nao aceita `--persist` ou `--mvc-case`.

Exemplo completo, com dados ficticios incluidos neste repositorio:

```bash
advplab --preview examples/preview-browse.prw --fixture fixtures/preview-browse.jsonc
```

Titulos das colunas usam AddColumn/SetFields do fonte ou `titulo`, `descricao`, `nome` dos campos no mock, nessa prioridade. `visivel: false` oculta um campo automatico. O resultado e uma aproximacao textual; nao reproduz layout, cores, botoes interativos, permissao de acesso ou o dicionario SX3 real. Consulte [detalhes e limites](docs/fase-preview-browse.md).

Colunas calculadas podem consultar outra tabela simulada com `Posicione()`. A tabela precisa declarar os campos e o indice usado no `mock.jsonc`:

```jsonc
{
  "SB1": {
    "campos": [
      {"nome": "B1_FILIAL", "tipo": "C"},
      {"nome": "B1_COD", "tipo": "C"},
      {"nome": "B1_DESC", "tipo": "C"}
    ],
    "indices": {"1": ["B1_FILIAL", "B1_COD"]},
    "registros": [
      {"B1_FILIAL": "01", "B1_COD": "PROD1", "B1_DESC": "Produto de teste"}
    ]
  }
}
```

```advpl
Posicione("SB1", 1, xFilial("SB1") + ZA4->ZA4_PROD, "B1_DESC")
```

Na simulacao, `Posicione` usa a ordem declarada em `indices`, devolve texto vazio quando a chave nao existe e gera erro claro para alias, ordem ou campo invalidos. A area corrente e restaurada depois da consulta; o alias pesquisado permanece posicionado no registro encontrado.

### Compilacao real recursiva no RPO (opcional)

`-validate` e `-run` continuam **locais e headless**. Para recompilar no RPO conectado ao AppServer, use `-compile`. Essa opcao chama o `advpls`/`advpls.exe` do [TDS-CLI oficial](https://github.com/totvs/tds-ls/blob/master/TDS-CLi.md); ela nao simula a tecla Ctrl+F9 e nunca roda implicitamente. O AdvPLab procura o executavel no `PATH` ou na extensao TOTVS do VS Code; se necessario, informe `--tds-cli`.

Primeiro confira o plano, sem conexao nem escrita no RPO:

```powershell
advplab -compile TRNSOL01.prw --dry-run
```

Por padrao, conecte e autentique o servidor no VS Code e execute:

```bash
advplab -compile Fontes/ZA4MVC.prw
```

O comando usa a conexao Protheus salva pelo VS Code para o usuario atual. Nao precisa informar usuario, senha ou `--tds-config`. Se a sessao nao estiver disponivel, reconecte o servidor no VS Code. `--include` permite substituir os includes salvos. O AdvPLab nao altera a configuracao do VS Code. O desenho tecnico, a evidencia de compilacao e os limites ficam em [Compilacao recursiva no RPO](docs/fase-compilacao-rpo.md).

Como alternativa, para compilar com autenticacao explicita, crie **fora do repositorio** um arquivo privado `tds-auth.ini` em CP1252 com sua conexao real (nao compartilhe nem versione usuario, senha ou token):

```ini
[authentication]
action=authentication
server=SEU_APPSERVER
port=PORTA_TDS
secure=0
build=AUTO
environment=SEU_AMBIENTE
user=SEU_USUARIO
psw=SUA_SENHA
```

Se sua instalacao exigir token de compilacao, acrescente uma secao `[authorization]` com `action=authorization` e o token conforme a [documentacao TOTVS](https://github.com/totvs/tds-ls/blob/master/TDS-cli-script.md). O AdvPLab aceita nesse arquivo somente `[user]`, `[authentication]` e `[authorization]`, criando sozinho a acao de compilacao. Informe ao menos uma pasta de includes existente:

```powershell
advplab -compile TRNSOL01.prw --tds-config 'C:\caminho-privado\tds-auth.ini' --include 'C:\caminho\includes'
```

O AdvPLab compila o grafo `//usePrw` com dependencias antes dos chamadores. Isso exige acesso ao AppServer, autenticacao, includes corretos e permissao de compilacao/acesso exclusivo ao RPO, conforme a [documentacao TDS-VSCode](https://github.com/totvs/tds-vscode/blob/master/docs/compilation.md).

Quando funcoes foram movidas entre fontes e o RPO ainda guarda os simbolos antigos, informe a ordem completa explicitamente. Por exemplo, para liberar as antigas `U_Z04*` de `TRNSOL01.prw` antes de compilar `OUACOES.prw`:

```powershell
advplab -compile TRNSOL01.prw --dry-run --compile-order 'ENVEMAIL.prw,NOTIFSOL.prw,UTILS.prw,TRNSOL01.prw,OUACOES.prw'
```

Repita com `--tds-config` e `--include` sem `--dry-run` para compilar nessa ordem. A ordem deve listar todos os fontes descobertos exatamente uma vez. Erros do TDS-CLI retornam codigo de saida nao zero; o AdvPLab nao exclui objetos do RPO automaticamente.

Para validar todas as funções do arquivo sem executar nenhuma delas:

```powershell
advplab -validate TRNSOL02.prw
```

O comando falha com erro de lexer, parser ou semântica quando encontra sintaxe inválida, construção sem suporte, variável não declarada ou função inexistente. O diagnóstico preserva a numeração do `.prw` original, inclusive quando existem diretivas `#include`, mostra a linha e aponta a coluna aproximada:

```text
SyntaxError: Token inesperado TokenType.NEWLINE (None)
  31 |     Local nI :=
     |                 ^
  --> C:\projeto\TRNSOL02.prw:31:13
```

Em um terminal interativo, o erro é exibido em vermelho e o processo termina com código `1`. Defina a variável de ambiente `NO_COLOR` para desativar cores. Saídas redirecionadas e ferramentas sem TTY recebem texto puro automaticamente.

Todo `.prw` precisa de `#Include "protheus.ch"` ou `"totvs.ch"` (ou outro include que os carregue): deles vem `User Function`, `CRLF`, `Default` e outros comandos. Sem ele, `-validate`, `-run`, `--preview` e `--serve` terminam com erro. A exigencia em fontes que so tem `Function` ou `Static Function` e uma convencao do AdvPLab. Fontes `.tlpp` nao precisam do include.

Por exemplo, `Local oStmt := Nilo` produz `SemanticError: Variável 'Nilo' não declarada`. `Nil` continua sendo reconhecido normalmente como o literal AdvPL. A atribuição direta a um nome ainda segue a semântica Clipper/AdvPL já adotada pelo LivrePL: `x := 1` pode criar uma variável `PRIVATE` implícita.

Uma `PRIVATE` declarada no fonte pode ser acessada por outra funcao enquanto seu escopo dinamico estiver ativo. Por isso, `-validate` aceita o nome em funcoes auxiliares; `-run` ainda gera erro se a funcao for executada sem a `PRIVATE` ativa. Variaveis `LOCAL` continuam restritas a funcao que as declarou. O diagnostico de nome ausente aponta para a linha da leitura, nao para uma mencao anterior em comentario ou declaracao.

O AdvPLab aplica uma **convenção estrita de organização**: no início de cada função ou método, declare `LOCAL`/`STATIC`, depois `PRIVATE` e por último `PUBLIC`, antes dos comandos executáveis. Uma declaração fora dessa ordem ou dentro de `If`/`For`/outro bloco gera `SemanticError` na linha da declaração. Exemplo: `Private nP := 1` seguido de `Local nL := 2` falha em `-validate` e `-run`. Esta é uma política de validação do AdvPLab; a [documentação da TOTVS](https://tdn.totvs.com/pages/viewpage.action?pageId=6063095) não impõe a mesma ordem como regra geral da linguagem AdvPL.

Para fontes MVC, a validacao tambem confere acoes literais `VIEWDEF.<modulo>` e `U_<nome>` (com ou sem `()`) de `ADD OPTION` contra as `User Function` carregadas. Por exemplo, `ACTION 'U_Z04CAN'` exige `User Function Z04CAN()` no fonte atual ou em um `//usePrw` carregado; uma funcao `Static` de mesmo nome nao atende a referencia. Uma resposta explicitamente configurada em `funcoes` do fixture tambem e aceita. Acoes calculadas dinamicamente nao sao verificadas estaticamente. A validacao tambem confere campos literais de `SetPrimaryKey({ ... })` contra a fixture e IDs literais de `GetValue('SUBMODELO', 'CAMPO')` contra `AddFields`/`AddGrid`. Isso ocorre mesmo que as funcoes MVC nao sejam executadas pela entrada headless. Por exemplo, `ZA1MASTE` em vez de `ZA1MASTER` falha tanto em `-validate` quanto em `-run`.

Da mesma forma, `Local aArea := GetAreaTESTE()` produz `SemanticError: Função 'GetAreaTESTE' não encontrada`. São aceitas as funções declaradas no próprio fonte, os built-ins implementados pelo LivrePL/AdvPLab, construtores de classes e funções simuladas em `funcoes` no JSON. Para validar uma simulação declarada em outro fixture, informe `--fixture arquivo.json` também com `-validate`.

Sem instalar, o mesmo fluxo pode ser executado dentro deste repositorio:

```powershell
python main.py -run examples/getmv.prw --fixture fixtures/getmv.json --entry ex
```

Funcoes de entrada com parametros podem ser chamadas assim:

```powershell
advplab -run NOTIFSOL.prw --entry NotificarSolicitacao --args-json '["ENVIO"]'
```

Saida:

```text
000007
```

Exemplo de diálogo e mensagens sem UI:

```powershell
advplab -run examples/ui-headless.prw --fixture fixtures/ui-headless.json
```

Saída:

```text
[MSDIALOG] Cadastro sem UI
[ALERTA] Atencao: Falha simulada
[INFO] Resultado: Operacao concluida
[INFO] MsgYesNo: Resposta configurada: nao
```

A pergunta `Continuar?` não é impressa; ela apenas seleciona o ramo `false` configurado no fixture.

## Rodar os testes

```powershell
python -m unittest discover -s tests -v
```

A suíte inclui fontes `.prw` propositalmente inválidos em `tests/fixtures` para conferir sintaxe incompleta, identificador não declarado, linha, trecho, marcador e cor do diagnóstico.

### Simulacao headless de e-mail

O `ENVEMAIL.prw` real e validado e executado pela suite. `TMailManager` e `TMailMessage` sao objetos somente em memoria: nenhuma conexao SMTP e aberta e `Send()` nunca envia uma mensagem real. Um envio aceito e armazenado em `FixtureInterpreter.sent_emails` sem senha, permitindo conferir remetente, destinatario, assunto, tipo e corpo.

Os retornos usam valores numericos em `ambiente`; quando ausentes, o padrao e sucesso (`0`). O bloco completo para copiar esta na secao `ambiente` acima.

Para exercitar o tratamento de erro de `Send()`, configure `MAIL_SEND_RESULT` com valor diferente de zero. `MAIL_ERROR_MESSAGE` sera devolvida por `GetErrorString()`. Tambem possuem suporte headless as funcoes `At`, `Left`, `EncodeUTF8` e `FreeObj`; `EncodeUTF8` preserva a string Python porque nao ha transporte de bytes real.

## Formato do fixture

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
        "campos": [
          {
            "nome": "B1_COD",
            "tipo": "C",
            "titulo": "Código"
          }
        ],
        "registros": []
      }
    }
  ]
}
```

Cada item de `parametros` deve declarar exatamente uma chave. Cada item de `tabelas` deve declarar exatamente um alias, cujo objeto possui a lista `registros` e pode possuir `campos`. As colecoes opcionais `funcoes` e `consultas` configuram respostas deterministicas para integracoes Protheus em modo headless.

O carregador ainda aceita o formato antigo baseado em objetos para manter compatibilidade, mas novos fixtures devem usar somente o formato acima.

O dicionário usa títulos apenas em português. Os campos precisam somente de `nome`, `tipo` e, quando útil para a saída, `titulo`; metadados como `tamanho`, `descricao`, `obrigatorio` e `decimais` não são necessários para a execução headless.

As coleções opcionais `funcoes` e `consultas` substituem integrações externas por respostas determinísticas:

```json
{
  "funcoes": [
    {"FASKFILTROS": true},
    {"MSGYESNO": false}
  ],
  "consultas": [
    {
      "Z04CON": {
        "registros": [
          {"Z04_CODIGO": "000001", "QT_ITENS": 2, "VL_TOTAL": 350.5}
        ]
      }
    }
  ]
}
```

O nome da consulta deve coincidir, sem diferenciar maiúsculas e minúsculas, com a função de entrada.

### Respostas de MsgYesNo por fonte e chamada

Como cada `.prw` pode possuir várias confirmações, configure `MsgYesNo` em `especificidadesPrw`:

```json
{
  "especificidadesPrw": [
    {
      "fonte": "TRNSOL02.prw",
      "funcoes": [
        {
          "nome": "MSGYESNO",
          "conteudo": "'Gerar arquivo Excel com o resultado da consulta?', 'Consulta'",
          "retorno": false
        }
      ]
    }
  ]
}
```

- `fonte` é comparado pelo nome do arquivo, sem diferenciar maiúsculas e minúsculas.
- `conteudo` identifica os argumentos da chamada no formato AdvPL, separados por vírgula e espaço.
- `retorno` de `MSGYESNO` deve ser `true` ou `false`.
- Várias chamadas no mesmo fonte são declaradas como vários itens em `funcoes`, cada uma com seu `conteudo`.
- Se duas chamadas tiverem exatamente o mesmo conteúdo e precisarem de respostas diferentes, adicione `"ocorrencia": 1`, `"ocorrencia": 2` e assim por diante. Sem `ocorrencia`, a regra é o padrão para todas as chamadas com aquele conteúdo.
- Em argumentos calculados, `conteudo` deve representar o valor depois da avaliação. Exemplo: se o código monta `"Confirmar " + cCodigo + "?"`, configure o texto final esperado para aquele cenário.
- `MsgYesNo` não imprime a pergunta; ele apenas devolve o valor configurado.
- Sem regra específica, o carregador ainda aceita `{"MSGYESNO": false}` na coleção global `funcoes` por compatibilidade.
- Sem regra específica nem retorno global, a execução falha com uma mensagem que informa fonte e conteúdo procurados.

### Diálogos e ambiente determinístico

`dialogos` aplica o estado final esperado quando o fonte executa `Activate Dialog`:

```json
{
  "dialogos": [
    {
      "fonte": "TRNSOL02.prw",
      "titulo": "Consulta de Solicitacoes - Filtros",
      "variaveis": [
        {"LRET": true}
      ]
    }
  ],
  "ambiente": [
    {"CUSERLOCAL": "C:\\advplab"},
    {"TIME": "12:34:56"}
  ]
}
```

No `TRNSOL02`, `LRET: true` representa o botão Consultar e `false` representa Cancelar. `ambiente` torna o caminho e o nome da exportação reproduzíveis; o arquivo continua virtual.

### Arquivos do servidor e XML

Os fontes nunca leem nem gravam o disco: `Directory`, `File`, `ExistDir`, `MakeDir`/`FWMakeDir`,
`MemoRead`/`MemoWrite`, `FRename`, `FErase`, `FOpen`/`FSeek`/`FRead`/`FClose` e `FCreate`/`FWrite`
usam arquivos em memoria
declarados em `arquivos`. Caminhos aceitam `\` ou `/` e nao diferenciam maiusculas.

```jsonc
"arquivos": [
  // conteudo direto ou lido de um arquivo, relativo a pasta do mock
  {"caminho": "\\importadorxml\\inn\\nota1.xml", "conteudo": "<nfcomProc>...</nfcomProc>"},
  {"caminho": "\\importadorxml\\inn\\nota2.xml", "arquivo": "xml/nota2.xml"},
  // pasta que ja existe, vazia
  {"pasta": "\\importadorxml\\lidos\\"}
]
```

- Como no servidor, `FRename` devolve `-1` e `MemoWrite` devolve `.F.` quando a pasta de
  destino nao existe; `FWMakeDir` cria a pasta (e as intermediarias). `FCreate` cria a pasta
  se faltar.
- Ao fim do `-run`, cada arquivo criado, alterado ou removido aparece como
  `[ARQUIVO] criado: \importadorxml\lidos\nota1.xml`. O mock no disco nao muda.
- `XmlParser(cXml, "_", @cErro, @cAviso)` devolve o no raiz: filhos e atributos viram
  propriedades `_NOME` em maiusculas (`oXml:_NFCOMPROC:_NFCOM:_INFNFCOM:_ID:TEXT`), filhos
  repetidos viram array, e cada no tem `:TEXT`, `:REALNAME` e `:TYPE` (`NOD` ou `ATT`). O
  prefixo de namespace e descartado. XML invalido devolve Nil e preenche `cErro`.
  `XmlChildEx(oNo, "_DET")` devolve o filho ou Nil.
- `FWLoadSM0()` monta uma linha por registro da `SM0` do mock, com as 24 posicoes do
  `fwcommand.ch`: 1 `M0_CODIGO`, 2 `M0_CODFIL`, 6 `M0_NOME`, 7 `M0_FILIAL`, 12 recno, 17
  `M0_NOMECOM` e 18 `M0_CGC`; as demais ficam vazias. `FWxFilial` e `FWTamSX3` equivalem a
  `xFilial` e `TamSX3`.
- Constantes de `fileio.ch` (`FO_READ`, `FO_SHARED`, `FS_SET`, `FS_END`...), `prconst.ch`
  (`CONTROL_ALIGN_*`) e `colors.ch` (`CLR_BLACK`, `CLR_HRED`...) ja existem sem `#define`, com os
  valores dos includes da TOTVS.

### Telas com objetos

`MSDialog():New`, `FWLayer`, `TWBrowse`, `TSay`, `TBitmap`, `TMultiGet` e `TFont` funcionam sem
SmartClient: layout e cores nao tem efeito. No `Activate`, o AdvPLab imprime a tela (`[TELA]`:
as linhas de cada grade pelo `bLine`, com `>` na linha posicionada, e o texto de cada
`TMultiGet`) e executa as `acoes` do dialogo, na ordem, como cliques do usuario:

```jsonc
"dialogos": [{"fonte": "NFCOMA01.prw", "titulo": "Monitor de Importação NFCom", "acoes": [
  {"selecionar": "Com erro (ERRO)", "linha": 1},   // foco (bGotFocus) e bChange da grade
  {"duploClique": "Processados (LIDOS)", "linha": 1}, // bLDblClick
  {"clicar": "Reprocessar"}                          // bLClicked do TSay (ou TBitmap) com esse texto
]}]
```

- A grade e achada pelo titulo da janela do `FWLayer` em que foi criada (ou do dialogo).
- Dialogo sem `acoes` (como um visualizador aberto por uma acao) e mostrado e fechado.
  `oDlg:End()` encerra as acoes restantes.
- `FWAlertInfo`/`Warning`/`Error`/`Success` escrevem `[INFO]`, `[ALERTA]`, `[ERRO]` e
  `[SUCESSO]`; `MsgYesNo` continua vindo de `especificidadesPrw`. `FindFunction` procura as
  funcoes carregadas e as nativas.

## Testar um novo projeto

1. Crie `mock.jsonc` na pasta dos fontes do caso de teste. Para projetos com varios desafios, use um fixture por pasta; a CLI prefere o fixture mais proximo do `.prw`.
   Nos fixtures versionados, mantenha sempre `parametros`, `tabelas`, `funcoes`, `ambiente`, `dialogos`, `especificidadesPrw` e `consultas`, usando `[]` para secoes vazias.
   `mock.jsonc` aceita comentarios e virgulas finais. Para fixtures legados ou caminhos explicitos em `.jsonc`, JSONC aceita comentarios `//` e `/* ... */` e virgulas finais; dentro de strings, esses caracteres sao preservados. Arquivos `.json` continuam aceitos, mas seguem JSON estrito, sem comentarios nem virgulas finais.
2. Cadastre parâmetros, tabelas, funções externas e consultas usadas pelo fonte.
3. Abra um terminal no diretório do `.prw`.
4. Execute `advplab -run NomeDoFonte.prw`.
5. Para validar o AdvPLab, execute `python -m unittest discover -s tests -v` neste repositório.

A suite propria do AdvPLab usa apenas fontes e fixtures deste repositorio; nao depende dos `.prw` de `desafios-aprendizado`. Os testes de integracao dos casos reais ficam em `desafios-aprendizado/tests` e podem ser executados separadamente naquele repositorio.

## Cobertura atual

### Implementado e interpretado

Estes recursos passam pelo parser e pelo interpretador, portanto sua lógica é executada:

- descoberta automática da primeira `User Function` ou seleção explícita por `--entry`;
- descoberta de `mock.jsonc` no diretório do fonte ou nos diretórios pais, com fallback para os nomes antigos;
- funções `Function`, `User Function` e `Static Function` dentro da cobertura do LivrePL;
- variáveis `Local`, `Private`, `Public` e `Static`;
- atribuições simples, `+=` e `-=`;
- valores texto, numérico, lógico, `Nil` e arrays;
- operadores aritméticos, relacionais e lógicos suportados pelo LivrePL;
- estruturas `If/ElseIf/Else`, `For`, `While`, `Do While`, `Do Case`, `Begin Sequence` e `Try/Catch/Finally/EndTry` (TLPP);
- passagem por referência com `@` em funções de usuário (a alteração volta ao chamador);
- `JsonObject` nativo do LivrePL (`FromJson`, `ToJson`, `GetNames`, `HasProperty`, `DelName`, `GetJsonText`, `GetJsonValue`), com `ValType` igual a `"J"`;
- rotas REST TLPP anotadas (`@Get`, `@Post`, `@Put`, `@Patch`, `@Delete`) com `oRest`, executadas por `--api-case`/`--api-all`;
- cliente `FWRest` (`New`, `SetPath`, `SetPostParams`, `SetGetParams`, `SetChkStatus`, `SetLegacySuccess`, `Get`, `Post`, `Put`, `Delete`, `GetResult`, `GetLastError`, `GetHTTPCode`) com respostas de `respostasHttp`;
- `Processa`, `ProcRegua` e `IncProc` (o bloco é executado e o progresso vira saída `[PROGRESSO]`), `FWGetArea`/`FWRestArea` (também em alias, como `SC5->(FWGetArea())`), `FWUUIDV4`, `IsBlind` (`.T.` durante cenários de API) e `Aviso` com o botão configurado em `funcoes` ou `especificidadesPrw`;
- chamadas de função, funções estáticas, acesso a arrays e retorno de valores;
- classes, métodos e code blocks dentro do subconjunto implementado pelo LivrePL;
- builtins básicos do LivrePL, como `Len`, `AllTrim`, `Upper`, `Lower`, `AAdd`, `Empty`, `ValType` e `cValToChar`;
- builtins Protheus adicionados pelo AdvPLab: `GetMV`, `StrTran`, `Chr`, `Transform`, `DToC` e `MsgStop`;
- `MsgAlert` e `MsgInfo` como saída textual `[ALERTA]` e `[INFO]`, sem janela;
- `MsgYesNo` com retorno determinístico por fonte e conteúdo, sem saída textual;
- `Define MSDialog ... TITLE ... FROM ...` como saída textual `[MSDIALOG]`;
- linhas de controles `@ ...` e `Activate Dialog` como operações sem interface;
- leitura e validação das coleções `parametros`, `tabelas`, `funcoes` e `consultas` do fixture;
- validação semântica de identificadores e chamadas contra parâmetros, declarações, globais, built-ins e funções simuladas;
- descoberta e execucao recursiva de dependencias locais declaradas com `//usePrw('arquivo.prw')`;
- simulacao sem rede de `TMailManager`, `TMailMessage` e `Send()`;
- `GetMV(cParam)` em modo estrito e `GetMV(cParam, lHelp, uDefault)` com valor padrão;
- `SuperGetMV(cParam, lHelp, uPadrao, cFilial)`: lê o mesmo `parametros` do fixture e devolve `uPadrao` quando o parâmetro não existe; sem padrão, erro como no `GetMV`. `lHelp` e `cFilial` são aceitos e ignorados;
- comando `Default` (do LivrePL), depois das declarações `Local`;
- execução integral dos casos isolados `U_SolMailCfg()` e `TextoHtml()` usados nos testes.

### NOTIFSOL.prw interpretado integralmente

O fonte real e sua dependencia `ENVEMAIL.prw` passam juntos por lexer, parser, validacao semantica e interpretacao. A suite executa `ENVIO`, `APROVACAO`, `REJEICAO`, `PROCESSAMENTO` e o evento invalido.

- aliases estaticos `Z02->CAMPO` e `Z03->(...)` leem as tabelas do fixture;
- `DbSetOrder`, `DbSeek`, `Eof`, `Deleted` e `DbSkip` operam somente em memoria;
- `UsrRetMail` e `FwGetUserName` recebem retornos determinísticos de `funcoes`;
- o HTML e montado pela logica original, incluindo totais e resultados por item;
- `U_EnviarEmailSolicitacao()` resolve a dependencia local e captura o envio em memoria, sem SMTP real;
- `--args-json` fornece o `cEvento` da funcao de entrada pela CLI.

### TRNSOL01.prw em modo headless

O fonte real e as dependencias declaradas com `//usePrw` passam por lexer, parser e validacao semantica. Depois da refatoracao em `OUACOES.prw`/`UTILS.prw`, a validacao do projeto alvo pode apontar funcoes `Static` chamadas de outro `.prw`; por exemplo, `fMostraErros()` em `TRNSOL01.prw`. Corrija o escopo dos auxiliares antes de executar o fluxo. Os testes de integracao no projeto alvo cobrem entrada, menu, modelo/view e fluxos de status, mas nao substituem essa validacao.

```powershell
advplab -validate TRNSOL01.prw
advplab -run TRNSOL01.prw
advplab -run TRNSOL01.prw --entry Z04PROC
```

- `Z04`, `Z05` e `Z06` sao registros em memoria; `DbSetOrder` usa `indices` do fixture, quando declarados, para ordenar e buscar pela chave configurada;
- `RecLock`, `MsUnlock` e transacoes alteram apenas os registros da execucao atual; `RECLOCK_Z06: false` em `ambiente` simula falha de bloqueio e exercita o rollback;
- `FWBrowse`, `MPFormModel`, `FWFormView`, `MSDialog` e controles de tela usam adaptadores sem UI; `dialogos` fornece os valores finais da rejeicao;
- confirmacoes `MsgYesNo` de processamento e cancelamento usam `especificidadesPrw` e podem ser alteradas entre `true` e `false`;
- as notificacoes passam pelo codigo real de `NOTIFSOL`/`ENVEMAIL`, mas o envio fica somente em memoria, sem SMTP.

`-run` valida todas as funcoes carregadas, mas executa apenas a entrada escolhida e os ramos que ela chamar. As acoes de menu nao sao clicadas automaticamente. Os adaptadores de controles `@` ignoram callbacks de UI, portanto a validacao headless nao comprova a sintaxe interna desses callbacks, nem substitui compilacao e testes no AppServer/DBAccess.

### Primitivas de banco simuladas

O runtime headless reconhece `DbSelectArea`, `DbSetOrder`, `DbRLock`, `DbCloseArea`, `DbCommit`, `DbCommitAll`, `DbDelete`, `DbGoTo`, `DbGoTop`, `DbGoBottom`, `DbRLockList`, `DbSeek`, `MsSeek`, `DbSkip`, `DbSetFilter`, `DbOrderNickname`, `DbUnlock`, `DbUnlockAll`, `DbUseArea`, `MsUnlock`, `RecLock`, `RLock`, `Select`, `SoftLock` e `Unlock`. `DbGoBotton` (grafia da pergunta) tambem e aceito como alias de `DbGoBottom` na simulacao.

- `Select(cAlias)` apenas informa o numero da area; `DbSelectArea(cAlias|nArea)` a seleciona. `DbUseArea` so reabre aliases declarados em `tabelas`; nao acessa um SGBD real.
- `DbSetOrder(n)` usa `indices`. Para `DbOrderNickname(cApelido)`, declare tambem `"apelidosIndices": {"CODIGO": 1}` na tabela, associando o apelido a uma ordem existente.
- `DbSeek`/`MsSeek` pesquisam pela chave do indice atual; `lSoft` opcional posiciona no proximo registro visivel se nao houver correspondencia. `DbSetFilter({|| ...}, cExpressao)` avalia o bloco na navegacao; a expressao textual e apenas descritiva. `DbSetFilter()` limpa o filtro.
- `DbRLock`, `RLock`, `RecLock` e `SoftLock(cAlias)` simulam bloqueios locais ao processo; `DbRLockList` lista recnos bloqueados. `DbDelete` exige bloqueio e marca `D_E_L_E_T_`, sem remover fisicamente o registro. `DbUnlock`/`Unlock`, `DbUnlockAll` e `MsUnlock` liberam os bloqueios simulados.
- `DbCommit` e `DbCommitAll` validam a chamada, mas nao fazem flush intermediario: com `--persist`, o snapshot e gravado apenas ao fim de uma execucao bem-sucedida. Concorrencia, RDD, transacoes do DBAccess e tempos de espera por lock nao sao reproduzidos.

### desafio0-Fat006 em modo headless

Os quatro fontes da pasta `desafios-aprendizado/desafio0-Fat006` usam um fixture proprio. `U_MSGDANFE`, `A410CONS` e `PE01NFESEFAZ` sao independentes; `UFATE003` carrega `U_MSGDANFE` via `usePrw`. A suite `desafios-aprendizado/tests/test_fat006.py` verifica consolidacao sem duplicatas, preview, mensagem da NF-e, gravacao em SC5 e falha de bloqueio.

- `AScan` avalia blocos de busca e a adaptacao aceita `a[linha, coluna]`;
- `PARAMIXB`, `aHeader` e `aCols` sao valores declarados em `ambiente`; `Type`, `AClone`, `ChkFile`, `ErrorBlock` e `Break` possuem adaptadores headless;
- `FieldPos`, `FieldGet`, `DbStruct`, atribuicao `ALIAS->CAMPO` e `ALIAS->(MsUnlock())` usam tabelas em memoria;
- a CLI executa uma entrada por vez e nao imprime automaticamente seu valor de retorno; os testes automatizados verificam os retornos.

Nada e persistido em SC5 real nem enviado ao emissor NF-e. `ErrorBlock` armazena/restaura o bloco no interpretador, mas nao simula toda a semantica de erros do AppServer.

### TRNSOL02.prw interpretado integralmente

O executor não possui mais um atalho especializado para esse fonte. As três funções são analisadas pelo lexer/parser e os cenários executam seus comandos pelo `FixtureInterpreter`:

- `Z04CON()` executa declarações, montagem do SQL, condições, parâmetros, statement, alias, browse, confirmação e fechamento;
- `fAskFiltros()` executa a declaração do diálogo e seus comandos headless; `dialogos` no fixture aplica os valores simulados durante `Activate Dialog`;
- `fGerarExcel()` executa condição, loop, leitura de campos, `nCnt++`, montagem do HTML e chamadas de arquivo;
- `FWExecStatement():New()`, `SetString()`, `SetDate()`, `OpenAlias()` e `Destroy()` possuem objetos simulados;
- `(cAlias)->(...)` e `(cAlias)->CAMPO` são adaptados para o runtime de alias;
- `DbGoTop()`, `DbSkip()`, `Eof()` e `DbCloseArea()` operam sobre registros em memória;
- `FWBrowse` recebe alias, descrição, colunas e legendas e renderiza os dados no terminal;
- `FCreate`, `FWrite` e `FClose` escrevem em arquivo virtual na memória, sem alterar o disco;
- `Time()` e `cUserLocal` podem ser definidos em `ambiente` para resultados determinísticos;
- os testes cobrem cancelamento do diálogo, consulta vazia, browse com dados e exportação confirmada.

O SQL é montado e seus parâmetros são vinculados pela lógica original, mas não é enviado a um banco. `OpenAlias()` hidrata o alias com `consultas -> Z04CON -> registros` do fixture.

### Limitações que permanecem

- os controles `SAY`, `GET` e `BUTTON` não possuem interação visual; `dialogos` injeta o estado final esperado;
- funções nativas simuladas não aceitam argumentos `@` (exceto `XmlParser` e `FreeObj`); a passagem por referência vale para funções de usuário e para mocks com `referencias`;
- arquivos do servidor ficam só em memória (`arquivos`); telas com objetos não desenham nada, só listam grades e textos e executam `acoes`;
- APIs REST: `--serve` abre uma porta local, mas sem autenticação, TLS, CORS nem paralelismo; não há `WSRESTFUL` (ADVPL clássico) nem `HttpGet`/`HttpPost`; o cliente usa somente `FWRest` com respostas do mock;
- SQL roda no dialeto do SQLite (com `TOP`, `ISNULL`, `LEN` e `NOLOCK` adaptados); `MSExecAuto` só simula a MATA410, sem gatilhos nem cálculo fiscal; outras rotinas automáticas precisam de um retorno em `funcoes`;
- a exportação é validada em memória e não cria um `.xls` físico;
- `FWExecStatement` não interpreta SQL nem aplica automaticamente os filtros aos registros do fixture;
- `DbSetOrder` usa os campos de `indices` quando configurados; sem eles, `DbSeek` usa a ordem dos campos do registro como chave de prefixo. Nao interpreta indices SX2/SIX;
- a cobertura implementada atende todo o `TRNSOL02.prw`, mas ainda não representa qualquer API Protheus ou qualquer `.prw` arbitrário.

### Garantias do fixture

- O fixture é somente entrada; a execução não altera o JSON no disco.
- Nomes de parâmetros, tabelas, funções e consultas são normalizados sem diferenciar maiúsculas e minúsculas.
- APIs ou sintaxes fora da cobertura devem ser implementadas incrementalmente com um caso real e teste automatizado.
- `-validate` sempre analisa todas as funções; `-run` valida o arquivo inteiro antes de executar a entrada.

## Documentacao

- `docs/AI_RULES.md`: regras obrigatorias do agente.
- `docs/CONTEXT.md`: arquitetura e estado consolidado.
- `docs/TODO.md`: roadmap e pendencias.
- `docs/DECISIONS.md`: decisoes de arquitetura.
- `docs/PROMPT.md`: objetivo mestre e bootstrap de sessao.
- `docs/fase-0-levantamento.md` e `docs/fase-1-getmv.md`: entregas tecnicas por fase.
- `docs/fase-1b-casos-reais.md`: primeiros casos extraidos de fontes funcionais.
- `docs/corpus-desafio1-context-map.md`: inventario e priorizacao do corpus real.
- `docs/fase-ui-headless.md`: mensagens e confirmacoes sem interface.
- `docs/fase-trnsol02-integral.md`: validacao e execucao das tres funcoes do primeiro fonte real.
- `docs/contributing.md`: workflow de pull request, skill do AdvPLab e politica de documentacao.

## Decisao de erro do GetMV

Quando o parametro nao existe, o harness gera `AdvPLRuntimeError`. Retornar `NIL` esconderia fixtures incompletos e poderia produzir falso positivo em testes de regra de negocio.

Para gerar MVC tipo 1 com legendas padrao:

```bash
advplab --mvc1 --table ZA4 -legendas
```

Inclui campo de status no mock, cores no browse e opcao Legenda com BrwLegenda. Ajuste os codigos ao SX3 real.
