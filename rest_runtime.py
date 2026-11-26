"""Simulacao headless de APIs REST: servidor TLPP (anotacoes + oRest) e cliente FWRest.

Comportamento seguido (TDN):
- oRest:setResponse() concatena ao corpo; Nil nao altera nada; retorna .T.
- oRest:setFault() troca o corpo pela mensagem e forca o status 500.
- oRest:setStatusCode() sobrescreve o status (padrao 200).
- oRest:setKeyHeaderResponse() acrescenta (pode duplicar);
  oRest:updateKeyHeaderResponse() substitui.
- oRest:resetResponse() limpa corpo e volta o status a 200;
  oRest:resetMessageResponse() limpa so o corpo.
- getHeaderRequest/getQueryRequest/getPathParamsRequest devolvem JsonObject;
  getBodyRequest devolve o texto bruto; getMethodRequest devolve o verbo.
- FWRest: Get/Post/Put/Delete devolvem .T. com HTTP 200-201 (200-299 com
  SetLegacySuccess(.F.)); com SetChkStatus(.F.) devolvem .T. sempre que houve
  resposta. GetHTTPCode devolve texto.
"""

import copy
import json
from http import HTTPStatus
from urllib.parse import parse_qsl, urlsplit

from fixture_runtime import FixtureError
from interpreter import AdvPLRuntimeError, NativeObject, VariableReference
from json_object import JsonObject, dumps, from_plain


HTTP_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


# ---------- rotas declaradas no fonte ----------

def _normalize_path(path):
    path = "/" + path.strip().strip("/")
    return path if path != "/" else "/"


def _segments(path):
    return [segment for segment in _normalize_path(path).split("/") if segment]


def _param_name(segment):
    if segment.startswith(":") and len(segment) > 1:
        return segment[1:]
    if segment.startswith("{") and segment.endswith("}") and len(segment) > 2:
        return segment[1:-1]
    return None


def match_path(template, path):
    """Devolve os path params quando `path` atende ao template, ou None."""
    expected, actual = _segments(template), _segments(path)
    if len(expected) != len(actual):
        return None
    params = {}
    for pattern, value in zip(expected, actual):
        name = _param_name(pattern)
        if name is not None:
            params[name] = value
        elif pattern != value:
            return None
    return params


def endpoint_of(annotation):
    if "endpoint" in annotation.named:
        return annotation.named["endpoint"]
    return annotation.positional[0] if annotation.positional else None


def rest_endpoints(functions):
    """Lista as rotas REST (@Get, @Post...) das funcoes compiladas."""
    endpoints, seen = [], {}
    for function in functions:
        for annotation in getattr(function, "annotations", []):
            method = annotation.name.upper()
            if method not in HTTP_METHODS:
                continue
            path = endpoint_of(annotation)
            if not isinstance(path, str) or not path.strip():
                raise FixtureError(
                    f"@{annotation.name} de '{function.name}' (linha {annotation.line}) "
                    "precisa do caminho da rota"
                )
            if function.kind == "STATIC":
                raise FixtureError(
                    f"@{annotation.name} na Static Function '{function.name}': "
                    "o servico REST so publica Function ou User Function"
                )
            key = (method, tuple(_param_name(s) and ":" or s for s in _segments(path)))
            if key in seen:
                raise FixtureError(
                    f"Rota duplicada {method} {_normalize_path(path)}: "
                    f"'{seen[key]}' e '{function.name}'"
                )
            seen[key] = function.name
            endpoints.append({
                "metodo": method,
                "caminho": _normalize_path(path),
                "funcao": function,
            })
    return endpoints


def find_endpoint(endpoints, method, path):
    for endpoint in endpoints:
        if endpoint["metodo"] != method:
            continue
        params = match_path(endpoint["caminho"], path)
        if params is not None:
            return endpoint, params
    return None, None


# ---------- oRest ----------

class RestUnavailable(NativeObject):
    """oRest fora de uma requisicao: o AppServer so cria oRest no servico REST."""

    def __init__(self):
        super().__init__("OREST")

    def native_call(self, interpreter, method_name, args):
        raise AdvPLRuntimeError(
            f"oRest:{method_name}() so existe durante uma requisicao REST; "
            "execute a rota com --api-case NOME (secao cenariosApi do mock)"
        )


def _json_from_mapping(mapping):
    result = JsonObject()
    result.data = dict(mapping)
    return result


def _response_text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(int(value)) if float(value).is_integer() else str(value)
    if isinstance(value, (JsonObject, list)):
        return dumps(value)
    raise AdvPLRuntimeError("oRest:setResponse recebeu tipo sem representacao HTTP")


class RestRequest(NativeObject):
    def __init__(self, method, path, headers, query, path_params, body):
        super().__init__("OREST")
        self.method = method
        self.path = path
        self.headers = _json_from_mapping(headers)
        self.query = _json_from_mapping(query)
        self.path_params = _json_from_mapping(path_params)
        self.body = body
        self.status = 200
        self.response = ""
        self.response_headers = []

    def _set_header(self, key, value, replace):
        if not isinstance(key, str) or not isinstance(value, str):
            raise AdvPLRuntimeError("Cabecalho de resposta espera chave e valor caractere")
        if replace:
            self.response_headers = [
                item for item in self.response_headers if item[0].lower() != key.lower()
            ]
        self.response_headers.append((key, value))
        return True

    def native_call(self, interpreter, method_name, args):
        method = method_name.upper()
        values = [arg.get() if isinstance(arg, VariableReference) else arg for arg in args]
        if method == "GETBODYREQUEST":
            return self.body
        if method == "GETHEADERREQUEST":
            return self.headers
        if method == "GETQUERYREQUEST":
            return self.query
        if method == "GETPATHPARAMSREQUEST":
            return self.path_params
        if method == "GETMETHODREQUEST":
            return self.method
        if method == "SETRESPONSE":
            if values and values[0] is not None:
                self.response += _response_text(values[0])
            return True
        if method == "SETSTATUSCODE":
            code = values[0] if values else None
            if isinstance(code, bool) or not isinstance(code, (int, float)) \
                    or not float(code).is_integer() or not 100 <= code <= 599:
                raise AdvPLRuntimeError("oRest:setStatusCode espera codigo HTTP numerico (100-599)")
            self.status = int(code)
            return True
        if method == "SETFAULT":
            self.response = _response_text(values[0]) if values and values[0] is not None else ""
            self.status = 500
            return True
        if method == "SETKEYHEADERRESPONSE":
            return self._set_header(values[0] if values else None,
                                    values[1] if len(values) > 1 else None, False)
        if method == "UPDATEKEYHEADERRESPONSE":
            return self._set_header(values[0] if values else None,
                                    values[1] if len(values) > 1 else None, True)
        if method == "SETHEADERRESPONSE":
            headers = values[0] if values else None
            if not isinstance(headers, JsonObject):
                raise AdvPLRuntimeError("oRest:setHeaderResponse espera JsonObject")
            for key, value in headers.data.items():
                self._set_header(key, value, True)
            return _json_from_mapping(dict(self.response_headers))
        if method == "RESETRESPONSE":
            self.response, self.status = "", 200
            return True
        if method == "RESETMESSAGERESPONSE":
            self.response = ""
            return True
        raise AdvPLRuntimeError(
            f"oRest:{method_name}() nao e simulado pelo AdvPLab"
        )


# ---------- cenarios da fixture ----------

def _text_map(case_name, section, value):
    if value is None:
        return {}
    if not isinstance(value, dict) or not all(
        isinstance(key, str) and isinstance(item, str) for key, item in value.items()
    ):
        raise FixtureError(f"Cenario API '{case_name}': '{section}' deve mapear texto para texto")
    return dict(value)


def _body_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def validate_api_cases(cases):
    if not isinstance(cases, list):
        raise FixtureError("'cenariosApi' deve ser uma lista JSON")
    normalized = {}
    for case in cases:
        if not isinstance(case, dict):
            raise FixtureError("Cada cenario API deve ser um objeto")
        name = case.get("nome")
        if not isinstance(name, str) or not name.strip():
            raise FixtureError("Cenario API deve ter 'nome' nao vazio")
        if name in normalized:
            raise FixtureError(f"Cenario API duplicado: '{name}'")
        method = case.get("metodo")
        if not isinstance(method, str) or method.upper() not in HTTP_METHODS:
            raise FixtureError(
                f"Cenario API '{name}': 'metodo' deve ser um de {', '.join(HTTP_METHODS)}"
            )
        path = case.get("caminho")
        if not isinstance(path, str) or not path.startswith("/"):
            raise FixtureError(f"Cenario API '{name}': 'caminho' deve comecar com '/'")
        _text_map(name, "cabecalhos", case.get("cabecalhos"))
        _text_map(name, "query", case.get("query"))
        expected = case.get("esperado", {})
        if not isinstance(expected, dict):
            raise FixtureError(f"Cenario API '{name}': 'esperado' deve ser objeto")
        status = expected.get("status")
        if status is not None and (type(status) is not int or not 100 <= status <= 599):
            raise FixtureError(f"Cenario API '{name}': 'esperado.status' deve ser codigo HTTP")
        _text_map(name, "esperado.cabecalhos", expected.get("cabecalhos"))
        normalized[name] = case
    return normalized


def validate_http_responses(responses):
    if not isinstance(responses, list):
        raise FixtureError("'respostasHttp' deve ser uma lista JSON")
    for index, response in enumerate(responses, start=1):
        where = f"respostasHttp[{index}]"
        if not isinstance(response, dict):
            raise FixtureError(f"{where} deve ser objeto")
        method = response.get("metodo")
        if not isinstance(method, str) or method.upper() not in ("GET", "POST", "PUT", "DELETE"):
            raise FixtureError(f"{where}: 'metodo' deve ser GET, POST, PUT ou DELETE (verbos do FWRest)")
        url = response.get("url")
        if not isinstance(url, str) or not url.lower().startswith(("http://", "https://")):
            raise FixtureError(f"{where}: 'url' deve ser absoluta (http:// ou https://)")
        if "erro" in response:
            if not isinstance(response["erro"], str) or not response["erro"]:
                raise FixtureError(f"{where}: 'erro' deve ser texto nao vazio")
        else:
            status = response.get("status")
            if type(status) is not int or not 100 <= status <= 599:
                raise FixtureError(f"{where}: 'status' deve ser codigo HTTP (ou use 'erro')")
        _text_map(where, "cabecalhos", response.get("cabecalhos"))
        sent = response.get("requisicaoEsperada")
        if sent is not None and not isinstance(sent, dict):
            raise FixtureError(f"{where}: 'requisicaoEsperada' deve ser objeto")
    return list(responses)


def _subset_diff(expected, actual, path="corpo"):
    """Primeira diferenca entre o esperado (parcial) e o obtido, ou None."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return f"{path}: esperado objeto, obtido {json.dumps(actual, ensure_ascii=False)}"
        for key, value in expected.items():
            if key not in actual:
                return f"{path}.{key}: ausente"
            diff = _subset_diff(value, actual[key], f"{path}.{key}")
            if diff:
                return diff
        return None
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return (f"{path}: esperado lista com {len(expected)} item(ns), obtido "
                    f"{json.dumps(actual, ensure_ascii=False)}")
        for index, (item, got) in enumerate(zip(expected, actual), start=1):
            diff = _subset_diff(item, got, f"{path}[{index}]")
            if diff:
                return diff
        return None
    if expected != actual or type(expected) is bool and type(actual) is not bool:
        return (f"{path}: esperado {json.dumps(expected, ensure_ascii=False)}, "
                f"obtido {json.dumps(actual, ensure_ascii=False)}")
    return None


def _compare_body(expected, text, label):
    if isinstance(expected, str):
        if expected != text:
            return f"{label}: esperado texto {expected!r}, obtido {text!r}"
        return None
    try:
        actual = json.loads(text)
    except json.JSONDecodeError:
        return f"{label}: esperado JSON, obtido {text!r}"
    return _subset_diff(expected, actual, label)


def _show_body(text):
    try:
        return json.dumps(json.loads(text), ensure_ascii=False, indent=2)
    except (json.JSONDecodeError, TypeError):
        return text


def function_label(function):
    return "U_" + function.name if function.kind == "USER" else function.name


def dispatch(interpreter, endpoint, request):
    """Executa a funcao da rota com oRest = request (como o servico REST do AppServer)
    e devolve o nome exibido da funcao. A resposta fica em request."""
    previous = interpreter.globals.get("OREST")
    interpreter.globals["OREST"] = request
    interpreter.blind = True
    function = endpoint["funcao"]
    try:
        interpreter.call_function(function.name, [])
    finally:
        interpreter.globals["OREST"] = previous
    return function_label(function)


def run_api_case(interpreter, case):
    name = case["nome"]
    method = case["metodo"].upper()
    split = urlsplit(case["caminho"])
    query = dict(parse_qsl(split.query, keep_blank_values=True))
    query.update(_text_map(name, "query", case.get("query")))
    endpoints = rest_endpoints(_declared_functions(interpreter))
    endpoint, path_params = find_endpoint(endpoints, method, split.path)
    if endpoint is None:
        routes = ", ".join(f"{item['metodo']} {item['caminho']}" for item in endpoints)
        raise FixtureError(
            f"Cenario API '{name}': nenhuma rota atende {method} {split.path}. "
            f"Rotas no fonte: {routes or 'nenhuma (use @Get, @Post, @Put, @Patch ou @Delete)'}"
        )
    request = RestRequest(
        method, split.path, _text_map(name, "cabecalhos", case.get("cabecalhos")),
        query, path_params, _body_text(case.get("corpo")),
    )
    label = dispatch(interpreter, endpoint, request)
    print(f"[API] {name}: {method} {case['caminho']} -> {label}() -> HTTP {request.status}")
    for key, value in request.response_headers:
        print(f"  {key}: {value}")
    if request.response:
        print(_show_body(request.response))
    result = {
        "status": request.status,
        "corpo": request.response,
        "cabecalhos": [list(item) for item in request.response_headers],
        "rota": f"{endpoint['metodo']} {endpoint['caminho']}",
        "funcao": label,
    }
    expected = case.get("esperado", {})
    failures = []
    if "status" in expected and expected["status"] != request.status:
        failures.append(f"status: esperado {expected['status']}, obtido {request.status}")
    if "corpo" in expected:
        diff = _compare_body(expected["corpo"], request.response, "corpo")
        if diff:
            failures.append(diff)
    sent_headers = {key.lower(): value for key, value in request.response_headers}
    for key, value in (expected.get("cabecalhos") or {}).items():
        if sent_headers.get(key.lower()) != value:
            failures.append(
                f"cabecalho {key}: esperado {value!r}, obtido {sent_headers.get(key.lower())!r}"
            )
    if failures:
        raise FixtureError(f"Cenario API '{name}' falhou: " + "; ".join(failures))
    if expected:
        print(f"[API] {name}: ok")
    return result


def _declared_functions(interpreter):
    seen, functions = set(), []
    groups = [interpreter.functions.values()]
    groups.extend(bucket.values() for bucket in interpreter.static_functions.values())
    for group in groups:
        for function in group:
            if id(function) not in seen:
                seen.add(id(function))
                functions.append(function)
    return functions


# ---------- cliente FWRest ----------

class FWRestClient(NativeObject):
    def __init__(self, interpreter):
        super().__init__("FWREST")
        self.interpreter = interpreter
        self.host = ""
        self.path = ""
        self.post_params = ""
        self.get_params = ""
        self.check_status = True
        self.legacy_success = True
        self.result = None
        self.last_error = ""
        self.http_code = ""

    @staticmethod
    def _text(method, value, default=""):
        if value is None:
            return default
        if not isinstance(value, str):
            raise AdvPLRuntimeError(f"FWRest:{method} espera texto")
        return value

    def _url(self, get_params):
        url = self.host.rstrip("/") + ("/" + self.path.lstrip("/") if self.path else "")
        params = (get_params or self.get_params or "").lstrip("?")
        return url + ("?" + params if params else "")

    def _send(self, verb, headers, body, get_params):
        if headers is not None and not isinstance(headers, list):
            raise AdvPLRuntimeError(f"FWRest:{verb.title()} espera array de cabecalhos")
        header_lines = [str(item) for item in headers or []]
        url = self._url(get_params)
        response = self.interpreter.http_response(verb, url)
        self.interpreter.http_requests.append({
            "metodo": verb, "url": url, "cabecalhos": header_lines, "corpo": body,
        })
        _check_sent(response, verb, url, header_lines, body)
        if "erro" in response:
            self.result, self.http_code, self.last_error = None, "", response["erro"]
            print(f"[HTTP] {verb} {url} -> falha: {response['erro']}")
            return False
        status = response["status"]
        text = _body_text(response.get("corpo"))
        self.http_code = str(status)
        limit = 201 if self.legacy_success else 299
        success = 200 <= status <= limit
        print(f"[HTTP] {verb} {url} -> {status}")
        if success or not self.check_status:
            self.result, self.last_error = text, ""
            return True
        try:
            reason = HTTPStatus(status).phrase
        except ValueError:
            reason = "HTTP " + str(status)
        self.result, self.last_error = None, reason
        return False

    def native_call(self, interpreter, method_name, args):
        method = method_name.upper()
        values = [arg.get() if isinstance(arg, VariableReference) else arg for arg in args]
        first = values[0] if values else None
        second = values[1] if len(values) > 1 else None
        third = values[2] if len(values) > 2 else None
        if method == "NEW":
            self.host = self._text("New", first)
            return self
        if method == "SETPATH":
            self.path = self._text("SetPath", first)
            return None
        if method == "SETPOSTPARAMS":
            self.post_params = self._text("SetPostParams", first)
            return None
        if method == "SETGETPARAMS":
            self.get_params = self._text("SetGetParams", first)
            return None
        if method == "SETCHKSTATUS":
            self.check_status = bool(first) if first is not None else True
            return None
        if method == "GETCHKSTATUS":
            return self.check_status
        if method == "SETLEGACYSUCCESS":
            self.legacy_success = bool(first)
            return True
        if method == "SETTIMEOUT":
            return None
        if method == "GET":
            return self._send("GET", first, "", self._text("Get", second))
        if method == "POST":
            return self._send("POST", first, self.post_params, "")
        if method == "PUT":
            return self._send("PUT", first, self._text("Put", second), self._text("Put", third))
        if method == "DELETE":
            return self._send("DELETE", first, self._text("Delete", second),
                              self._text("Delete", third))
        if method == "GETRESULT":
            return self.result
        if method == "GETLASTERROR":
            return self.last_error
        if method == "GETHTTPCODE":
            return self.http_code
        raise AdvPLRuntimeError(f"FWRest:{method_name}() nao e simulado pelo AdvPLab")


def _check_sent(response, verb, url, headers, body):
    expected = response.get("requisicaoEsperada")
    if not expected:
        return
    label = f"respostasHttp {verb} {url}"
    if "corpo" in expected:
        diff = _compare_body(expected["corpo"], body, "requisicao.corpo")
        if diff:
            raise FixtureError(f"{label}: {diff}")
    sent = {}
    for line in headers:
        key, _, value = line.partition(":")
        sent[key.strip().lower()] = value.strip()
    for key, value in (expected.get("cabecalhos") or {}).items():
        if sent.get(key.lower()) != value:
            raise FixtureError(
                f"{label}: cabecalho {key} esperado {value!r}, enviado {sent.get(key.lower())!r}"
            )


def find_http_response(responses, verb, url):
    actual = urlsplit(url)
    for response in responses:
        if response["metodo"].upper() != verb:
            continue
        expected = urlsplit(response["url"])
        same_target = (
            expected.scheme.lower() == actual.scheme.lower()
            and expected.netloc.lower() == actual.netloc.lower()
            and expected.path.rstrip("/") == actual.path.rstrip("/")
        )
        if same_target and (not expected.query or expected.query == actual.query):
            return copy.deepcopy(response)
    raise FixtureError(
        f"FWRest: sem resposta simulada para {verb} {url}. "
        "Inclua-a em 'respostasHttp' do mock (metodo, url, status, corpo) "
        "ou use 'erro' para simular falha de conexao"
    )


__all__ = [
    "FWRestClient", "RestRequest", "RestUnavailable", "find_http_response",
    "from_plain", "rest_endpoints", "run_api_case", "validate_api_cases",
    "validate_http_responses",
]
