import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) in sys.path:
    sys.path.remove(str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT))

from executor import validate_file
from fixture_runtime import Fixture, run_source
from main import main
from naming import NameCollisionError


SOURCE = Path(__file__).parent / "fixtures" / "naming" / "collision.prw"


class TestLabNameProfileTests(unittest.TestCase):
    def test_modern_accepts_distinct_long_names(self):
        self.assertEqual(2, validate_file(SOURCE, name_profile="modern"))

    def test_legacy_is_the_default_for_prw(self):
        with self.assertRaises(NameCollisionError):
            validate_file(SOURCE)

    def test_tlpp_keeps_long_names_by_default(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nomes.tlpp"
            path.write_text(SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
            error = io.StringIO()
            with contextlib.redirect_stderr(error):
                self.assertEqual(2, validate_file(path))
            self.assertEqual("", error.getvalue())

    def test_legacy_keeps_include_constants_distinct(self):
        source = (
            "Function Main()\n"
            "Return {CONTROL_ALIGN_LEFT, CONTROL_ALIGN_ALLCLIENT, MODEL_OPERATION_INSERT}\n"
        )
        self.assertEqual([1, 5, 3], run_source(source, fixture=Fixture(), name_profile="legacy10"))

    def test_legacy_long_environment_name_can_be_read_and_changed(self):
        fixture = Fixture.from_dict({"ambiente": [{"cUsuarioAtual": "ana"}]})
        source = (
            "Function Main()\nLocal cAntes := cUsuarioAtual\n"
            "cUsuarioAtual := 'bia'\nReturn cAntes + cUsuarioAtual\n"
        )
        self.assertEqual("anabia", run_source(source, fixture=fixture, name_profile="legacy10"))

    def test_legacy_validation_rejects_colliding_names(self):
        with self.assertRaises(NameCollisionError):
            validate_file(SOURCE, name_profile="legacy10")

    def test_legacy_semantic_validation_resolves_truncated_variable(self):
        source = (
            "Function Main()\n"
            "Local nTotalGeralAnual := 3\n"
            "Return nTotalGeralMensal\n"
        )
        self.assertEqual(3, run_source(source, fixture=Fixture(), name_profile="legacy10"))

    def test_legacy_fixture_function_uses_same_name_policy(self):
        fixture = Fixture.from_dict({"funcoes": [{"RetornoLongo": 4}]})
        source = "Function Main()\nReturn RetornoLonga()\n"
        self.assertEqual(4, run_source(source, fixture=fixture, name_profile="legacy10"))

    def test_cli_reports_collision_in_legacy_profile(self):
        error = io.StringIO()
        with contextlib.redirect_stderr(error):
            code = main(["-validate", str(SOURCE), "--name-profile", "legacy10"])
        self.assertEqual(1, code)
        self.assertIn("colidem", error.getvalue())

    def run_cli(self, source, *options):
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nomes.prw"
            path.write_text(source, encoding="utf-8")
            (Path(folder) / "mock.jsonc").write_text("{}", encoding="utf-8")
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main([options[0], str(path), *options[1:]])
        return code, out.getvalue(), err.getvalue()

    def test_legacy_warns_about_truncated_names_and_still_runs(self):
        source = (
            '#Include "protheus.ch" // User Function ComentadaLonga()\n'
            "User Function printOlaABC12345()\n"
            "ConOut(AuxiliarLonga())\n"
            "Return Nil\n"
            "Static Function AuxiliarLonga()\n"
            "Return 'rodou'\n"
        )
        for action in ("-run", "-validate"):
            with self.subTest(action=action):
                code, out, err = self.run_cli(source, action)
                self.assertEqual(0, code)
                self.assertEqual(2, err.count("[AVISO]"))
                self.assertIn("nomes.prw:2: 'printOlaABC12345' tem 16 caracteres", err)
                self.assertIn("'U_PRINTOLA'", err)
                self.assertIn("nomes.prw:5: 'AuxiliarLonga'", err)
                self.assertIn("'AUXILIARLO'", err)
                self.assertNotIn("[AVISO]", out)
                if action == "-run":
                    self.assertIn("rodou", out)

    def test_names_at_the_limit_do_not_warn(self):
        source = (
            '#Include "protheus.ch"\n'
            "User Function Oito5678()\nReturn Dez4567890()\n"
            "Static Function Dez4567890()\nReturn 1\n"
        )
        self.assertEqual((0, ""), self.run_cli(source, "-run", "--name-profile", "legacy10")[::2])

    def test_modern_does_not_warn(self):
        source = '#Include "protheus.ch"\nUser Function printOlaABC12345()\nReturn 1\n'
        self.assertEqual((0, ""), self.run_cli(source, "-run", "--name-profile", "modern")[::2])


if __name__ == "__main__":
    unittest.main()
