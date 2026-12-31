import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from fixture_runtime import Fixture
from main import main

ROTINA = '''#Include "TOTVS.CH"
//usePrw('APOIO.prw')

/*/ comentario: GetMV("MV_COMENT") e U_NaoConta() nao contam /*/
User Function ZROT()
    Local cAdmin := SuperGetMV("MV_ZADMIN", .F., "000001")
    Local nDias  := GetNewPar("MV_ZDIAS", 30)
    Local cSem   := GetMV("MV_ZSEMPAD")
    Local cMotivo := ""
    Local lOk    := .F.
    // U_Comentada() tambem nao conta
    DbSelectArea("SC5")
    If SC5->(FieldPos("C5_XSOLIC")) > 0 .And. !SC5->(Deleted())
        cMotivo := SC5->C5_NUM + SA1->A1_NOME
    EndIf
    lOk := U_ZEXTERNA(SC5->C5_NUM, @cMotivo) .And. U_ZAPOIO() .And. U_ZOUTRO()
    If MsgYesNo("Confirma?", "Titulo")
        ConOut(cAdmin + cValToChar(nDias) + cSem + cValToChar(ParamIXB[1]) + cEmpAnt)
    EndIf
    TamSX3("C6_VALOR")
    ConOut(FwGetUserName(__cUserId))
    ConOut(FWSM0Util():GetSM0Data(cEmpAnt, cFilAnt, {"M0_ESTENT"})[1][2])
Return lOk
'''

DIALOGO = '''#Include "protheus.ch"
User Function ZDLG()
    Local oDlg := Nil
    Local cUsr := Space(10)
    Local lMarca := .F.
    Local lConf := .F.
    DEFINE MSDIALOG oDlg TITLE "Acesso" FROM 0,0 TO 100,100 PIXEL
    @ 10,10 MSGET oGet VAR cUsr SIZE 50,10 OF oDlg PIXEL
    @ 20,10 CHECKBOX oChk VAR lMarca PROMPT "Marca" SIZE 50,10 OF oDlg PIXEL
    @ 30,10 BUTTON "Ok" SIZE 30,10 OF oDlg PIXEL ;
        ACTION Confirma(oDlg, @lConf)
    @ 30,50 BUTTON "Sair" SIZE 30,10 OF oDlg PIXEL ACTION oDlg:End()
    ACTIVATE MSDIALOG oDlg CENTERED
    If Aviso("T", "Escolha", {"A", "B"}, 1, "") == 1
        ConOut(cUsr)
    EndIf
Return lConf

Static Function Confirma(oDlg, lConf)
    lConf := .T.
    oDlg:End()
Return Nil
'''

API = '''#Include "tlpp-core.th"
#Include "tlpp-rest.th"

@Get("/api/zrot/:id")
User Function ZROTGET()
    Local oHttp := FWRest():New(cBase)
    Local cBase := "https://servidor:8080/rest"
    oHttp := FWRest():New(cBase)
    oHttp:SetPath("/destino")
    oHttp:Post({})
    oRest:setResponse("{}")
Return .T.

@Post(endpoint="/api/zrot")
User Function ZROTPOS()
Return .T.
'''

APOIO = '#Include "protheus.ch"\nUser Function ZAPOIO()\nReturn .T.\n'
OUTRO = '#Include "protheus.ch"\nUser Function ZOUTRO()\nReturn .T.\n'


PEDIDO = """#include "protheus.ch"
User Function ZPED(cNum)
    Local nTotal := 0
    Local nItens := 0
    Local cChave := ""
    Local cNome := ""
    SC5->(DbSetOrder(1))
    If !SC5->(MsSeek(xFilial("SC5") + PadR(cNum, TamSX3("C5_NUM")[1])))
        ConOut("nao achou")
        Return .F.
    EndIf
    cNome := Posicione("SA1", 1, xFilial("SA1") + SC5->C5_CLIENTE + SC5->C5_LOJACLI, "A1_NOME")
    cChave := xFilial("SC6") + SC5->C5_NUM
    SC6->(DbSetOrder(1))
    SC6->(MsSeek(cChave))
    While !SC6->(Eof()) .And. SC6->(C6_FILIAL + C6_NUM) == cChave
        nItens++
        nTotal += SC6->C6_VALOR
        SC6->(DbSkip())
    EndDo
    SF2->(DbSetOrder(1))
    ConOut(SC5->C5_NUM + "|" + AllTrim(cNome) + "|" + cValToChar(nItens) + "|" + AllTrim(Transform(nTotal, "@E 999,999.99")) + "|" + ;
        IIf(SF2->(MsSeek(xFilial("SF2") + SC5->C5_NOTA + SC5->C5_SERIE)) .And. !Empty(SC5->C5_NOTA), SF2->F2_DOC, ""))
Return .T.
"""


class InitScanTests(unittest.TestCase):
    def init(self, files):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        for name, content in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(content.replace("\n", "\r\n").encode("cp1252"))
        previous = Path.cwd()
        os.chdir(root)
        self.addCleanup(os.chdir, previous)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(0, main(["--init"]))
        path = root / "mock.jsonc"
        return root, path.read_text(encoding="utf-8"), Fixture.read_data(path), output.getvalue()

    def test_fills_sections_from_sources(self):
        root, text, data, output = self.init({
            "Fontes/ROTINA.prw": ROTINA, "Fontes/APOIO.prw": APOIO, "Fontes/OUTRO.prw": OUTRO,
            "Fontes/DIALOGO.prw": DIALOGO, "Fontes/API.tlpp": API,
            ".venv/IGNORADO.prw": "User Function Z()\nReturn U_ZIGNORADO()\n",
        })
        self.assertIn("[OK] Lidos 5 fonte(s): 3 parametro(s)", output)
        self.assertEqual([{"MV_ZADMIN": "000001"}, {"MV_ZDIAS": 30}, {"MV_ZSEMPAD": ""}], data["parametros"])

        tables = {next(iter(item)): item[next(iter(item))] for item in data["tabelas"]}
        # tabelas comuns sempre, com registros de exemplo; o campo lido so no fonte entra em branco
        self.assertEqual({"SM0", "SA1", "SA2", "SB1", "SE4", "SF4", "SC5", "SC6", "SF2", "SD2"}, set(tables))
        self.assertEqual(["01", "02"], [r["M0_CODFIL"] for r in tables["SM0"]["registros"]])
        self.assertEqual(["000001", "000002", "000003"], [r["C5_NUM"] for r in tables["SC5"]["registros"]])
        self.assertTrue(all(r["C5_XSOLIC"] == "" for r in tables["SC5"]["registros"]))
        self.assertIn({"nome": "C5_XSOLIC", "tipo": "C"}, tables["SC5"]["campos"])
        self.assertEqual("E", tables["SC5"]["compartilhamento"])
        self.assertEqual("C", tables["SA1"]["compartilhamento"])

        functions = {next(iter(item)): item[next(iter(item))] for item in data["funcoes"]}
        self.assertEqual({"retorno": None, "referencias": {"2": None}}, functions["U_ZEXTERNA"])
        self.assertNotIn("U_ZOUTRO", functions)  # definida em OUTRO.prw: carregada da pasta, como no RPO
        self.assertNotIn("TamSX3", functions)  # simulada a partir de "campos"
        self.assertIn({"nome": "C6_VALOR", "tipo": "N", "tamanho": 14, "decimais": 2, "titulo": "Vlr.Total"},
                      tables["SC6"]["campos"])
        self.assertEqual(1, functions["Aviso"])
        self.assertEqual("Usuario Teste", functions["FwGetUserName"])  # sem duplicar o padrao
        for absent in ("U_ZAPOIO", "Deleted", "FieldPos", "MsgYesNo", "ConOut", "Confirma",
                       "U_NaoConta", "U_Comentada", "U_ZIGNORADO", "FWRest"):
            self.assertNotIn(absent, functions)

        environment = {next(iter(item)) for item in data["ambiente"]}
        self.assertLessEqual({"DDATABASE", "TIME", "CUSERLOCAL", "CEMPANT", "CFILANT", "PARAMIXB"}, environment)
        self.assertEqual([{"fonte": "DIALOGO.prw", "titulo": "Acesso",
                           "variaveis": [{"cUsr": ""}, {"lMarca": False}, {"lConf": True}]}], data["dialogos"])
        self.assertEqual([{"fonte": "ROTINA.prw", "funcoes": [
            {"nome": "MSGYESNO", "conteudo": "'Confirma?', 'Titulo'", "retorno": True}]}],
            data["especificidadesPrw"])
        self.assertEqual([
            {"nome": "zrotget", "metodo": "GET", "caminho": "/api/zrot/1", "cabecalhos": {}},
            {"nome": "zrotpos", "metodo": "POST", "caminho": "/api/zrot", "cabecalhos": {}, "corpo": {}},
        ], data["cenariosApi"])
        self.assertEqual([{"metodo": "POST", "url": "https://servidor:8080/rest/destino", "status": 200,
                           "corpo": {}}], data["respostasHttp"])
        Fixture.from_file(root / "mock.jsonc")  # carrega sem erro

    def test_generated_mock_validates_sources(self):
        root, _, _, _ = self.init({"ROTINA.prw": ROTINA, "APOIO.prw": APOIO, "OUTRO.prw": OUTRO,
                                   "DIALOGO.prw": DIALOGO})
        for name in ("ROTINA.prw", "DIALOGO.prw"):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, main(["-validate", name]), name)

    def test_without_sources_keeps_template(self):
        _, text, data, output = self.init({"leia.txt": "nada"})
        self.assertIn("// Valores consultados por GetMV().", text)
        self.assertNotIn("Lidos", output)
        self.assertEqual([], data["parametros"])
        self.assertEqual(10, len(data["tabelas"]))  # tabelas comuns tambem no modelo

    def test_common_tables_answer_a_real_query(self):
        """Pedido 000001 com tres itens e cliente na SA1; 000003 so na filial 02."""
        root, _, _, _ = self.init({"ZPED.prw": PEDIDO})
        for filial, numero, esperado in (("01", "000001", "000001|MERCADO BOM PRECO LTDA|3|7.898,00|"),
                                         ("01", "000002", "000002|DISTRIBUIDORA NORTE SA|1|899,00|000000001"),
                                         ("01", "000003", "nao achou"),
                                         ("02", "000003", "000003|JOAO DA SILVA|1|3.500,00|")):
            path = root / "mock.jsonc"
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace('{"CFILANT": "01"}', '{"CFILANT": "%s"}' % filial)
                            .replace('{"CFILANT": "02"}', '{"CFILANT": "%s"}' % filial), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(0, main(["-run", "ZPED.prw", "ZPED", "--arg", numero]))
            self.assertIn(esperado, output.getvalue(), (filial, numero))


if __name__ == "__main__":
    unittest.main()
