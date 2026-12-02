"""Sintaxe de fontes Protheus reais (importador NFCom): Static de arquivo, TryException,
++ e #define com comentario, do --init ate a execucao."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

from main import main

FONTE = '''#Include "TOTVS.CH"
#Include "TRYEXCEPTION.CH"

#DEFINE ST_OK    1  // gravado no monitor
#DEFINE ST_ERRO  2  // com erro

Static nTotal := 0

User Function ZNFC()
    Local aRes  := {0, 0}
    Local oErro := Nil
    TryException
        aRes[ST_OK]++
        nTotal++
        UserException("XML invalido")
    CatchException Using oErro
        aRes[ST_ERRO]++
        ConOut("erro: " + oErro:Description)
    EndException
    ConOut("ok: " + cValToChar(aRes[ST_OK]) + " erro: " + cValToChar(aRes[ST_ERRO]) + ;
           " total: " + cValToChar(nTotal) + " janela: " + ValType(oMainWnd))
Return
'''


class ProtheusSourceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        (root / "ZNFC.prw").write_bytes(FONTE.replace("\n", "\r\n").encode("cp1252"))
        previous = Path.cwd()
        os.chdir(root)
        self.addCleanup(os.chdir, previous)

    def cli(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = main(list(args))
        return code, output.getvalue()

    def test_init_validate_and_run(self):
        code, output = self.cli("--init")
        self.assertEqual(0, code, output)
        self.assertIn('"OMAINWND": null', Path("mock.jsonc").read_text(encoding="utf-8"))

        code, output = self.cli("-validate", "ZNFC.prw")
        self.assertEqual(0, code, output)

        code, output = self.cli("-run", "ZNFC.prw")
        self.assertEqual(0, code, output)
        self.assertIn("erro: XML invalido", output)
        self.assertIn("ok: 1 erro: 1 total: 1 janela: U", output)

    def test_errors_point_to_the_original_line(self):
        self.cli("--init")
        Path("ZNFC.prw").write_text(FONTE.replace("nTotal++", "nTotal := nNaoExiste"), encoding="cp1252")
        code, output = self.cli("-validate", "ZNFC.prw")
        self.assertNotEqual(0, code)
        self.assertIn("ZNFC.prw:14:", output)  # linha de "nTotal++" no FONTE


if __name__ == "__main__":
    unittest.main()
