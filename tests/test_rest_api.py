import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from executor import execute_file, validate_file
from fixture_runtime import Fixture, FixtureError, run_source, run_sources
from interpreter import AdvPLRuntimeError
from main import main


SERVER = '''#Include "tlpp-core.th"
#Include "tlpp-rest.th"

@Get("/api/clientes/:id")
User Function CliGet()
    Local oParams := oRest:getPathParamsRequest()
    Local oQuery  := oRest:getQueryRequest()
    Local oHead   := oRest:getHeaderRequest()
    Local oResp   := JsonObject():New()

    oResp["id"]     := oParams["id"]
    oResp["campos"] := oQuery["campos"]
    oResp["tenant"] := oHead["tenantId"]
    oResp["metodo"] := oRest:getMethodRequest()
    oRest:setKeyHeaderResponse("Content-Type", "application/json")
    oRest:setResponse(oResp)
Return .T.

@Post(endpoint="/api/clientes", description="inclui")
User Function CliPost()
    Local oCorpo := JsonObject():New()

    If ValType(oCorpo:FromJson(oRest:getBodyRequest())) == "C"
        oRest:setStatusCode(400)
        oRest:setResponse('{"erro":')
        oRest:setResponse('"json"}')
        Return .T.
    EndIf
    oRest:setStatusCode(201)
    oRest:setResponse(oCorpo:ToJson())
Return .T.

@Delete("/api/clientes/{id}")
User Function CliDel()
    oRest:setResponse("descartado")
    oRest:resetResponse()
    oRest:setFault('{"erro":"falha interna"}')
Return .T.
'''


def fixture_with(cases=None, responses=None, **extra):
    data = {"cenariosApi": cases or [], "respostasHttp": responses or []}
    data.update(extra)
    return Fixture.from_dict(data)


def quiet(callable_, *args, **kwargs):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        result = callable_(*args, **kwargs)
    return result, output.getvalue()


def run_api(source, cases, case):
    return quiet(run_sources, [("api.tlpp", source)], fixture=fixture_with(cases),
                 entry="CliGet", api_case=case)[0]


class RestServerTests(unittest.TestCase):
    def test_get_reads_path_query_headers_and_method(self):
        cases = [{"nome": "get", "metodo": "GET", "caminho": "/api/clientes/42?campos=nome",
                  "cabecalhos": {"tenantId": "01,0101"},
                  "esperado": {"status": 200, "cabecalhos": {"content-type": "application/json"},
                               "corpo": {"id": "42", "campos": "nome", "tenant": "01,0101"}}}]
        result = run_api(SERVER, cases, "get")
        self.assertEqual(200, result["status"])
        self.assertEqual("GET", json.loads(result["corpo"])["metodo"])
        self.assertEqual("U_CliGet", result["funcao"])

    def test_post_named_endpoint_and_concatenated_response(self):
        cases = [
            {"nome": "ok", "metodo": "POST", "caminho": "/api/clientes",
             "corpo": {"nome": "Ana"}, "esperado": {"status": 201, "corpo": {"nome": "Ana"}}},
            {"nome": "invalido", "metodo": "POST", "caminho": "/api/clientes",
             "corpo": "{x", "esperado": {"status": 400, "corpo": '{"erro":"json"}'}},
        ]
        self.assertEqual(201, run_api(SERVER, cases, "ok")["status"])
        self.assertEqual('{"erro":"json"}', run_api(SERVER, cases, "invalido")["corpo"])

    def test_set_fault_replaces_body_and_forces_500(self):
        cases = [{"nome": "del", "metodo": "DELETE", "caminho": "/api/clientes/1",
                  "esperado": {"status": 500, "corpo": {"erro": "falha interna"}}}]
        self.assertEqual(500, run_api(SERVER, cases, "del")["status"])

    def test_expectation_mismatch_fails_with_details(self):
        cases = [{"nome": "get", "metodo": "GET", "caminho": "/api/clientes/42",
                  "esperado": {"status": 201, "corpo": {"id": "43"}}}]
        with self.assertRaises(FixtureError) as error:
            run_api(SERVER, cases, "get")
        self.assertIn("status: esperado 201, obtido 200", str(error.exception))
        self.assertIn('corpo.id: esperado "43", obtido "42"', str(error.exception))

    def test_unknown_route_lists_available_routes(self):
        cases = [{"nome": "x", "metodo": "PUT", "caminho": "/api/clientes/1"}]
        with self.assertRaises(FixtureError) as error:
            run_api(SERVER, cases, "x")
        self.assertIn("GET /api/clientes/:id", str(error.exception))

    def test_duplicate_route_is_rejected_on_compile(self):
        source = '@Get("/a/:id")\nUser Function A()\nReturn .T.\n@Get("/a/{codigo}")\nUser Function B()\nReturn .T.\n'
        with self.assertRaises(FixtureError) as error:
            quiet(run_source, source, entry="A")
        self.assertIn("Rota duplicada GET /a/{codigo}: 'A' e 'B'", str(error.exception))

    def test_orest_outside_request_explains_api_case(self):
        source = 'User Function A()\n    oRest:setResponse("x")\nReturn .T.\n'
        with self.assertRaises(AdvPLRuntimeError) as error:
            quiet(run_source, source, entry="A")
        self.assertIn("--api-case", str(error.exception))

    def test_ui_control_lines_are_still_adapted(self):
        source = 'User Function A()\n    Local cX := ""\n    @ 10, 20 SAY "x" SIZE 10,10 OF oDlg PIXEL\nReturn "ok"\n'
        self.assertEqual("ok", quiet(run_source, source, entry="A")[0])

    def test_fixture_validates_api_cases(self):
        with self.assertRaises(FixtureError):
            fixture_with([{"nome": "x", "metodo": "TRACE", "caminho": "/x"}])
        with self.assertRaises(FixtureError):
            fixture_with([{"nome": "x", "metodo": "GET", "caminho": "x"}])


CLIENT = '''User Function Cli(lChk, lLegacy)
    Local oHttp := FWRest():New("https://api.exemplo.com/rest")
    Local lOk := .F.

    oHttp:SetPath("/pedidos")
    oHttp:SetPostParams('{"id": 1, "nome": "A"}')
    If ValType(lChk) == "L"
        oHttp:SetChkStatus(lChk)
    EndIf
    If ValType(lLegacy) == "L"
        oHttp:SetLegacySuccess(lLegacy)
    EndIf
    lOk := oHttp:Post({"Content-Type: application/json", "tenantId: 01,0101"})
Return {lOk, oHttp:GetHTTPCode(), oHttp:GetResult(), oHttp:GetLastError()}
'''


def client_response(**fields):
    response = {"metodo": "POST", "url": "https://api.exemplo.com/rest/pedidos"}
    response.update(fields)
    return response


def run_client(response, *args):
    fixture = fixture_with(responses=[response])
    return quiet(run_source, CLIENT, fixture=fixture, entry="Cli", args=list(args))[0]


class FWRestClientTests(unittest.TestCase):
    def test_success_returns_body_and_text_http_code(self):
        result = run_client(client_response(status=201, corpo={"pedido": "000123"}))
        self.assertEqual([True, "201", '{"pedido":"000123"}', ""], result)

    def test_http_error_with_status_check(self):
        result = run_client(client_response(status=400, corpo={"erro": "x"}))
        self.assertEqual([False, "400", None, "Bad Request"], result)

    def test_http_error_without_status_check_keeps_body(self):
        result = run_client(client_response(status=400, corpo={"erro": "x"}), False)
        self.assertEqual([True, "400", '{"erro":"x"}', ""], result)

    def test_legacy_success_range(self):
        self.assertFalse(run_client(client_response(status=202, corpo=""))[0])
        self.assertTrue(run_client(client_response(status=202, corpo=""), None, False)[0])

    def test_connection_failure(self):
        result = run_client(client_response(erro="Connection refused"))
        self.assertEqual([False, "", None, "Connection refused"], result)

    def test_missing_response_is_reported(self):
        with self.assertRaises(FixtureError) as error:
            quiet(run_source, CLIENT, fixture=fixture_with(), entry="Cli")
        self.assertIn("POST https://api.exemplo.com/rest/pedidos", str(error.exception))

    def test_expected_request_is_checked(self):
        ok = client_response(status=200, corpo="", requisicaoEsperada={
            "corpo": {"nome": "A"}, "cabecalhos": {"TENANTID": "01,0101"}})
        self.assertTrue(run_client(ok)[0])
        wrong = client_response(status=200, corpo="", requisicaoEsperada={"corpo": {"nome": "B"}})
        with self.assertRaises(FixtureError):
            run_client(wrong)


class ApiAllMissingSourceTests(unittest.TestCase):
    def test_reports_missing_source_before_fixture(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = Path.cwd()
            os.chdir(directory)
            try:
                output = io.StringIO()
                with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                    self.assertEqual(1, main(["-run", "NAOEXISTE.tlpp", "--api-all"]))
            finally:
                os.chdir(previous)
        self.assertIn("Fonte PRW nao encontrado", output.getvalue())
        self.assertNotIn("Fixture nao encontrado", output.getvalue())


class MockAndRuntimeTests(unittest.TestCase):
    def test_function_mock_returns_json_and_fills_references(self):
        source = (
            'User Function A()\n    Local oPedido := Nil\n    Local nStatus := 0\n'
            '    Local oCfg := U_Config()\n'
            '    nStatus := U_Gravar("x", @oPedido)\n'
            'Return {nStatus, ValType(oPedido), oPedido["numero"], oCfg["modo"]}\n'
        )
        fixture = Fixture.from_dict({"funcoes": [
            {"U_Gravar": {"retorno": 201, "referencias": {"2": {"numero": "000123"}}}},
            {"U_Config": {"modo": "teste"}},
        ]})
        self.assertEqual([201, "J", "000123", "teste"],
                         quiet(run_source, source, fixture=fixture, entry="A")[0])

    def test_reference_mock_requires_at_sign(self):
        source = 'User Function A()\n    Local oP := Nil\nReturn U_Gravar(oP)\n'
        fixture = Fixture.from_dict({"funcoes": [
            {"U_Gravar": {"retorno": 1, "referencias": {"1": {}}}}]})
        with self.assertRaises(AdvPLRuntimeError):
            quiet(run_source, source, fixture=fixture, entry="A")

    def test_reference_arguments_propagate_between_user_functions(self):
        source = (
            'User Function A()\n    Local aErros := {"velho"}\n    Local cNome := ""\n'
            '    U_B(@aErros, @cNome)\nReturn {aErros, cNome}\n'
            'User Function B(aErros, cNome)\n    aErros := {"novo"}\n    cNome := "ok"\nReturn Nil\n'
        )
        self.assertEqual([["novo"], "ok"], quiet(run_source, source, entry="A")[0])

    def test_if_statement_starting_with_parenthesis(self):
        source = 'User Function A()\n    Local n := 0\n    If (n := 3) > 1\n        n++\n    EndIf\nReturn n\n'
        self.assertEqual(4, quiet(run_source, source, entry="A")[0])

    def test_xfilial_uses_cfilant_and_progress_helpers(self):
        source = (
            'User Function A()\n    Local aArea := FWGetArea()\n    Local lFeito := .F.\n'
            '    Processa({|| lFeito := .T.}, "Titulo", "Mensagem", .F.)\n'
            '    ProcRegua(1)\n    IncProc("passo")\n    FWRestArea(aArea)\n'
            'Return {xFilial("SC5"), lFeito, Len(FWUUIDV4(.T.)), IsBlind()}\n'
        )
        fixture = Fixture.from_dict({"ambiente": [{"CFILANT": "010001"}]})
        result, output = quiet(run_source, source, fixture=fixture, entry="A")
        self.assertEqual(["010001", True, 36, False], result)
        self.assertIn("[PROGRESSO] Titulo: Mensagem", output)

    def test_fwgetarea_inside_alias_expression(self):
        source = (
            'User Function A()\n    Local aArea := FWGetArea()\n    Local aAreaC5 := Nil\n'
            '    Local cAntes := ""\n    Local cDepois := ""\n'
            '    DbSelectArea("SC9")\n'
            '    aAreaC5 := SC5->(FWGetArea())\n'
            '    SC5->(DbSkip())\n    cAntes := SC5->C5_NUM\n'
            '    SC5->(FWRestArea(aAreaC5))\n    cDepois := SC5->C5_NUM\n'
            '    FWRestArea(aArea)\n'
            'Return {aAreaC5[1], cAntes, cDepois}\n'
        )
        fixture = Fixture.from_dict({"tabelas": [
            {"SC5": {"registros": [{"C5_NUM": "000001"}, {"C5_NUM": "000002"}]}},
            {"SC9": {"registros": [{"C9_PEDIDO": "000001"}]}},
        ]})
        self.assertEqual(["SC5", "000002", "000001"],
                         quiet(run_source, source, fixture=fixture, entry="A")[0])

    def test_aviso_uses_configured_button(self):
        source = 'User Function A()\nReturn Aviso("T", "Escolha", {"Um", "Dois"}, 1, "")\n'
        fixture = Fixture.from_dict({"funcoes": [{"Aviso": 2}]})
        self.assertEqual(2, quiet(run_source, source, fixture=fixture, entry="A")[0])
        with self.assertRaises(AdvPLRuntimeError):
            quiet(run_source, source, fixture=Fixture.from_dict({"funcoes": [{"Aviso": 3}]}), entry="A")


class ApiScaffoldTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(directory.name)

    def invoke(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            code = main(list(args))
        return code, output.getvalue()

    def test_generated_project_validates_and_passes_all_cases(self):
        code, output = self.invoke('--api', '--table', 'za4')
        self.assertEqual(0, code)
        self.assertIn('advplab -run Fontes/ZA4API.tlpp --api-all', output)
        source = Path('Fontes/ZA4API.tlpp')
        client = Path('Fontes/ZA4CLI.prw')
        for path in (source, client, Path('mock.jsonc'), Path('README.md'), Path('AGENTS.md'),
                     Path('.gitignore'), Path('.agents/skills/monasteiro/SKILL.md')):
            self.assertTrue(path.is_file(), path)
        self.assertIn('@Post("/api/za4")', source.read_text())
        self.assertNotIn('@TABLE@', source.read_text() + Path('README.md').read_text())
        self.assertEqual(11, validate_file(source))
        original = Path('mock.jsonc').read_bytes()
        code, output = self.invoke('-run', str(source), '--api-all')
        self.assertEqual(0, code, output)
        self.assertIn('[API] 8/8 cenario(s) aprovados', output)
        self.assertEqual(original, Path('mock.jsonc').read_bytes())
        result, _ = quiet(execute_file, client)
        self.assertEqual(1, result)

    def test_persisted_insert_is_seen_by_next_case(self):
        self.invoke('--api')
        source = Path('Fontes/ZA1API.tlpp')
        quiet(execute_file, source, api_case='incluir', persist=True)
        with self.assertRaises(FixtureError):
            quiet(execute_file, source, api_case='listar', persist=True)
        self.assertIn('000002', Path('state.json').read_text())

    def test_failed_case_makes_api_all_return_error(self):
        self.invoke('--api')
        data = Fixture.read_data(Path('mock.jsonc'))
        data['cenariosApi'][0]['esperado']['status'] = 418
        Path('mock.jsonc').write_text(json.dumps(data))
        code, output = self.invoke('-run', 'Fontes/ZA1API.tlpp', '--api-all')
        self.assertEqual(1, code)
        self.assertIn('listar: FALHOU', output)

    def test_does_not_overwrite_and_rejects_invalid_options(self):
        Path('README.md').write_text('meu')
        self.assertEqual(1, self.invoke('--api')[0])
        self.assertEqual('meu', Path('README.md').read_text())
        self.assertFalse(Path('Fontes').exists())
        self.assertEqual(1, self.invoke('--api', '--table', 'X')[0])
        self.assertEqual(1, self.invoke('--api', '--persist')[0])

    def test_api_options_require_run(self):
        self.invoke('--api')
        self.assertEqual(1, self.invoke('-validate', 'Fontes/ZA1API.tlpp', '--api-case', 'listar')[0])
        self.assertEqual(1, self.invoke('-run', 'Fontes/ZA1API.tlpp', '--api-case', 'x', '--api-all')[0])
        code, output = self.invoke('-run', 'Fontes/ZA1API.tlpp', '--api-case', 'inexistente')
        self.assertEqual(1, code)


if __name__ == "__main__":
    unittest.main()
