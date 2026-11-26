import contextlib
import io
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import HTTPServer

from fixture_runtime import Fixture
from rest_server import RestServer, make_handler

SOURCE = '''#Include "tlpp-core.th"
#Include "tlpp-rest.th"

@Get("/clientes/:id")
User Function CliGet()
    Local cId := oRest:getPathParamsRequest()["id"]
    Local oResp := JsonObject():New()
    SA1->(DbSetOrder(1))
    If !SA1->(DbSeek(xFilial("SA1") + PadR(cId, 6)))
        oRest:setStatusCode(404)
        oRest:setResponse('{"erro":"nao encontrado"}')
        Return .T.
    EndIf
    oResp["id"] := AllTrim(SA1->A1_COD)
    oResp["nome"] := AllTrim(SA1->A1_NOME)
    oResp["filtro"] := oRest:getQueryRequest()["campos"]
    oRest:setResponse(oResp:ToJson())
Return .T.

@Post("/clientes")
User Function CliPost()
    Local oBody := JsonObject():New()
    oBody:FromJson(oRest:getBodyRequest())
    RecLock("SA1", .T.)
    SA1->A1_FILIAL := xFilial("SA1")
    SA1->A1_COD := oBody["id"]
    SA1->A1_NOME := oBody["nome"]
    SA1->(MsUnlock())
    LockByName("TRAVA_" + oBody["id"], .F., .F.)
    oRest:setStatusCode(201)
    oRest:setKeyHeaderResponse("Location", "/rest/clientes/" + oBody["id"])
    oRest:setResponse("criado")
Return .T.

@Delete("/clientes/:id")
User Function CliDel()
    Begin Transaction
        RecLock("SA1", .T.)
        SA1->A1_COD := "XXX"
        SA1->(MsUnlock())
        x := 1 / 0
    End Transaction
Return .T.
'''


def make_server(prefix="/rest"):
    fixture = Fixture.from_dict({
        "ambiente": [{"CFILANT": "01"}],
        "tabelas": [{"SA1": {"campos": [
            {"nome": "A1_FILIAL", "tipo": "C", "tamanho": 2}, {"nome": "A1_COD", "tipo": "C", "tamanho": 6},
            {"nome": "A1_NOME", "tipo": "C", "tamanho": 30}],
            "registros": [{"A1_FILIAL": "01", "A1_COD": "000001", "A1_NOME": "Ana"}]}}],
    })
    return RestServer([("api.tlpp", SOURCE)], fixture, prefix=prefix)


def call(server, method, path, body="", headers=None):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        (status, response_headers, text), label = server.handle(method, path, headers or {}, body)
    return status, dict(response_headers), text, label, output.getvalue()


class RestServerTests(unittest.TestCase):
    def test_get_with_path_and_query_params(self):
        status, headers, text, label, _ = call(make_server(), "GET", "/rest/clientes/000001?campos=nome")
        self.assertEqual(200, status)
        self.assertEqual("U_CliGet", label)
        self.assertEqual({"id": "000001", "nome": "Ana", "filtro": "nome"}, json.loads(text))
        self.assertEqual("application/json; charset=utf-8", headers["Content-Type"])

    def test_state_is_kept_between_requests(self):
        server = make_server()
        status, headers, text, _, _ = call(server, "POST", "/rest/clientes", '{"id": "000002", "nome": "Bia"}')
        self.assertEqual((201, "criado", "/rest/clientes/000002"), (status, text, headers["Location"]))
        self.assertEqual("text/plain; charset=utf-8", headers["Content-Type"])
        status, _, text, _, _ = call(server, "GET", "/rest/clientes/000002")
        self.assertEqual((200, "Bia"), (status, json.loads(text)["nome"]))
        # LockByName criado na requisicao nao fica preso para a seguinte.
        self.assertEqual(set(), server.interpreter._named_locks)

    def test_not_found_method_not_allowed_and_prefix(self):
        server = make_server()
        self.assertEqual(404, call(server, "GET", "/rest/nada")[0])
        status, headers, _, _, _ = call(server, "PUT", "/rest/clientes/1")
        self.assertEqual((405, "DELETE, GET"), (status, headers["Allow"]))
        self.assertEqual(404, call(server, "GET", "/clientes/000001")[0])
        self.assertEqual(200, call(make_server(prefix=""), "GET", "/clientes/000001")[0])

    def test_advpl_error_is_500_and_server_keeps_working(self):
        server = make_server()
        status, _, text, _, output = call(server, "DELETE", "/rest/clientes/000001")
        self.assertEqual(500, status)
        self.assertIn("U_CliDel", json.loads(text)["message"])
        self.assertIn("[SERVE] erro em U_CliDel()", output)
        # A transacao aberta foi desfeita e a pilha limpa: o registro XXX nao ficou.
        self.assertEqual(0, server.interpreter._transaction_depth)
        self.assertEqual(1, len(server.interpreter._aliases["SA1"].records))
        self.assertEqual(200, call(server, "GET", "/rest/clientes/000001")[0])

    def test_real_http_port(self):
        server = make_server()
        httpd = HTTPServer(("127.0.0.1", 0), make_handler(server))
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            thread.start()
            try:
                port = httpd.server_address[1]
                request = urllib.request.Request(f"http://127.0.0.1:{port}/rest/clientes",
                                                 data='{"id": "000003", "nome": "Cid"}'.encode(), method="POST")
                with urllib.request.urlopen(request) as response:
                    self.assertEqual((201, b"criado"), (response.status, response.read()))
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/rest/clientes/000003") as response:
                    self.assertEqual("Cid", json.loads(response.read())["nome"])
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/rest/clientes/999999")
                self.assertEqual(404, error.exception.code)
            finally:
                httpd.shutdown()
                httpd.server_close()
        self.assertIn("[SERVE] GET /rest/clientes/000003 -> U_CliGet() -> 200", output.getvalue())


if __name__ == "__main__":
    unittest.main()
