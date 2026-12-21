# mock_scan.py
# Le os fontes de uma pasta e monta um mock.jsonc ja preenchido com o que eles usam:
# parametros (GetMV/SuperGetMV/GetNewPar), tabelas e campos, funcoes externas, variaveis
# do ambiente, dialogos, MsgYesNo, rotas REST e chamadas FWRest.
#
# A leitura e textual (expressoes regulares sobre o fonte sem comentarios): funciona
# tambem em fontes que o AdvPLab ainda nao interpreta (BeginSql, MSExecAuto). Os valores
# sao modelos para o usuario ajustar; o arquivo diz isso nos comentarios.

import json
import re
from pathlib import Path

SOURCE_SUFFIXES = {".prw", ".prx", ".tlpp"}
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".agents", "build", "dist"}
MAX_SOURCES = 500

KEYWORDS = {
    "IF", "ELSEIF", "WHILE", "RETURN", "AND", "OR", "NOT", "FOR", "CASE", "FUNCTION",
    "DO", "WHEN", "LOCAL", "STATIC", "PRIVATE", "PUBLIC", "DEFAULT", "UNTIL", "IN",
    "METHOD", "CLASS", "DATA", "FROM", "TO", "STEP", "WSMETHOD", "WSDATA", "SELECT",
    "WHERE", "JOIN", "ON", "EXISTS", "BREAK", "USER", "MAIN", "SEQUENCE", "RECOVER",
}

# Funcoes que o AdvPLab simula quando chamadas dentro de ALIAS->(...).
ALIAS_METHODS = {"DELETED", "FIELDPOS", "FIELDGET", "DBSTRUCT", "GETAREA", "FWGETAREA", "INDEXKEY",
                 "MSUNLOCK", "EOF", "DBSKIP", "DBSEEK", "MSSEEK", "DBGOTOP", "DBGOTO", "DBGOBOTTOM",
                 "DBSETORDER", "RESTAREA", "FWRESTAREA", "DBCLOSEAREA", "DBDELETE", "DBCOMMIT"}

# Builtins do AdvPLab que precisam de uma resposta no mock: valor de exemplo.
CONFIGURED_BUILTINS = {"AVISO": ("Aviso", 1, "botao escolhido nas chamadas de Aviso() (1 = primeiro)")}

# Variaveis publicas do Protheus e valor de exemplo quando o fonte as le.
ENVIRONMENT_DEFAULTS = {
    "CEMPANT": "01", "CFILANT": "01", "CNUMEMP": "0101", "DDATABASE": "2026-01-01",
    "__CUSERID": "000000", "CUSERNAME": "Administrador", "NMODULO": 5,
    "INCLUI": False, "ALTERA": False, "AROTINA": [], "PARAMIXB": [],
    "LMSERROAUTO": False, "LMSHELPAUTO": True, "CCADASTRO": "",
    # Janela principal do SmartClient: sem interface, basta existir (parent de MSDialog).
    "OMAINWND": None,
}

_FUNCTION_DEF = re.compile(
    r"^[ \t]*(?:(?:User|Static|Main|Template|Project)[ \t]+)?Function[ \t]+(\w+)", re.I | re.M)
_CLASS_DEF = re.compile(r"^[ \t]*Class[ \t]+(\w+)", re.I | re.M)
_CALL = re.compile(r"(?<![\w.>:])([A-Za-z_]\w*)[ \t]*\(")
_PARAM = re.compile(
    r"\b(SuperGetMV|GetMV|GetNewPar|GetMVDef|FWGetMV)\s*\(\s*([\"'])(\w+)\2", re.I)
_ALIAS_FIELD = re.compile(r"\b([A-Za-z][A-Za-z0-9]{2})->\(?\s*([A-Za-z][A-Za-z0-9]{1,2}_\w+)")
_FIELDPOS = re.compile(
    r"\b([A-Za-z][A-Za-z0-9]{2})->\(\s*(?:FieldPos|FieldGet\s*\(\s*FieldPos)\s*\(\s*[\"']([A-Za-z][A-Za-z0-9]{1,2}_\w+)",
    re.I)
_FIELD_LITERAL = re.compile(
    r"\b(?:TamSX3|FWTamSX3|GetSX3Cache|FWX3Titulo|X3Titulo|FieldPos|GetSX3)\s*\(\s*[\"']([A-Za-z][A-Za-z0-9]{1,2})_(\w+)[\"']",
    re.I)
_SQL_FIELD = re.compile(r"\b([A-Z][A-Z0-9]{2})\.([A-Z][A-Z0-9]{1,2}_\w+)")
_ALIAS_LITERAL = re.compile(
    r"\b(?:xFilial|RetSqlName|DbSelectArea|Select|Posicione|ChkFile|FWxFilial|ExistCpo|"
    r"FWModeAccess|RetFullName)\s*\(\s*[\"']([A-Za-z][A-Za-z0-9]{2})[\"']", re.I)
_ALIAS_ARROW = re.compile(r"\b([A-Za-z][A-Za-z0-9]{2})->")
_SQL_TABLE = re.compile(r"%(?:table|xfilial):([A-Za-z][A-Za-z0-9]{2})%", re.I)
_ANNOTATION = re.compile(
    r"^[ \t]*@(Get|Post|Put|Patch|Delete)\s*\(\s*(?:endpoint\s*=\s*)?[\"']([^\"']+)[\"'][^\n]*\n"
    r"(?:[ \t]*(?://[^\n]*)?\n)*[ \t]*(?:User[ \t]+)?Function[ \t]+(\w+)", re.I | re.M)
_FWREST_NEW = re.compile(r"(\w+)\s*:=\s*FWRest\(\)\s*:\s*New\s*\(\s*([^)]*)\)", re.I)
_DIALOG = re.compile(r"DEFINE\s+MSDIALOG\s+\w+\s+TITLE\s+([\"'])(.*?)\1", re.I)
_MSGET = re.compile(r"^[ \t]*@[^\n]*?\bMSGET\s+(?:\w+\s+VAR\s+)?(\w+)", re.I | re.M)
_CHECKBOX = re.compile(r"^[ \t]*@[^\n]*?\bCHECKBOX\s+(?:\w+\s+VAR\s+)?(\w+)", re.I | re.M)
_COMBO = re.compile(r"^[ \t]*@[^\n]*?\bCOMBOBOX\s+(?:\w+\s+VAR\s+)?(\w+)", re.I | re.M)
_BUTTON_ACTION = re.compile(r"\bBUTTON\b[^\n]*?\bACTION\b([^\n]*)", re.I)
_BOOL_ASSIGN = re.compile(r"(\w+)\s*:=\s*\.T\.", re.I)
_MSGYESNO = re.compile(r"\bMsgYesNo\s*\(", re.I)
_BEGIN_SQL = re.compile(r"^[ \t]*BeginSql\b.*?^[ \t]*EndSql\b", re.I | re.M | re.S)
_NUMERIC_FIELD = re.compile(r"_(?:QTD\w*|QUANT\w*|VALOR|VLR\w*|PRC\w*|PRUNIT|TOTAL|PESO\w*|"
                            r"DESC\w*|ALIQ\w*|BASE\w*|PERC\w*|ITEMQTD|SALDO\w*)$", re.I)


def strip_comments(source):
    """Remove comentarios // /* */ && e linhas iniciadas por *, preservando strings
    e quebras de linha (os numeros de linha continuam os mesmos)."""
    out, i, n = [], 0, len(source)
    line_start = True
    while i < n:
        ch = source[i]
        if line_start and ch in " \t":
            out.append(ch); i += 1; continue
        if line_start and ch == "*":
            while i < n and source[i] != "\n":
                i += 1
            continue
        line_start = False
        if ch in "\"'":
            end = source.find(ch, i + 1)
            newline = source.find("\n", i + 1)
            if end == -1 or (newline != -1 and newline < end):
                out.append(ch); i += 1; continue
            out.append(source[i:end + 1]); i = end + 1; continue
        if source.startswith("//", i) or source.startswith("&&", i):
            while i < n and source[i] != "\n":
                i += 1
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            end = n if end == -1 else end + 2
            out.append("\n" * source.count("\n", i, end)); i = end
            if out[-1].endswith("\n"):
                line_start = True
            continue
        if ch == "\n":
            line_start = True
        out.append(ch); i += 1
    return "".join(out)


def blank_strings(code):
    return re.sub(r"\"[^\"\n]*\"|'[^'\n]*'", '""', code)


def join_continuations(code):
    return re.sub(r";[ \t]*\n", " ", code)


def _call_arguments(code, open_index):
    """Argumentos de topo da chamada cujo '(' esta em open_index."""
    depth, start, args, i = 0, open_index + 1, [], open_index
    while i < len(code):
        ch = code[i]
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
            if depth == 0:
                args.append(code[start:i].strip())
                return [a for a in args if a] if args != [""] else []
        elif ch == "," and depth == 1:
            args.append(code[start:i].strip()); start = i + 1
        elif ch in "\"'":
            end = code.find(ch, i + 1)
            i = end if end != -1 else i
        i += 1
    return args


def _text_expression(text):
    """Valor de "a" + CRLF + 'b' (literais de texto e CRLF somados), ou None."""
    parts, current, quote = [], "", None
    for char in text:
        if quote:
            current += char
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
            current += char
        elif char == "+":
            parts.append(current.strip())
            current = ""
        else:
            current += char
    if quote:
        return None
    parts.append(current.strip())
    values = []
    for part in parts:
        if part.upper() == "CRLF":
            values.append("\r\n")
        elif len(part) >= 2 and part[0] == part[-1] and part[0] in "\"'" and part[0] not in part[1:-1]:
            values.append(part[1:-1])
        else:
            return None
    return "".join(values)


def _literal(text):
    text = (text or "").strip()
    if not text:
        return None
    if text[0] in "\"'":
        return _text_expression(text)
    if text.upper() in (".T.", ".F."):
        return text.upper() == ".T."
    if re.fullmatch(r"-?\d+(\.\d+)?", text):
        return float(text) if "." in text else int(text)
    return None


def _string_vars(code):
    return {m.group(1).upper(): m.group(3)
            for m in re.finditer(r"\b(\w+)\s*:=\s*([\"'])([^\"'\n]*)\2", code)}


def _find_sources(root):
    found = []
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS or part.startswith(".") for part in path.relative_to(root).parts[:-1]):
            continue
        if path.is_file() and path.suffix.lower() in SOURCE_SUFFIXES:
            found.append(path)
            if len(found) >= MAX_SOURCES:
                break
    return found


def _read(path):
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


class Scan:
    def __init__(self):
        self.sources = []
        self.parameters = {}          # nome -> padrao
        self.tables = {}              # alias -> set(campos)
        self.defined = set()
        self.calls = {}               # NOME -> {"nome": original, "refs": set, "fontes": set}
        self.environment = set()
        self.dialogs = []
        self.yes_no = []
        self.routes = []
        self.http = []
        self.configured = set()
        self.defined_in = {}          # funcao -> arquivo da pasta que a define
        self.project_users = set()    # User Functions definidas em qualquer fonte da pasta


_USE_PRW = re.compile(r"(?im)^\s*//\s*usePrw\s*\(\s*(['\"])([^'\"]+)\1\s*\)\s*$")


def _reachable(path, links):
    """Fontes carregados com o fonte (ele e o grafo //usePrw), como no -run/-validate."""
    seen, pending = set(), [path]
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        pending.extend(links.get(current, ()))
    return seen


def scan_sources(paths, root, builtins=()):
    scan = Scan()
    builtins = {name.upper() for name in builtins}
    texts, definitions, links = [], {}, {}
    for path in paths:
        relative = path.relative_to(root).as_posix()
        raw = _read(path)
        code = join_continuations(strip_comments(raw))
        scan.sources.append(relative)
        texts.append((path, path.name, code))
        names = {m.group(1).upper() for m in _FUNCTION_DEF.finditer(code)}
        names.update(m.group(1).upper() for m in _CLASS_DEF.finditer(code))
        definitions[path] = names
        links[path] = [(path.parent / m.group(2)).resolve() for m in _USE_PRW.finditer(raw)]
        for name in names:
            scan.defined_in.setdefault(name, path.name)
        # User Functions da pasta: o advplab as carrega como o RPO (executor.resolve_project_units).
        scan.project_users.update(m.group(1).upper() for m in re.finditer(
            r"^[ \t]*User[ \t]+Function[ \t]+(\w+)", code, re.I | re.M))

    for path, name, code in texts:
        scan.defined = set().union(*(definitions.get(p, set()) for p in _reachable(path.resolve(), {
            k.resolve(): v for k, v in links.items()}) | {path})) | scan.project_users
        _scan_parameters(scan, code)
        _scan_tables(scan, code)
        no_sql = _BEGIN_SQL.sub(lambda m: "\n" * m.group(0).count("\n"), code)
        _scan_calls(scan, name, blank_strings(no_sql), builtins)
        _scan_environment(scan, blank_strings(no_sql))
        _scan_dialogs(scan, name, code)
        _scan_yes_no(scan, name, code)
        _scan_routes(scan, code)
        _scan_http(scan, code)
    return scan


def _scan_parameters(scan, code):
    for m in _PARAM.finditer(code):
        name = m.group(3).upper()
        args = _call_arguments(code, code.index("(", m.start()))
        function = m.group(1).upper()
        default = None
        if function == "SUPERGETMV" and len(args) >= 3:
            default = _literal(args[2])
        elif function in ("GETNEWPAR", "GETMVDEF", "FWGETMV") and len(args) >= 2:
            default = _literal(args[1])
        if scan.parameters.get(name) is None:
            scan.parameters[name] = default


def _scan_tables(scan, code):
    def add(alias, field=None):
        alias = alias.upper()
        if alias in ("THI", "SEL", "OBJ"):
            return
        fields = scan.tables.setdefault(alias, set())
        prefix = (alias[1:] if alias.startswith("S") else alias) + "_"
        if field and field.upper().startswith(prefix):
            fields.add(field.upper())

    for m in _ALIAS_LITERAL.finditer(code):
        add(m.group(1))
    for m in _SQL_TABLE.finditer(code):
        add(m.group(1))
    for m in _ALIAS_FIELD.finditer(code):
        add(m.group(1), m.group(2))
    for m in _FIELDPOS.finditer(code):
        add(m.group(1), m.group(2))
    for m in _FIELD_LITERAL.finditer(code):
        prefix = m.group(1).upper()
        add("S" + prefix if len(prefix) == 2 else prefix, f"{prefix}_{m.group(2).upper()}")
    for m in _ALIAS_ARROW.finditer(code):
        alias = m.group(1)
        if re.fullmatch(r"[A-Z][A-Z0-9]{2}", alias.upper()) and not alias[0].islower():
            add(alias)
    for m in re.finditer(r"GetSM0Data\s*\(", code, re.I):
        add("SM0", "M0_CODIGO")
        add("SM0", "M0_CODFIL")
        args = _call_arguments(code, code.index("(", m.start()))
        if len(args) >= 3:
            for field in re.findall(r"[\"'](M0_\w+)[\"']", args[2], re.I):
                add("SM0", field)
    for m in _SQL_FIELD.finditer(code):
        if m.group(1) in scan.tables or re.fullmatch(r"S[A-Z][A-Z0-9]|Z[A-Z0-9]{2}|[A-Z][0-9][A-Z0-9]", m.group(1)):
            add(m.group(1), m.group(2))


def _scan_calls(scan, source_name, code, builtins):
    for m in _CALL.finditer(code):
        original = m.group(1)
        key = original.upper()
        before = code[:m.start()].rstrip()
        if before.endswith(":") or before.endswith("@"):
            continue
        if key in ALIAS_METHODS and re.search(r"->\(\s*!?$", before):
            continue
        line_start = code.rfind("\n", 0, m.start()) + 1
        line = code[line_start:m.start()].strip().upper()
        if line.startswith("#") or re.search(r"\bFUNCTION$|\bMETHOD$|\bCLASS$", line):
            continue
        if key in KEYWORDS or key.startswith("TESTLAB"):
            continue
        base = key[2:] if key.startswith("U_") else key
        if (key in scan.defined and not key.startswith("U_")) or (key.startswith("U_") and base in scan.defined):
            continue
        if key in CONFIGURED_BUILTINS:
            scan.configured.add(key)
            continue
        if key in builtins:
            continue
        entry = scan.calls.setdefault(key, {"nome": original, "refs": set(), "fontes": set()})
        entry["fontes"].add(source_name)
        for index, arg in enumerate(_call_arguments(code, code.index("(", m.start())), 1):
            if arg.startswith("@"):
                entry["refs"].add(index)


def _scan_environment(scan, code):
    for name in ENVIRONMENT_DEFAULTS:
        if re.search(rf"(?<![\w:>]){re.escape(name)}\b", code, re.I):
            scan.environment.add(name)
    for m in re.finditer(r"\b(MV_PAR\d{2})\b", code, re.I):
        scan.environment.add(m.group(1).upper())


def _scan_dialogs(scan, source_name, code):
    for m in _DIALOG.finditer(code):
        end = re.search(r"ACTIVATE\s+MSDIALOG", code[m.end():], re.I)
        body = code[m.end(): m.end() + end.start()] if end else code[m.end():]
        variables = {}
        for get in _MSGET.finditer(body):
            variables.setdefault(get.group(1), "")
        for combo in _COMBO.finditer(body):
            variables.setdefault(combo.group(1), "")
        for check in _CHECKBOX.finditer(body):
            variables.setdefault(check.group(1), False)
        actions = _BUTTON_ACTION.findall(body)
        if actions:
            for assign in _BOOL_ASSIGN.finditer(actions[0]):
                variables.setdefault(assign.group(1), True)
            for ref in re.finditer(r"@\s*(l\w+)", actions[0]):
                variables.setdefault(ref.group(1), True)
        scan.dialogs.append({"fonte": source_name, "titulo": m.group(2),
                             "variaveis": [{k: v} for k, v in variables.items()]})


def _scan_yes_no(scan, source_name, code):
    for m in _MSGYESNO.finditer(code):
        args = _call_arguments(code, code.index("(", m.start()))
        if args and all(_literal(arg) is not None and isinstance(_literal(arg), str) for arg in args):
            # Mesmo formato da execucao (_format_advpl_arguments): aspas simples dobradas
            content = ", ".join("'" + _literal(arg).replace("'", "''") + "'" for arg in args)
            item = {"fonte": source_name, "nome": "MSGYESNO", "conteudo": content, "retorno": True}
            if item not in scan.yes_no:
                scan.yes_no.append(item)


def _scan_routes(scan, code):
    for m in _ANNOTATION.finditer(code):
        method, path, function = m.group(1).upper(), m.group(2), m.group(3)
        sample = re.sub(r":(\w+)|\{(\w+)\}", "1", path)
        scan.routes.append({"nome": function.lower(), "metodo": method, "caminho": sample})


def _scan_http(scan, code):
    variables = _string_vars(code)
    for m in _FWREST_NEW.finditer(code):
        var, arg = m.group(1), m.group(2).strip()
        base = _literal(arg) if _literal(arg) is not None else variables.get(arg.upper())
        if not isinstance(base, str):
            base = "https://servidor/rest"
        tail = code[m.end():]
        following = re.search(rf"(?<!\w){re.escape(var)}\s*:=\s*FWRest\(\)", tail, re.I)
        tail = tail[: following.start()] if following else tail
        paths = []
        for p in re.finditer(rf"\b{re.escape(var)}\s*:\s*SetPath\s*\(\s*([^)]*)\)", tail, re.I):
            value = _literal(p.group(1))
            if value is None:
                value = variables.get(p.group(1).strip().upper())
            paths.append(value if isinstance(value, str) else "/caminho")
        verbs = sorted({v.upper() for v in re.findall(
            rf"\b{re.escape(var)}\s*:\s*(Get|Post|Put|Delete|Patch)\s*\(", tail, re.I)})
        for path in paths or [""]:
            for verb in verbs:
                item = {"metodo": verb, "url": base.rstrip("/") + path, "status": 200, "corpo": {}}
                if item not in scan.http:
                    scan.http.append(item)


TABLES_COMMENT = ("Tabelas comuns com dados de exemplo e as tabelas usadas pelos fontes, "
                  "com registros simulados.")


def _sample_record(alias, fields):
    record = {}
    prefix = alias[1:] if alias.startswith("S") else alias
    extra = set() if alias == "SM0" else {f"{prefix}_FILIAL"}
    for field in sorted(set(fields) | extra):
        if field.endswith("_FILIAL") or field == "M0_CODFIL":
            record[field] = ENVIRONMENT_DEFAULTS["CFILANT"]
        elif field == "M0_CODIGO":
            record[field] = ENVIRONMENT_DEFAULTS["CEMPANT"]
        elif _NUMERIC_FIELD.search(field):
            record[field] = 0
        else:
            record[field] = ""
    return record


def _dump(value):
    return json.dumps(value, ensure_ascii=False)


def _table(alias, fields, records, sharing=None):
    """Uma tabela com um campo por linha e um registro por linha."""
    inner = ",\n".join(f"        {_dump(field)}" for field in fields)
    rows = ",\n".join(f"        {_dump(record)}" for record in records)
    head = f'      "compartilhamento": {_dump(sharing)},\n' if sharing else ""
    return (f'{{"{alias}": {{\n{head}      "campos": [\n{inner}\n      ],\n'
            f'      "registros": [\n{rows}\n      ]\n    }}}}')


def table_items(tables, skip=()):
    """Itens da secao "tabelas": as tabelas comuns (common_tables) sempre, com registros de
    exemplo e os campos extras lidos nos fontes; depois as demais tabelas dos fontes.
    skip: aliases que o chamador declara por conta propria (a tabela de --mvc1/--api)."""
    from common_tables import COMMON_TABLES

    items = []
    for alias, spec in COMMON_TABLES.items():
        if alias in skip:
            continue
        fields = [dict(field) for field in spec["campos"]]
        known = {field["nome"] for field in fields}
        extras = sorted(set(tables.get(alias, ())) - known)
        fields += [{"nome": name, "tipo": "N" if _NUMERIC_FIELD.search(name) else "C"} for name in extras]
        records = [dict(record, **{name: 0 if _NUMERIC_FIELD.search(name) else "" for name in extras})
                   for record in spec["registros"]]
        items.append((f"{alias}: tabela comum com dados de exemplo: {spec['descricao']}",
                      _table(alias, fields, records, spec.get("compartilhamento"))))
    for alias in sorted(tables):
        if alias in COMMON_TABLES:
            continue
        fields = tables[alias]
        if fields:
            record = _sample_record(alias, fields)
            fields_spec = [{"nome": name, "tipo": "N" if isinstance(value, int) else "C"}
                           for name, value in record.items()]
            items.append((f"{alias}: campos lidos nos fontes e um registro modelo",
                          _table(alias, fields_spec, [record])))
        else:
            items.append((f"{alias}: nenhum campo lido diretamente; inclua registros se precisar",
                          _dump({alias: {"registros": []}})))
    return items


def append_common_tables(fixture_text, own_table):
    """Acrescenta as tabelas comuns ao fim da secao "tabelas" de um mock gerado por
    json.dumps(indent=2) (--mvc1, --api), sem repetir a tabela do proprio projeto."""
    start = fixture_text.index('  "tabelas": [\n')
    end = fixture_text.index("\n  ],\n", start)
    extra = "".join(f",\n    // {comment}\n    {value}" for comment, value in table_items({}, skip={own_table}))
    return fixture_text[:end] + extra + fixture_text[end:]


def section_text(name, comment, items, last=False):
    lines = []
    _section(lines, name, comment, items, last)
    return "\n".join(lines)


def _section(lines, name, comment, items, last=False):
    lines.append(f"  // {comment}")
    if not items:
        lines.append(f'  "{name}": []' + ("" if last else ","))
        return
    lines.append(f'  "{name}": [')
    for index, (item_comment, value) in enumerate(items):
        if item_comment:
            lines.append(f"    // {item_comment}")
        lines.append("    " + value + ("," if index < len(items) - 1 else ""))
    lines.append("  ]" + ("" if last else ","))


def render_mock(scan):
    lines = ["{",
             f"  // Gerado por advplab --init a partir de {len(scan.sources)} fonte(s): "
             + ", ".join(scan.sources[:8]) + (" ..." if len(scan.sources) > 8 else ""),
             "  // Os valores sao modelos: ajuste-os ao caso que quer testar."]

    _section(lines, "parametros", "Valores consultados por GetMV(), SuperGetMV() e GetNewPar() nos fontes.",
             [(None if value is not None else "sem padrao no fonte: informe o valor",
               _dump({name: value if value is not None else ""}))
              for name, value in sorted(scan.parameters.items())])

    _section(lines, "tabelas", TABLES_COMMENT, table_items(scan.tables))

    function_items = [(None, _dump({"FwGetUserName": "Usuario Teste"}))]
    calls = {key: entry for key, entry in scan.calls.items() if key != "FWGETUSERNAME"}
    for key in sorted(scan.configured):
        name, value, note = CONFIGURED_BUILTINS[key]
        function_items.append((note, _dump({name: value})))
    for key in sorted(calls):
        entry = calls[key]
        where = ", ".join(sorted(entry["fontes"]))
        base = key[2:] if key.startswith("U_") else key
        origin = scan.defined_in.get(base) if key.startswith("U_") else scan.defined_in.get(key)
        if origin and origin.lower().endswith(".prw"):
            note = (f"chamada em {where}; definida em {origin}, que nao e carregado junto "
                    f"(simule o retorno aqui ou ligue com //usePrw('{origin}'))")
        elif origin:
            note = f"chamada em {where}; definida em {origin}, que nao e carregado junto: simule o retorno aqui"
        else:
            note = f"chamada em {where}; sem simulacao no AdvPLab"
        if entry["refs"]:
            value = {"retorno": None, "referencias": {str(i): None for i in sorted(entry["refs"])}}
            note += "; preenche os argumentos passados com @"
        else:
            value = None
        function_items.append((note, _dump({entry["nome"]: value})))
    _section(lines, "funcoes", "Retornos simulados de funcoes que nao estao nos fontes nem no AdvPLab.",
             function_items)

    environment = {"DDATABASE": "2026-01-01", "TIME": "12:00:00", "CUSERLOCAL": ".",
                   "CEMPANT": ENVIRONMENT_DEFAULTS["CEMPANT"], "CFILANT": ENVIRONMENT_DEFAULTS["CFILANT"]}
    for name in sorted(scan.environment):
        environment.setdefault(name, ENVIRONMENT_DEFAULTS.get(name, ""))
    env_items = []
    for name, value in environment.items():
        note = None
        if name == "PARAMIXB":
            note = "parametros recebidos pelo ponto de entrada (ajuste ao PE)"
        env_items.append((note, _dump({name: value})))
    _section(lines, "ambiente", "Variaveis do ambiente Protheus lidas pelos fontes.", env_items)

    _section(lines, "dialogos", "Estado final de cada dialogo (Activate MsDialog): campos e botao de confirmar.",
             [(None, _dump(item)) for item in scan.dialogs])
    _section(lines, "especificidadesPrw", "Respostas de MsgYesNo por fonte e texto da pergunta.",
             [(None, _dump({"fonte": fonte, "funcoes": [
                 {k: v for k, v in item.items() if k != "fonte"}
                 for item in scan.yes_no if item["fonte"] == fonte]}))
              for fonte in sorted({item["fonte"] for item in scan.yes_no})])
    _section(lines, "consultas", "Resultados simulados de consultas.", [])
    _section(lines, "cenariosMvc", 'Cenarios MVC. Operacoes suportadas no campo "operacao": "incluir".', [])

    route_items = []
    for route in scan.routes:
        item = {"nome": route["nome"], "metodo": route["metodo"], "caminho": route["caminho"],
                "cabecalhos": {}}
        if route["metodo"] in ("POST", "PUT", "PATCH"):
            item["corpo"] = {}
        route_items.append(('acrescente "esperado": {"status": 200, "corpo": {...}} para conferir a resposta',
                            _dump(item)))
    _section(lines, "cenariosApi",
             "Requisicoes para as rotas REST dos fontes: advplab -run X.tlpp --api-case NOME (ou --api-all).",
             route_items)
    _section(lines, "respostasHttp", "Respostas simuladas para as chamadas FWRest dos fontes.",
             [(None, _dump(item)) for item in scan.http])
    _section(lines, "arquivos", "Arquivos e pastas do servidor para Directory, MemoRead, FRename...: "
             '{"caminho": "\\\\pasta\\\\a.xml", "arquivo": "dados/a.xml"} (ou "conteudo"), {"pasta": "\\\\saida\\\\"}.',
             [], last=True)
    lines.append("}")
    return "\n".join(lines) + "\n"


def build_mock(root, builtins=()):
    """Texto do mock.jsonc para a pasta, ou None quando nao ha fontes nela."""
    root = Path(root)
    sources = _find_sources(root)
    if not sources:
        return None, None
    scan = scan_sources(sources, root, builtins)
    return render_mock(scan), scan
