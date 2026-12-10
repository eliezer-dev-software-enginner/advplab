import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from executor import execute_file, validate_file
from fixture_runtime import Fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import main
from scaffold import create_mvc1


class Mvc1ScaffoldTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        previous = Path.cwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(directory.name)

    def invoke(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(list(args))

    def test_custom_table_validates_and_includes_with_persistence(self):
        self.assertEqual(0, self.invoke('--mvc1', '--table', 'za4'))
        source = Path('Fontes/ZA4MVC.prw')
        config = Path('mock.jsonc')
        original = config.read_bytes()
        self.assertIn("cenariosMvc", Fixture.read_data(config))
        self.assertIn("// Campos de exemplo", config.read_text())
        self.assertIn('// Cenarios MVC. Operacoes suportadas no campo \"operacao\": \"incluir\".', config.read_text())
        fixture = Fixture.from_file(config)
        self.assertIn('ZA4', fixture.tabelas)
        self.assertEqual('Usuario Teste', fixture.get_function_result('FwGetUserName'))
        self.assertEqual('2026-01-01', fixture.get_environment('DDATABASE'))
        self.assertEqual('12:00:00', fixture.get_environment('TIME'))
        self.assertEqual('.', fixture.get_environment('CUSERLOCAL'))
        self.assertEqual(4, validate_file(source))
        with contextlib.redirect_stdout(io.StringIO()):
            execute_file(source)
            result = execute_file(source, mvc_case='incluir-registro', persist=True)
        self.assertTrue(result['salvou'])
        self.assertEqual('000001', result['registros'][0]['ZA4_COD'])
        self.assertTrue(Path('state.json').is_file())
        self.assertEqual(original, config.read_bytes())
        self.assertIn("Static Function ViewDef()", source.read_text())
        readme = Path('README.md').read_text()
        self.assertIn('Cadastro ZA4', readme)
        self.assertIn('mock.jsonc', readme)
        self.assertIn('.agents/skills/monasteiro/SKILL.md', readme)
        self.assertIn('~/.codex/skills/monasteiro', readme)
        self.assertIn('advplab --run Fontes/OutroFonte.prw MinhaFuncao --arg valor1 --arg valor2', readme)
        self.assertIn("--args-json '[2, true]'", readme)
        self.assertNotIn('@TABLE@', readme)
        skill = Path('.agents/skills/monasteiro/SKILL.md').read_text()
        self.assertIn('name: monasteiro', skill)
        self.assertIn('advplab -validate Fontes/ALIASMVC.prw', skill)
        self.assertIn('advplab -compile Fontes/ALIASMVC.prw', skill)
        self.assertIn('Posicione("SB1"', skill)
        self.assertIn('command -v livrepl', skill)
        self.assertIn('pipx install --force --editable <caminho-do-checkout-livrePL>', skill)
        self.assertIn('comando exato que falhou', skill)
        self.assertIn('campo `operacao` aceita atualmente apenas `incluir`', skill)
        self.assertTrue(Path('AGENTS.md').is_file())
        gitignore = Path('.gitignore').read_text()
        self.assertIn('.vscode/.advpl/', gitignore)
        self.assertIn('.vscode/advpl/', gitignore)
        self.assertIn('state.json', gitignore)
        for command in readme.splitlines():
            if (command.startswith('advplab ') and '--persist' not in command and
                    'OutroFonte.prw' not in command):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(0, main(command.split()[1:]))

    def test_legends_generate_status_menu_and_preview(self):
        self.assertEqual(0, self.invoke('--mvc1', '--table', 'ZA4', '-legendas'))
        source = Path('Fontes/ZA4MVC.prw')
        self.assertEqual(5, validate_file(source))
        self.assertIn("ACTION 'U_ZA4LEG'", source.read_text())
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = execute_file(source, preview=True)
            saved = execute_file(source, mvc_case='incluir-registro')
        self.assertIn('Legendas: Disponivel | Em uso | Baixado', output.getvalue())
        self.assertTrue(saved['salvou'])
        self.assertIn('Legenda', result['acoes'])

    def test_legends_require_mvc1(self):
        self.assertEqual(1, self.invoke('--init', '-legendas'))
        self.assertEqual([], list(Path.cwd().iterdir()))

    def test_default_table(self):
        self.assertEqual(0, self.invoke('--mvc1'))
        self.assertTrue(Path('Fontes/ZA1MVC.prw').exists())
        tables = Fixture.from_file(Path('mock.jsonc')).tabelas
        self.assertEqual(['ZA1', 'SM0', 'SA1', 'SA2', 'SB1', 'SE4', 'SF4', 'SC5', 'SC6', 'SF2', 'SD2'], list(tables))
        self.assertEqual(3, len(tables['SC5']['registros']))

    def test_standard_table_is_not_repeated(self):
        self.assertEqual(0, self.invoke('--mvc1', '--table', 'SA1'))
        data = Fixture.read_data(Path('mock.jsonc'))
        self.assertEqual(1, sum('SA1' in item for item in data['tabelas']))

    def test_existing_files_are_preserved_without_partial_output(self):
        for name, other in [('Fontes/ZA4MVC.prw', 'mock.jsonc'),
                            ('mock.jsonc', 'Fontes/ZA4MVC.prw')]:
            with self.subTest(name=name):
                path = Path(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('conteudo existente')
                self.assertEqual(1, self.invoke('--mvc1', '--table', 'ZA4'))
                self.assertEqual('conteudo existente', path.read_text())
                self.assertFalse(Path(other).exists())
                path.unlink()

    def test_invalid_alias_and_unrelated_flags_create_nothing(self):
        for args in [('--mvc1', '--table', '../ZA4'), ('--mvc1', '--table', ''),
                     ('--mvc1', '--table', 'TOOLONG'), ('--mvc1', '--persist'),
                     ('--init', '--table', 'ZA4')]:
            with self.subTest(args=args):
                self.assertEqual(1, self.invoke(*args))
                self.assertEqual([], list(Path.cwd().iterdir()))

    def test_write_failure_removes_only_new_files(self):
        original = Path.open
        def fail_fixture(path, *args, **kwargs):
            if path.name == 'mock.jsonc':
                raise PermissionError('falha simulada')
            return original(path, *args, **kwargs)
        with patch.object(Path, 'open', fail_fixture):
            with self.assertRaises(PermissionError):
                create_mvc1('ZA4')
        self.assertEqual([], list(Path.cwd().iterdir()))

    def test_existing_fontes_directory_and_files_are_preserved(self):
        Path('Fontes').mkdir()
        existing = Path('Fontes/outro.prw')
        existing.write_text('fonte existente')
        self.assertEqual(0, self.invoke('--mvc1', '--table', 'ZA4'))
        self.assertEqual('fonte existente', existing.read_text())
        self.assertTrue(Path('Fontes/ZA4MVC.prw').is_file())

    def test_fontes_as_file_fails_without_creating_mock(self):
        Path('Fontes').write_text('arquivo existente')
        self.assertEqual(1, self.invoke('--mvc1'))
        self.assertFalse(Path('mock.jsonc').exists())
        self.assertEqual('arquivo existente', Path('Fontes').read_text())

    def test_existing_readme_prevents_generation_and_is_preserved(self):
        Path('README.md').write_text('Documentacao existente')
        self.assertEqual(1, self.invoke('--mvc1', '--table', 'ZA4'))
        self.assertEqual('Documentacao existente', Path('README.md').read_text())
        self.assertFalse(Path('Fontes').exists())
        self.assertFalse(Path('mock.jsonc').exists())

    def test_existing_gitignore_prevents_generation_and_is_preserved(self):
        Path('.gitignore').write_text('regra existente')
        self.assertEqual(1, self.invoke('--mvc1', '--table', 'ZA4'))
        self.assertEqual('regra existente', Path('.gitignore').read_text())
        self.assertFalse(Path('Fontes').exists())

    def test_existing_agents_file_prevents_generation_and_is_preserved(self):
        Path('AGENTS.md').write_text('instrucao existente')
        self.assertEqual(1, self.invoke('--mvc1', '--table', 'ZA4'))
        self.assertEqual('instrucao existente', Path('AGENTS.md').read_text())
        self.assertFalse(Path('Fontes').exists())

    def test_existing_monasteiro_skill_prevents_generation_and_is_preserved(self):
        skill = Path('.agents/skills/monasteiro/SKILL.md')
        skill.parent.mkdir(parents=True)
        skill.write_text('skill existente')
        self.assertEqual(1, self.invoke('--mvc1', '--table', 'ZA4'))
        self.assertEqual('skill existente', skill.read_text())
        self.assertFalse(Path('Fontes').exists())

    def test_agents_as_file_fails_without_partial_output(self):
        Path('.agents').write_text('arquivo existente')
        self.assertEqual(1, self.invoke('--mvc1', '--table', 'ZA4'))
        self.assertEqual('arquivo existente', Path('.agents').read_text())
        self.assertFalse(Path('Fontes').exists())
        self.assertFalse(Path('mock.jsonc').exists())

    def test_existing_agent_skill_directories_are_preserved(self):
        existing = Path('.agents/skills/outra/SKILL.md')
        existing.parent.mkdir(parents=True)
        existing.write_text('outra skill')
        self.assertEqual(0, self.invoke('--mvc1', '--table', 'ZA4'))
        self.assertEqual('outra skill', existing.read_text())
        self.assertTrue(Path('.agents/skills/monasteiro/SKILL.md').is_file())

    def test_readme_write_failure_rolls_back_generated_files(self):
        original = Path.open
        def fail_readme(path, *args, **kwargs):
            if path.name == 'README.md':
                raise PermissionError('falha simulada')
            return original(path, *args, **kwargs)
        with patch.object(Path, 'open', fail_readme):
            with self.assertRaises(PermissionError):
                create_mvc1('ZA4')
        self.assertEqual([], list(Path.cwd().iterdir()))

    def test_skill_write_failure_rolls_back_generated_files_and_directories(self):
        original = Path.open
        def fail_skill(path, *args, **kwargs):
            if path.name == 'SKILL.md':
                raise PermissionError('falha simulada')
            return original(path, *args, **kwargs)
        with patch.object(Path, 'open', fail_skill):
            with self.assertRaises(PermissionError):
                create_mvc1('ZA4')
        self.assertEqual([], list(Path.cwd().iterdir()))
