import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from diagnostics import SourceValidationError
from fixture_runtime import (
    Fixture,
    FixtureError,
    SourceUnitError,
    compile_sources,
    run_source,
    run_sources,
)
from interpreter import AdvPLRuntimeError
from lexer import LexError
from naming import NamePolicy
from parser import ParseError
from semantic import SemanticError


_USER_FUNCTION = re.compile(
    r"(?im)^\s*user\s+function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("
)
_FUNCTION_HEADER = re.compile(
    r"^[ \t]*(?:(User|Static|Main|Template|Project)[ \t]+)?Function[ \t]+(\w+)",
    re.I | re.M,
)
_INCLUDE = re.compile(r"""^[ \t]*#[ \t]*include[ \t]+["'<]([^"'>\n]+)["'>]""", re.I | re.M)
# Includes da TOTVS que definem o comando User Function, direto ou por outro include.
_USER_FUNCTION_INCLUDES = {
    "protheus.ch", "totvs.ch", "rwmake.ch", "sigawin.ch", "prtopdef.ch",
    "protdef.ch", "axsdef.ch", "prbtvdef.ch", "prctrdef.ch",
}
_USE_PRW = re.compile(
    r"(?im)^\s*//\s*usePrw\s*\(\s*(['\"])([^'\"]+)\1\s*\)\s*$"
)


def _read_source(source_path):
    raw = Path(source_path).read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def discover_source_units(source_path, dependencies_first=False):
    root_source = Path(source_path).resolve()
    root_directory = root_source.parent
    units = []
    visited = set()

    def visit(current_path):
        resolved = Path(current_path).resolve()
        if resolved in visited:
            return
        if not resolved.is_file():
            raise FixtureError(f"Fonte PRW nao encontrado: '{resolved}'")
        visited.add(resolved)
        source = _read_source(resolved)
        if not dependencies_first:
            units.append((resolved, source))

        for match in _USE_PRW.finditer(source):
            reference = match.group(2)
            dependency = (resolved.parent / reference).resolve()
            if dependency.suffix.lower() != ".prw":
                raise FixtureError(
                    f"usePrw em '{resolved.name}' deve referenciar um arquivo .prw: "
                    f"'{reference}'"
                )
            if not dependency.is_relative_to(root_directory):
                raise FixtureError(
                    f"usePrw em '{resolved.name}' deve permanecer no diretorio "
                    f"do fonte principal: '{reference}'"
                )
            if not dependency.is_file():
                raise FixtureError(
                    f"usePrw em '{resolved.name}': fonte nao encontrado "
                    f"'{reference}'"
                )
            visit(dependency)

        if dependencies_first:
            units.append((resolved, source))

    visit(root_source)
    return units


def resolve_project_units(units, root_directory, mocked=()):
    """Acrescenta os fontes da pasta do projeto que definem as User Functions chamadas
    e nao encontradas, como o RPO faria (todos os fontes compilados juntos). Funcoes
    simuladas em 'funcoes' do mock nao sao carregadas: o mock prevalece."""
    from mock_scan import _CALL, _FUNCTION_DEF, _find_sources, _read, blank_strings, strip_comments

    mocked = {str(name).upper() for name in mocked}
    loaded = {Path(path).resolve() for path, _ in units}
    index = {}
    for path in _find_sources(Path(root_directory)):
        code = strip_comments(_read(path))
        for match in re.finditer(r"^[ \t]*User[ \t]+Function[ \t]+(\w+)", code, re.I | re.M):
            index.setdefault(match.group(1).upper(), path.resolve())
    added = []
    pending = list(units)
    while pending:
        defined = set()
        calls = set()
        for _, source in units:
            code = blank_strings(strip_comments(source))
            defined.update(m.group(1).upper() for m in _FUNCTION_DEF.finditer(code))
            calls.update(m.group(1).upper()[2:] for m in _CALL.finditer(code)
                         if m.group(1).upper().startswith("U_"))
        pending = []
        for name in sorted(calls - defined):
            path = index.get(name)
            if path is None or path in loaded or f"U_{name}" in mocked:
                continue
            loaded.add(path)
            unit = (path, _read_source(path))
            units.append(unit)
            pending.append(unit)
            added.append(path.name)
    if added:
        print("[PROJETO] User Functions carregadas da pasta: " + ", ".join(added))
    return units


def _project_root(source_path, fixture_path=None):
    if fixture_path is not None:
        root = Path(fixture_path).resolve().parent
        if Path(source_path).resolve().is_relative_to(root):
            return root
    return Path(source_path).resolve().parent


def discover_entry(source):
    match = _USER_FUNCTION.search(source)
    if not match:
        raise FixtureError("Nenhuma 'User Function' foi encontrada no fonte")
    return match.group(1)


def discover_fixture(source_path):
    source_path = Path(source_path).resolve()
    for directory in (source_path.parent, *source_path.parents):
        for name in (
            "mock.jsonc", "mock.json",
            "testlab.jsonc", "testlab.json",
            "advpl-testlab.jsonc", "advpl-testlab.json",
        ):
            candidate = directory / name
            if candidate.is_file():
                return candidate
    raise FixtureError(
        "Fixture nao encontrado. Crie 'mock.jsonc' no diretorio do fonte "
        "ou em um diretorio pai, ou informe --fixture."
    )


def _defines_user_function(source, folder, visited=None):
    """Segue tambem os includes proprios do projeto, na pasta do fonte."""
    from mock_scan import strip_comments

    visited = set() if visited is None else visited
    local = {path.name.lower(): path for path in folder.iterdir() if path.is_file()}
    for match in _INCLUDE.finditer(strip_comments(source)):
        name = re.split(r"[\\/]", match.group(1).strip())[-1].lower()
        if name in _USER_FUNCTION_INCLUDES:
            return True
        if name in local and name not in visited:
            visited.add(name)
            if _defines_user_function(_read_source(local[name]), folder, visited):
                return True
    return False


def require_user_function_include(units):
    """User Function e um comando do protheus.ch: sem o include o Protheus nao compila.
    Em TLPP o comando e nativo."""
    from mock_scan import blank_strings, strip_comments

    for path, source in units:
        path = Path(path)
        if path.suffix.lower() == ".tlpp":
            continue
        code = blank_strings(strip_comments(source))
        match = _USER_FUNCTION.search(code)
        if match is None or _defines_user_function(source, path.resolve().parent):
            continue
        line = code.count("\n", 0, match.start(1)) + 1
        error = SemanticError(
            f"'User Function {match.group(1)}' exige #Include \"protheus.ch\" ou \"totvs.ch\" no fonte"
        )
        error.line = line
        raise SourceValidationError(path, source, error)


def default_name_profile(source_path):
    """TLPP aceita nomes longos; os demais fontes seguem o limite historico."""
    return "modern" if Path(source_path).suffix.lower() == ".tlpp" else "legacy10"


def warn_truncated_names(units, name_profile):
    """Avisa em stderr sobre funcoes que o perfil de nomes corta, sem impedir a execucao."""
    from mock_scan import blank_strings, strip_comments

    policy = NamePolicy(name_profile)
    for path, source in units:
        code = blank_strings(strip_comments(source))
        for match in _FUNCTION_HEADER.finditer(code):
            kind, name = match.groups()
            if (kind or "").upper() == "USER":
                symbol, full = policy.user_symbol(name), "U_" + name.upper()
                limit = "8 caracteres, mais o prefixo U_"
            else:
                symbol, full = policy.key(name), name.upper()
                limit = "10 caracteres"
            if symbol == full:
                continue
            line = code.count("\n", 0, match.start()) + 1
            print(
                f"[AVISO] {Path(path).name}:{line}: '{name}' tem {len(name)} caracteres e "
                f"sera cortada para '{symbol}' (limite: {limit})",
                file=sys.stderr,
            )


def execute_source(source, fixture, entry=None, source_name="<memoria>",
                   name_profile="modern"):
    entry = entry or discover_entry(source)
    return run_source(
        source,
        fixture=fixture,
        entry=entry,
        source_name=source_name,
        name_profile=name_profile,
    )


def execute_file(source_path, fixture_path=None, entry=None, args=None,
                 name_profile=None, mvc_case=None, persist=False, preview=False,
                 api_case=None, warn_names=True):
    source_path = Path(source_path).resolve()
    if not source_path.is_file():
        raise FixtureError(f"Fonte PRW nao encontrado: '{source_path}'")
    name_profile = name_profile or default_name_profile(source_path)
    fixture_path = Path(fixture_path).resolve() if fixture_path else discover_fixture(source_path)
    fixture = Fixture.from_file(fixture_path)
    source_units = resolve_project_units(
        discover_source_units(source_path), _project_root(source_path, fixture_path), fixture.funcoes)
    source = source_units[0][1]
    require_user_function_include(source_units)
    if warn_names:
        warn_truncated_names(source_units, name_profile)
    try:
        entry = entry or discover_entry(source)
        return run_sources(
            source_units,
            fixture=fixture,
            entry=entry,
            args=args,
            source_name=source_path,
            name_profile=name_profile,
            mvc_case=mvc_case,
            preview=preview,
            state_path=fixture_path.parent / "state.json" if persist else None,
            api_case=api_case,
        )
    except SourceUnitError as exc:
        raise SourceValidationError(
            exc.source_name,
            exc.source,
            exc.original,
        ) from exc
    except (ParseError, LexError, SemanticError) as exc:
        raise SourceValidationError(source_path, source, exc) from exc


def execute_api_cases(source_path, fixture_path=None, name_profile=None):
    """Roda todos os cenarios de cenariosApi, cada um com o mock original."""
    source_path = Path(source_path).resolve()
    if not source_path.is_file():
        raise FixtureError(f"Fonte PRW nao encontrado: '{source_path}'")
    resolved_fixture = Path(fixture_path).resolve() if fixture_path else discover_fixture(source_path)
    names = list(Fixture.from_file(resolved_fixture).cenarios_api)
    if not names:
        raise FixtureError(f"Nenhum cenario em 'cenariosApi' de '{resolved_fixture}'")
    failures = []
    for index, name in enumerate(names):
        try:
            execute_file(source_path, fixture_path=resolved_fixture,
                         name_profile=name_profile, api_case=name, warn_names=index == 0)
        except (FixtureError, AdvPLRuntimeError) as exc:
            failures.append(name)
            print(f"[API] {name}: FALHOU - {exc}")
    print(f"[API] {len(names) - len(failures)}/{len(names)} cenario(s) aprovados")
    if failures:
        raise FixtureError("Cenarios API com falha: " + ", ".join(failures))
    return len(names)


def validate_file(source_path, fixture_path=None, name_profile=None):
    source_path = Path(source_path).resolve()
    if not source_path.is_file():
        raise FixtureError(f"Fonte PRW nao encontrado: '{source_path}'")
    name_profile = name_profile or default_name_profile(source_path)
    resolved_fixture = None
    if fixture_path:
        resolved_fixture = Path(fixture_path).resolve()
        fixture = Fixture.from_file(resolved_fixture)
    else:
        try:
            resolved_fixture = discover_fixture(source_path)
        except FixtureError:
            fixture = Fixture()
        else:
            fixture = Fixture.from_file(resolved_fixture)
    source_units = resolve_project_units(
        discover_source_units(source_path), _project_root(source_path, resolved_fixture), fixture.funcoes)
    source = source_units[0][1]
    require_user_function_include(source_units)
    warn_truncated_names(source_units, name_profile)
    try:
        program = compile_sources(
            source_units, fixture=fixture, name_profile=name_profile
        )
    except SourceUnitError as exc:
        raise SourceValidationError(
            exc.source_name,
            exc.source,
            exc.original,
        ) from exc
    except (ParseError, LexError, SemanticError) as exc:
        raise SourceValidationError(source_path, source, exc) from exc
    return len(program.functions)


class CompileError(Exception):
    pass


def ordered_sources(source_path, compile_order=None):
    source_path = Path(source_path).resolve()
    units = discover_source_units(source_path, dependencies_first=True)
    paths = [path for path, _ in units]
    if compile_order is None:
        return paths

    root_directory = source_path.parent
    by_relative_name = {
        path.relative_to(root_directory).as_posix().casefold(): path
        for path in paths
    }
    names = [name.strip().replace("\\", "/").casefold()
             for name in compile_order.split(",")]
    if not names or any(not name for name in names):
        raise CompileError("--compile-order deve listar todos os arquivos .prw")
    if len(names) != len(set(names)) or set(names) != set(by_relative_name):
        raise CompileError(
            "--compile-order deve listar cada fonte do grafo usePrw "
            "exatamente uma vez: " + ", ".join(by_relative_name)
        )
    return [by_relative_name[name] for name in names]


def find_tds_cli(explicit_path=None):
    if explicit_path:
        candidate = Path(explicit_path).resolve()
        if not candidate.is_file():
            raise CompileError(f"TDS-CLI nao encontrado: '{candidate}'")
        return candidate

    executable = "advpls.exe" if os.name == "nt" else "advpls"
    on_path = shutil.which(executable)
    if on_path:
        return Path(on_path).resolve()

    extension_roots = (
        Path.home() / ".vscode" / "extensions",
        Path.home() / ".vscode-insiders" / "extensions",
    )
    candidates = []
    platform_directory = "windows" if os.name == "nt" else ("mac" if sys.platform == "darwin" else "linux")
    for extension_root in extension_roots:
        if extension_root.is_dir():
            candidates.extend(extension_root.glob(
                f"totvs.tds-vscode-*/node_modules/@totvs/tds-ls/bin/{platform_directory}/{executable}"
            ))
    if candidates:
        return sorted(candidates)[-1].resolve()
    raise CompileError(
        "TDS-CLI nao encontrado. Informe --tds-cli com o caminho do advpls (ou advpls.exe no Windows)."
    )


def _read_authentication(config_path):
    path = Path(config_path).resolve()
    if not path.is_file():
        raise CompileError(f"Configuracao TDS-CLI nao encontrada: '{path}'")
    content = path.read_text(encoding="cp1252")
    sections = re.findall(r"(?im)^\s*\[([^]]+)\]\s*$", content)
    section_names = [section.casefold() for section in sections]
    if "authentication" not in section_names:
        raise CompileError("--tds-config precisa conter [authentication]")
    if any(section not in {"user", "authentication", "authorization"}
           for section in section_names):
        raise CompileError(
            "--tds-config aceita somente [user], [authentication] e [authorization]"
        )
    actions = re.findall(r"(?im)^\s*action\s*=\s*(\S+)\s*$", content)
    if any(action.casefold() not in {"authentication", "authorization"}
           for action in actions):
        raise CompileError("--tds-config contem uma acao nao permitida")
    if not re.search(r"(?im)^\s*action\s*=\s*authentication\s*$", content):
        raise CompileError("--tds-config precisa definir action=authentication")
    return content.rstrip() + "\r\n"


def compile_source_tree(source_path, *, config_path=None, includes=(), cli_path=None,
                        compile_order=None):
    paths = ordered_sources(source_path, compile_order)
    session = None
    if config_path is None:
        from tds_session import read_connected_server, TdsSessionError
        try:
            session = read_connected_server()
        except TdsSessionError as exc:
            raise CompileError(str(exc)) from None
        includes = includes or session[2]
    include_paths = [Path(os.path.expandvars(str(item).replace("${workspaceFolder}", str(Path.cwd())))).expanduser().resolve()
                     for item in includes]
    if not include_paths:
        raise CompileError("Informe ao menos um diretorio com --include")
    for include_path in include_paths:
        if not include_path.is_dir():
            raise CompileError(f"Diretorio de includes nao encontrado: '{include_path}'")
        if ";" in str(include_path) or "\n" in str(include_path):
            raise CompileError(f"Caminho de include invalido: '{include_path}'")

    cli = find_tds_cli(cli_path)
    if session is not None:
        from tds_session import compile_connected, TdsSessionError
        try:
            compile_connected(paths, include_paths, cli, session[0], session[1], session[3])
        except TdsSessionError as exc:
            raise CompileError(str(exc)) from None
        return paths
    authentication = _read_authentication(config_path)
    with tempfile.TemporaryDirectory(prefix="advpl-testlab-compile-") as temp_dir:
        directory = Path(temp_dir)
        program_list = directory / "programs.txt"
        script = directory / "compile.ini"
        program_list.write_bytes(
            ("\r\n".join(path.as_posix() for path in paths) + "\r\n").encode("cp1252")
        )
        script_text = (
            "showConsoleOutput=true\r\n" + authentication
            + "\r\n[compile]\r\n"
            + "action=compile\r\n"
            + f"programList={program_list.as_posix()}\r\n"
            + "recompile=T\r\n"
            + "includes=" + ";".join(path.as_posix() for path in include_paths) + "\r\n"
        )
        script.write_bytes(script_text.encode("cp1252"))
        result = subprocess.run([str(cli), "cli", str(script)], check=False)
    if result.returncode:
        raise CompileError(f"TDS-CLI falhou (codigo {result.returncode})")
    return paths
