import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from diagnostics import SourceValidationError
from executor import validate_file
from main import main

BODY = "User Function Rotina()\nReturn Nil\n"


class RequiredIncludeTests(unittest.TestCase):
    def validate(self, source, name="rotina.prw", **others):
        with tempfile.TemporaryDirectory() as folder:
            for other, text in others.items():
                (Path(folder) / other.replace("_ch", ".ch")).write_text(text, encoding="utf-8")
            path = Path(folder) / name
            path.write_text(source, encoding="utf-8")
            return validate_file(path)

    def test_missing_or_commented_include_is_an_error(self):
        for prefix in ("\n", '//#Include "protheus.ch"\n', '#Include "topconn.ch"\n'):
            with self.subTest(prefix=prefix), self.assertRaises(SourceValidationError) as captured:
                self.validate(prefix + BODY)
            self.assertEqual(2, captured.exception.line)
            self.assertIn("protheus.ch", str(captured.exception))

    def test_run_and_validate_fail_in_the_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rotina.prw"
            path.write_text(BODY, encoding="utf-8")
            (Path(folder) / "mock.jsonc").write_text("{}", encoding="utf-8")
            for action in ("-run", "-validate"):
                error = io.StringIO()
                with self.subTest(action=action), contextlib.redirect_stderr(error):
                    self.assertEqual(1, main([action, str(path)]))
                self.assertIn("precisa de #Include", error.getvalue())

    def test_includes_that_define_the_command_are_accepted(self):
        for line in ('#Include "protheus.ch"', "#INCLUDE 'TOTVS.CH'", "#include <rwmake.ch>"):
            with self.subTest(line=line):
                self.assertEqual(1, self.validate(line + "\n" + BODY))

    def test_project_include_that_loads_protheus_is_accepted(self):
        self.assertEqual(1, self.validate(
            '#Include "meu.ch"\n' + BODY, meu_ch='#Include "totvs.ch"\n'))
        with self.assertRaises(SourceValidationError):
            self.validate('#Include "meu.ch"\n' + BODY, meu_ch="#define X 1\n")

    def test_sources_without_user_function_also_need_it(self):
        for kind in ("Function", "Static Function"):
            source = f"{kind} Rotina()\nReturn CRLF\n"
            with self.subTest(kind=kind):
                with self.assertRaises(SourceValidationError):
                    self.validate(source)
                self.assertEqual(1, self.validate('#Include "protheus.ch"\n' + source))

    def test_tlpp_does_not_need_it(self):
        self.assertEqual(1, self.validate(BODY, name="rotina.tlpp"))


if __name__ == "__main__":
    unittest.main()
