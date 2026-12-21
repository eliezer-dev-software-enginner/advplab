import json
import re
from pathlib import Path

from fixture_runtime import FixtureError
from mock_scan import append_common_tables


MVC1_SOURCE = '''#Include "TOTVS.CH"
#Include "FWMVCDef.ch"

User Function @TABLE@MVC()
    Local oBrowse := FWMBrowse():New()
    oBrowse:SetAlias('@TABLE@')
    oBrowse:SetDescription('Cadastro @TABLE@')
    oBrowse:Activate()
Return NIL

Static Function MenuDef()
    Local aRotina := {}
    ADD OPTION aRotina TITLE 'Visualizar' ACTION 'VIEWDEF.@TABLE@MVC' OPERATION 2 ACCESS 0
    ADD OPTION aRotina TITLE 'Incluir' ACTION 'VIEWDEF.@TABLE@MVC' OPERATION 3 ACCESS 0
    ADD OPTION aRotina TITLE 'Alterar' ACTION 'VIEWDEF.@TABLE@MVC' OPERATION 4 ACCESS 0
    ADD OPTION aRotina TITLE 'Excluir' ACTION 'VIEWDEF.@TABLE@MVC' OPERATION 5 ACCESS 0
Return aRotina

Static Function ModelDef()
    Local oStruct := FWFormStruct(1, '@TABLE@')
    Local oModel := MPFormModel():New('MODEL_@TABLE@', , {|oModel| .T.})
    oModel:AddFields('@TABLE@MASTER', , oStruct)
    oModel:SetPrimaryKey({'@TABLE@_FILIAL', '@TABLE@_COD'})
    oModel:SetDescription('Cadastro @TABLE@')
Return oModel

Static Function ViewDef()
    Local oModel := FWLoadModel('@TABLE@MVC')
    Local oStruct := FWFormStruct(2, '@TABLE@')
    Local oView := FWFormView():New()
    oView:SetModel(oModel)
    oView:AddField('VIEW_@TABLE@', oStruct, '@TABLE@MASTER')
    oView:CreateHorizontalBox('BOX_@TABLE@', 100)
    oView:SetOwnerView('VIEW_@TABLE@', 'BOX_@TABLE@')
Return oView
'''


MVC1_README = """# Cadastro @TABLE@ - MVC tipo 1

Projeto gerado pelo AdvPLab para a tabela `@TABLE@`.

## Estrutura

```text
Fontes/
    @TABLE@MVC.prw
.agents/
    skills/
        monasteiro/
            SKILL.md
.gitignore
AGENTS.md
mock.jsonc
README.md
```

O fonte inclui browse, MenuDef, ModelDef e ViewDef para um cadastro de uma tabela.
`mock.jsonc` define os dados simulados e aceita comentarios.
Ele inclui valores locais de exemplo para `FwGetUserName`, `DDATABASE`, `TIME` e
`CUSERLOCAL`. Ajuste-os ao cenario do teste; eles nao consultam o Protheus real.

## Executar localmente

Com o comando `advplab` instalado, abra o terminal na raiz deste projeto:

```bash
advplab -validate Fontes/@TABLE@MVC.prw
advplab --preview Fontes/@TABLE@MVC.prw
advplab -run Fontes/@TABLE@MVC.prw
advplab -run Fontes/@TABLE@MVC.prw --mvc-case incluir-registro
```

A validacao deve indicar quatro funcoes. O browse inicial mostra a tabela vazia.
O cenario `incluir-registro` espera `salvou=true, totalRegistros=1`.
Em `cenariosMvc`, o campo `operacao` aceita atualmente apenas `incluir`.
Sem `--persist`, os registros ficam apenas em memoria e o mock nao e alterado.

Para executar uma funcao especifica de qualquer fonte do projeto, informe o caminho,
o nome da funcao e repita `--arg` para cada argumento textual:

```bash
advplab --run Fontes/OutroFonte.prw MinhaFuncao --arg valor1 --arg valor2
```

Use `--args-json '[2, true]'` quando os argumentos precisarem manter tipos JSON. A forma
explicita `--entry MinhaFuncao` continua aceita; nao misture `--entry` com a funcao
posicional nem `--args-json` com `--arg`.

## Ajustar a tabela

Os campos `@TABLE@_FILIAL`, `@TABLE@_COD` e `@TABLE@_DESC` sao exemplos.
Ajuste `tabelas`, `campos` e `cenariosMvc` no mock e a chave primaria em
`ModelDef` conforme o SX3 da tabela real. Acrescente as regras de negocio
na pos-validacao do modelo, que inicialmente aceita qualquer registro.

## Persistencia opcional

```bash
advplab -run Fontes/@TABLE@MVC.prw --mvc-case incluir-registro --persist
advplab -run Fontes/@TABLE@MVC.prw --persist
```

A inclusao grava `state.json` na raiz. O segundo comando exibe o estado salvo.
Repetir a inclusao com `--persist` pode falhar na expectativa de um registro.
Para reiniciar, guarde ou remova conscientemente `state.json`; o mock e preservado.

## Limites

Os testes locais simulam o ambiente sem AppServer e sem banco real.
O menu inclui visualizar, incluir, alterar e excluir; o cenario automatizado
cobre inclusao e nao reproduz a interface grafica MVC.
O gerador nao consulta SX3 nem cria tabelas no Protheus. A compilacao no RPO
exige um ambiente Protheus configurado e os campos reais da tabela.

## Skill Monasteiro

O projeto inclui a skill `.agents/skills/monasteiro/SKILL.md`, com o fluxo de trabalho
para fontes AdvPL, fixtures, MVC, browse, validacao local e compilacao. O `AGENTS.md`
orienta agentes que trabalham neste repositorio a ler a skill antes de alterar o projeto.

Para instalar a skill no Codex do usuario, execute na raiz do projeto:

```bash
mkdir -p ~/.codex/skills/monasteiro
cp .agents/skills/monasteiro/SKILL.md ~/.codex/skills/monasteiro/SKILL.md
```

No PowerShell:

```powershell
New-Item -ItemType Directory -Force "$HOME/.codex/skills/monasteiro"
Copy-Item ".agents/skills/monasteiro/SKILL.md" "$HOME/.codex/skills/monasteiro/SKILL.md" -Force
```

Abra uma nova conversa do Codex depois da instalacao. A copia local no projeto continua
sendo a fonte de verdade; repita a copia quando ela for atualizada.
"""


MONASTEIRO_AGENTS = """# Instrucoes para agentes

Antes de analisar ou alterar este projeto AdvPL, leia integralmente
`.agents/skills/monasteiro/SKILL.md` e siga o fluxo de validacao descrito nela.

Preserve os dados do usuario, nao sobrescreva o `mock.jsonc` e nao inclua artefatos
gerados em `.vscode/.advpl/` ou `.vscode/advpl/` nos commits.
"""


MONASTEIRO_SKILL = """---
name: monasteiro
description: Desenvolver e validar projetos AdvPL/Protheus gerados pelo AdvPLab, com fontes MVC, APIs REST TLPP, clientes FWRest, fixtures, preview, cenarios locais e compilacao opcional no RPO.
---

# Monasteiro

Use esta skill ao criar, corrigir ou testar fontes AdvPL neste projeto. Ela reune os
padroes comprovados nos projetos MVC tipo 1, mestre-detalhe, notificacoes e pontos de
entrada usados como corpus do AdvPLab.

## Comece pelo projeto real

1. Leia `README.md`, `mock.jsonc` e os fontes em `Fontes/`.
2. Confirme o alias, os campos, a chave primaria e os indices usados no fonte.
3. Preserve alteracoes existentes. Antes do commit, revise `git status` e o diff.
4. Trate o SX3 do ambiente como autoridade para tipo, tamanho, decimal, titulo,
   obrigatoriedade e visibilidade no browse. O mock documenta e simula; nao altera o SX3.

## Mantenha fonte e mock sincronizados

- Declare no `mock.jsonc` todas as tabelas, campos e indices lidos pelo fonte.
- Preserve as secoes `parametros`, `tabelas`, `funcoes`, `ambiente`, `dialogos`,
  `especificidadesPrw`, `consultas`, `cenariosMvc`, `cenariosApi`, `respostasHttp` e `arquivos`,
  usando listas vazias quando necessario.
- Em `cenariosMvc`, o campo `operacao` aceita atualmente apenas `incluir`; nao invente suporte a alteracao ou exclusao.
- Para `DbSetOrder`, `DbSeek` ou `Posicione`, declare `indices` na mesma ordem da chave real.
- Para funcoes externas sem integracao local, configure retornos deterministas em `funcoes`
  ou `especificidadesPrw`; nao invente acesso a servidor, SMTP ou banco.
- `FwGetUserName`, `DDATABASE`, `TIME` e `CUSERLOCAL` ja possuem valores locais de exemplo.
  Ajuste-os ao caso testado; nao os trate como dados do usuario ou do ambiente Protheus.
- Datas do mock usam `AAAA-MM-DD`. A persistencia opcional vai para `state.json`; o mock
  original nao deve ser reescrito pela execucao.

Exemplo de busca de descricao de produto:

```advpl
Posicione("SB1", 1, xFilial("SB1") + ZA4->ZA4_PROD, "B1_DESC")
```

O mock precisa conter `SB1`, os campos `B1_FILIAL`, `B1_COD`, `B1_DESC`, o indice 1 e
registros coerentes. `SetFields` adiciona uma coluna calculada; para ocultar o codigo
original, ajuste a visibilidade do campo no SX3, sem remover o campo do modelo.

## APIs REST

- Rotas TLPP usam anotacoes antes da funcao: `@Get("/api/x/:id")`, `@Post("/api/x")`,
  `@Put`, `@Patch`, `@Delete` (ou `endpoint="..."`). Inclua `tlpp-core.th` e `tlpp-rest.th`.
- Leia a requisicao com `oRest:getBodyRequest()`, `getHeaderRequest()`, `getQueryRequest()`
  e `getPathParamsRequest()` (os tres ultimos devolvem `JsonObject`). Responda com
  `oRest:setStatusCode()`, `setKeyHeaderResponse()` e `setResponse()`; `setResponse`
  concatena, e `setFault` troca o corpo e forca HTTP 500.
- Monte JSON com `JsonObject`: `FromJson` devolve `Nil` em sucesso e o texto do erro em
  falha; confira `ValType(...) == "J"` antes de ler objetos recebidos.
- Cada rota precisa de cenarios em `cenariosApi` (metodo, caminho, cabecalhos, query, corpo
  e `esperado` com status, corpo parcial e cabecalhos), incluindo os casos de erro (400,
  404, 409). Rode `advplab -run Fontes/X.tlpp --api-all`.
- Chamadas `FWRest` nao acessam a rede: declare a resposta em `respostasHttp` (url completa,
  status, corpo ou `erro`) e use `requisicaoEsperada` para conferir o que foi enviado.
- Funcoes externas que devolvem JSON ou preenchem argumentos `@` podem ser simuladas em
  `funcoes` com `{"retorno": valor, "referencias": {"2": {...}}}`.

## Estruture o AdvPL com cuidado

- Mantenha declaracoes `Local`, `Static`, `Private` e `Public` no inicio da funcao.
- Use `User Function` para entradas chamadas pelo Protheus. Uma `Static Function` pertence
  somente ao proprio `.prw`; dependencias entre arquivos devem usar funcoes publicas e
  podem ser declaradas com `//usePrw('OutroFonte.prw')` para a validacao local.
- Preserve e restaure workareas ao consultar outros aliases.
- Use indices adequados nas buscas. Filtre filial e exclusao logica nas consultas reais.
- Salve fontes destinados ao Protheus em Windows-1252 quando houver acentos; mantenha
  README, JSONC e esta skill em UTF-8.
- Legendas devem usar os codigos cadastrados no dominio do campo, e nao valores genericos
  presumidos. `AddLegend` colore o browse e `BrwLegenda` exibe o dialogo.

## Valide do menor para o maior

Na raiz do projeto, execute:

```bash
advplab -validate Fontes/ALIASMVC.prw
advplab --preview Fontes/ALIASMVC.prw
advplab -run Fontes/ALIASMVC.prw
advplab -run Fontes/ALIASMVC.prw --mvc-case incluir-registro
```

- `-validate` comprova sintaxe e simbolos cobertos pelo simulador.
- `--preview` mostra uma aproximacao textual do browse; nao comprova layout, permissoes,
  callbacks de UI, cores ou comportamento exato do WebApp.
- `-run` executa apenas a entrada e os ramos alcancados.
- `--mvc-case` verifica o cenario declarado e o estado final esperado.
- Em APIs, `--api-case NOME` envia uma requisicao de `cenariosApi` a rota anotada e
  `--api-all` roda todos os cenarios. `advplab --serve` publica as rotas em
  `http://127.0.0.1:8080/rest` para testar com curl, Postman ou um front-end.
- Use `--persist` somente quando quiser criar ou atualizar `state.json` conscientemente.

### Confira o executavel instalado

Se os testes do checkout passarem, mas `livrepl` ou `advplab` no terminal ainda rejeitar
uma opcao nova, confirme qual executavel global esta sendo usado antes de alterar o fonte:

```bash
command -v livrepl
command -v advplab
head -n 1 "$(command -v livrepl)"
head -n 1 "$(command -v advplab)"
```

Uma instalacao antiga no `PATH` pode continuar carregando uma copia desatualizada. Quando
a CLI tiver sido instalada com pipx, atualize o checkout correto em modo editavel:

```bash
pipx install --force --editable <caminho-do-checkout-livrePL>
pipx install --force --editable <caminho-do-checkout-advplab>
```

Depois, repita no diretorio do projeto o comando exato que falhou. Nao considere a suite
do repositorio suficiente para comprovar que o executavel global foi atualizado.

Quando a tarefa exigir compilacao real e o servidor estiver conectado no VS Code:

```bash
advplab -compile Fontes/ALIASMVC.prw
```

A compilacao usa a sessao em `~/.totvsls/servers.json`. Ela pode falhar se a sessao tiver
expirado ou se o usuario estiver ativo no Protheus; reconecte pelo VS Code e tente novamente.
Compilar no RPO nao substitui o teste funcional no ambiente Protheus.

## Limites que devem ser declarados

O AdvPLab trabalha em memoria. Ele nao cria tabelas, nao consulta o SX3 real, nao envia
e-mail, nao executa DBAccess, nao abre porta HTTP nem acessa a rede e nao reproduz toda a
interface MVC. Ao concluir, informe
se houve apenas validacao local, preview, cenario simulado ou compilacao real no RPO.
"""


MVC1_GITIGNORE = """# Estado local do AdvPLab
state.json

# Binarios e metadados gerados pela extensao AdvPL/TLPP
.vscode/.advpl/
.vscode/advpl/
"""


def legend_source(table):
    return "\n".join(
        f"    oBrowse:AddLegend(\"{table}_STATUS == '{code}'\", '{color}', '{label}')"
        for code, color, label in [('1', 'GREEN', 'Disponivel'),
                                   ('2', 'YELLOW', 'Em uso'), ('3', 'RED', 'Baixado')])


def legend_function(table):
    return f"""
/*/{{Protheus.doc}} {table}LEG
Exibe as legendas de situacao do cadastro.
@type Function
@param Nenhum
@return Nil
@author EliezerDev
@since 28/10/2026
@example U_{table}LEG()
/*/
User Function {table}LEG()
    Local aLegenda := {{ ;
        {{ 'BR_VERDE', 'Disponivel' }}, ;
        {{ 'BR_AMARELO', 'Em uso' }}, ;
        {{ 'BR_VERMELHO', 'Baixado' }} ;
    }}
    BrwLegenda('Cadastro {table}', 'Legenda', aLegenda)
Return NIL
"""


def create_mvc1(table='ZA1', legendas=False):
    table = table.upper()
    if not re.fullmatch(r'[A-Z][A-Z0-9]{2}', table, flags=re.ASCII):
        raise FixtureError('--table deve ser um alias de tres caracteres, como ZA4')
    source_directory = Path.cwd() / 'Fontes'
    source_path = source_directory / f'{table}MVC.prw'
    fixture_path = Path.cwd() / 'mock.jsonc'
    readme_path = Path.cwd() / 'README.md'
    agents_path = Path.cwd() / 'AGENTS.md'
    gitignore_path = Path.cwd() / '.gitignore'
    skill_directory = Path.cwd() / '.agents' / 'skills' / 'monasteiro'
    skill_path = skill_directory / 'SKILL.md'
    directories = (
        source_directory,
        skill_directory.parent.parent,
        skill_directory.parent,
        skill_directory,
    )
    for directory in directories:
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            raise FixtureError(
                f'Diretorio invalido para geracao: {directory}; nenhum arquivo foi criado'
            )
    for path in (source_path, fixture_path, readme_path, agents_path,
                 gitignore_path, skill_path):
        if path.exists() or path.is_symlink():
            raise FixtureError(f'Arquivo ja existe: {path}; nenhum arquivo foi criado')
    record = {f'{table}_FILIAL': '01', f'{table}_COD': '000001',
              f'{table}_DESC': 'Exemplo de cadastro'}
    if legendas:
        record[f'{table}_STATUS'] = '1'
    source = MVC1_SOURCE.replace('@TABLE@', table)
    readme = MVC1_README.replace('@TABLE@', table)
    if legendas:
        source = source.replace('    oBrowse:Activate()', legend_source(table) + '\n    oBrowse:Activate()')
        source = source.replace('Return aRotina', f"    ADD OPTION aRotina TITLE 'Legenda' ACTION 'U_{table}LEG' OPERATION 2 ACCESS 0\nReturn aRotina")
        source += legend_function(table)
        readme = readme.replace('quatro funcoes', 'cinco funcoes')
        readme += f'\n## Legendas\n\nGerado com -legendas. Campo {table}_STATUS: 1=Disponivel (verde), 2=Em uso (amarelo), 3=Baixado (vermelho). Ajuste os codigos ao SX3 do ambiente. O menu Legenda abre BrwLegenda; AddLegend define as cores do browse.\n'
    fixture = {
        'parametros': [],
        'tabelas': [{table: {
            'campos': [{'nome': field, 'tipo': 'C'} for field in record],
            'registros': [],
        }}],
        'funcoes': [{'FwGetUserName': 'Usuario Teste'}],
        'ambiente': [
            {'DDATABASE': '2026-01-01'},
            {'TIME': '12:00:00'},
            {'CUSERLOCAL': '.'},
        ],
        'dialogos': [],
        'especificidadesPrw': [], 'consultas': [],
        'cenariosMvc': [{
            'nome': 'incluir-registro', 'operacao': 'incluir',
            'dados': {f'{table}MASTER': record},
            'esperado': {'salvou': True, 'totalRegistros': 1, 'registro': record},
        }],
    }
    comments = {
        'parametros': 'Valores consultados por GetMV().',
        'tabelas': 'Campos de exemplo: ajuste ao SX3 da tabela real. Depois, tabelas comuns com dados de exemplo.',
        'funcoes': 'Retornos simulados de funcoes; ajuste ao cenario local.',
        'ambiente': 'Data, hora e diretorio deterministas; nao representam o Protheus real.',
        'dialogos': 'Respostas de dialogos simulados.',
        'especificidadesPrw': 'Configuracoes especificas por fonte PRW.',
        'consultas': 'Resultados simulados de consultas.',
        'cenariosMvc': 'Cenarios MVC. Operacoes suportadas no campo \"operacao\": \"incluir\".',
    }
    fixture_text = json.dumps(fixture, indent=2, ensure_ascii=False) + '\n'
    for key, comment in comments.items():
        fixture_text = fixture_text.replace(f'  "{key}":', f'  // {comment}\n  "{key}":', 1)
    fixture_text = append_common_tables(fixture_text, table)
    created = []
    created_directories = []
    try:
        for directory in directories:
            if not directory.exists():
                directory.mkdir()
                created_directories.append(directory)
        for path, content in (
            (source_path, source),
            (fixture_path, fixture_text),
            (readme_path, readme),
            (agents_path, MONASTEIRO_AGENTS),
            (gitignore_path, MVC1_GITIGNORE),
            (skill_path, MONASTEIRO_SKILL),
        ):
            with path.open('x', encoding='utf-8') as output:
                created.append(path)
                output.write(content)
    except OSError:
        for path in reversed(created):
            path.unlink()
        for directory in reversed(created_directories):
            directory.rmdir()
        raise
    return source_path, fixture_path, readme_path


API_SOURCE = '''#Include "tlpp-core.th"
#Include "tlpp-rest.th"
#Include "totvs.ch"

// Tamanho de @TABLE@_COD: ajuste ao SX3 da tabela real.
#Define TAM_COD 6

/*/{Protheus.doc} @TABLE@LIST
Lista os registros da tabela @TABLE@ na filial corrente.
@type Function
@return Logical, .T. depois de montar a resposta
@example GET /@ROUTE@
/*/
@Get("/@ROUTE@")
User Function @TABLE@LIST()
    Local aItens := {}
    Local oResp  := JsonObject():New()

    DbSelectArea("@TABLE@")
    @TABLE@->(DbSetOrder(1))
    @TABLE@->(DbGoTop())
    While !@TABLE@->(Eof())
        If !@TABLE@->(Deleted()) .And. @TABLE@->@TABLE@_FILIAL == xFilial("@TABLE@")
            AAdd(aItens, Registro())
        EndIf
        @TABLE@->(DbSkip())
    EndDo
    oResp["itens"] := aItens
    oResp["total"] := Len(aItens)
Return Responde(200, oResp)

/*/{Protheus.doc} @TABLE@GET
Consulta um registro de @TABLE@ pelo codigo informado na rota.
@type Function
@return Logical, .T. depois de montar a resposta
@example GET /@ROUTE@/000001
/*/
@Get("/@ROUTE@/:codigo")
User Function @TABLE@GET()
    Local cCodigo := Parametro()

    If !Posiciona(cCodigo)
        Return Erro(404, "Registro " + cCodigo + " nao encontrado.")
    EndIf
Return Responde(200, Registro())

/*/{Protheus.doc} @TABLE@POST
Inclui um registro em @TABLE@ a partir de {"codigo": "...", "descricao": "..."}.
@type Function
@return Logical, .T. depois de montar a resposta
@example POST /@ROUTE@
/*/
@Post("/@ROUTE@")
User Function @TABLE@POST()
    Local oCorpo  := JsonObject():New()
    Local cFalha  := oCorpo:FromJson(oRest:getBodyRequest())
    Local cCodigo := ""
    Local cDesc   := ""

    If ValType(cFalha) == "C"
        Return Erro(400, "Envie um objeto JSON valido.")
    EndIf
    cCodigo := Texto(oCorpo, "codigo")
    cDesc   := Texto(oCorpo, "descricao")
    If Empty(cCodigo) .Or. Len(cCodigo) > TAM_COD
        Return Erro(400, "codigo: informe um texto de 1 a " + cValToChar(TAM_COD) + " caracteres.")
    EndIf
    If Empty(cDesc)
        Return Erro(400, "descricao: informe um texto nao vazio.")
    EndIf
    If Posiciona(cCodigo)
        Return Erro(409, "Registro " + cCodigo + " ja existe.")
    EndIf
    If !RecLock("@TABLE@", .T.)
        Return Erro(409, "Nao foi possivel incluir o registro " + cCodigo + ".")
    EndIf
    @TABLE@->@TABLE@_FILIAL := xFilial("@TABLE@")
    @TABLE@->@TABLE@_COD    := PadR(cCodigo, TAM_COD)
    @TABLE@->@TABLE@_DESC   := cDesc
    @TABLE@->(MsUnlock())
Return Responde(201, Registro())

/*/{Protheus.doc} @TABLE@PUT
Altera a descricao de um registro de @TABLE@.
@type Function
@return Logical, .T. depois de montar a resposta
@example PUT /@ROUTE@/000001
/*/
@Put("/@ROUTE@/:codigo")
User Function @TABLE@PUT()
    Local cCodigo := Parametro()
    Local oCorpo  := JsonObject():New()
    Local cFalha  := oCorpo:FromJson(oRest:getBodyRequest())
    Local cDesc   := ""

    If ValType(cFalha) == "C"
        Return Erro(400, "Envie um objeto JSON valido.")
    EndIf
    cDesc := Texto(oCorpo, "descricao")
    If Empty(cDesc)
        Return Erro(400, "descricao: informe um texto nao vazio.")
    EndIf
    If !Posiciona(cCodigo)
        Return Erro(404, "Registro " + cCodigo + " nao encontrado.")
    EndIf
    If !RecLock("@TABLE@", .F.)
        Return Erro(409, "Registro " + cCodigo + " bloqueado por outro usuario.")
    EndIf
    @TABLE@->@TABLE@_DESC := cDesc
    @TABLE@->(MsUnlock())
Return Responde(200, Registro())

/*/{Protheus.doc} @TABLE@DEL
Exclui um registro de @TABLE@.
@type Function
@return Logical, .T. depois de montar a resposta
@example DELETE /@ROUTE@/000001
/*/
@Delete("/@ROUTE@/:codigo")
User Function @TABLE@DEL()
    Local cCodigo := Parametro()
    Local oResp   := JsonObject():New()

    If !Posiciona(cCodigo)
        Return Erro(404, "Registro " + cCodigo + " nao encontrado.")
    EndIf
    If !RecLock("@TABLE@", .F.)
        Return Erro(409, "Registro " + cCodigo + " bloqueado por outro usuario.")
    EndIf
    @TABLE@->(DbDelete())
    @TABLE@->(MsUnlock())
    oResp["mensagem"] := "Registro " + cCodigo + " excluido."
Return Responde(200, oResp)

// Codigo recebido na rota (:codigo).
Static Function Parametro()
    Local oParams := oRest:getPathParamsRequest()
    Local cCodigo := ""

    If ValType(oParams) == "J" .And. ValType(oParams["codigo"]) == "C"
        cCodigo := AllTrim(oParams["codigo"])
    EndIf
Return cCodigo

// Texto de uma chave do corpo, ou "" quando ausente ou de outro tipo.
Static Function Texto(oCorpo, cChave)
    Local cValor := ""

    If ValType(oCorpo[cChave]) == "C"
        cValor := AllTrim(oCorpo[cChave])
    EndIf
Return cValor

// Posiciona no registro ativo da filial corrente.
Static Function Posiciona(cCodigo)
    Local cChave := xFilial("@TABLE@") + PadR(cCodigo, TAM_COD)

    If Empty(cCodigo)
        Return .F.
    EndIf
    DbSelectArea("@TABLE@")
    @TABLE@->(DbSetOrder(1))
    If !@TABLE@->(DbSeek(cChave))
        Return .F.
    EndIf
    While !@TABLE@->(Eof()) .And. @TABLE@->@TABLE@_FILIAL + @TABLE@->@TABLE@_COD == cChave
        If !@TABLE@->(Deleted())
            Return .T.
        EndIf
        @TABLE@->(DbSkip())
    EndDo
Return .F.

// Registro corrente de @TABLE@ como JSON.
Static Function Registro()
    Local oItem := JsonObject():New()

    oItem["filial"]    := @TABLE@->@TABLE@_FILIAL
    oItem["codigo"]    := AllTrim(@TABLE@->@TABLE@_COD)
    oItem["descricao"] := AllTrim(@TABLE@->@TABLE@_DESC)
Return oItem

Static Function Erro(nStatus, cMensagem)
    Local oResp := JsonObject():New()

    oResp["erro"] := cMensagem
Return Responde(nStatus, oResp)

Static Function Responde(nStatus, oResp)
    oRest:setKeyHeaderResponse("Content-Type", "application/json; charset=utf-8")
    oRest:setStatusCode(nStatus)
    oRest:setResponse(oResp:ToJson())
Return .T.
'''


API_CLIENT = '''#Include "TOTVS.CH"

/*/{Protheus.doc} @TABLE@CLI
Consome GET /@ROUTE@ com FWRest e mostra quantos registros a API devolveu.
@type Function
@param cHost, Character, endereco base do REST, por exemplo http://localhost:8080/rest
@return Numeric, total de registros, ou -1 quando a chamada falha
@example U_@TABLE@CLI("http://localhost:8080/rest")
/*/
User Function @TABLE@CLI(cHost)
    Local oHttp    := Nil
    Local oResp    := JsonObject():New()
    Local aHeaders := {"Accept: application/json"}
    Local nTotal   := -1

    Default cHost := "http://localhost:8080/rest"

    oHttp := FWRest():New(cHost)
    oHttp:SetPath("/@ROUTE@")
    If !oHttp:Get(aHeaders)
        ConOut("Falha ao consultar a API: " + oHttp:GetLastError())
        Return nTotal
    EndIf
    If ValType(oResp:FromJson(oHttp:GetResult())) == "C"
        ConOut("Resposta da API nao e JSON.")
        Return nTotal
    EndIf
    nTotal := oResp["total"]
    ConOut("HTTP " + oHttp:GetHTTPCode() + ": " + cValToChar(nTotal) + " registro(s).")
Return nTotal
'''


API_README = """# API REST @TABLE@ - TLPP

Projeto gerado pelo AdvPLab: uma API REST em TLPP para a tabela `@TABLE@` e um
cliente `FWRest` de exemplo.

## Estrutura

```text
Fontes/
    @TABLE@API.tlpp     rotas REST (@Get, @Post, @Put, @Delete)
    @TABLE@CLI.prw      cliente FWRest que consome GET /@ROUTE@
.agents/
    skills/
        monasteiro/
            SKILL.md
.gitignore
AGENTS.md
mock.jsonc
README.md
```

| Rota | Funcao | Resultado |
|---|---|---|
| `GET /@ROUTE@` | `U_@TABLE@LIST` | 200 com `itens` e `total` |
| `GET /@ROUTE@/:codigo` | `U_@TABLE@GET` | 200 com o registro, 404 se nao existir |
| `POST /@ROUTE@` | `U_@TABLE@POST` | 201 com o registro; 400 corpo invalido; 409 codigo repetido |
| `PUT /@ROUTE@/:codigo` | `U_@TABLE@PUT` | 200 com o registro; 400; 404 |
| `DELETE /@ROUTE@/:codigo` | `U_@TABLE@DEL` | 200; 404 |

Corpo do `POST`: `{"codigo": "000002", "descricao": "Novo registro"}`. O `PUT` recebe
`{"descricao": "..."}`. As respostas sao JSON com `Content-Type: application/json`.

## Testar localmente

Com o comando `advplab` instalado, abra o terminal na raiz deste projeto:

```bash
advplab -validate Fontes/@TABLE@API.tlpp
advplab -run Fontes/@TABLE@API.tlpp --api-all
advplab -run Fontes/@TABLE@API.tlpp --api-case incluir
advplab -run Fontes/@TABLE@CLI.prw
```

`--api-case NOME` envia a requisicao do cenario de mesmo nome em `cenariosApi`
(metodo, caminho, cabecalhos, query e corpo) para a rota anotada que atende ao caminho,
mostra status, cabecalhos e corpo da resposta e confere `esperado`. `--api-all` roda
todos os cenarios, cada um com o mock original.

Exemplo de cenario:

```jsonc
{
  "nome": "incluir",
  "metodo": "POST",
  "caminho": "/@ROUTE@",
  "cabecalhos": {"Content-Type": "application/json"},
  "corpo": {"codigo": "000002", "descricao": "Novo registro"},
  "esperado": {"status": 201, "corpo": {"codigo": "000002"}}
}
```

`esperado.corpo` confere apenas as chaves informadas; listas precisam ter o mesmo
tamanho. Um texto em `esperado.corpo` compara a resposta inteira.

O cliente nao acessa a rede: cada chamada `FWRest` precisa de uma resposta em
`respostasHttp` (metodo, url completa, status e corpo). Use `erro` no lugar de `status`
para simular falha de conexao e `requisicaoEsperada` para conferir o corpo e os
cabecalhos enviados.

## Servidor local

```bash
advplab --serve --port 8080
curl http://127.0.0.1:8080/rest/@ROUTE@
```

`--serve` publica as rotas dos fontes da pasta em `http://127.0.0.1:8080/rest`. As
tabelas do mock ficam em memoria enquanto o servidor estiver no ar: um POST que inclui
aparece no GET seguinte; reiniciar volta ao mock (ou a `state.json`, com `--persist`).

## Ajustar a tabela

Os campos `@TABLE@_FILIAL`, `@TABLE@_COD` e `@TABLE@_DESC`, o indice 1 e o tamanho
`TAM_COD` sao exemplos. Ajuste o mock, o `#Define TAM_COD` e as funcoes `Registro` e
`@TABLE@POST` conforme o SX3 da tabela real.

## Persistencia opcional

```bash
advplab -run Fontes/@TABLE@API.tlpp --api-case incluir --persist
advplab -run Fontes/@TABLE@API.tlpp --api-case listar --persist
```

Com `--persist`, as gravacoes vao para `state.json` na raiz e as execucoes seguintes
partem desse estado; o mock e preservado. Sem `--persist`, tudo fica em memoria.

## Limites

O AdvPLab simula o objeto `oRest` e o `FWRest` sem AppServer, sem porta HTTP e sem
banco real. Ele nao reproduz autenticacao, configuracao do `appserver.ini`, prefixo
`/rest` do servidor, CORS nem limites de threads. Compilar no RPO e chamar a API
publicada continuam necessarios para validar no Protheus.

## Skill Monasteiro

O projeto inclui a skill `.agents/skills/monasteiro/SKILL.md`. O `AGENTS.md` orienta
agentes que trabalham neste repositorio a le-la antes de alterar o projeto.
"""


def create_api(table='ZA1'):
    table = table.upper()
    if not re.fullmatch(r'[A-Z][A-Z0-9]{2}', table, flags=re.ASCII):
        raise FixtureError('--table deve ser um alias de tres caracteres, como ZA4')
    route = f'api/{table.lower()}'
    source_directory = Path.cwd() / 'Fontes'
    source_path = source_directory / f'{table}API.tlpp'
    client_path = source_directory / f'{table}CLI.prw'
    fixture_path = Path.cwd() / 'mock.jsonc'
    readme_path = Path.cwd() / 'README.md'
    agents_path = Path.cwd() / 'AGENTS.md'
    gitignore_path = Path.cwd() / '.gitignore'
    skill_directory = Path.cwd() / '.agents' / 'skills' / 'monasteiro'
    skill_path = skill_directory / 'SKILL.md'
    directories = (
        source_directory,
        skill_directory.parent.parent,
        skill_directory.parent,
        skill_directory,
    )
    for directory in directories:
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            raise FixtureError(
                f'Diretorio invalido para geracao: {directory}; nenhum arquivo foi criado'
            )
    for path in (source_path, client_path, fixture_path, readme_path, agents_path,
                 gitignore_path, skill_path):
        if path.exists() or path.is_symlink():
            raise FixtureError(f'Arquivo ja existe: {path}; nenhum arquivo foi criado')

    def fill(text):
        return text.replace('@TABLE@', table).replace('@ROUTE@', route)

    record = {f'{table}_FILIAL': '01', f'{table}_COD': '000001',
              f'{table}_DESC': 'Exemplo de cadastro'}
    json_header = {'Content-Type': 'application/json; charset=utf-8'}
    cases = [
        {'nome': 'listar', 'metodo': 'GET', 'caminho': f'/{route}',
         'esperado': {'status': 200, 'cabecalhos': json_header,
                      'corpo': {'total': 1, 'itens': [{'codigo': '000001'}]}}},
        {'nome': 'consultar', 'metodo': 'GET', 'caminho': f'/{route}/000001',
         'esperado': {'status': 200, 'corpo': {'codigo': '000001',
                                               'descricao': 'Exemplo de cadastro'}}},
        {'nome': 'consultar-inexistente', 'metodo': 'GET', 'caminho': f'/{route}/999999',
         'esperado': {'status': 404}},
        {'nome': 'incluir', 'metodo': 'POST', 'caminho': f'/{route}',
         'cabecalhos': {'Content-Type': 'application/json'},
         'corpo': {'codigo': '000002', 'descricao': 'Novo registro'},
         'esperado': {'status': 201, 'corpo': {'codigo': '000002',
                                               'descricao': 'Novo registro'}}},
        {'nome': 'incluir-repetido', 'metodo': 'POST', 'caminho': f'/{route}',
         'corpo': {'codigo': '000001', 'descricao': 'Repetido'},
         'esperado': {'status': 409}},
        {'nome': 'incluir-invalido', 'metodo': 'POST', 'caminho': f'/{route}',
         'corpo': '{"codigo": ',
         'esperado': {'status': 400}},
        {'nome': 'alterar', 'metodo': 'PUT', 'caminho': f'/{route}/000001',
         'corpo': {'descricao': 'Descricao alterada'},
         'esperado': {'status': 200, 'corpo': {'descricao': 'Descricao alterada'}}},
        {'nome': 'excluir', 'metodo': 'DELETE', 'caminho': f'/{route}/000001',
         'esperado': {'status': 200}},
    ]
    fixture = {
        'parametros': [],
        'tabelas': [{table: {
            'campos': [{'nome': field, 'tipo': 'C'} for field in record],
            'indices': {'1': [f'{table}_FILIAL', f'{table}_COD']},
            'registros': [record],
        }}],
        'funcoes': [{'FwGetUserName': 'Usuario Teste'}],
        'ambiente': [
            {'DDATABASE': '2026-01-01'},
            {'TIME': '12:00:00'},
            {'CUSERLOCAL': '.'},
        ],
        'dialogos': [],
        'especificidadesPrw': [], 'consultas': [], 'cenariosMvc': [],
        'cenariosApi': cases,
        'respostasHttp': [{
            'metodo': 'GET',
            'url': f'http://localhost:8080/rest/{route}',
            'status': 200,
            'corpo': {'itens': [{'filial': '01', 'codigo': '000001',
                                 'descricao': 'Exemplo de cadastro'}], 'total': 1},
            'requisicaoEsperada': {'cabecalhos': {'Accept': 'application/json'}},
        }],
    }
    comments = {
        'parametros': 'Valores consultados por GetMV().',
        'tabelas': 'Campos e indice de exemplo: ajuste ao SX3/SIX da tabela real. Depois, tabelas comuns com dados de exemplo.',
        'funcoes': 'Retornos simulados de funcoes; ajuste ao cenario local.',
        'ambiente': 'Data, hora e diretorio deterministas; nao representam o Protheus real.',
        'dialogos': 'Respostas de dialogos simulados.',
        'especificidadesPrw': 'Configuracoes especificas por fonte PRW.',
        'consultas': 'Resultados simulados de consultas.',
        'cenariosMvc': 'Cenarios MVC (nao usados por este projeto).',
        'cenariosApi': 'Requisicoes enviadas as rotas REST: advplab -run Fontes/'
                       f'{table}API.tlpp --api-case NOME (ou --api-all).',
        'respostasHttp': 'Respostas simuladas para o cliente FWRest (sem rede).',
    }
    fixture_text = json.dumps(fixture, indent=2, ensure_ascii=False) + '\n'
    for key, comment in comments.items():
        fixture_text = fixture_text.replace(f'  "{key}":', f'  // {comment}\n  "{key}":', 1)
    fixture_text = append_common_tables(fixture_text, table)
    created = []
    created_directories = []
    try:
        for directory in directories:
            if not directory.exists():
                directory.mkdir()
                created_directories.append(directory)
        for path, content in (
            (source_path, fill(API_SOURCE)),
            (client_path, fill(API_CLIENT)),
            (fixture_path, fixture_text),
            (readme_path, fill(API_README)),
            (agents_path, MONASTEIRO_AGENTS),
            (gitignore_path, MVC1_GITIGNORE),
            (skill_path, MONASTEIRO_SKILL),
        ):
            with path.open('x', encoding='utf-8') as output:
                created.append(path)
                output.write(content)
    except OSError:
        for path in reversed(created):
            path.unlink()
        for directory in reversed(created_directories):
            directory.rmdir()
        raise
    return source_path, client_path, fixture_path, readme_path
