# sql_runtime.py
# SQL embutido (BeginSql ... EndSql) e consultas de texto (TCGenQry, MPSysOpenQuery)
# executados sobre as tabelas do mock, num SQLite em memoria montado a cada consulta
# com o estado atual das tabelas (inclusive gravacoes feitas na execucao).
#
# Semantica seguida:
#   - %table:SA1% vira a tabela SA1; RetSqlName("SA1") ja devolve "SA1";
#   - %xfilial:SA1% e %exp:expressao% viram parametros vinculados (avaliados no AdvPL);
#   - %notDel% vira D_E_L_E_T_ = ' '; cada tabela tem D_E_L_E_T_ e R_E_C_N_O_;
#   - campos texto comparam ignorando espacos a direita (como o SQL Server com
#     ANSI_PADDING), por isso valores gravados com PadR casam com literais curtos;
#   - datas vao para o banco como texto AAAAMMDD (DTOS), como no Protheus;
#   - "column X as Date|Numeric(t,d)|Logical" no BeginSql e TCSetField convertem o
#     resultado.
#
# Limites: dialeto do SQLite com adaptacoes de T-SQL (TOP n, ISNULL, LEN, WITH (NOLOCK));
# funcoes especificas de um banco que o SQLite nao tenha geram erro com a consulta.

import re
import sqlite3
from datetime import date

if __package__:
    from .interpreter import AdvPLRuntimeError
    from .advpl_date import AdvPLDate
else:
    from interpreter import AdvPLRuntimeError
    from advpl_date import AdvPLDate


class QueryRef:
    """Valor devolvido por TCGenQry: o texto da consulta, aberto depois por DbUseArea."""

    def __init__(self, sql):
        self.sql = sql


_BEGIN = re.compile(r"^(?P<indent>\s*)BeginSql\s+Alias\s+(?P<alias>.+?)\s*$", re.I)
_END = re.compile(r"^\s*EndSql\b", re.I)
_COLUMN = re.compile(
    r"^\s*column\s+(?P<name>\w+)\s+as\s+(?P<type>\w+)\s*(?:\(\s*(?P<size>\d+)\s*(?:,\s*(?P<dec>\d+)\s*)?\))?\s*$",
    re.I)
_TOKEN = re.compile(r"%(?P<name>\w+)(?::(?P<arg>[^%]*))?%")
_TYPES = {"DATE": "D", "NUMERIC": "N", "LOGICAL": "L", "CHAR": "C", "CHARACTER": "C"}


def _advpl_string(text):
    parts = text.split('"')
    return " + '\"' + ".join(f'"{part}"' for part in parts)


def adapt_begin_sql(lines, start):
    """Converte o bloco BeginSql que comeca em lines[start] numa chamada
    TestLabEmbeddedSql na primeira linha e linhas vazias no resto (os numeros de
    linha do fonte se mantem). Devolve (linhas geradas, indice depois do EndSql)."""
    header = _BEGIN.match(lines[start])
    end = next((i for i in range(start + 1, len(lines)) if _END.match(lines[i])), None)
    if end is None:
        raise AdvPLRuntimeError(f"BeginSql sem EndSql (linha {start + 1})")
    columns, body = [], []
    for line in lines[start + 1:end]:
        column = _COLUMN.match(line)
        if column:
            kind = _TYPES.get(column.group("type").upper())
            if kind is None:
                raise AdvPLRuntimeError(f"BeginSql: tipo de column nao suportado: {column.group('type')}")
            columns.append(f'{{"{column.group("name").upper()}", "{kind}", '
                           f'{int(column.group("size") or 0)}, {int(column.group("dec") or 0)}}}')
        elif line.strip().lower() != "%noparser%":
            body.append(line.strip())
    expressions = []

    def token(match):
        name, arg = match.group("name").upper(), (match.group("arg") or "").strip()
        if name == "TABLE":
            return arg.upper()
        if name == "XFILIAL":
            expressions.append(f'xFilial("{arg.upper()}")')
            return "?"
        if name == "NOTDEL":
            return "D_E_L_E_T_ = ' '"
        if name == "EXP":
            expressions.append(arg)
            return "?"
        raise AdvPLRuntimeError(f"BeginSql: %{match.group('name')}% nao suportado")

    sql = _TOKEN.sub(token, " ".join(part for part in body if part))
    call = (f"{header.group('indent')}TestLabEmbeddedSql({header.group('alias')}, {_advpl_string(sql)}, "
            f"{{{', '.join(expressions)}}}, {{{', '.join(columns)}}})")
    return [call] + [""] * (end - start), end + 1


def _to_db(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return "T" if value else "F"
    if isinstance(value, AdvPLDate):
        return value.value.strftime("%Y%m%d") if value.ordinal else ""
    if isinstance(value, (int, float, str)):
        return value
    return str(value)


def _from_db(value, kind):
    if kind == "N":
        if value in (None, ""):
            return 0
        number = float(value)
        return int(number) if number.is_integer() else number
    if kind == "D":
        text = str(value or "").strip()
        if not text:
            return AdvPLDate()
        try:
            return AdvPLDate.from_date(date(int(text[:4]), int(text[4:6]), int(text[6:8])))
        except ValueError:
            return AdvPLDate()
    if kind == "L":
        return str(value).strip().upper() in ("T", "1", ".T.")
    return "" if value is None else value


def convert_field(value, kind):
    return _from_db(_to_db(value), kind)


def _translate(sql):
    sql = re.sub(r"\bWITH\s*\(\s*NOLOCK\s*\)", "", sql, flags=re.I)
    top = re.match(r"^\s*SELECT\s+TOP\s+(\d+)\s+(.*)$", sql, re.I | re.S)
    if top:
        sql = f"SELECT {top.group(2)} LIMIT {top.group(1)}"
    return sql


def _register_functions(connection):
    connection.create_function("ISNULL", 2, lambda a, b: b if a is None else a)
    connection.create_function("LEN", 1, lambda a: None if a is None else len(str(a).rstrip()))
    connection.create_function("GETDATE", 0, lambda: date.today().strftime("%Y%m%d"))


def execute(sql, params, tables):
    """Executa a consulta. ``tables``: {alias: (campos, registros)}. Devolve a lista de
    registros (dict com os nomes das colunas em maiusculas)."""
    connection = sqlite3.connect(":memory:")
    try:
        _register_functions(connection)
        for alias, (fields, records) in tables.items():
            kinds = {f["nome"].upper(): str(f.get("tipo", "C")).upper()
                     for f in fields or [] if isinstance(f, dict) and "nome" in f}
            names = list(kinds)
            for record in records:
                for key, value in record.items():
                    if key not in names:
                        names.append(key)
                    if key not in kinds and isinstance(value, (int, float)) and not isinstance(value, bool):
                        kinds[key] = "N"
            names = [n for n in names if n not in ("D_E_L_E_T_", "R_E_C_N_O_")]
            columns = [f'"{n}" {"NUMERIC" if kinds.get(n) == "N" else "TEXT COLLATE RTRIM"}' for n in names]
            columns += ['"D_E_L_E_T_" TEXT COLLATE RTRIM', '"R_E_C_N_O_" INTEGER']
            connection.execute(f'CREATE TABLE "{alias}" ({", ".join(columns)})')
            rows = []
            for recno, record in enumerate(records, 1):
                row = []
                for name in names:
                    value = _to_db(record.get(name))
                    if value is None:
                        value = 0 if kinds.get(name) == "N" else ""
                    row.append(value)
                row += [str(record.get("D_E_L_E_T_") or " "), record.get("R_E_C_N_O_", recno)]
                rows.append(row)
            if rows:
                marks = ", ".join("?" * len(rows[0]))
                connection.executemany(f'INSERT INTO "{alias}" VALUES ({marks})', rows)
        try:
            cursor = connection.execute(_translate(sql), [_to_db(p) for p in params])
        except sqlite3.Error as error:
            message = str(error)
            table = re.match(r"no such table: (\w+)", message)
            column = re.match(r"no such column: ([\w.]+)", message)
            if table:
                detail = f"tabela {table.group(1).upper()} nao declarada em 'tabelas' do mock"
            elif column:
                detail = (f"campo {column.group(1).upper()} nao existe na tabela do mock; "
                          "declare-o em 'campos' ou nos registros")
            else:
                detail = message
            raise AdvPLRuntimeError(f"SQL: {detail}. Consulta: {' '.join(sql.split())}") from error
        names = [d[0].upper() for d in cursor.description or []]
        return [dict(zip(names, row)) for row in cursor.fetchall()]
    finally:
        connection.close()
