"""Arquivos do servidor em memoria (secao "arquivos"), XmlParser/XmlChildEx e FWLoadSM0."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from fixture_runtime import Fixture, FixtureError
from main import main

XML = """<?xml version="1.0" encoding="UTF-8"?>
<nfcomProc xmlns="http://www.portalfiscal.inf.br/nfcom">
  <NFCom><infNFCom Id="NFCom123">
    <ide><nNF>42</nNF></ide>
    <det nItem="1"><prod><cProd>A1</cProd></prod></det>
    <det nItem="2"><prod><cProd>B2</cProd></prod></det>
  </infNFCom></NFCom>
</nfcomProc>"""

ARQUIVOS = '''#Include "TOTVS.CH"
User Function ZARQ()
    Local aArq := Directory("\\in\\*.xml")
    Local nI   := 0
    ConOut("qtd: " + cValToChar(Len(aArq)) + " primeiro: " + aArq[1][1])
    ConOut("le: " + MemoRead("\\IN\\a.xml") + " | ausente: [" + MemoRead("\\in\\nada.xml") + "]")
    ConOut("pasta in: " + cValToChar(ExistDir("\\in")) + " saida: " + cValToChar(ExistDir("\\saida\\")) + ;
           " sem: " + cValToChar(ExistDir("\\sem\\")))
    ConOut("move sem pasta: " + cValToChar(FRename("\\in\\a.xml", "\\sem\\a.xml")))
    ConOut("move: " + cValToChar(FRename("\\in\\a.xml", "\\saida\\a.xml")) + ;
           " file: " + cValToChar(File("\\saida\\A.XML")) + cValToChar(File("\\in\\a.xml")))
    ConOut("grava sem pasta: " + cValToChar(MemoWrite("\\log\\x.log", "1")))
    FWMakeDir("\\log\\")
    ConOut("grava: " + cValToChar(MemoWrite("\\log\\x.log", "1")) + " apaga: " + cValToChar(FErase("\\in\\b.xml")))
Return
'''

XMLFONTE = '''#Include "TOTVS.CH"
User Function ZXML()
    Local cErro := "", cAviso := ""
    Local oXml  := XmlParser(MemoRead("\\in\\nota.xml"), "_", @cErro, @cAviso)
    Local oInf  := oXml:_NFCOMPROC:_NFCOM:_INFNFCOM
    Local oDet  := XmlChildEx(oInf, "_DET")
    ConOut("tipo: " + ValType(oXml) + " erro: [" + cErro + "] id: " + oInf:_ID:TEXT + " nnf: " + oInf:_IDE:_NNF:TEXT)
    ConOut("dets: " + ValType(oDet) + cValToChar(Len(oDet)) + " " + oDet[2]:_PROD:_CPROD:TEXT + ;
           " item: " + oDet[1]:_NITEM:TEXT + " nome: " + oInf:REALNAME)
    ConOut("ausente: " + ValType(XmlChildEx(oInf, "_NAOTEM")))
    oXml := XmlParser("<a><b>", "_", @cErro, @cAviso)
    ConOut("ruim: " + ValType(oXml) + " " + cValToChar(!Empty(cErro)))
Return
'''

SM0FONTE = '''#Include "TOTVS.CH"
User Function ZSM0()
    Local aSM0 := FWLoadSM0()
    ConOut("sm0: " + cValToChar(Len(aSM0)) + " " + aSM0[2][1] + "/" + aSM0[2][2] + " " + aSM0[2][18] + ;
           " tam " + cValToChar(Len(aSM0[2])) + " recno " + cValToChar(aSM0[2][12]) + " " + aSM0[2][6])
    ConOut("const: " + cValToChar(CONTROL_ALIGN_ALLCLIENT) + " " + cValToChar(CLR_HRED) + " " + cValToChar(FO_SHARED))
    ConOut("fw: " + FWxFilial("SA2") + " " + cValToChar(FWTamSX3("A2_CGC")[1]))
Return
'''


class FilesAndXmlTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        previous = Path.cwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, previous)

    def write(self, name, source, mock):
        (self.root / name).write_text(source, encoding="cp1252")
        base = {"parametros": [], "tabelas": [], "funcoes": [], "ambiente": [], "dialogos": [],
                "especificidadesPrw": [], "consultas": []}
        (self.root / "mock.jsonc").write_text(json.dumps({**base, **mock}), encoding="utf-8")

    def run_cli(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = main(list(args))
        return code, output.getvalue()

    def test_server_files_from_the_mock(self):
        (self.root / "dados").mkdir()
        (self.root / "dados" / "b.xml").write_text("<b/>", encoding="utf-8")
        self.write("ZARQ.prw", ARQUIVOS, {"arquivos": [
            {"caminho": "\\in\\a.xml", "conteudo": "<a/>"},
            {"caminho": "/in/b.xml", "arquivo": "dados/b.xml"},
            {"pasta": "\\saida\\"},
        ]})
        code, output = self.run_cli("-run", "ZARQ.prw")
        self.assertEqual(0, code, output)
        for expected in ("qtd: 2 primeiro: a.xml", "le: <a/> | ausente: []",
                         "pasta in: .T. saida: .T. sem: .F.", "move sem pasta: -1",
                         "move: 0 file: .T..F.", "grava sem pasta: .F.", "grava: .T. apaga: 0",
                         "[ARQUIVO] removido: \\in\\a.xml", "[ARQUIVO] criado: \\saida\\a.xml",
                         "[ARQUIVO] criado: \\log\\x.log", "[ARQUIVO] removido: \\in\\b.xml"):
            self.assertIn(expected, output)

    def test_xmlparser_and_xmlchildex(self):
        self.write("ZXML.prw", XMLFONTE, {"arquivos": [{"caminho": "\\in\\nota.xml", "conteudo": XML}]})
        code, output = self.run_cli("-run", "ZXML.prw")
        self.assertEqual(0, code, output)
        self.assertIn("tipo: O erro: [] id: NFCom123 nnf: 42", output)
        self.assertIn("dets: A2 B2 item: 1 nome: infNFCom", output)
        self.assertIn("ausente: U", output)
        self.assertIn("ruim: U .T.", output)

    def test_fwloadsm0_fwxfilial_and_fwtamsx3(self):
        self.write("ZSM0.prw", SM0FONTE, {"tabelas": [
            {"SM0": {"registros": [{"M0_CODIGO": "01", "M0_CODFIL": "01", "M0_CGC": "111"},
                                   {"M0_CODIGO": "01", "M0_CODFIL": "02", "M0_CGC": "222", "M0_NOME": "Matriz"}]}},
            {"SA2": {"campos": [{"nome": "A2_FILIAL", "tipo": "C", "tamanho": 2},
                                {"nome": "A2_CGC", "tipo": "C", "tamanho": 14}], "registros": []}},
        ], "ambiente": [{"CFILANT": "01"}]})
        code, output = self.run_cli("-run", "ZSM0.prw")
        self.assertEqual(0, code, output)
        self.assertIn("sm0: 2 01/02 222 tam 24 recno 2 Matriz", output)
        self.assertIn("const: 5 255 64", output)
        self.assertIn("fw: 01 14", output)

    def test_invalid_entries_are_fixture_errors(self):
        for entries in ([{"caminho": "\\a.xml"}],
                        [{"caminho": "\\a.xml", "conteudo": "x", "arquivo": "a.xml"}],
                        [{"caminho": "\\pasta\\", "conteudo": "x"}],
                        [{"pasta": "\\p\\", "conteudo": "x"}],
                        [{"caminho": "\\a.xml", "arquivo": "nao-existe.xml"}]):
            with self.assertRaises(FixtureError, msg=entries):
                Fixture.from_dict({"arquivos": entries}, base_dir=self.root)
        with self.assertRaises(FixtureError):
            Fixture.from_dict({"arquivos": [{"caminho": "\\a.xml", "arquivo": "a.xml"}]})


if __name__ == "__main__":
    unittest.main()
