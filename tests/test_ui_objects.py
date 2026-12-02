"""Telas com objetos (MSDialog():New, FWLayer, TWBrowse, TSay, TMultiGet) roteirizadas pelo
mock, FOpen/FSeek/FRead sobre os arquivos em memoria e MsgYesNo com CRLF no --init."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from fixture_runtime import Fixture, FixtureError
from main import main

TELA = '''#Include "TOTVS.CH"
#Include "FILEIO.CH"

Static oBrw    := Nil
Static cTxtLog := ""

User Function ZTELA()
    Local oDlg   := MSDialog():New(0, 0, 400, 600, "Monitor", , , , , , , , oMainWnd, .T.)
    Local oLayer := FWLayer():New()
    Local oPan   := Nil
    Local oSay   := Nil
    Local oMemo  := Nil
    oLayer:Init(oDlg, .F., .T.)
    oLayer:AddLine("L01", 50, .F.)
    oLayer:AddCollumn("C01", 100, .T., "L01")
    oLayer:AddWindow("C01", "W01", "Arquivos", 100, .F., .T., , "L01", )
    oLayer:AddWindow("C01", "W02", "Conteudo", 100, .F., .T., , "L01", )
    oPan := oLayer:GetWinPanel("C01", "W01", "L01")
    oBrw := TWBrowse():New(0, 0, 0, 0, , {"Arquivo"}, {100}, oPan, , , , {|| FMostra()}, {|| FApaga()}, , , , , , , .F., , .T., , .F., , , )
    oBrw:Align := CONTROL_ALIGN_ALLCLIENT
    oMemo := TMultiGet():New(0, 0, {|u| IIf(PCount() > 0, cTxtLog := u, cTxtLog)}, oLayer:GetWinPanel("C01", "W02", "L01"), 100, 100, , .T.)
    oSay := TSay():New(4, 10, {|| "Sair"}, oPan, , , , , , .T., , , 40, 10)
    oSay:bLClicked := {|| oDlg:End()}
    FCarrega()
    oDlg:Activate(, , , .T.)
Return

Static Function FCarrega()
    Local aArq := Directory("\\pasta\\*.txt")
    Local aLin := {}
    Local nI   := 0
    For nI := 1 To Len(aArq)
        AAdd(aLin, {aArq[nI][1]})
    Next
    oBrw:SetArray(aLin)
    oBrw:bLine := {|| {aLin[oBrw:nAt][1]}}
Return

Static Function FMostra()
    Local nH := FOpen("\\pasta\\" + oBrw:aArray[oBrw:nAt][1], FO_READ + FO_SHARED)
    Local nT := FSeek(nH, 0, FS_END)
    Local cB := Space(nT)
    FSeek(nH, 0, FS_SET)
    FRead(nH, @cB, nT)
    FClose(nH)
    cTxtLog := cB
Return

Static Function FApaga()
    If MsgYesNo("Apagar o arquivo?" + CRLF + oBrw:aArray[oBrw:nAt][1], "Tela")
        FErase("\\pasta\\" + oBrw:aArray[oBrw:nAt][1])
        FWAlertInfo("Arquivo apagado", "Tela")
        FCarrega()
    EndIf
Return
'''


class UiObjectTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        previous = Path.cwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, previous)
        (self.root / "ZTELA.prw").write_text(TELA, encoding="cp1252")

    def cli(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = main(list(args))
        return code, output.getvalue()

    def test_init_reads_concatenated_msgyesno_and_screen_runs_the_actions(self):
        code, output = self.cli("--init")
        self.assertEqual(0, code, output)
        mock = Fixture.read_data(self.root / "mock.jsonc")
        self.assertEqual(["FwGetUserName"], [next(iter(f)) for f in mock["funcoes"]])  # so o padrao do --init
        mock["arquivos"] = [{"caminho": "\\pasta\\a.txt", "conteudo": "linha A1\r\nlinha A2"},
                            {"caminho": "\\pasta\\b.txt", "conteudo": "conteudo B"}]
        mock["especificidadesPrw"] = [{"fonte": "ZTELA.prw", "funcoes": [
            {"nome": "MSGYESNO", "conteudo": "'Apagar o arquivo?\r\na.txt', 'Tela'", "retorno": True}]}]
        mock["dialogos"] = [{"fonte": "ZTELA.prw", "titulo": "Monitor", "acoes": [
            {"selecionar": "Arquivos", "linha": 2},
            {"duploClique": "Arquivos", "linha": 1},
            {"clicar": "Sair"},
            {"selecionar": "Arquivos", "linha": 1}]}]
        (self.root / "mock.jsonc").write_text(json.dumps(mock), encoding="utf-8")

        code, output = self.cli("-run", "ZTELA.prw")
        self.assertEqual(0, code, output)
        expected = [
            "[MSDIALOG] Monitor",
            "[TELA] Arquivos: 2 linha(s)",
            "  > a.txt",
            "[ACAO] selecionar 'Arquivos' linha 2",
            "  > b.txt",
            "    conteudo B",
            "[ACAO] duploClique 'Arquivos' linha 1",
            "[INFO] Tela: Arquivo apagado",
            "[TELA] Arquivos: 1 linha(s)",
            "    linha A1",
            "[ACAO] clicar 'Sair'",
            "[ACAO] dialogo encerrado; acoes restantes ignoradas",
            "[ARQUIVO] removido: \\pasta\\a.txt",
        ]
        position = 0
        for line in expected:
            found = output.find(line, position)
            self.assertNotEqual(-1, found, f"{line!r} fora de ordem ou ausente em:\n{output}")
            position = found + len(line)

    def test_actions_are_validated(self):
        for actions in ([{"clicar": "Sair", "linha": 1}], [{"apertar": "Sair"}],
                        [{"selecionar": "Arquivos", "linha": "1"}], {"clicar": "Sair"}):
            with self.assertRaises(FixtureError, msg=actions):
                Fixture.from_dict({"dialogos": [{"fonte": "ZTELA.prw", "titulo": "Monitor",
                                                 "acoes": actions}]})

    def test_missing_window_is_a_clear_error(self):
        self.cli("--init")
        mock = Fixture.read_data(self.root / "mock.jsonc")
        mock["dialogos"] = [{"fonte": "ZTELA.prw", "titulo": "Monitor",
                             "acoes": [{"selecionar": "Nao existe"}]}]
        (self.root / "mock.jsonc").write_text(json.dumps(mock), encoding="utf-8")
        code, output = self.cli("-run", "ZTELA.prw")
        self.assertNotEqual(0, code)
        self.assertIn("grade da janela 'Nao existe' nao encontrada", output)


if __name__ == "__main__":
    unittest.main()
