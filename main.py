import argparse
import json
import sys
from pathlib import Path

from diagnostics import SourceValidationError, print_diagnostic
from executor import (
    CompileError, compile_source_tree, execute_api_cases, execute_file, ordered_sources,
    validate_file,
)
from fixture_runtime import FixtureError
from interpreter import AdvPLRuntimeError
from lexer import LexError
from naming import NameCollisionError
from parser import ParseError
from state_store import StateError
from scaffold import create_api, create_mvc1


INIT_FIXTURE = """{
  // Valores consultados por GetMV().
  "parametros": [],
  // Tabelas, campos e registros simulados.
  "tabelas": [],
  // Retornos simulados de funcoes.
  "funcoes": [
    {
      "FwGetUserName": "Usuario Teste"
    }
  ],
  // Variaveis do ambiente, como DDATABASE e TIME.
  "ambiente": [
    {
      "DDATABASE": "2026-01-01"
    },
    {
      "TIME": "12:00:00"
    },
    {
      "CUSERLOCAL": "."
    }
  ],
  // Respostas de dialogos simulados.
  "dialogos": [],
  // Configuracoes especificas por fonte PRW.
  "especificidadesPrw": [],
  // Resultados simulados de consultas.
  "consultas": [],
  // Cenarios MVC. Operacoes suportadas no campo "operacao": "incluir".
  "cenariosMvc": [],
  // Requisicoes para rotas REST TLPP (@Get, @Post...): advplab -run X.tlpp --api-case NOME.
  "cenariosApi": [],
  // Respostas simuladas para chamadas FWRest (metodo, url, status, corpo).
  "respostasHttp": []
}
"""


def init_mock(root):
    """mock.jsonc do --init: preenchido com o que os fontes da pasta usam ou, sem
    fontes, o modelo com as secoes vazias."""
    from fixture_runtime import Fixture, FixtureInterpreter
    from mock_scan import build_mock
    from parser import Program

    builtins = FixtureInterpreter(Program([], [], []), fixture=Fixture()).builtins
    content, scan = build_mock(root, builtins)
    if content is not None:
        return content, scan
    from mock_scan import TABLES_COMMENT, section_text, table_items
    tables = section_text("tabelas", TABLES_COMMENT, table_items({}))
    return INIT_FIXTURE.replace('  // Tabelas, campos e registros simulados.\n  "tabelas": [],', tables, 1), None


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="advplab",
        description="Executa fontes AdvPL com fixtures JSON, sem Protheus.",
    )
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--mvc1", action="store_true",
                        help="gera projeto MVC tipo 1 com fonte, mock, skill e documentacao")
    action.add_argument("--api", action="store_true",
                        help="gera projeto de API REST TLPP (CRUD) com cliente FWRest, mock, skill e documentacao")
    parser.add_argument("--table", metavar="ALIAS",
                        help="tabela alvo de --mvc1 ou --api (padrao: ZA1)")
    parser.add_argument("-legendas", "--legendas", action="store_true",
                        help="adiciona legendas padrao ao projeto --mvc1")
    action.add_argument("--init", action="store_true",
                        help="cria mock.jsonc no diretorio atual sem sobrescrever, preenchido com o que os fontes da pasta usam")
    action.add_argument("--serve", nargs="?", const=".", metavar="FONTE_OU_PASTA",
                        help="publica as rotas REST (@Get, @Post...) numa porta HTTP local; "
                             "sem argumento, todos os fontes com rotas da pasta atual")
    parser.add_argument("--port", type=int, default=8080, help="porta do --serve (padrao: 8080)")
    parser.add_argument("--host", default="127.0.0.1", help="endereco do --serve (padrao: 127.0.0.1)")
    parser.add_argument("--prefix", default="/rest",
                        help='prefixo das rotas no --serve, como no appserver.ini (padrao: /rest; "" desliga)')
    action.add_argument("--preview", metavar="ARQUIVO.PRW",
                        help="pre-visualiza o primeiro browse no terminal usando o mock")
    action.add_argument("-run", "--run", dest="source", metavar="ARQUIVO.PRW")
    parser.add_argument("entry_positional", nargs="?", metavar="FUNCAO")
    action.add_argument(
        "-validate",
        "--validate",
        dest="validate_source",
        metavar="ARQUIVO.PRW",
        help="valida todo o fonte sem executar a funcao de entrada",
    )
    action.add_argument(
        "-compile", "--compile", dest="compile_source", metavar="ARQUIVO.PRW",
        help="recompila no RPO com sessao do VS Code ou INI opcional",
    )
    parser.add_argument("--fixture", help="fixture JSON/JSONC (padrao: mock.jsonc)")
    parser.add_argument("--tds-config", help="alternativa: INI privado do TDS-CLI; padrao usa sessao do VS Code")
    parser.add_argument("--tds-cli", help="caminho do advpls/advpls.exe (deteccao automatica por padrao)")
    parser.add_argument("--include", action="append", default=[], help="includes; pode repetir (padrao: servidor conectado no VS Code)")
    parser.add_argument("--compile-order", help="ordem explicita, separada por virgulas, de todos os PRW do grafo")
    parser.add_argument("--dry-run", action="store_true", help="mostra a ordem de compilacao sem acessar o RPO")
    parser.add_argument("--entry", help="User Function de entrada")
    parser.add_argument("--mvc-case", help="cenario MVC nomeado na fixture JSONC (somente -run)")
    parser.add_argument("--api-case", metavar="NOME",
                        help="requisicao de cenariosApi enviada a rota REST do fonte (somente -run)")
    parser.add_argument("--api-all", action="store_true",
                        help="executa todos os cenariosApi da fixture (somente -run)")
    parser.add_argument("--persist", action="store_true",
                        help="carrega e salva registros em state.json junto da fixture (somente -run)")
    parser.add_argument(
        "--name-profile", choices=("modern", "legacy10"),
        help="regras de identificadores (padrao: legacy10; modern para .tlpp)",
    )
    parser.add_argument(
        "--args-json",
        help='argumentos da entrada como array JSON, por exemplo: ["ENVIO"]',
    )
    parser.add_argument(
        "--arg", action="append", default=[], metavar="TEXTO",
        help="argumento textual da entrada; pode repetir",
    )
    args = parser.parse_args(argv)
    try:
        if args.legendas and not args.mvc1:
            raise FixtureError("-legendas requer --mvc1")
        if args.entry_positional and not args.source:
            raise FixtureError("funcao posicional requer -run")
        if args.entry_positional and args.entry:
            raise FixtureError("informe a funcao pela posicao ou por --entry, nao pelos dois")
        if args.arg and not args.source:
            raise FixtureError("--arg requer -run")
        if args.arg and args.args_json is not None:
            raise FixtureError("--arg e --args-json nao podem ser usados juntos")
        if args.table is not None and not (args.mvc1 or args.api):
            raise FixtureError("--table requer --mvc1 ou --api")
        if args.mvc1:
            if (args.fixture or args.entry or args.mvc_case or args.api_case or args.api_all or args.persist or
                    args.args_json is not None or args.tds_config or args.tds_cli or
                    args.include or args.compile_order or args.dry_run or
                    args.name_profile is not None):
                raise FixtureError("--mvc1 nao aceita opcoes de execucao ou compilacao")
            source, fixture, readme = create_mvc1(args.table if args.table is not None else 'ZA1', legendas=args.legendas)
            source_name = source.relative_to(Path.cwd()).as_posix()
            print(
                f"[OK] Criados: {source_name}, {fixture.name}, {readme.name}, "
                "AGENTS.md, .gitignore e .agents/skills/monasteiro/SKILL.md"
            )
            print(f"Validar: advplab -validate {source_name}")
            print(f"Testar inclusao: advplab -run {source_name} --mvc-case incluir-registro")
        elif args.api:
            if (args.fixture or args.entry or args.mvc_case or args.api_case or args.api_all
                    or args.persist or args.args_json is not None or args.tds_config
                    or args.tds_cli or args.include or args.compile_order or args.dry_run
                    or args.name_profile is not None):
                raise FixtureError("--api nao aceita opcoes de execucao ou compilacao")
            source, client, fixture, readme = create_api(
                args.table if args.table is not None else 'ZA1'
            )
            source_name = source.relative_to(Path.cwd()).as_posix()
            client_name = client.relative_to(Path.cwd()).as_posix()
            print(
                f"[OK] Criados: {source_name}, {client_name}, {fixture.name}, {readme.name}, "
                "AGENTS.md, .gitignore e .agents/skills/monasteiro/SKILL.md"
            )
            print(f"Validar: advplab -validate {source_name}")
            print(f"Testar rotas: advplab -run {source_name} --api-all")
            print(f"Testar cliente: advplab -run {client_name}")
        elif args.init:
            if (args.fixture or args.entry or args.mvc_case or args.api_case or args.api_all or args.persist or
                    args.args_json is not None or args.tds_config or args.tds_cli or
                    args.include or args.compile_order or args.dry_run):
                raise FixtureError("--init nao aceita opcoes de execucao ou compilacao")
            path = Path.cwd() / "mock.jsonc"
            if path.exists():
                raise FixtureError(f"Arquivo ja existe: '{path}'")
            content, scan = init_mock(Path.cwd())
            try:
                with path.open("x", encoding="utf-8") as config:
                    config.write(content)
            except FileExistsError as exc:
                raise FixtureError(f"Arquivo ja existe: '{path}'") from exc
            print(f"[OK] Configuracao criada: {path}")
            if scan is not None:
                print(
                    f"[OK] Lidos {len(scan.sources)} fonte(s): {len(scan.parameters)} parametro(s), "
                    f"{len(scan.tables)} tabela(s), {len(scan.calls)} funcao(oes) sem simulacao, "
                    f"{len(scan.dialogs)} dialogo(s), {len(scan.routes)} rota(s) REST, "
                    f"{len(scan.http)} chamada(s) FWRest"
                )
        elif args.serve is not None:
            if (args.entry or args.mvc_case or args.api_case or args.api_all or args.args_json is not None
                    or args.arg or args.tds_config or args.tds_cli or args.include or args.compile_order
                    or args.dry_run):
                raise FixtureError("--serve aceita somente --fixture, --persist, --port, --host, --prefix e --name-profile")
            from executor import (
                _project_root, default_name_profile, discover_fixture,
                require_user_function_include, warn_truncated_names,
            )
            from fixture_runtime import Fixture, SourceUnitError
            from rest_server import RestServer, load_server_units, serve
            target = Path(args.serve).resolve()
            probe = target if target.is_file() else target / "_"
            fixture_path = Path(args.fixture).resolve() if args.fixture else discover_fixture(probe)
            fixture = Fixture.from_file(fixture_path)
            try:
                units = load_server_units(target, fixture, _project_root(probe, fixture_path))
                require_user_function_include(units)
                profile = args.name_profile or (
                    "modern" if any(default_name_profile(path) == "modern" for path, _ in units)
                    else "legacy10")
                warn_truncated_names(units, profile)
                server = RestServer(units, fixture, prefix=args.prefix, name_profile=profile,
                                    state_path=fixture_path.parent / "state.json" if args.persist else None,
                                    source_name=str(target))
            except SourceUnitError as exc:
                raise SourceValidationError(exc.source_name, exc.source, exc.original) from exc
            serve(server, host=args.host, port=args.port)
        elif args.compile_source:
            if args.fixture or args.entry or args.mvc_case or args.api_case or args.api_all or args.persist or args.args_json:
                raise CompileError("-compile nao aceita opcoes de fixture ou execucao")
            paths = ordered_sources(args.compile_source, args.compile_order)
            for index, path in enumerate(paths, start=1):
                print(f"{index}. {path}")
            if not args.dry_run:
                compile_source_tree(
                    args.compile_source,
                    config_path=args.tds_config,
                    includes=args.include,
                    cli_path=args.tds_cli,
                    compile_order=args.compile_order,
                )
                print(f"[OK] {len(paths)} fonte(s) recompilado(s) no RPO")
        elif args.validate_source:
            if args.tds_config or args.tds_cli or args.include or args.compile_order or args.dry_run:
                raise FixtureError("opcoes de compilacao requerem -compile")
            if args.mvc_case:
                raise FixtureError("--mvc-case requer -run")
            if args.api_case or args.api_all:
                raise FixtureError("--api-case/--api-all requerem -run")
            if args.persist:
                raise FixtureError("--persist requer -run")
            function_count = validate_file(
                args.validate_source,
                fixture_path=args.fixture,
                name_profile=args.name_profile,
            )
            print(
                f"[OK] Sintaxe valida: {args.validate_source} "
                f"({function_count} funcao(oes))"
            )
        else:
            if args.preview and (args.mvc_case or args.persist or args.api_case or args.api_all):
                raise FixtureError("--preview nao aceita --mvc-case, --api-case ou --persist")
            if args.api_case and args.api_all:
                raise FixtureError("use --api-case NOME ou --api-all, nao os dois")
            if (args.api_case or args.api_all) and (
                    args.mvc_case or args.entry or args.entry_positional or args.arg
                    or args.args_json is not None):
                raise FixtureError(
                    "--api-case/--api-all escolhem a funcao pela rota; "
                    "nao informe funcao, argumentos ou --mvc-case"
                )
            if args.api_all:
                if args.persist:
                    raise FixtureError("--api-all nao aceita --persist")
                execute_api_cases(args.source, fixture_path=args.fixture,
                                  name_profile=args.name_profile)
                return 0
            if args.tds_config or args.tds_cli or args.include or args.compile_order or args.dry_run:
                raise FixtureError("opcoes de compilacao requerem -compile")
            entry_args = list(args.arg)
            if args.args_json is not None:
                try:
                    entry_args = json.loads(args.args_json)
                except json.JSONDecodeError as exc:
                    raise FixtureError(
                        f"--args-json invalido: {exc.msg}"
                    ) from exc
                if not isinstance(entry_args, list):
                    raise FixtureError("--args-json deve ser um array JSON")
            execute_file(
                args.preview or args.source,
                fixture_path=args.fixture,
                entry=args.entry or args.entry_positional,
                args=entry_args,
                name_profile=args.name_profile,
                mvc_case=args.mvc_case,
                persist=args.persist,
                preview=bool(args.preview),
                api_case=args.api_case,
            )
    except (
        FixtureError,
        StateError,
        SourceValidationError,
        ParseError,
        LexError,
        AdvPLRuntimeError,
        NameCollisionError,
        CompileError,
        OSError,
    ) as exc:
        print_diagnostic(exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
