# rest_server.py
# advplab --serve: publica as rotas REST TLPP (@Get, @Post...) dos fontes numa porta HTTP
# local, como o servico REST do AppServer, para testar com curl, Postman ou um front-end.
#
# - Um unico interpretador fica vivo: as tabelas do mock ficam em memoria entre as
#   requisicoes (um POST que grava e visto pelo GET seguinte); reiniciar volta ao mock.
#   Com --persist, o estado tambem vai para state.json depois de cada requisicao.
# - As requisicoes sao atendidas uma por vez (o interpretador nao e paralelo).
# - Depois de cada requisicao: pilha de chamadas, transacoes abertas, travas de registro e
#   travas por nome criadas nela sao desfeitas, para um erro nao contaminar a seguinte
#   (no AppServer elas acabam com a thread).
# - Erro AdvPL na rota: HTTP 500 com a mensagem em JSON e o erro no terminal.
# - Escuta em 127.0.0.1 por padrao; sem autenticacao nem TLS.

import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from fixture_runtime import FixtureError, build_interpreter_sources, _save_state
from interpreter import AdvPLRuntimeError
from rest_runtime import (
    HTTP_METHODS, RestRequest, _declared_functions, dispatch, find_endpoint,
    function_label, match_path, rest_endpoints,
)


def _normalize_prefix(prefix):
    prefix = (prefix or "").strip()
    if not prefix or prefix == "/":
        return ""
    return "/" + prefix.strip("/")


def load_server_units(target, fixture, root):
    """Fontes publicados: o arquivo informado (com usePrw e as U_ da pasta) ou, para uma
    pasta, todos os fontes dela que tenham rotas REST."""
    from executor import discover_source_units, resolve_project_units
    from mock_scan import _ANNOTATION, _find_sources, _read, strip_comments

    target = Path(target).resolve()
    if target.is_file():
        units = discover_source_units(target)
    elif target.is_dir():
        roots = [path for path in _find_sources(target)
                 if _ANNOTATION.search(strip_comments(_read(path)))]
        if not roots:
            raise FixtureError(f"Nenhuma rota REST (@Get, @Post...) nos fontes de '{target}'")
        units, seen = [], set()
        for path in roots:
            for unit_path, source in discover_source_units(path):
                if Path(unit_path).resolve() not in seen:
                    seen.add(Path(unit_path).resolve())
                    units.append((unit_path, source))
    else:
        raise FixtureError(f"Fonte ou pasta nao encontrado: '{target}'")
    return resolve_project_units(units, root, fixture.funcoes)


class RestServer:
    def __init__(self, units, fixture, prefix="/rest", state_path=None, name_profile="modern",
                 source_name="<serve>"):
        self.prefix = _normalize_prefix(prefix)
        self.interpreter = build_interpreter_sources(
            units, fixture=fixture, entry="MAIN", source_name=source_name, name_profile=name_profile)
        self.endpoints = rest_endpoints(_declared_functions(self.interpreter))
        if not self.endpoints:
            raise FixtureError("Os fontes carregados nao tem rotas REST (@Get, @Post, @Put, @Patch, @Delete)")
        self.state_path = state_path
        self.initial_records = None
        if state_path is not None:
            from state_store import load_state
            import copy
            for alias, records in load_state(state_path, fixture.tabelas).items():
                runtime = self.interpreter._aliases[alias]
                runtime.records = [runtime.hydrate_record(record) for record in records]
                runtime.position = 0
            self.initial_records = {alias: copy.deepcopy(self.interpreter._aliases[alias].records)
                                    for alias in fixture.tabelas}

    def routes(self):
        return [(e["metodo"], self.prefix + e["caminho"], function_label(e["funcao"])) for e in self.endpoints]

    def handle(self, method, raw_path, headers, body):
        """Atende uma requisicao. Devolve (status, [(cabecalho, valor)], corpo texto, rota)."""
        split = urlsplit(raw_path)
        path = split.path
        if self.prefix:
            if path != self.prefix and not path.startswith(self.prefix + "/"):
                return self._error(404, f"Caminho fora do prefixo {self.prefix}"), None
            path = path[len(self.prefix):] or "/"
        endpoint, path_params = find_endpoint(self.endpoints, method, path)
        if endpoint is None:
            allowed = sorted({e["metodo"] for e in self.endpoints if match_path(e["caminho"], path) is not None})
            if allowed:
                status, response_headers, text = self._error(405, f"Metodo {method} nao atendido em {path}")
                return (status, response_headers + [("Allow", ", ".join(allowed))], text), None
            return self._error(404, f"Nenhuma rota atende {method} {path}"), None
        request = RestRequest(method, path, headers, dict(parse_qsl(split.query, keep_blank_values=True)),
                              path_params, body)
        interpreter = self.interpreter
        depth = len(interpreter.call_stack)
        named_locks = set(interpreter._named_locks)
        label = function_label(endpoint["funcao"])
        try:
            dispatch(interpreter, endpoint, request)
        except (AdvPLRuntimeError, FixtureError, RecursionError, ZeroDivisionError,
                TypeError, ValueError, IndexError, KeyError) as error:
            print(f"[SERVE] erro em {label}(): {error}")
            return self._error(500, f"{label}: {error}"), label
        finally:
            del interpreter.call_stack[depth:]
            while interpreter._transaction_depth > 0:
                interpreter.abort_transaction()
            interpreter._record_locks.clear()
            interpreter._locked_alias = None
            # LockByName criado na requisicao acaba com ela (no AppServer, com a thread).
            interpreter._named_locks = {n for n in interpreter._named_locks if n in named_locks}
            if self.state_path is not None:
                _save_state(interpreter, self.state_path, self.initial_records)
        response_headers = list(request.response_headers)
        if not any(key.lower() == "content-type" for key, _ in response_headers):
            response_headers.append(("Content-Type", _content_type(request.response)))
        return (request.status, response_headers, request.response), label

    @staticmethod
    def _error(status, message):
        body = json.dumps({"code": status, "message": message}, ensure_ascii=False)
        return status, [("Content-Type", "application/json; charset=utf-8")], body


def _content_type(text):
    try:
        json.loads(text)
        return "application/json; charset=utf-8"
    except (json.JSONDecodeError, TypeError):
        return "text/plain; charset=utf-8"


def make_handler(server):
    class Handler(BaseHTTPRequestHandler):
        server_version = "advplab"
        sys_version = ""

        def _serve(self):
            started = time.monotonic()
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                body = raw.decode("utf-8")
            except UnicodeDecodeError:
                body = raw.decode("cp1252", errors="replace")
            headers = {key: value for key, value in self.headers.items()}
            (status, response_headers, text), label = server.handle(self.command, self.path, headers, body)
            payload = text.encode("utf-8")
            self.send_response(status)
            for key, value in response_headers:
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)
            elapsed = int((time.monotonic() - started) * 1000)
            target = f" -> {label}()" if label else ""
            print(f"[SERVE] {self.command} {self.path}{target} -> {status} ({elapsed} ms)", flush=True)

        def log_message(self, format, *args):
            pass

    for method in HTTP_METHODS:
        setattr(Handler, f"do_{method}", Handler._serve)
    return Handler


def serve(server, host="127.0.0.1", port=8080):
    import signal
    import threading

    def stop(signum, frame):
        raise KeyboardInterrupt

    if threading.current_thread() is threading.main_thread():
        # SIGTERM (kill, gerenciadores de processo) encerra como o Ctrl+C.
        signal.signal(signal.SIGTERM, stop)
    httpd = HTTPServer((host, port), make_handler(server))
    actual_port = httpd.server_address[1]
    print(f"[SERVE] http://{host}:{actual_port}{server.prefix} (Ctrl+C encerra)", flush=True)
    for method, path, label in server.routes():
        print(f"  {method:6} {path} -> {label}()", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[SERVE] encerrado", flush=True)
    finally:
        httpd.server_close()
