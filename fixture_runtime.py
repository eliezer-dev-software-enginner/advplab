import copy
import uuid
import json
import re
import sys
from pathlib import Path

from browse_preview import PreviewComplete, format_cell, render_browse


_MISSING = object()


class FixtureError(ValueError):
    pass


def _jsonc_to_json(source):
    """Remove comentarios e virgulas finais sem alterar as posicoes de linha."""
    chars = list(source)
    index = 0
    in_string = False
    escaped = False

    while index < len(chars):
        char = chars[index]
        next_char = chars[index + 1] if index + 1 < len(chars) else ""
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            index += 1
            continue
        if char == "/" and next_char == "/":
            while index < len(chars) and chars[index] not in "\r\n":
                chars[index] = " "
                index += 1
            continue
        if char == "/" and next_char == "*":
            start = index
            chars[index] = chars[index + 1] = " "
            index += 2
            while index + 1 < len(chars) and chars[index:index + 2] != ["*", "/"]:
                if chars[index] not in "\r\n":
                    chars[index] = " "
                index += 1
            if index + 1 >= len(chars):
                line = source.count("\n", 0, start) + 1
                raise FixtureError(f"Comentario de bloco nao terminado na linha {line}")
            chars[index] = chars[index + 1] = " "
            index += 2
            continue
        index += 1

    in_string = False
    escaped = False
    for index, char in enumerate(chars):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
            continue
        if char != ",":
            continue
        next_index = index + 1
        while next_index < len(chars) and chars[next_index].isspace():
            next_index += 1
        if next_index < len(chars) and chars[next_index] in "]}":
            chars[index] = " "
    return "".join(chars)


class SourceUnitError(Exception):
    def __init__(self, source_name, source, original):
        self.source_name = source_name
        self.source = source
        self.original = original
        super().__init__(str(original))


def _load_livrepl():
    default_path = Path(__file__).resolve().parent.parent / "livrePL"
    source_path = default_path.resolve()
    if not source_path.is_dir():
        raise FixtureError(
            f"LivrePL nao encontrado em '{source_path}'. "
            "Mantenha livrePL e advpl-testlab como diretorios irmaos."
        )
    source_text = str(source_path)
    if source_text not in sys.path:
        # Preserve os modulos do AdvPLab quando LivrePL tiver nomes iguais, como diagnostics.py.
        sys.path.append(source_text)


_load_livrepl()

from interpreter import (
    AdvPLBlock, AdvPLObject, AdvPLRuntimeError, Interpreter, NativeObject, VariableReference,
)
from advpl_date import AdvPLDate
from lexer import LexError
from naming import NameCollisionError
from parser import Call, ParseError, Program, parse_source
from preprocessor import preprocess
from semantic import (
    SemanticError, mvc_field_names, private_names, validate_mvc_metadata,
    validate_program,
)
from state_store import load_state, save_state


class Fixture:
    def __init__(
        self,
        parametros=None,
        tabelas=None,
        funcoes=None,
        consultas=None,
        especificidades_prw=None,
        ambiente=None,
        dialogos=None,
        cenarios_mvc=None,
        cenarios_api=None,
        respostas_http=None,
        arquivos=None,
        base_dir=None,
    ):
        self.parametros = self._normalize_parameters(
            [] if parametros is None else parametros
        )
        self.tabelas = self._validate_tables([] if tabelas is None else tabelas)
        self.funcoes = self._normalize_named_values(
            "funcoes", [] if funcoes is None else funcoes
        )
        self.consultas = self._normalize_named_values(
            "consultas", [] if consultas is None else consultas
        )
        self.especificidades_prw = self._validate_prw_specificities(
            [] if especificidades_prw is None else especificidades_prw
        )
        self.ambiente = self._normalize_parameters(
            [] if ambiente is None else ambiente
        )
        self.dialogos, self.dialog_actions = self._validate_dialogs(
            [] if dialogos is None else dialogos
        )
        self.cenarios_mvc = self._validate_mvc_cases(
            [] if cenarios_mvc is None else cenarios_mvc
        )
        from rest_runtime import validate_api_cases, validate_http_responses
        self.cenarios_api = validate_api_cases(
            [] if cenarios_api is None else cenarios_api
        )
        self.respostas_http = validate_http_responses(
            [] if respostas_http is None else respostas_http
        )
        from virtual_files import VirtualFileError, load_entries
        try:
            self.arquivos, self.pastas = load_entries(
                [] if arquivos is None else arquivos, base_dir
            )
        except VirtualFileError as exc:
            raise FixtureError(str(exc)) from exc

    @classmethod
    def from_dict(cls, data, base_dir=None):
        if not isinstance(data, dict):
            raise FixtureError("A raiz do fixture deve ser um objeto JSON")
        if "especificidadesPrw" in data and "especificicidadesPrw" in data:
            raise FixtureError(
                "Use apenas 'especificidadesPrw'; a grafia alternativa nao pode coexistir"
            )
        especificidades = data.get(
            "especificidadesPrw", data.get("especificicidadesPrw", [])
        )
        return cls(
            parametros=data.get("parametros", []),
            tabelas=data.get("tabelas", []),
            funcoes=data.get("funcoes", []),
            consultas=data.get("consultas", []),
            especificidades_prw=especificidades,
            ambiente=data.get("ambiente", []),
            dialogos=data.get("dialogos", []),
            cenarios_mvc=data.get("cenariosMvc", []),
            cenarios_api=data.get("cenariosApi", []),
            respostas_http=data.get("respostasHttp", []),
            arquivos=data.get("arquivos", []),
            base_dir=base_dir,
        )

    @staticmethod
    def _validate_mvc_cases(cases):
        if not isinstance(cases, list):
            raise FixtureError("'cenariosMvc' deve ser uma lista JSON")
        normalized = {}
        for case in cases:
            if not isinstance(case, dict):
                raise FixtureError("Cada cenario MVC deve ser um objeto")
            name = case.get("nome")
            if not isinstance(name, str) or not name.strip():
                raise FixtureError("Cenario MVC deve ter 'nome' nao vazio")
            if name in normalized:
                raise FixtureError(f"Cenario MVC duplicado: '{name}'")
            if str(case.get("operacao", "")).lower() != "incluir":
                raise FixtureError(f"Cenario MVC '{name}': operacao deve ser 'incluir'")
            data = case.get("dados")
            if not isinstance(data, dict) or not data or not all(
                isinstance(key, str) and isinstance(value, dict)
                for key, value in data.items()
            ):
                raise FixtureError(f"Cenario MVC '{name}': 'dados' deve mapear modelos para campos")
            expected = case.get("esperado")
            if not isinstance(expected, dict) or type(expected.get("salvou")) is not bool:
                raise FixtureError(f"Cenario MVC '{name}': 'esperado.salvou' deve ser booleano")
            if "totalRegistros" in expected and (
                type(expected["totalRegistros"]) is not int
                or expected["totalRegistros"] < 0
            ):
                raise FixtureError(
                    f"Cenario MVC '{name}': 'esperado.totalRegistros' deve ser inteiro nao negativo"
                )
            if "registro" in expected and not isinstance(expected["registro"], dict):
                raise FixtureError(f"Cenario MVC '{name}': 'esperado.registro' deve ser objeto")
            normalized[name] = case
        return normalized

    @classmethod
    def read_data(cls, path):
        fixture_path = Path(path)
        try:
            with fixture_path.open(encoding="utf-8") as fixture_file:
                source = fixture_file.read()
            if (fixture_path.suffix.lower() == ".jsonc" or
                    fixture_path.name.lower() == "mock.json"):
                source = _jsonc_to_json(source)
            return json.loads(source)
        except FileNotFoundError as exc:
            raise FixtureError(f"Fixture nao encontrado: '{fixture_path}'") from exc
        except json.JSONDecodeError as exc:
            raise FixtureError(
                f"JSON invalido em '{fixture_path}', linha {exc.lineno}: {exc.msg}"
            ) from exc

    @classmethod
    def from_file(cls, path):
        # base_dir: "arquivo" da secao "arquivos" e relativo a pasta do mock
        return cls.from_dict(cls.read_data(path), base_dir=Path(path).resolve().parent)

    @staticmethod
    def _normalize_parameters(parameters):
        if isinstance(parameters, dict):
            entries = parameters.items()
        elif isinstance(parameters, list):
            entries = []
            for item in parameters:
                if not isinstance(item, dict) or len(item) != 1:
                    raise FixtureError(
                        "Cada item de 'parametros' deve conter exatamente um parametro"
                    )
                entries.extend(item.items())
        else:
            raise FixtureError("'parametros' deve ser uma lista JSON")

        normalized = {}
        for name, value in entries:
            key = str(name).upper()
            if key in normalized:
                raise FixtureError(f"Parametro duplicado: '{key}'")
            normalized[key] = value
        return normalized

    @staticmethod
    def _validate_tables(tables):
        canonical = isinstance(tables, list)
        if isinstance(tables, dict):
            entries = tables.items()
        elif canonical:
            entries = []
            for item in tables:
                if not isinstance(item, dict) or len(item) != 1:
                    raise FixtureError(
                        "Cada item de 'tabelas' deve conter exatamente um alias"
                    )
                entries.extend(item.items())
        else:
            raise FixtureError("'tabelas' deve ser uma lista JSON")

        normalized = {}
        for alias, table in entries:
            key = str(alias).upper()
            if key in normalized:
                raise FixtureError(f"Tabela duplicada: '{key}'")
            if canonical:
                if not isinstance(table, dict) or not isinstance(
                    table.get("registros"), list
                ):
                    raise FixtureError(
                        f"Tabela '{alias}' deve possuir 'registros' como lista"
                    )
            elif not isinstance(table, (list, dict)):
                raise FixtureError(
                    f"Tabela '{alias}' deve ser uma lista ou um objeto com metadados"
                )
            if isinstance(table, dict) and "indices" in table:
                indices = table["indices"]
                if not isinstance(indices, dict):
                    raise FixtureError(f"Indices de '{alias}' devem ser um objeto")
                fields = {
                    str(field.get("nome", "")).upper()
                    for field in table.get("campos", [])
                    if isinstance(field, dict)
                }
                for order, names in indices.items():
                    if not str(order).isdigit() or int(order) < 1:
                        raise FixtureError(f"Ordem de indice invalida em '{alias}': {order}")
                    if not isinstance(names, list) or not names or not all(
                        isinstance(name, str) and name.upper() in fields
                        for name in names
                    ):
                        raise FixtureError(
                            f"Indice {order} de '{alias}' deve listar campos declarados"
                        )
            if isinstance(table, dict) and "apelidosIndices" in table:
                nicknames = table["apelidosIndices"]
                indices = table.get("indices", {})
                if not isinstance(nicknames, dict) or any(
                    not isinstance(nickname, str) or not nickname
                    or str(order) not in indices
                    for nickname, order in nicknames.items()
                ):
                    raise FixtureError(
                        f"Apelidos de indices de '{alias}' devem apontar para ordens declaradas"
                    )
            if isinstance(table, dict) and "numeracao" in table:
                numbering = table["numeracao"]
                fields = {
                    str(field.get("nome", "")).upper()
                    for field in table.get("campos", []) if isinstance(field, dict)
                }
                if not isinstance(numbering, dict):
                    raise FixtureError(f"Numeracao de '{alias}' deve ser um objeto")
                for field, config in numbering.items():
                    if str(field).upper() not in fields or not isinstance(config, dict):
                        raise FixtureError(
                            f"Numeracao de '{alias}.{field}' exige campo declarado e configuracao"
                        )
                    if (type(config.get("digitos")) is not int
                            or config["digitos"] < 1
                            or type(config.get("inicio", 1)) is not int
                            or config.get("inicio", 1) < 0):
                        raise FixtureError(
                            f"Numeracao de '{alias}.{field}' exige digitos positivos e inicio valido"
                        )
            normalized[key] = table
        return normalized

    @staticmethod
    def _normalize_named_values(section, values):
        if isinstance(values, dict):
            entries = values.items()
        elif isinstance(values, list):
            entries = []
            for item in values:
                if not isinstance(item, dict) or len(item) != 1:
                    raise FixtureError(
                        f"Cada item de '{section}' deve conter exatamente um nome"
                    )
                entries.extend(item.items())
        else:
            raise FixtureError(f"'{section}' deve ser uma lista JSON")

        normalized = {}
        for name, value in entries:
            key = str(name).upper()
            if key in normalized:
                raise FixtureError(f"Nome duplicado em '{section}': '{key}'")
            normalized[key] = value
        return normalized

    @staticmethod
    def _validate_prw_specificities(specificities):
        if not isinstance(specificities, list):
            raise FixtureError("'especificidadesPrw' deve ser uma lista JSON")

        normalized = {}
        seen = set()
        for specificity in specificities:
            if not isinstance(specificity, dict):
                raise FixtureError(
                    "Cada item de 'especificidadesPrw' deve ser um objeto"
                )
            source = specificity.get("fonte")
            functions = specificity.get("funcoes")
            if not isinstance(source, str) or not source.strip():
                raise FixtureError(
                    "Cada especificidade PRW deve possuir 'fonte' como texto"
                )
            if not isinstance(functions, list):
                raise FixtureError(
                    f"Especificidade de '{source}' deve possuir 'funcoes' como lista"
                )

            source_key = Path(source.replace("\\", "/")).name.upper()
            target = normalized.setdefault(source_key, [])
            for function in functions:
                if not isinstance(function, dict):
                    raise FixtureError(
                        f"Cada funcao especifica de '{source}' deve ser um objeto"
                    )
                name = function.get("nome")
                content = function.get("conteudo")
                if not isinstance(name, str) or not name.strip():
                    raise FixtureError(
                        f"Funcao especifica de '{source}' deve possuir 'nome'"
                    )
                if not isinstance(content, str):
                    raise FixtureError(
                        f"Funcao '{name}' de '{source}' deve possuir 'conteudo' como texto"
                    )
                name_key = name.upper()
                result = function.get("retorno", _MISSING)
                occurrence = function.get("ocorrencia")
                if result is _MISSING:
                    raise FixtureError(
                        f"Funcao '{name}' de '{source}' deve possuir 'retorno'"
                    )
                if name_key == "MSGYESNO" and not isinstance(result, bool):
                    raise FixtureError(
                        f"MSGYESNO de '{source}' deve possuir retorno logico true ou false"
                    )
                if occurrence is not None and (
                    isinstance(occurrence, bool)
                    or not isinstance(occurrence, int)
                    or occurrence < 1
                ):
                    raise FixtureError(
                        f"Funcao '{name}' de '{source}' deve possuir 'ocorrencia' "
                        "como inteiro positivo"
                    )
                rule_key = (source_key, name_key, content.strip(), occurrence)
                if rule_key in seen:
                    raise FixtureError(
                        f"Regra duplicada para {name_key} em '{source}': {content}"
                    )
                seen.add(rule_key)
                target.append(
                    {
                        "nome": name_key,
                        "conteudo": content.strip(),
                        "retorno": result,
                        "ocorrencia": occurrence,
                    }
                )
        return normalized

    @staticmethod
    def _validate_dialogs(dialogs):
        """Devolve (variaveis, acoes) por (fonte, titulo)."""
        if not isinstance(dialogs, list):
            raise FixtureError("'dialogos' deve ser uma lista JSON")
        normalized, actions = {}, {}
        for dialog in dialogs:
            if not isinstance(dialog, dict):
                raise FixtureError("Cada item de 'dialogos' deve ser um objeto")
            source = dialog.get("fonte")
            title = dialog.get("titulo")
            variables = dialog.get("variaveis", [])
            if not isinstance(source, str) or not source.strip():
                raise FixtureError("Dialogo deve possuir 'fonte' como texto")
            if not isinstance(title, str) or not title:
                raise FixtureError("Dialogo deve possuir 'titulo' como texto")
            values = Fixture._normalize_parameters(variables)
            from ui_runtime import validate_actions
            problem = validate_actions(title, dialog.get("acoes", []))
            if problem:
                raise FixtureError(problem)
            key = (Path(source.replace("\\", "/")).name.upper(), title)
            if key in normalized:
                raise FixtureError(
                    f"Dialogo duplicado para '{source}' com titulo '{title}'"
                )
            normalized[key] = values
            actions[key] = dialog.get("acoes", [])
        return normalized, actions

    def get_parameter(self, name, default=_MISSING, function="GetMV"):
        key = str(name).upper()
        if key not in self.parametros:
            if default is not _MISSING:
                return default
            raise AdvPLRuntimeError(
                f"{function}: parametro '{name}' nao encontrado no fixture"
            )
        return self.parametros[key]

    def get_environment(self, name, default=_MISSING):
        key = str(name).upper()
        if key in self.ambiente:
            return self.ambiente[key]
        if default is not _MISSING:
            return default
        raise AdvPLRuntimeError(
            f"Ambiente: valor '{name}' nao encontrado no fixture"
        )

    def get_dialog_actions(self, source_name, title):
        source_key = Path(str(source_name).replace("\\", "/")).name.upper()
        return self.dialog_actions.get((source_key, title), [])

    def get_dialog_variables(self, source_name, title):
        source_key = Path(str(source_name).replace("\\", "/")).name.upper()
        return self.dialogos.get((source_key, title), {})

    def get_function_result(self, name, default=_MISSING):
        key = str(name).upper()
        if key in self.funcoes:
            return self.funcoes[key]
        if default is not _MISSING:
            return default
        raise FixtureError(f"Funcao '{name}' nao configurada no fixture")

    def get_prw_function_result(self, source_name, name, args, occurrence=None):
        source_key = Path(str(source_name).replace("\\", "/")).name.upper()
        name_key = str(name).upper()
        content = _format_advpl_arguments(args)
        rules = self.especificidades_prw.get(source_key, [])
        for rule in rules:
            if (
                rule["nome"] == name_key
                and rule["conteudo"] == content
                and rule["ocorrencia"] == occurrence
            ):
                return rule["retorno"]
        for rule in rules:
            if (
                rule["nome"] == name_key
                and rule["conteudo"] == content
                and rule["ocorrencia"] is None
            ):
                return rule["retorno"]

        legacy = self.funcoes.get(name_key, _MISSING)
        if legacy is not _MISSING:
            if name_key == "MSGYESNO" and not isinstance(legacy, bool):
                raise AdvPLRuntimeError(
                    "MsgYesNo: retorno global em 'funcoes' deve ser logico"
                )
            return legacy

        raise AdvPLRuntimeError(
            f"{name}: retorno nao configurado para fonte '{source_key}' "
            f"e conteudo {content} na ocorrencia {occurrence or 1}"
        )

    def get_query_records(self, name):
        query = self.consultas.get(str(name).upper())
        if query is None:
            raise FixtureError(f"Consulta '{name}' nao configurada no fixture")
        if not isinstance(query, dict) or not isinstance(query.get("registros"), list):
            raise FixtureError(
                f"Consulta '{name}' deve possuir 'registros' como lista"
            )
        return query["registros"]


# Indice 1 das tabelas padrao do Protheus, usado quando o mock nao declara "indices".
STANDARD_INDEXES = {
    "SA1": {1: ["A1_FILIAL", "A1_COD", "A1_LOJA"]},
    "SA2": {1: ["A2_FILIAL", "A2_COD", "A2_LOJA"]},
    "SB1": {1: ["B1_FILIAL", "B1_COD"]},
    "SC5": {1: ["C5_FILIAL", "C5_NUM"]},
    "SC6": {1: ["C6_FILIAL", "C6_NUM", "C6_ITEM", "C6_PRODUTO"]},
    "SC9": {1: ["C9_FILIAL", "C9_PEDIDO", "C9_ITEM", "C9_SEQUEN", "C9_PRODUTO"]},
    "SE4": {1: ["E4_FILIAL", "E4_CODIGO"]},
    "SF4": {1: ["F4_FILIAL", "F4_CODIGO"]},
    "SF2": {1: ["F2_FILIAL", "F2_DOC", "F2_SERIE", "F2_CLIENTE", "F2_LOJA", "F2_FORMUL", "F2_TIPO"]},
    "SD2": {1: ["D2_FILIAL", "D2_COD", "D2_LOCAL", "D2_NUMSEQ"],
            3: ["D2_FILIAL", "D2_DOC", "D2_SERIE", "D2_CLIENTE", "D2_LOJA", "D2_COD", "D2_ITEM"]},
}


def _empty_value(field):
    kind = str(field.get("tipo", "C")).upper()
    if kind == "N":
        return 0
    if kind == "D":
        return AdvPLDate()
    if kind == "L":
        return False
    if kind == "M":
        return ""
    return " " * int(field.get("tamanho", 0) or 0)


class _SM0UtilRuntime(NativeObject):
    """FWSM0Util: dados das empresas/filiais lidos da tabela SM0 do mock."""

    def __init__(self, interpreter):
        super().__init__("FWSM0UTIL")
        self.interpreter = interpreter

    def native_call(self, interpreter, method_name, args):
        values = [arg.get() if isinstance(arg, VariableReference) else arg for arg in args]
        method = method_name.upper()
        if method == "NEW":
            return self
        if method == "GETSM0DATA":
            company, branch, fields = (values + [None, None, None])[:3]
            company = company if company is not None else interpreter.lookup("CEMPANT")
            branch = branch if branch is not None else interpreter.lookup("CFILANT")
            table = interpreter.fixture.tabelas.get("SM0")
            if table is None:
                raise AdvPLRuntimeError(
                    "FWSM0Util:GetSM0Data: declare a tabela SM0 no mock com M0_CODIGO, M0_CODFIL "
                    "e os campos consultados"
                )
            record = next((r for r in interpreter._aliases["SM0"].records
                           if str(r.get("M0_CODIGO", "")).strip() == str(company).strip()
                           and str(r.get("M0_CODFIL", "")).strip() == str(branch).strip()), None)
            if record is None:
                return []
            wanted = fields if isinstance(fields, list) else list(record)
            return [[str(name).upper(), record.get(str(name).upper())] for name in wanted]
        return super().native_call(interpreter, method_name, args)


class _AliasRuntime:
    def __init__(self, records, indices=None, nicknames=None, fields=None):
        self.declared = {
            str(field['nome']).upper(): field for field in (fields or [])
            if isinstance(field, dict) and 'nome' in field
        }
        self.date_fields = {
            field['nome'].upper() for field in (fields or [])
            if field.get('tipo', '').upper() == 'D'
        }
        self.records = [
            self.hydrate_record(record)
            for record in records
        ]
        # R_E_C_N_O_ fica fora do registro (coluna de controle do banco, nao dado de
        # negocio): id(registro) -> (registro, numero).
        self._recnos = {id(record): (record, number) for number, record in enumerate(self.records, 1)}
        self.filter_text = ""
        self.indices = {
            int(order): tuple(str(field).upper() for field in fields)
            for order, fields in (indices or {}).items()
        }
        self.nicknames = {
            str(nickname).upper(): int(order)
            for nickname, order in (nicknames or {}).items()
        }
        self.order = None
        self.position = 0
        self.closed = False
        self.filter_block = None

    def hydrate_record(self, record):
        result = {str(field).upper(): value for field, value in record.items()}
        for field in self.date_fields & result.keys():
            try:
                result[field] = AdvPLDate.from_iso(result[field])
            except (TypeError, ValueError) as exc:
                raise FixtureError(f"Campo data '{field}' exige AAAA-MM-DD ou vazio") from exc
        return result

    def index_key(self, record, fields):
        """Chave do indice como no banco: caractere completado ate o tamanho do campo,
        data AAAAMMDD e numero alinhado a direita no tamanho do campo."""
        parts = []
        for field in fields:
            value = record.get(field, "")
            spec = self.declared.get(field, {})
            size = int(spec.get("tamanho", 0) or 0)
            if isinstance(value, AdvPLDate):
                parts.append(value.value.strftime("%Y%m%d") if value.ordinal else " " * 8)
            elif isinstance(value, bool):
                parts.append("T" if value else "F")
            elif isinstance(value, (int, float)):
                text = str(int(value)) if float(value).is_integer() else str(value)
                parts.append(text.rjust(size) if size else text)
            else:
                text = "" if value is None else str(value)
                parts.append(text.ljust(size) if size else text)
        return "".join(parts)

    def record_recno(self, record):
        """R_E_C_N_O_ do registro, atribuido na chegada (como no banco)."""
        entry = self._recnos.get(id(record))
        if entry is None or entry[0] is not record:
            number = max((n for _, n in self._recnos.values()), default=0) + 1
            entry = self._recnos[id(record)] = (record, number)
        return entry[1]

    def __deepcopy__(self, memo):
        clone = self.__class__.__new__(self.__class__)
        memo[id(self)] = clone
        for key, value in self.__dict__.items():
            if key != "_recnos":
                clone.__dict__[key] = copy.deepcopy(value, memo)
        clone._recnos = {}
        for record, number in self._recnos.values():
            copied = memo.get(id(record))
            if copied is not None:
                clone._recnos[id(copied)] = (copied, number)
        return clone

    def recno(self):
        if self.eof():
            return len(self.records) + 1
        return self.record_recno(self.records[self.position])

    def set_order(self, order):
        number = int(order)
        if number == 0:
            current = self.records[self.position] if not self.eof() else None
            self.order = 0
            self.records.sort(key=self.record_recno)
            if current is not None:
                self.position = next(i for i, r in enumerate(self.records) if r is current)
            return
        if self.indices and number != 0 and number not in self.indices:
            raise AdvPLRuntimeError(f"Indice {number} nao definido no fixture")
        current = self.records[self.position] if not self.eof() else None
        self.order = number
        if number in self.indices:
            fields = self.indices[number]
            self.records.sort(key=lambda record: self.index_key(record, fields))
            if current is not None:
                self.position = next(
                    index for index, record in enumerate(self.records) if record is current
                )

    def go_top(self):
        self.position = 0

    def eof(self):
        return self.closed or self.position >= len(self.records)

    def skip(self):
        self.position += 1

    def go_bottom(self):
        self.position = len(self.records) - 1 if self.records else 0

    def go_to(self, recno):
        if isinstance(recno, bool) or not isinstance(recno, int) or recno < 1:
            raise AdvPLRuntimeError("DbGoTo espera numero de registro positivo")
        self.position = next((index for index, record in enumerate(self.records)
                              if self.record_recno(record) == recno), len(self.records))

    def seek(self, key):
        sought = str(key)
        fields = self.indices.get(self.order)
        for position, record in enumerate(self.records):
            record_key = (
                self.index_key(record, fields)
                if fields is not None
                else "".join(
                    str(value) for field, value in record.items()
                    if field != "D_E_L_E_T_"
                )
            )
            if record_key.startswith(sought):
                self.position = position
                return True
        self.position = len(self.records)
        return False

    def deleted(self):
        if self.eof():
            return False
        return str(self.records[self.position].get("D_E_L_E_T_", " ")) == "*"

    def field(self, name):
        if self.eof():
            raise AdvPLRuntimeError(
                f"Alias sem registro corrente para ler o campo '{name}'"
            )
        record = self.records[self.position]
        key = str(name).upper()
        spec = self.declared.get(key)
        if key not in record and spec is not None:
            return _empty_value(spec)
        value = record.get(key)
        # Como no banco do Protheus, campo caractere vem com o tamanho do dicionario.
        if (spec is not None and isinstance(value, str) and str(spec.get("tipo", "C")).upper() == "C"
                and spec.get("tamanho")):
            return value.ljust(int(spec["tamanho"]))
        return value


class _StatementRuntime(AdvPLObject):
    def __init__(self):
        super().__init__("FWEXECSTATEMENT")
        self.query = ""
        self.parameters = {}


class _BrowseRuntime(AdvPLObject):
    def __init__(self):
        super().__init__("FWBROWSE")
        self.alias = ""
        self.description = "Resultado AdvPL"
        self.columns = []
        self.calculated_fields = []
        self.legends = []


class _MvcRuntime(AdvPLObject):
    def __init__(self, name):
        super().__init__(name)
        self.models = {}
        self.alias = None
        self.position = 0
        self.post_block = None
        self.draft = None


class _MailManagerRuntime(AdvPLObject):
    def __init__(self):
        super().__init__("TMAILMANAGER")
        self.connected = False


class _MailMessageRuntime(AdvPLObject):
    def __init__(self):
        super().__init__("TMAILMESSAGE")


class FixtureInterpreter(Interpreter):
    def __init__(
        self,
        program,
        fixture=None,
        source_name="<memoria>",
        entry_name="MAIN",
        name_profile="modern",
    ):
        self.fixture = fixture or Fixture()
        self.source_name = source_name
        self.entry_name = entry_name
        self._prw_function_calls = {}
        self._aliases = {
            alias: _AliasRuntime(
                table.get("registros", []) if isinstance(table, dict) else table,
                (table.get("indices") or STANDARD_INDEXES.get(alias.upper(), {}))
                if isinstance(table, dict) else None,
                table.get("apelidosIndices", {}) if isinstance(table, dict) else None,
                table.get("campos", []) if isinstance(table, dict) else None,
            )
            for alias, table in self.fixture.tabelas.items()
        }
        self._alias_sequence = 0
        from virtual_files import VirtualFileSystem
        self._fs = VirtualFileSystem(self.fixture.arquivos, self.fixture.pastas)
        self.ui_objects = []
        self._file_handles = {}
        self._file_sequence = 0
        self._current_dialog_title = None
        self._statements = []
        self._sent_emails = []
        self._transaction_snapshot = None
        self._current_alias = next(iter(self._aliases), None)
        self._locked_alias = None
        self._auto_log = []
        self._transaction_depth = 0
        self._transaction_broken = False
        self._fun_name = None
        self._named_locks = set()
        self._record_locks = {}
        self._number_reservations = {}
        self._prepared_company = None
        self._prepared_branch = None
        self.preview = False
        self.preview_result = None
        self.mvc_case = None
        self.mvc_result = None
        self.http_requests = []
        self.blind = False
        super().__init__(program, name_profile=name_profile)
        from rest_runtime import RestUnavailable
        self.globals["OREST"] = RestUnavailable()
        self._fixture_function_symbols = {}
        for name in self.fixture.funcoes:
            key = self.name_policy.key(name)
            previous = self._fixture_function_symbols.get(key)
            if previous is not None:
                raise NameCollisionError(
                    f"Funcoes de fixture '{previous}' e '{name}' "
                    f"colidem no simbolo '{key}' ({name_profile})"
                )
            self._fixture_function_symbols[key] = name
        self.globals["CUSERLOCAL"] = self.fixture.get_environment(
            "CUSERLOCAL", default="."
        )
        # Constantes de include usadas sem #define no fonte, com os valores dos includes da
        # TOTVS: fileio.ch (FO_*, FS_*), prconst.ch (CONTROL_ALIGN_*) e colors.ch (CLR_*).
        constants = {
            "FO_READ": 0, "FO_WRITE": 1, "FO_READWRITE": 2, "FO_COMPAT": 0,
            "FO_EXCLUSIVE": 16, "FO_DENYWRITE": 32, "FO_DENYREAD": 48, "FO_DENYNONE": 64,
            "FO_SHARED": 64, "FS_SET": 0, "FS_RELATIVE": 1, "FS_END": 2,
            "CONTROL_ALIGN_NONE": 0, "CONTROL_ALIGN_LEFT": 1, "CONTROL_ALIGN_RIGHT": 2,
            "CONTROL_ALIGN_TOP": 3, "CONTROL_ALIGN_BOTTOM": 4, "CONTROL_ALIGN_ALLCLIENT": 5,
            "CONTROL_ALIGN_CENTER": 6,
            "CLR_BLACK": 0, "CLR_BLUE": 8388608, "CLR_GREEN": 32768, "CLR_CYAN": 8421376,
            "CLR_RED": 128, "CLR_MAGENTA": 8388736, "CLR_BROWN": 32896, "CLR_HGRAY": 12632256,
            "CLR_LIGHTGRAY": 12632256, "CLR_GRAY": 8421504, "CLR_HBLUE": 16711680,
            "CLR_HGREEN": 65280, "CLR_HCYAN": 16776960, "CLR_HRED": 255,
            "CLR_HMAGENTA": 16711935, "CLR_YELLOW": 65535, "CLR_WHITE": 16777215,
            "MODEL_OPERATION_INSERT": 3,
        }
        constants.update({name.upper(): value for name, value in self.fixture.ambiente.items()})
        # No Protheus sao #define, trocados antes de compilar: o limite de nomes nao os corta.
        # Cortadas, todas as CONTROL_ALIGN_* seriam o mesmo simbolo.
        self._full_names = {name: value for name, value in constants.items()
                            if self.name_policy.key(name) != name}
        self.globals.update({name: value for name, value in constants.items()
                             if name not in self._full_names})
        self.globals["DDATABASE"] = AdvPLDate.from_iso(self.fixture.get_environment(
            "DDATABASE", default="2026-09-22"
        ))
        self.globals["DDATABASE"] = AdvPLDate.from_iso(self.globals["DDATABASE"])

    def _field_alias(self, name):
        key = name.upper()
        for alias_name, table in self.fixture.tabelas.items():
            if not isinstance(table, dict):
                continue
            if any(field.get("nome", "").upper() == key for field in table.get("campos", [])):
                return alias_name
        return None

    def _mvc_grid_positions(self, obj):
        items = self._get_alias(obj.alias).records
        master = self._get_alias("Z04")
        if master.eof():
            return []
        request = master.records[master.position]
        return [
            index for index, item in enumerate(items)
            if item.get("Z05_FILIAL") == request.get("Z04_FILIAL")
            and item.get("Z05_CODIGO") == request.get("Z04_CODIGO")
        ]

    def lookup(self, name):
        if self._field_alias(name):
            if not self._current_alias:
                raise AdvPLRuntimeError(f"Campo '{name}' sem alias selecionado")
            return self._get_alias(self._current_alias).field(name)
        upper = name.upper()
        if upper in self._full_names and self.name_policy.key(name) not in self.call_stack[-1].locals:
            return self._full_names[upper]
        return super().lookup(name)

    def assign_existing(self, name, value):
        if self._field_alias(name):
            alias = self._get_alias(self._current_alias)
            if alias.recno() not in self._record_locks.get(self._current_alias, set()):
                raise AdvPLRuntimeError(
                    f"Campo '{name}' requer RecLock no alias '{self._current_alias}'"
                )
            if alias.eof():
                raise AdvPLRuntimeError(f"Alias '{self._current_alias}' sem registro corrente")
            alias.records[alias.position][name.upper()] = value
            return
        self._full_names.pop(name.upper(), None)
        return super().assign_existing(name, value)

    def assign_target(self, target, value):
        if isinstance(target, Call) and target.name.upper() == "TESTLABALIASFIELD":
            if len(target.args) != 2:
                raise AdvPLRuntimeError("Atribuicao de campo espera alias e nome")
            alias_name = str(self.eval(target.args[0])).upper()
            field_name = str(self.eval(target.args[1])).upper()
            alias = self._get_alias(alias_name)
            if alias.eof() or alias.recno() not in self._record_locks.get(alias_name, set()):
                raise AdvPLRuntimeError(f"Campo '{field_name}' requer RecLock em '{alias_name}'")
            alias.records[alias.position][field_name] = value
            return
        return super().assign_target(target, value)

    def http_response(self, verb, url):
        from rest_runtime import find_http_response
        return find_http_response(self.fixture.respostas_http, verb, url)

    @property
    def virtual_files(self):
        return self._fs.snapshot()

    def file_changes(self):
        return self._fs.changes()

    def activate_ui_dialog(self, dialog):
        from ui_runtime import run_actions
        run_actions(self, dialog, self.fixture.get_dialog_actions(self.source_name, dialog.title))

    @property
    def statements(self):
        return [
            {"query": statement.query, "parameters": dict(statement.parameters)}
            for statement in self._statements
        ]

    @property
    def sent_emails(self):
        return [dict(message) for message in self._sent_emails]

    def call_function(self, name, args):
        upper = name.upper()
        configured = self._fixture_function_symbols.get(self.name_policy.key(name))
        if configured is not None and upper not in self.builtins:
            return self._mocked_result(name, self.fixture.get_function_result(configured), args)
        if (upper.startswith("U_")
                and self.name_policy.key(upper) not in self.user_functions
                and self.name_policy.key(upper[2:]) in self.functions):
            upper = upper[2:]
        return super().call_function(upper, args)

    @staticmethod
    def _mocked_result(name, result, args):
        """Valor de 'funcoes': objetos JSON viram JsonObject. A forma
        {"retorno": x, "referencias": {"2": y}} tambem grava y no 2o argumento,
        que deve ser passado com @."""
        if not isinstance(result, dict):
            return result
        from json_object import from_plain
        if "retorno" not in result or not set(result) <= {"retorno", "referencias"}:
            return from_plain(copy.deepcopy(result))
        references = result.get("referencias") or {}
        if not isinstance(references, dict):
            raise AdvPLRuntimeError(f"{name}: 'referencias' do mock deve ser objeto")
        for position, value in references.items():
            if not str(position).isdigit() or int(position) < 1:
                raise AdvPLRuntimeError(
                    f"{name}: chave '{position}' de 'referencias' deve ser a posicao do argumento (1, 2...)"
                )
            index = int(position) - 1
            if index >= len(args) or not isinstance(args[index], VariableReference):
                raise AdvPLRuntimeError(
                    f"{name}: o mock grava o argumento {position}, que deve ser passado por referencia (@)"
                )
            args[index].set(from_plain(copy.deepcopy(value)))
        return from_plain(copy.deepcopy(result["retorno"]))

    def apply_binop(self, op, left, right):
        if op == "!=":
            op = "<>"
        return super().apply_binop(op, left, right)

    def call_method(self, obj, method_name, args):
        method = method_name.upper()
        if isinstance(obj, _MailManagerRuntime):
            if method == "NEW":
                return obj
            if method in ("SETUSESSL", "SETUSETLS"):
                if len(args) != 1 or not isinstance(args[0], bool):
                    raise AdvPLRuntimeError(
                        f"TMailManager:{method_name} espera um argumento logico"
                    )
                obj.attrs[method] = args[0]
                return None
            if method == "INIT":
                if len(args) != 6:
                    raise AdvPLRuntimeError("TMailManager:Init espera 6 argumentos")
                obj.attrs["SERVER"] = args[1]
                obj.attrs["ACCOUNT"] = args[2]
                obj.attrs["PORT"] = args[5]
                return self._mail_result("MAIL_INIT_RESULT")
            if method == "SETSMTPTIMEOUT":
                if len(args) != 1:
                    raise AdvPLRuntimeError(
                        "TMailManager:SetSMTPTimeout espera 1 argumento"
                    )
                obj.attrs["TIMEOUT"] = args[0]
                return self._mail_result("MAIL_TIMEOUT_RESULT")
            if method == "SMTPCONNECT":
                if args:
                    raise AdvPLRuntimeError(
                        "TMailManager:SMTPConnect nao espera argumentos"
                    )
                result = self._mail_result("MAIL_CONNECT_RESULT")
                obj.connected = result == 0
                return result
            if method == "SMTPAUTH":
                if len(args) != 2:
                    raise AdvPLRuntimeError("TMailManager:SMTPAuth espera 2 argumentos")
                return self._mail_result("MAIL_AUTH_RESULT")
            if method == "GETERRORSTRING":
                if len(args) != 1:
                    raise AdvPLRuntimeError(
                        "TMailManager:GetErrorString espera 1 argumento"
                    )
                return self.fixture.get_environment(
                    "MAIL_ERROR_MESSAGE",
                    default=f"Erro SMTP simulado ({args[0]})",
                )
            if method == "SMTPDISCONNECT":
                if args:
                    raise AdvPLRuntimeError(
                        "TMailManager:SMTPDisconnect nao espera argumentos"
                    )
                obj.connected = False
                return 0
            raise AdvPLRuntimeError(
                f"Metodo TMailManager:{method_name} nao suportado"
            )

        if isinstance(obj, _MailMessageRuntime):
            if method == "NEW":
                return obj
            if method == "CLEAR":
                if args:
                    raise AdvPLRuntimeError("TMailMessage:Clear nao espera argumentos")
                obj.attrs.clear()
                return None
            if method == "MSGBODYTYPE":
                if len(args) != 1 or not isinstance(args[0], str):
                    raise AdvPLRuntimeError(
                        "TMailMessage:MsgBodyType espera um argumento de texto"
                    )
                obj.attrs["BODY_TYPE"] = args[0]
                return None
            if method == "SEND":
                if len(args) != 1 or not isinstance(args[0], _MailManagerRuntime):
                    raise AdvPLRuntimeError(
                        "TMailMessage:Send espera um TMailManager"
                    )
                result = self._mail_result("MAIL_SEND_RESULT")
                if result == 0:
                    self._sent_emails.append(
                        {
                            "from": obj.attrs.get("CFROM", ""),
                            "to": obj.attrs.get("CTO", ""),
                            "subject": obj.attrs.get("CSUBJECT", ""),
                            "body_type": obj.attrs.get("BODY_TYPE", ""),
                            "body": obj.attrs.get("CBODY", ""),
                        }
                    )
                return result
            raise AdvPLRuntimeError(
                f"Metodo TMailMessage:{method_name} nao suportado"
            )

        if isinstance(obj, _StatementRuntime):
            if method == "NEW":
                obj.query = args[0] if args else ""
                return obj
            if method in ("SETSTRING", "SETDATE"):
                if len(args) != 2:
                    raise AdvPLRuntimeError(
                        f"FWExecStatement:{method_name} espera indice e valor"
                    )
                obj.parameters[int(args[0])] = args[1]
                return None
            if method == "OPENALIAS":
                if len(args) != 1 or not isinstance(args[0], str):
                    raise AdvPLRuntimeError(
                        "FWExecStatement:OpenAlias espera um alias como texto"
                    )
                alias = args[0].upper()
                records = self.fixture.get_query_records(self.entry_name)
                self._aliases[alias] = _AliasRuntime(records)
                return args[0]
            if method == "DESTROY":
                return None
            raise AdvPLRuntimeError(
                f"Metodo FWExecStatement:{method_name} nao suportado"
            )

        if isinstance(obj, _BrowseRuntime):
            if method == "NEW":
                return obj
            if method == "SETALIAS":
                obj.alias = str(args[0]).upper()
                return None
            if method == "SETDESCRIPTION":
                obj.description = str(args[0])
                return None
            if method in ("SETMENUDEF", "SETCACHEVIEW"):
                obj.attrs = getattr(obj, "attrs", {})
                obj.attrs[method] = args[0]
                return None
            if method == "ADDCOLUMN":
                if len(args) < 2:
                    raise AdvPLRuntimeError(
                        "FWBrowse:AddColumn espera campo e titulo"
                    )
                obj.columns.append((str(args[0]).upper(), str(args[1])))
                return None
            if method == "SETFIELDS":
                if len(args) != 1 or not isinstance(args[0], list):
                    raise AdvPLRuntimeError("FWBrowse:SetFields espera array de colunas")
                for field in args[0]:
                    if (not isinstance(field, list) or len(field) < 2
                            or not isinstance(field[0], str)
                            or not isinstance(field[1], AdvPLBlock)):
                        raise AdvPLRuntimeError(
                            "FWBrowse:SetFields espera titulo e bloco em cada coluna"
                        )
                obj.calculated_fields = list(args[0])
                return None
            if method == "ADDLEGEND":
                obj.legends.append(tuple(args))
                return None
            if method == "ACTIVATE":
                self._activate_browse(obj)
                return None
            raise AdvPLRuntimeError(f"Metodo FWBrowse:{method_name} nao suportado")

        if isinstance(obj, _MvcRuntime):
            if method == "NEW":
                if obj.class_name == "MPFORMMODEL" and len(args) > 2:
                    obj.post_block = args[2]
                return obj
            if method == "SETPRIMARYKEY":
                if len(args) != 1 or not isinstance(args[0], list):
                    raise AdvPLRuntimeError("SetPrimaryKey espera array de campos")
                fields = mvc_field_names(self.fixture)
                for field in args[0]:
                    if not isinstance(field, str) or field.upper() not in fields:
                        raise AdvPLRuntimeError(
                            f"Campo '{field}' de SetPrimaryKey nao existe na fixture"
                        )
                return None
            if method == "GETMODEL":
                if len(args) != 1:
                    raise AdvPLRuntimeError("GetModel espera identificador")
                key = str(args[0]).upper()
                if key not in obj.models:
                    raise AdvPLRuntimeError(f"Modelo '{key}' nao encontrado")
                return obj.models[key]
            if method in ("ADDFIELDS", "ADDGRID") and obj.class_name == "MPFORMMODEL":
                if not args:
                    raise AdvPLRuntimeError(f"{method_name} espera identificador")
                child = _MvcRuntime("MVCGRID" if method == "ADDGRID" else "MVCFIELDS")
                child.alias = (
                    args[2].alias if len(args) > 2 and isinstance(args[2], _MvcRuntime)
                    and args[2].alias else ("Z05" if method == "ADDGRID" else "Z04")
                )
                child.models = obj.models
                obj.models[str(args[0]).upper()] = child
                return None
            if method == "GETOPERATION":
                if self.mvc_case is not None:
                    return 3
                return self.fixture.get_environment("MODEL_OPERATION", default=2)
            if method == "GETVALUE":
                if obj.class_name == "MPFORMMODEL":
                    if len(args) != 2:
                        raise AdvPLRuntimeError("GetValue espera modelo e campo")
                    child = obj.models.get(str(args[0]).upper())
                    if child is None:
                        raise AdvPLRuntimeError(f"GetValue: modelo '{args[0]}' nao encontrado")
                    return self.call_method(child, "GetValue", [args[1]])
                if len(args) != 1:
                    raise AdvPLRuntimeError("GetValue espera campo")
                if obj.draft is not None:
                    key = str(args[0]).upper()
                    if key not in obj.draft:
                        raise AdvPLRuntimeError(f"GetValue: campo '{key}' ausente nos dados do cenario MVC")
                    return obj.draft[key]
                alias = self._get_alias(obj.alias)
                if obj.class_name == "MVCGRID":
                    alias.position = self._mvc_grid_positions(obj)[obj.position]
                return alias.field(args[0])
            if method == "LENGTH":
                if obj.class_name == "MVCGRID":
                    return len(self._mvc_grid_positions(obj))
                return len(self._get_alias(obj.alias).records)
            if method == "GOLINE":
                length = self.call_method(obj, "Length", [])
                if len(args) != 1 or not 1 <= int(args[0]) <= length:
                    raise AdvPLRuntimeError("GoLine: linha fora do grid")
                obj.position = int(args[0]) - 1
                return None
            if method == "ISDELETED":
                alias = self._get_alias(obj.alias)
                alias.position = self._mvc_grid_positions(obj)[obj.position]
                return alias.deleted()
            if method in (
                "SETRELATION", "SETUNIQUELINE", "SETDESCRIPTION",
                "REMOVEFIELD", "SETMODEL", "ADDFIELD", "ADDGRID", "CREATEHORIZONTALBOX",
                "SETOWNERVIEW", "ENABLETITLEVIEW", "ADDINCREMENTFIELD",
            ):
                return None
            raise AdvPLRuntimeError(f"Metodo MVC '{method_name}' nao suportado")

        return super().call_method(obj, method_name, args)

    def _mail_result(self, name):
        result = self.fixture.get_environment(name, default=0)
        if isinstance(result, bool) or not isinstance(result, (int, float)):
            raise AdvPLRuntimeError(f"Ambiente {name} deve ser numerico")
        return result

    # Transacoes (BEGIN/END TRANSACTION do LivrePL): aninhadas como no Protheus; o
    # snapshot das tabelas e tirado na mais externa e restaurado por DisarmTransaction
    # ou por um erro que atravessa o bloco.
    def begin_transaction(self):
        self._transaction_depth += 1
        if self._transaction_depth == 1:
            self._transaction_snapshot = copy.deepcopy(self._aliases)
            self._transaction_broken = False

    def end_transaction(self):
        self._transaction_depth = max(0, self._transaction_depth - 1)
        if self._transaction_depth == 0:
            self._transaction_snapshot = None
            self._transaction_broken = False

    def abort_transaction(self):
        if self._transaction_depth == 1 and self._transaction_snapshot is not None:
            self._aliases = self._transaction_snapshot
        self.end_transaction()

    def _alias_fields(self, name):
        """Estrutura do alias: os 'campos' da tabela no mock ou, num alias de consulta,
        as colunas do resultado."""
        name = str(name).upper()
        table = self.fixture.tabelas.get(name)
        fields = table.get("campos", []) if isinstance(table, dict) else []
        if fields:
            return [field for field in fields if isinstance(field, dict) and "nome" in field]
        alias = self._get_alias(name)
        result = []
        for record in alias.records[:1]:
            for key, value in record.items():
                if key in ("D_E_L_E_T_", "R_E_C_N_O_"):
                    continue
                kind = ("N" if isinstance(value, (int, float)) and not isinstance(value, bool)
                        else "L" if isinstance(value, bool)
                        else "D" if isinstance(value, AdvPLDate) else "C")
                result.append({"nome": key, "tipo": kind, "tamanho": len(value) if isinstance(value, str) else 0})
        return result

    def _field_spec(self, field_name):
        wanted = str(field_name).strip().upper()
        for table in self.fixture.tabelas.values():
            for field in (table.get("campos", []) if isinstance(table, dict) else []):
                if isinstance(field, dict) and str(field.get("nome", "")).upper() == wanted:
                    return field
        return None

    def _open_query(self, alias_name, sql, params, columns):
        """Executa a consulta sobre as tabelas do mock e abre o resultado no alias."""
        from sql_runtime import convert_field, execute
        tables = {}
        for name, table in self.fixture.tabelas.items():
            runtime = self._aliases.get(name)
            fields = table.get("campos", []) if isinstance(table, dict) else []
            tables[name] = (fields, [dict(record, R_E_C_N_O_=runtime.record_recno(record))
                                     for record in runtime.records] if runtime else [])
        records = execute(sql, list(params or []), tables)
        for column in columns or []:
            field, kind = str(column[0]).upper(), str(column[1]).upper()
            for record in records:
                if field in record:
                    record[field] = convert_field(record[field], kind)
        name = alias_name.upper()
        self._aliases[name] = _AliasRuntime(records)
        self._current_alias = name
        return None

    def _get_alias(self, name):
        key = str(name).upper()
        alias = self._aliases.get(key)
        if alias is None or alias.closed:
            raise AdvPLRuntimeError(f"Alias '{name}' nao esta aberto")
        return alias

    def _preview_browse(self, browse):
        alias = self._get_alias(browse.alias)
        table = self.fixture.tabelas.get(browse.alias, {})
        metadata = {field['nome'].upper(): field for field in table.get('campos', [])} if isinstance(table, dict) else {}
        columns = browse.columns or [
            (name, field.get('titulo') or field.get('descricao') or name)
            for name, field in metadata.items() if field.get('visivel', True)
        ]
        if not columns and not metadata and alias.records:
            columns = [(name, name) for name in alias.records[0]]
        titles = [title for _, title in columns] + [field[0] for field in browse.calculated_fields]
        rows = []
        previous_alias, previous_position = self._current_alias, alias.position
        try:
            self._current_alias = browse.alias
            for position, record in enumerate(alias.records[:20]):
                alias.position = position
                row = [format_cell(record.get(name), metadata.get(name, {})) for name, _ in columns]
                row.extend(str(self.invoke_block(field[1], [])) for field in browse.calculated_fields)
                rows.append(row)
            try:
                menu = self.lookup('aRotina')
            except AdvPLRuntimeError:
                menu = None
            configured = getattr(browse, 'attrs', {}).get('SETMENUDEF')
            if isinstance(configured, list):
                menu = configured
            if menu is None:
                source = self.call_stack[-1].source_path
                key = self.name_policy.key('MenuDef')
                if (key in self.static_functions.get(source, {}) or key in self.functions or key in self.user_functions):
                    menu = self.call_function('MenuDef', [])
            actions = [option[0] for option in menu if isinstance(option, list) and option] if isinstance(menu, list) else []
            render_browse(browse.description, browse.alias, titles, rows, actions,
                          browse.legends, total=len(alias.records))
            self.preview_result = {'titulo': browse.description, 'alias': browse.alias,
                                   'colunas': titles, 'registros': rows, 'acoes': actions}
        finally:
            self._current_alias, alias.position = previous_alias, previous_position
        raise PreviewComplete()

    def _activate_browse(self, browse):
        if self.preview:
            self._preview_browse(browse)
        if self.mvc_case is not None:
            self._run_mvc_case(browse)
            return
        alias = self._get_alias(browse.alias)
        print(browse.description)
        if not alias.records:
            print("Nenhum registro encontrado.")
            return
        columns = browse.columns or [
            (field, field) for field in alias.records[0]
        ]
        titles = [title for _, title in columns]
        titles.extend(field[0] for field in browse.calculated_fields)
        rows = []
        previous_alias = self._current_alias
        previous_position = alias.position
        try:
            self._current_alias = browse.alias
            for position, record in enumerate(alias.records):
                alias.position = position
                row = [str(record.get(field, "")) for field, _ in columns]
                row.extend(str(self.invoke_block(field[1], []))
                           for field in browse.calculated_fields)
                rows.append(row)
        finally:
            alias.position = previous_position
            self._current_alias = previous_alias
        widths = [
            max(len(title), *(len(row[index]) for row in rows))
            for index, title in enumerate(titles)
        ]
        print(
            " | ".join(
                title.ljust(width)
                for title, width in zip(titles, widths)
            )
        )
        print("-+-".join("-" * width for width in widths))
        for row in rows:
            print(
                " | ".join(
                    value.ljust(width)
                    for value, width in zip(row, widths)
                )
            )

    def _run_mvc_case(self, browse):
        case = self.mvc_case
        if self.mvc_result is not None:
            raise FixtureError(f"Cenario MVC '{case['nome']}' acionou mais de um browse")
        model = self.call_function("ModelDef", [])
        if not isinstance(model, _MvcRuntime) or model.class_name != "MPFORMMODEL":
            raise FixtureError(f"Cenario MVC '{case['nome']}': ModelDef nao retornou MPFormModel")
        if not isinstance(model.post_block, AdvPLBlock):
            raise FixtureError(f"Cenario MVC '{case['nome']}': MPFormModel nao possui bPost")
        if len(case["dados"]) != 1:
            raise FixtureError(f"Cenario MVC '{case['nome']}': inclusao suporta um modelo de campos")
        model_name, fields = next(iter(case["dados"].items()))
        child = model.models.get(model_name.upper())
        if child is None or child.class_name != "MVCFIELDS":
            raise FixtureError(f"Cenario MVC '{case['nome']}': modelo '{model_name}' nao encontrado")
        if child.alias != browse.alias:
            raise FixtureError(
                f"Cenario MVC '{case['nome']}': modelo '{model_name}' usa '{child.alias}', "
                f"mas browse usa '{browse.alias}'"
            )
        table = self.fixture.tabelas.get(child.alias)
        if not isinstance(table, dict) or not isinstance(table.get("campos"), list):
            raise FixtureError(f"Cenario MVC '{case['nome']}': tabela '{child.alias}' sem metadados de campos")
        declared = {field["nome"].upper(): field.get("tipo", "").upper()
                    for field in table["campos"]}
        draft = {}
        for name, value in fields.items():
            key = str(name).upper()
            if key not in declared:
                raise FixtureError(f"Cenario MVC '{case['nome']}': campo '{name}' nao existe em '{child.alias}'")
            kind = declared[key]
            if kind == "N" and (isinstance(value, bool) or not isinstance(value, (int, float))):
                raise FixtureError(f"Cenario MVC '{case['nome']}': campo '{name}' deve ser numerico")
            if kind == "C" and not isinstance(value, str):
                raise FixtureError(f"Cenario MVC '{case['nome']}': campo '{name}' deve ser texto")
            draft[key] = value
        child.draft = draft
        saved = self.invoke_block(model.post_block, [model])
        if type(saved) is not bool:
            raise FixtureError(f"Cenario MVC '{case['nome']}': bPost deve retornar logico")
        alias = self._get_alias(child.alias)
        if saved:
            alias.records.append(copy.deepcopy(draft))
        self.mvc_result = {"salvou": saved, "totalRegistros": len(alias.records),
                           "registros": copy.deepcopy(alias.records)}
        expected = case["esperado"]
        if saved != expected["salvou"]:
            raise FixtureError(
                f"Cenario MVC '{case['nome']}': esperado salvou={expected['salvou']}, "
                f"obtido salvou={saved}"
            )
        if "totalRegistros" in expected and len(alias.records) != expected["totalRegistros"]:
            raise FixtureError(
                f"Cenario MVC '{case['nome']}': esperado totalRegistros="
                f"{expected['totalRegistros']}, obtido {len(alias.records)}"
            )
        if "registro" in expected:
            expected_record = {str(key).upper(): value
                               for key, value in expected["registro"].items()}
            if not saved or alias.records[-1] != expected_record:
                raise FixtureError(
                    f"Cenario MVC '{case['nome']}': ultimo registro difere de 'esperado.registro'"
                )
        print(f"[MVC] {case['nome']}: salvou={str(saved).lower()}, "
              f"totalRegistros={len(alias.records)}")

    def _build_builtins(self):
        builtins = super()._build_builtins()

        def b_getmv(args):
            if not 1 <= len(args) <= 3:
                raise AdvPLRuntimeError("GetMV espera de 1 a 3 argumentos")
            if not isinstance(args[0], str):
                raise AdvPLRuntimeError("GetMV espera o nome do parametro como texto")
            default = args[2] if len(args) == 3 else _MISSING
            return self.fixture.get_parameter(args[0], default=default)

        def b_supergetmv(args):
            # SuperGetMV(cParametro, lHelp, xPadrao, cFilial): sem o parametro no fixture,
            # devolve xPadrao; sem xPadrao, erro (mesma decisao do GetMV). lHelp e cFilial
            # sao aceitos e ignorados: o fixture nao separa parametros por filial.
            if not 1 <= len(args) <= 4:
                raise AdvPLRuntimeError("SuperGetMV espera de 1 a 4 argumentos")
            if not isinstance(args[0], str):
                raise AdvPLRuntimeError("SuperGetMV espera o nome do parametro como texto")
            if len(args) >= 2 and args[1] is not None and not isinstance(args[1], bool):
                raise AdvPLRuntimeError("SuperGetMV espera lHelp logico")
            if len(args) == 4 and args[3] is not None and not isinstance(args[3], str):
                raise AdvPLRuntimeError("SuperGetMV espera a filial como texto")
            default = args[2] if len(args) >= 3 else _MISSING
            return self.fixture.get_parameter(args[0], default=default, function="SuperGetMV")

        def b_getnewpar(args):
            # GetNewPar(cParametro, xPadrao): como SuperGetMV sem lHelp e filial.
            if not 1 <= len(args) <= 3 or not isinstance(args[0], str):
                raise AdvPLRuntimeError("GetNewPar espera o nome do parametro e o valor padrao")
            default = args[1] if len(args) >= 2 else _MISSING
            return self.fixture.get_parameter(args[0], default=default, function="GetNewPar")

        def b_fwisincallstack(args):
            # Pilha real do interpretador mais "PILHACHAMADAS" do ambiente, para simular
            # a rotina do Protheus que chamou o fonte (ex.: MATA460).
            require_count("FWIsInCallStack", args, 1)
            wanted = str(args[0]).strip().upper()
            wanted = wanted[2:] if wanted.startswith("U_") else wanted
            names = []
            for frame in self.call_stack:
                name = frame.func_name[1] if isinstance(frame.func_name, tuple) else frame.func_name
                names.append(str(name).upper())
            extra = self.fixture.get_environment("PILHACHAMADAS", default=[])
            if not isinstance(extra, list):
                raise AdvPLRuntimeError("Ambiente PILHACHAMADAS deve ser uma lista de nomes")
            names += [str(name).upper() for name in extra]
            return any((n[2:] if n.startswith("U_") else n) == wanted for n in names)

        _SX3_KEYS = {"X3_TIPO": "tipo", "X3_TAMANHO": "tamanho", "X3_DECIMAL": "decimais",
                     "X3_TITULO": "titulo", "X3_DESCRIC": "descricao", "X3_CBOX": "cbox",
                     "X3_PICTURE": "picture", "X3_OBRIGAT": "obrigatorio", "X3_F3": "f3",
                     "X3_VALID": "valid", "X3_RELACAO": "relacao", "X3_CONTEXT": "contexto"}
        _SX3_DEFAULTS = {"tipo": "C", "tamanho": 0, "decimais": 0, "obrigatorio": False, "contexto": "R"}

        def b_getsx3cache(args):
            # GetSX3Cache(cCampo, cAtributo): le o atributo dos 'campos' do mock (tipo,
            # tamanho, decimais, titulo, cbox, picture, obrigatorio...). Campo inexistente: Nil.
            require_count("GetSX3Cache", args, 2)
            spec = self._field_spec(args[0])
            if spec is None:
                return None
            attribute = str(args[1]).strip().upper()
            key = _SX3_KEYS.get(attribute, attribute[3:].lower() if attribute.startswith("X3_") else attribute.lower())
            if key == "nome":
                return str(spec.get("nome", "")).upper()
            value = spec.get(key, _SX3_DEFAULTS.get(key, ""))
            if key == "tipo":
                return str(value).upper()
            return value

        def b_x3obrigat(args):
            require_count("X3Obrigat", args, 1)
            spec = self._field_spec(args[0])
            return bool(spec.get("obrigatorio", False)) if spec is not None else False

        def b_chkfile(args):
            require_count("ChkFile", args, 1)
            return str(args[0]).upper() in self._aliases

        def b_contains(args):
            if len(args) != 2 or not all(isinstance(value, str) for value in args):
                raise AdvPLRuntimeError("Operador $ espera dois textos")
            return self.apply_binop("$", args[0], args[1])

        def b_tmail_manager(args):
            if args:
                raise AdvPLRuntimeError("TMailManager nao espera argumentos")
            return _MailManagerRuntime()

        def b_tmail_message(args):
            if args:
                raise AdvPLRuntimeError("TMailMessage nao espera argumentos")
            return _MailMessageRuntime()

        def message_args(name, args):
            if not 1 <= len(args) <= 2 or not all(
                isinstance(value, str) for value in args
            ):
                raise AdvPLRuntimeError(
                    f"{name} espera mensagem e titulo opcional como texto"
                )
            return args[0], args[1] if len(args) == 2 else ""

        def b_msgalert(args):
            message, title = message_args("MsgAlert", args)
            prefix = f"{title}: " if title else ""
            print(f"[ALERTA] {prefix}{message}")
            return None

        def b_msginfo(args):
            message, title = message_args("MsgInfo", args)
            prefix = f"{title}: " if title else ""
            print(f"[INFO] {prefix}{message}")
            return None

        def b_msgstop(args):
            message, title = message_args("MsgStop", args)
            prefix = f"{title}: " if title else ""
            print(f"[ERRO] {prefix}{message}")
            return None

        def b_msgyesno(args):
            message_args("MsgYesNo", args)
            call_key = ("MSGYESNO", _format_advpl_arguments(args))
            occurrence = self._prw_function_calls.get(call_key, 0) + 1
            self._prw_function_calls[call_key] = occurrence
            return self.fixture.get_prw_function_result(
                self.source_name,
                "MsgYesNo",
                args,
                occurrence=occurrence,
            )

        def b_testlab_msdialog(args):
            if len(args) != 1 or not isinstance(args[0], str):
                raise AdvPLRuntimeError("Define MSDialog espera titulo como texto")
            self._current_dialog_title = args[0]
            print(f"[MSDIALOG] {args[0]}")
            return None

        def b_testlab_noop(args):
            return None

        def b_testlab_activate_dialog(args):
            require_count("Activate Dialog", args, 0)
            if self._current_dialog_title is None:
                raise AdvPLRuntimeError(
                    "Activate Dialog executado sem Define MSDialog anterior"
                )
            values = self.fixture.get_dialog_variables(
                self.source_name, self._current_dialog_title
            )
            frame = self.call_stack[-1]
            for name, value in values.items():
                if name not in frame.locals:
                    raise AdvPLRuntimeError(
                        f"Dialogo '{self._current_dialog_title}': variavel "
                        f"'{name}' nao existe na funcao atual"
                    )
                frame.locals[name] = value
            return None

        def require_count(name, args, count):
            if len(args) != count:
                raise AdvPLRuntimeError(f"{name} espera {count} argumento(s)")

        def b_getarea(args):
            require_count("GetArea", args, 0)
            position = None
            if self._current_alias in self._aliases:
                position = self._aliases[self._current_alias].position
            return [self._current_alias, position]

        def b_restarea(args):
            require_count("RestArea", args, 1)
            area = args[0]
            if not isinstance(area, list) or len(area) != 2:
                raise AdvPLRuntimeError("RestArea espera area salva por GetArea")
            self._current_alias = area[0]
            if area[0] in self._aliases and area[1] is not None:
                self._aliases[area[0]].position = area[1]
            return None

        def b_select(args):
            if len(args) > 1:
                raise AdvPLRuntimeError("Select espera zero ou um alias")
            name = str(args[0]).upper() if args else self._current_alias
            if name not in self._aliases or self._aliases[name].closed:
                return 0
            return list(self._aliases).index(name) + 1

        def b_dbselectarea(args):
            require_count("DbSelectArea", args, 1)
            name = args[0]
            if isinstance(name, int) and not isinstance(name, bool):
                names = list(self._aliases)
                name = names[name - 1] if 1 <= name <= len(names) else name
            name = str(name).upper()
            self._get_alias(name)
            self._current_alias = name
            return None

        def b_dbsetorder(args):
            require_count("DbSetOrder", args, 1)
            self._get_alias(self._current_alias).set_order(args[0])
            return None

        def b_dbseek(args):
            if not 1 <= len(args) <= 2 or (len(args) == 2 and not isinstance(args[1], bool)):
                raise AdvPLRuntimeError("DbSeek espera chave e lSoft opcional")
            alias = self._get_alias(self._current_alias)
            sought = str(args[0])
            fields = alias.indices.get(alias.order)
            soft_position = None
            for index, record in enumerate(alias.records):
                key = (alias.index_key(record, fields)
                       if fields else "".join(str(value) for field, value in record.items()
                                              if field != "D_E_L_E_T_"))
                alias.position = index
                if not visible(alias):
                    continue
                if key.startswith(sought):
                    return True
                if len(args) == 2 and args[1] and soft_position is None and key >= sought:
                    soft_position = index
            alias.position = soft_position if soft_position is not None else len(alias.records)
            return False

        def visible(alias):
            if alias.eof() or alias.deleted():
                return False
            if alias.filter_block is None:
                return True
            result = self.invoke_block(alias.filter_block, [])
            if not isinstance(result, bool):
                raise AdvPLRuntimeError("DbSetFilter: bloco deve retornar logico")
            return result

        def advance(alias, direction):
            alias.position += direction
            while 0 <= alias.position < len(alias.records) and not visible(alias):
                alias.position += direction
            if alias.position < 0:
                alias.position = 0

        def b_eof(args):
            require_count("Eof", args, 0)
            return self._get_alias(self._current_alias).eof()

        def b_dbskip(args):
            if len(args) > 1 or (args and (isinstance(args[0], bool) or not isinstance(args[0], int))):
                raise AdvPLRuntimeError("DbSkip espera deslocamento inteiro opcional")
            alias = self._get_alias(self._current_alias)
            count = args[0] if args else 1
            for _ in range(abs(count)):
                advance(alias, 1 if count >= 0 else -1)
            return None

        def b_reclock(args):
            # RecLock(cAlias, lInclui, lSoft, lMulti, lHelp): os tres ultimos so mudam a
            # espera/mensagem de bloqueio, que aqui e local ao processo.
            if not 2 <= len(args) <= 5 or not isinstance(args[1], bool):
                raise AdvPLRuntimeError("RecLock espera alias e indicador de inclusao")
            args = args[:2]
            name = str(args[0]).upper()
            alias = self._get_alias(name)
            self._current_alias = name
            permitted = self.fixture.get_environment(f"RECLOCK_{name}", default=True)
            if not isinstance(permitted, bool):
                raise AdvPLRuntimeError(f"Ambiente RECLOCK_{name} deve ser logico")
            if not permitted:
                return False
            if args[1]:
                record = {}
                alias.records.append(record)
                alias.record_recno(record)
                alias.position = len(alias.records) - 1
            elif alias.eof():
                return False
            self._locked_alias = name
            self._record_locks.setdefault(name, set()).add(alias.recno())
            return True

        def b_getsxenum(args):
            if len(args) != 2 or not all(isinstance(value, str) and value for value in args):
                raise AdvPLRuntimeError("GetSXENum espera alias e campo como textos")
            name, field = (value.upper() for value in args)
            alias = self._get_alias(name)
            table = self.fixture.tabelas.get(name, {})
            numbering = table.get("numeracao", {}) if isinstance(table, dict) else {}
            config = next(
                (value for key, value in numbering.items() if key.upper() == field),
                None,
            )
            if config is None:
                raise AdvPLRuntimeError(
                    f"GetSXENum: configure numeracao para '{name}.{field}' no fixture"
                )
            width = config["digitos"]
            values = []
            for record in alias.records:
                value = record.get(field)
                if value is None or value == "":
                    continue
                if isinstance(value, bool) or not str(value).isdigit():
                    raise AdvPLRuntimeError(
                        f"GetSXENum: valor nao numerico em '{name}.{field}': {value!r}"
                    )
                values.append(int(value))
            key = (name, field)
            next_value = max(
                [config.get("inicio", 1) - 1, *values,
                 self._number_reservations.get(key, 0)]
            ) + 1
            if next_value >= 10 ** width:
                raise AdvPLRuntimeError(
                    f"GetSXENum: numeracao de '{name}.{field}' excede {width} digitos"
                )
            self._number_reservations[key] = next_value
            return str(next_value).zfill(width)

        def b_msunlock(args):
            require_count("MsUnlock", args, 0)
            if self._locked_alias is not None:
                self._record_locks.pop(self._locked_alias, None)
            self._locked_alias = None
            return None

        def b_dbgoto(args):
            require_count("DbGoTo", args, 1)
            self._get_alias(self._current_alias).go_to(args[0])
            return None

        def b_dbgotop(args):
            require_count("DbGoTop", args, 0)
            alias = self._get_alias(self._current_alias)
            alias.go_top()
            while not alias.eof() and not visible(alias):
                alias.position += 1
            return None

        def b_dbgobottom(args):
            require_count("DbGoBottom", args, 0)
            alias = self._get_alias(self._current_alias)
            alias.go_bottom()
            while alias.records and not visible(alias) and alias.position > 0:
                alias.position -= 1
            if alias.records and not visible(alias):
                alias.position = len(alias.records)
            return None

        def b_dbclosearea(args):
            require_count("DbCloseArea", args, 0)
            alias = self._get_alias(self._current_alias)
            alias.closed = True
            self._record_locks.pop(self._current_alias, None)
            if self._locked_alias == self._current_alias:
                self._locked_alias = None
            self._current_alias = None
            return None

        def b_dbcommit(args):
            require_count("DbCommit", args, 0)
            self._get_alias(self._current_alias)
            return None

        def b_dbcommitall(args):
            require_count("DbCommitAll", args, 0)
            return None

        def b_dbdelete(args):
            require_count("DbDelete", args, 0)
            alias = self._get_alias(self._current_alias)
            if alias.eof():
                raise AdvPLRuntimeError("DbDelete sem registro corrente")
            if alias.recno() not in self._record_locks.get(self._current_alias, set()):
                raise AdvPLRuntimeError("DbDelete requer bloqueio do registro corrente")
            alias.records[alias.position]["D_E_L_E_T_"] = "*"
            return None

        def b_dbrlock(args):
            if len(args) > 1:
                raise AdvPLRuntimeError("DbRLock espera recno opcional")
            alias = self._get_alias(self._current_alias)
            recno = args[0] if args else alias.position + 1
            if isinstance(recno, bool) or not isinstance(recno, int):
                raise AdvPLRuntimeError("DbRLock espera recno inteiro")
            if not 1 <= recno <= len(alias.records):
                return False
            permitted = self.fixture.get_environment(f"RECLOCK_{self._current_alias}", default=True)
            if not isinstance(permitted, bool):
                raise AdvPLRuntimeError(f"Ambiente RECLOCK_{self._current_alias} deve ser logico")
            if not permitted:
                return False
            self._record_locks.setdefault(self._current_alias, set()).add(recno)
            self._locked_alias = self._current_alias
            return True

        def b_dbrlocklist(args):
            require_count("DbRLockList", args, 0)
            self._get_alias(self._current_alias)
            return sorted(self._record_locks.get(self._current_alias, set()))

        def b_dbunlock(args):
            require_count("DbUnlock", args, 0)
            self._get_alias(self._current_alias)
            self._record_locks.pop(self._current_alias, None)
            if self._locked_alias == self._current_alias:
                self._locked_alias = None
            return None

        def b_dbunlockall(args):
            require_count("DbUnlockAll", args, 0)
            self._record_locks.clear()
            self._locked_alias = None
            return None

        def b_dbsetfilter(args):
            if len(args) > 2 or (args and args[0] is not None and not isinstance(args[0], AdvPLBlock)):
                raise AdvPLRuntimeError("DbSetFilter espera bloco e expressao textual opcional")
            if len(args) == 2 and not isinstance(args[1], str):
                raise AdvPLRuntimeError("DbSetFilter: expressao deve ser texto")
            alias = self._get_alias(self._current_alias)
            alias.filter_block = args[0] if args else None
            alias.filter_text = args[1] if len(args) == 2 and args[0] is not None else ""
            return None

        def b_dbordernickname(args):
            require_count("DbOrderNickname", args, 1)
            alias = self._get_alias(self._current_alias)
            nickname = str(args[0]).upper()
            if nickname not in alias.nicknames:
                raise AdvPLRuntimeError(
                    f"DbOrderNickname: apelido '{args[0]}' nao configurado no fixture"
                )
            alias.set_order(alias.nicknames[nickname])
            return None

        def b_softlock(args):
            require_count("SoftLock", args, 1)
            name = str(args[0]).upper()
            alias = self._get_alias(name)
            if alias.eof():
                return False
            previous = self._current_alias
            self._current_alias = name
            try:
                return b_dbrlock([])
            finally:
                self._current_alias = previous

        def b_dbusearea(args):
            if not 3 <= len(args) <= 6:
                raise AdvPLRuntimeError("DbUseArea espera lNew, cDriver, cName, cAlias e opcoes")
            from sql_runtime import QueryRef
            if isinstance(args[2], QueryRef):
                if len(args) < 4 or not isinstance(args[3], str) or not args[3]:
                    raise AdvPLRuntimeError("DbUseArea com TCGenQry espera o alias do resultado")
                return self._open_query(args[3], args[2].sql, [], [])
            name = args[3] if len(args) >= 4 and args[3] else args[2]
            if not isinstance(name, str) or not name:
                raise AdvPLRuntimeError("DbUseArea espera alias textual")
            name = name.upper()
            if name not in self._aliases:
                raise AdvPLRuntimeError(f"DbUseArea: alias '{name}' nao configurado no fixture")
            if not isinstance(args[0], bool):
                raise AdvPLRuntimeError("DbUseArea espera lNew logico")
            alias = self._aliases[name]
            if not args[0] and self._current_alias in self._aliases and self._current_alias != name:
                b_dbclosearea([])
            alias.closed = False
            alias.go_top()
            self._current_alias = name
            return None

        def b_retsqlname(args):
            require_count("RetSQLName", args, 1)
            return str(args[0])

        def b_xfilial(args):
            if len(args) > 1:
                raise AdvPLRuntimeError("xFilial espera zero ou um alias")
            alias = str(args[0]).upper() if args else self._current_alias
            if not alias:
                raise AdvPLRuntimeError("xFilial sem alias e sem area corrente")
            table = self.fixture.tabelas.get(alias, {})
            records = table.get("registros", []) if isinstance(table, dict) else table
            branch = self.globals.get(self.name_policy.key("CFILANT"))
            branch = self._prepared_branch or (branch if isinstance(branch, str) and branch else "01")
            sharing = str(table.get("compartilhamento", "")).upper() if isinstance(table, dict) else ""
            if sharing == "C":
                return " " * len(branch)
            if sharing == "E":
                return branch
            # Sem compartilhamento declarado: a filial do primeiro registro (tabelas S usam
            # o prefixo sem o S: SC5 -> C5_FILIAL) ou a filial corrente.
            prefix = alias[1:] if len(alias) == 3 and alias.startswith("S") else alias
            for field in (f"{prefix}_FILIAL", f"{alias}_FILIAL"):
                if records and isinstance(records[0], dict) and field in records[0]:
                    return records[0][field]
            return branch

        def b_posicione(args):
            if len(args) != 4:
                raise AdvPLRuntimeError(
                    "Posicione espera alias, ordem, chave e campo"
                )
            alias_name, order, key, field = args
            if not isinstance(alias_name, str) or not alias_name:
                raise AdvPLRuntimeError("Posicione espera alias textual")
            if isinstance(order, bool) or not isinstance(order, (int, float)):
                raise AdvPLRuntimeError("Posicione espera ordem numerica")
            if int(order) != order or int(order) < 1:
                raise AdvPLRuntimeError("Posicione espera ordem inteira positiva")
            if not isinstance(field, str) or not field:
                raise AdvPLRuntimeError("Posicione espera campo textual")

            alias_name = alias_name.upper()
            field = field.upper()
            alias = self._get_alias(alias_name)
            table = self.fixture.tabelas.get(alias_name, {})
            declared_fields = {
                str(item.get("nome", "")).upper()
                for item in table.get("campos", [])
                if isinstance(item, dict)
            } if isinstance(table, dict) else set()
            record_fields = {
                str(name).upper()
                for record in alias.records if isinstance(record, dict)
                for name in record
            }
            if field not in declared_fields | record_fields:
                raise AdvPLRuntimeError(
                    f"Posicione: campo '{field}' nao existe no alias '{alias_name}'"
                )

            previous_alias = self._current_alias
            self._current_alias = alias_name
            try:
                alias.set_order(int(order))
                if not b_dbseek([key]):
                    return ""
                value = alias.field(field)
                return "" if value is None else value
            finally:
                self._current_alias = previous_alias

        def b_prepare_environment(args):
            if len(args) != 2 or not all(isinstance(value, str) and value for value in args):
                raise AdvPLRuntimeError("PREPARE ENVIRONMENT espera EMPRESA e FILIAL como texto nao vazio")
            self._prepared_company, self._prepared_branch = args
            return None

        def b_reset_environment(args):
            require_count("RESET ENVIRONMENT", args, 0)
            self._prepared_company = None
            self._prepared_branch = None
            return None

        def b_alert(args):
            if len(args) != 1 or not isinstance(args[0], str):
                raise AdvPLRuntimeError("Alert espera uma mensagem de texto")
            print(f"[ALERTA] {args[0]}")
            return None

        def b_date(args):
            require_count("Date", args, 0)
            value = self.globals["DDATABASE"]
            if not isinstance(value, AdvPLDate):
                raise AdvPLRuntimeError("DDATABASE deve estar em formato AAAA-MM-DD")
            return value

        def b_embedded_sql(args):
            require_count("BeginSql", args, 4)
            alias, sql, params, columns = args
            if not isinstance(alias, str) or not alias:
                raise AdvPLRuntimeError("BeginSql Alias espera um alias textual")
            return self._open_query(alias, sql, params, columns)

        def b_tcgenqry(args):
            if not args or not isinstance(args[-1], str):
                raise AdvPLRuntimeError("TCGenQry espera o texto da consulta no terceiro argumento")
            from sql_runtime import QueryRef
            return QueryRef(args[-1])

        def b_mpsysopenquery(args):
            if not 2 <= len(args) <= 4 or not isinstance(args[0], str) or not isinstance(args[1], str):
                raise AdvPLRuntimeError("MPSysOpenQuery espera a consulta e o alias")
            columns = []
            if len(args) >= 3 and isinstance(args[2], list):
                columns = [list(item) + [0] * (4 - len(item)) for item in args[2]]
            return self._open_query(args[1], args[0], list(args[3]) if len(args) == 4 and args[3] else [], columns)

        def b_tcsetfield(args):
            if not 3 <= len(args) <= 5:
                raise AdvPLRuntimeError("TCSetField espera alias, campo, tipo, tamanho e decimais")
            from sql_runtime import convert_field
            alias = self._get_alias(str(args[0]).upper())
            field, kind = str(args[1]).upper(), str(args[2]).upper()
            for record in alias.records:
                if field in record:
                    record[field] = convert_field(record[field], kind)
            return None

        def current_fields():
            if not self._current_alias:
                raise AdvPLRuntimeError("Nenhuma area de trabalho selecionada")
            return self._alias_fields(self._current_alias)

        def b_fieldpos(args):
            require_count("FieldPos", args, 1)
            wanted = str(args[0]).upper()
            return next((index for index, field in enumerate(current_fields(), start=1)
                         if field["nome"].upper() == wanted), 0)

        def b_fieldget(args):
            require_count("FieldGet", args, 1)
            fields = current_fields()
            index = int(args[0]) - 1
            if not 0 <= index < len(fields):
                raise AdvPLRuntimeError("FieldGet: campo fora da estrutura")
            return self._get_alias(self._current_alias).field(fields[index]["nome"])

        def b_dbstruct(args):
            require_count("DbStruct", args, 0)
            return [[field["nome"].upper(), str(field.get("tipo", "C")).upper(),
                     int(field.get("tamanho", 0)), int(field.get("decimais", 0))]
                    for field in current_fields()]

        def b_tamsx3(args):
            require_count("TamSX3", args, 1)
            spec = self._field_spec(args[0])
            if spec is None or "tamanho" not in spec:
                raise AdvPLRuntimeError(
                    f"TamSX3: campo '{args[0]}' sem tamanho no mock; declare em 'campos' da tabela "
                    '{"nome": ..., "tipo": ..., "tamanho": ..., "decimais": ...}'
                )
            return [int(spec["tamanho"]), int(spec.get("decimais", 0)), str(spec.get("tipo", "C")).upper()]

        def b_avkey(args):
            require_count("AvKey", args, 2)
            value = args[0]
            spec = self._field_spec(args[1])
            if spec is None or "tamanho" not in spec:
                raise AdvPLRuntimeError(f"AvKey: campo '{args[1]}' sem tamanho no mock")
            if isinstance(value, str):
                return value[:int(spec["tamanho"])].ljust(int(spec["tamanho"]))
            return value

        def b_msexecauto(args):
            if not args or not isinstance(args[0], AdvPLBlock):
                raise AdvPLRuntimeError("MSExecAuto espera um bloco de codigo e os parametros da rotina")
            return self.invoke_block(args[0], list(args[1:]))

        def make_routine(routine):
            def run(args):
                from execauto_runtime import ExecAutoSimulator
                values = [a.get() if isinstance(a, VariableReference) else a for a in args]
                header, items, operation = (values + [None, None, None])[:3]
                errors = ExecAutoSimulator(self).run(routine, header, items or [], operation)
                self._auto_log = list(errors)
                self.assign_existing("LMSERROAUTO", bool(errors))
                if errors:
                    print(f"[EXECAUTO] {routine} recusou: " + " | ".join(errors))
                return None
            return run

        def b_getautogrlog(args):
            require_count("GetAutoGRLog", args, 0)
            log, self._auto_log = self._auto_log, []
            return log

        def b_funname(args):
            if len(args) > 1:
                raise AdvPLRuntimeError("FunName espera no maximo um argumento")
            if self._fun_name is None:
                return str(self.fixture.get_environment("FUNNAME", default=""))
            return self._fun_name

        def b_setfunname(args):
            require_count("SetFunName", args, 1)
            self._fun_name = str(args[0])
            return None

        def b_lockbyname(args):
            if not 1 <= len(args) <= 4:
                raise AdvPLRuntimeError("LockByName espera nome e indicadores de empresa e filial")
            name = str(args[0])
            if name in self._named_locks:
                return False
            self._named_locks.add(name)
            return True

        def b_unlockbyname(args):
            if not 1 <= len(args) <= 4:
                raise AdvPLRuntimeError("UnLockByName espera nome e indicadores de empresa e filial")
            self._named_locks.discard(str(args[0]))
            return None

        def b_fwnoaccent(args):
            require_count("FWNoAccent", args, 1)
            import unicodedata
            value = args[0]
            if not isinstance(value, str):
                return value
            decomposed = unicodedata.normalize("NFD", value)
            return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")

        def b_changequery(args):
            require_count("ChangeQuery", args, 1)
            return args[0]

        def b_getnextalias(args):
            require_count("GetNextAlias", args, 0)
            self._alias_sequence += 1
            return f"TL{self._alias_sequence:04d}"

        def b_fwexecstatement(args):
            require_count("FWExecStatement", args, 0)
            statement = _StatementRuntime()
            self._statements.append(statement)
            return statement

        def b_fwbrowse(args):
            require_count("FWBrowse", args, 0)
            return _BrowseRuntime()

        def b_mvc_object(name, args):
            if name != "FWFORMSTRUCT" and args:
                raise AdvPLRuntimeError(f"{name} nao espera argumentos")
            result = _MvcRuntime(name)
            if name == "FWFORMSTRUCT" and len(args) > 1 and isinstance(args[1], str):
                result.alias = args[1].upper()
            return result

        def b_fwloadmodel(args):
            require_count("FWLoadModel", args, 1)
            return self.call_function("ModelDef", [])

        def b_fwmsgrun(args):
            if len(args) != 4 or not isinstance(args[1], AdvPLBlock):
                raise AdvPLRuntimeError("FWMsgRun espera componente, bloco, titulo e mensagem")
            print(f"[PROGRESSO] {args[2]}: {args[3]}")
            return self.invoke_block(args[1], [])

        def b_processa(args):
            if not 1 <= len(args) <= 4 or not isinstance(args[0], AdvPLBlock):
                raise AdvPLRuntimeError("Processa espera bloco, titulo, mensagem e lAbort opcionais")
            title = args[1] if len(args) > 1 and isinstance(args[1], str) else ""
            message = args[2] if len(args) > 2 and isinstance(args[2], str) else ""
            print(f"[PROGRESSO] {title}: {message}".rstrip(": "))
            return self.invoke_block(args[0], [])

        def b_procregua(args):
            if len(args) > 1:
                raise AdvPLRuntimeError("ProcRegua espera o total de passos")
            return None

        def b_incproc(args):
            if len(args) > 1 or (args and not isinstance(args[0], str)):
                raise AdvPLRuntimeError("IncProc espera mensagem opcional como texto")
            if args and args[0]:
                print(f"[PROGRESSO] {args[0]}")
            return None

        def b_fwuuidv4(args):
            if len(args) > 1 or (args and not isinstance(args[0], bool)):
                raise AdvPLRuntimeError("FWUUIDV4 espera logico opcional")
            return str(uuid.uuid4())

        def b_isblind(args):
            require_count("IsBlind", args, 0)
            return self.blind

        def b_aviso(args):
            if not 3 <= len(args) <= 6 or not isinstance(args[0], str) \
                    or not isinstance(args[1], str) or not isinstance(args[2], list) \
                    or not args[2] or not all(isinstance(item, str) for item in args[2]):
                raise AdvPLRuntimeError(
                    "Aviso espera titulo, mensagem e array de botoes (texto)"
                )
            print(f"[AVISO] {args[0]}: {args[1]} {args[2]}")
            call_key = ("AVISO", _format_advpl_arguments(args[:3]))
            occurrence = self._prw_function_calls.get(call_key, 0) + 1
            self._prw_function_calls[call_key] = occurrence
            choice = self.fixture.get_prw_function_result(
                self.source_name, "Aviso", args[:3], occurrence=occurrence,
            )
            if isinstance(choice, bool) or not isinstance(choice, int) \
                    or not 1 <= choice <= len(args[2]):
                raise AdvPLRuntimeError(
                    f"Aviso: retorno simulado deve ser o numero do botao (1 a {len(args[2])})"
                )
            return choice

        def b_indexkey(args):
            if len(args) > 1:
                raise AdvPLRuntimeError("IndexKey espera no maximo a ordem")
            alias = self._get_alias(self._current_alias)
            order = int(args[0]) if args and args[0] is not None else (alias.order or 0)
            if order == 0:
                return ""
            fields = alias.indices.get(order)
            if fields is None:
                return f"INDEX_{order}"
            return "+".join(fields)

        def current_area():
            return self._get_alias(self._current_alias)

        def b_deleted(args):
            require_count("Deleted", args, 0)
            return current_area().deleted()

        def b_recno(args):
            require_count("RecNo", args, 0)
            return current_area().recno()

        def b_dbfilter(args):
            require_count("DbFilter", args, 0)
            alias = current_area()
            if alias.filter_block is None:
                return ""
            return alias.filter_text or "<bloco>"

        def b_dbclearfilter(args):
            require_count("DbClearFilter", args, 0)
            alias = current_area()
            alias.filter_block, alias.filter_text = None, ""
            return None

        def b_fieldput(args):
            require_count("FieldPut", args, 2)
            alias = current_area()
            fields = self._alias_fields(self._current_alias)
            index = int(args[0]) - 1
            if not 0 <= index < len(fields):
                raise AdvPLRuntimeError("FieldPut: campo fora da estrutura")
            if alias.eof():
                raise AdvPLRuntimeError("FieldPut sem registro corrente")
            if alias.recno() not in self._record_locks.get(self._current_alias, set()):
                raise AdvPLRuntimeError(
                    f"FieldPut em '{fields[index]['nome']}' requer RecLock em '{self._current_alias}'")
            alias.records[alias.position][fields[index]["nome"].upper()] = args[1]
            return args[1]

        def b_bof(args):
            require_count("Bof", args, 0)
            return current_area().position < 0

        def b_lastrec(args):
            require_count("LastRec", args, 0)
            return len(current_area().records)

        def b_fcount(args):
            require_count("FCount", args, 0)
            return len(self._alias_fields(self._current_alias))

        def b_fieldname(args):
            require_count("FieldName", args, 1)
            fields = self._alias_fields(self._current_alias)
            index = int(args[0]) - 1
            return fields[index]["nome"].upper() if 0 <= index < len(fields) else ""

        def b_alias(args):
            if len(args) > 1:
                raise AdvPLRuntimeError("Alias espera no maximo o numero da area")
            return self._current_alias or ""

        def b_indexord(args):
            require_count("IndexOrd", args, 0)
            return current_area().order or 0

        def b_in_alias(args):
            require_count("TestLabInAlias", args, 2)
            name = str(args[0]).upper()
            self._get_alias(name)
            previous = self._current_alias
            self._current_alias = name
            try:
                return self.invoke_block(args[1], [])
            finally:
                alias = self._aliases.get(name)
                if not (previous == name and alias is not None and alias.closed):
                    self._current_alias = previous

        def b_brwlegenda(args):
            if len(args) != 3:
                raise AdvPLRuntimeError("BrwLegenda espera titulo, subtitulo e legendas")
            print(f"[LEGENDA] {args[0]}: {args[1]}")

        def b_alias_call(args):
            if len(args) > 2:
                # Com argumentos: mesmo tratamento do alias fixo, ALIAS->(Metodo(args)).
                return b_static_alias_call([str(args[0]).upper(), *args[1:]])
            require_count("TestLabAliasCall", args, 2)
            name = str(args[0]).upper()
            self._get_alias(name)
            method = str(args[1]).upper()
            if method in builtins:
                previous = self._current_alias
                self._current_alias = name
                try:
                    return builtins[method]([])
                finally:
                    if method != "DBCLOSEAREA" or previous != name:
                        self._current_alias = previous
            raise AdvPLRuntimeError(f"Metodo de alias '{args[1]}' nao suportado")

        def b_alias_field(args):
            require_count("TestLabAliasField", args, 2)
            return self._get_alias(args[0]).field(args[1])

        def b_static_alias_call(args):
            if len(args) < 2:
                raise AdvPLRuntimeError(
                    "TestLabStaticAliasCall espera alias e metodo"
                )
            alias = self._get_alias(args[0])
            method = str(args[1]).upper()
            method_args = args[2:]
            if method in {"DBGOTO", "DBGOTOP", "DBGOBOTTOM", "DBGOBOTTON",
                          "DBSEEK", "MSSEEK", "DBSKIP", "DBSETORDER", "DBSETFILTER",
                          "DBDELETE", "DBRLOCK", "DBRLOCKLIST", "DBUNLOCK",
                          "DBCOMMIT", "DBORDERNICKNAME", "DBCLOSEAREA", "EOF",
                          "RESTAREA", "FWRESTAREA", "FIELDPOS", "FIELDGET", "DBSTRUCT", "RECLOCK"}:
                previous = self._current_alias
                self._current_alias = str(args[0]).upper()
                try:
                    return builtins[method](method_args)
                finally:
                    if method != "DBCLOSEAREA" or previous != str(args[0]).upper():
                        self._current_alias = previous
            if method in {"GETAREA", "FWGETAREA"}:
                require_count(args[1], method_args, 0)
                return [str(args[0]).upper(), alias.position]
            if method == "DBSETORDER":
                require_count("DbSetOrder", method_args, 1)
                alias.set_order(method_args[0])
                return None
            if method == "INDEXKEY":
                require_count("IndexKey", method_args, 1)
                return f"INDEX_{method_args[0]}"
            if method == "DBSEEK":
                require_count("DbSeek", method_args, 1)
                return alias.seek(method_args[0])
            if method == "EOF":
                require_count("Eof", method_args, 0)
                return alias.eof()
            if method == "DELETED":
                require_count("Deleted", method_args, 0)
                return alias.deleted()
            if method == "DBSKIP":
                require_count("DbSkip", method_args, 0)
                alias.skip()
                return None
            if method == "MSUNLOCK":
                require_count("MsUnlock", method_args, 0)
                self._locked_alias = None
                return None
            raise AdvPLRuntimeError(
                f"Metodo de alias estatico '{args[1]}' nao suportado"
            )

        def b_begin_transaction(args):
            require_count("Begin Transaction", args, 0)
            self.begin_transaction()

        def b_disarm_transaction(args):
            require_count("DisarmTransaction", args, 0)
            if self._transaction_depth == 0:
                raise AdvPLRuntimeError("DisarmTransaction sem transacao")
            if self._transaction_snapshot is not None:
                self._aliases = self._transaction_snapshot
                self._transaction_snapshot = None
            self._transaction_broken = True

        def b_end_transaction(args):
            require_count("End Transaction", args, 0)
            self.end_transaction()

        def b_intransact(args):
            require_count("InTransact", args, 0)
            return self._transaction_depth > 0

        def b_fwinttsbreak(args):
            require_count("FwInTTSBreak", args, 0)
            return self._transaction_broken

        def b_time(args):
            require_count("Time", args, 0)
            value = self.fixture.get_environment("TIME", default="00:00:00")
            if not isinstance(value, str):
                raise AdvPLRuntimeError("Ambiente TIME deve ser texto")
            return value

        def b_fcreate(args):
            require_count("FCreate", args, 1)
            if not isinstance(args[0], str):
                raise AdvPLRuntimeError("FCreate espera o caminho como texto")
            self._file_sequence += 1
            handle = self._file_sequence
            # FCreate cria a pasta se faltar: o mock de quem so grava nao precisa declara-la
            from virtual_files import _parent
            self._fs.make_dir(_parent(args[0]))
            self._fs.write(args[0], "")
            self._file_handles[handle] = args[0]
            return handle

        def b_fwrite(args):
            require_count("FWrite", args, 2)
            handle = int(args[0])
            path = self._file_handles.get(handle)
            if path is None:
                raise AdvPLRuntimeError(f"FWrite: handle {handle} nao esta aberto")
            text = str(args[1])
            self._fs.append(path, text)
            return len(text)

        def b_fclose(args):
            require_count("FClose", args, 1)
            handle = int(args[0])
            if handle not in self._file_handles:
                raise AdvPLRuntimeError(f"FClose: handle {handle} nao esta aberto")
            del self._file_handles[handle]
            return 0

        builtins["GETMV"] = b_getmv
        builtins["SUPERGETMV"] = b_supergetmv
        builtins["CHKFILE"] = b_chkfile
        builtins["TESTLABCONTAINS"] = b_contains
        builtins["TMAILMANAGER"] = b_tmail_manager
        builtins["TMAILMESSAGE"] = b_tmail_message
        builtins["MSGALERT"] = b_msgalert
        builtins["MSGINFO"] = b_msginfo
        builtins["MSGSTOP"] = b_msgstop
        builtins["MSGYESNO"] = b_msgyesno
        builtins["TESTLABMSDIALOG"] = b_testlab_msdialog
        builtins["TESTLABNOOP"] = b_testlab_noop
        builtins["TESTLABACTIVATEDIALOG"] = b_testlab_activate_dialog
        builtins["GETAREA"] = b_getarea
        builtins["RESTAREA"] = b_restarea
        builtins["SELECT"] = b_select
        builtins["DBSELECTAREA"] = b_dbselectarea
        builtins["DBSETORDER"] = b_dbsetorder
        builtins["DBSEEK"] = b_dbseek
        builtins["MSSEEK"] = b_dbseek
        builtins["EOF"] = b_eof
        builtins["DBSKIP"] = b_dbskip
        builtins["DBGOTO"] = b_dbgoto
        builtins["DBGOTOP"] = b_dbgotop
        builtins["DBGOBOTTOM"] = b_dbgobottom
        builtins["DBGOBOTTON"] = b_dbgobottom
        builtins["DBCLOSEAREA"] = b_dbclosearea
        builtins["DBCOMMIT"] = b_dbcommit
        builtins["DBCOMMITALL"] = b_dbcommitall
        builtins["DBDELETE"] = b_dbdelete
        builtins["DBRLOCK"] = b_dbrlock
        builtins["RLOCK"] = b_dbrlock
        builtins["SOFTLOCK"] = b_softlock
        builtins["DBRLOCKLIST"] = b_dbrlocklist
        builtins["DBUNLOCK"] = b_dbunlock
        builtins["UNLOCK"] = b_dbunlock
        builtins["DBUNLOCKALL"] = b_dbunlockall
        builtins["DBSETFILTER"] = b_dbsetfilter
        builtins["DBORDERNICKNAME"] = b_dbordernickname
        builtins["DBUSEAREA"] = b_dbusearea
        builtins["TESTLABEMBEDDEDSQL"] = b_embedded_sql
        builtins["GETNEWPAR"] = b_getnewpar
        builtins["FWISINCALLSTACK"] = b_fwisincallstack
        builtins["GETSX3CACHE"] = b_getsx3cache
        builtins["X3OBRIGAT"] = b_x3obrigat
        builtins["INTRANSACT"] = b_intransact
        builtins["FWINTTSBREAK"] = b_fwinttsbreak
        builtins["MSEXECAUTO"] = b_msexecauto
        from execauto_runtime import ROUTINES
        for routine in ROUTINES:
            builtins[routine] = make_routine(routine)
        builtins["GETAUTOGRLOG"] = b_getautogrlog
        builtins["FUNNAME"] = b_funname
        builtins["SETFUNNAME"] = b_setfunname
        builtins["LOCKBYNAME"] = b_lockbyname
        builtins["UNLOCKBYNAME"] = b_unlockbyname
        builtins["FWNOACCENT"] = b_fwnoaccent
        builtins["FWSM0UTIL"] = lambda args: _SM0UtilRuntime(self)
        builtins["FIELDPOS"] = b_fieldpos
        builtins["FIELDGET"] = b_fieldget
        builtins["DBSTRUCT"] = b_dbstruct
        builtins["TAMSX3"] = b_tamsx3
        builtins["AVKEY"] = b_avkey
        builtins["TCGENQRY"] = b_tcgenqry
        builtins["MPSYSOPENQUERY"] = b_mpsysopenquery
        builtins["TCSETFIELD"] = b_tcsetfield
        builtins["RECLOCK"] = b_reclock
        builtins["GETSXENUM"] = b_getsxenum
        builtins["MSUNLOCK"] = b_msunlock
        builtins["RETSQLNAME"] = b_retsqlname
        builtins["XFILIAL"] = b_xfilial
        builtins["POSICIONE"] = b_posicione
        builtins["TESTLABPREPAREENVIRONMENT"] = b_prepare_environment
        builtins["TESTLABRESETENVIRONMENT"] = b_reset_environment
        builtins["ALERT"] = b_alert
        builtins["DATE"] = b_date
        builtins["CHANGEQUERY"] = b_changequery
        builtins["GETNEXTALIAS"] = b_getnextalias
        builtins["FWEXECSTATEMENT"] = b_fwexecstatement
        builtins["FWBROWSE"] = b_fwbrowse
        builtins["FWMBROWSE"] = b_fwbrowse
        from rest_runtime import FWRestClient
        builtins["FWREST"] = lambda args: FWRestClient(self)
        builtins["FWFORMSTRUCT"] = lambda args: b_mvc_object("FWFORMSTRUCT", args)
        builtins["MPFORMMODEL"] = lambda args: b_mvc_object("MPFORMMODEL", args)
        builtins["FWFORMVIEW"] = lambda args: b_mvc_object("FWFORMVIEW", args)
        builtins["FWLOADMODEL"] = b_fwloadmodel
        builtins["FWMSGRUN"] = b_fwmsgrun
        builtins["PROCESSA"] = b_processa
        builtins["PROCREGUA"] = b_procregua
        builtins["INCPROC"] = b_incproc
        builtins["FWGETAREA"] = b_getarea
        builtins["FWRESTAREA"] = b_restarea
        builtins["FWUUIDV4"] = b_fwuuidv4
        builtins["ISBLIND"] = b_isblind
        builtins["AVISO"] = b_aviso
        builtins["INDEXKEY"] = b_indexkey
        for _name, _function in {
            "DELETED": b_deleted, "RECNO": b_recno, "DBFILTER": b_dbfilter,
            "DBCLEARFILTER": b_dbclearfilter, "FIELDPUT": b_fieldput, "BOF": b_bof,
            "LASTREC": b_lastrec, "RECCOUNT": b_lastrec, "FCOUNT": b_fcount,
            "FIELDNAME": b_fieldname, "ALIAS": b_alias, "INDEXORD": b_indexord,
            "TESTLABINALIAS": b_in_alias,
        }.items():
            builtins[_name] = _function
        builtins["BRWLEGENDA"] = b_brwlegenda
        builtins["TESTLABALIASCALL"] = b_alias_call
        builtins["TESTLABALIASFIELD"] = b_alias_field
        builtins["TESTLABSTATICALIASCALL"] = b_static_alias_call
        builtins["TESTLABBEGINTRANSACTION"] = b_begin_transaction
        builtins["DISARMTRANSACTION"] = b_disarm_transaction
        builtins["TESTLABENDTRANSACTION"] = b_end_transaction
        builtins["TIME"] = b_time
        from virtual_files import build_file_builtins
        from xml_runtime import build_xml_builtins
        builtins.update(build_file_builtins(self, self._fs))
        builtins.update(build_xml_builtins())
        from ui_runtime import build_ui_builtins
        builtins.update(build_ui_builtins(self))

        def alert(kind):
            def b_alert(args):
                # FWAlertInfo/Warning/Error/Success(cMensagem, [cTitulo]): mensagem no terminal
                title = f" {args[1]}:" if len(args) > 1 and isinstance(args[1], str) else ""
                print(f"[{kind}]{title} {args[0] if args else ''}")
                return None
            return b_alert

        for name, kind in (("FWALERTINFO", "INFO"), ("FWALERTWARNING", "ALERTA"),
                           ("FWALERTERROR", "ERRO"), ("FWALERTSUCCESS", "SUCESSO")):
            builtins[name] = alert(kind)

        def b_findfunction(args):
            require_count("FindFunction", args, 1)
            name = str(args[0]).strip().upper()
            key = self.name_policy.key(name)
            return (key in self.functions or key in self.user_functions or name in builtins
                    or (name.startswith("U_") and self.name_policy.key(name[2:]) in self.functions))

        builtins["FINDFUNCTION"] = b_findfunction
        def b_fwloadsm0(args):
            # Uma linha por registro da SM0 do mock, com as 24 posicoes de fwcommand.ch
            # (SM0_SIZEARRAY): 1 SM0_GRPEMP (M0_CODIGO), 2 SM0_CODFIL (M0_CODFIL), 6 SM0_NOME
            # (M0_NOME), 7 SM0_NOMRED (M0_FILIAL), 12 SM0_RECNO, 17 SM0_NOMECOM (M0_NOMECOM) e
            # 18 SM0_CGC (M0_CGC). Gestao de empresas, leiautes e acesso do usuario nao sao
            # simulados: as demais posicoes ficam vazias.
            table = self.fixture.tabelas.get("SM0", {})
            records = table.get("registros", []) if isinstance(table, dict) else table
            rows = []
            for recno, record in enumerate(records, start=1):
                row = [""] * 24
                for position, field in ((1, "M0_CODIGO"), (2, "M0_CODFIL"), (6, "M0_NOME"),
                                        (7, "M0_FILIAL"), (17, "M0_NOMECOM"), (18, "M0_CGC")):
                    row[position - 1] = record.get(field, "")
                row[11] = recno
                rows.append(row)
            return rows

        builtins["FWLOADSM0"] = b_fwloadsm0
        builtins["FWXFILIAL"] = builtins["XFILIAL"]
        builtins["FWTAMSX3"] = builtins["TAMSX3"]
        builtins["FCREATE"] = b_fcreate
        builtins["FWRITE"] = b_fwrite
        builtins["FCLOSE"] = b_fclose
        return builtins


def _format_advpl_arguments(args):
    def format_value(value):
        if isinstance(value, str):
            return "'" + value.replace("'", "''") + "'"
        if isinstance(value, bool):
            return ".T." if value else ".F."
        if value is None:
            return "NIL"
        return str(value)

    return ", ".join(format_value(value) for value in args)


_DEFINE_MSDIALOG = re.compile(
    r"^(?P<indent>\s*)DEFINE\s+MSDIALOG\s+\w+\s+TITLE\s+"
    r"(?P<title>.+?)\s+FROM\s+.+$",
    re.IGNORECASE,
)
# "@ 10, 20 SAY ..." e controle de tela; "@Post(...)" e anotacao TLPP.
_UI_CONTROL = re.compile(r"^\s*@(?!\s*[A-Za-z_]\w*\s*\()")
_ACTIVATE_DIALOG = re.compile(r"^\s*ACTIVATE\s+DIALOG\b", re.IGNORECASE)
_ACTIVATE_MSDIALOG = re.compile(r"^\s*ACTIVATE\s+MSDIALOG\b", re.IGNORECASE)
_BEGIN_TRANSACTION = re.compile(r"^\s*BEGIN\s+TRANSACTION\s*$", re.IGNORECASE)
_END_TRANSACTION = re.compile(r"^\s*END\s+TRANSACTION\s*$", re.IGNORECASE)
_PREPARE_ENVIRONMENT = re.compile(
    r"^(?P<indent>\s*)PREPARE\s+ENVIRONMENT\s+EMPRESA\s+"
    r"(?P<company>'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|[A-Za-z_]\w*)\s+"
    r"FILIAL\s+(?P<branch>'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|[A-Za-z_]\w*)\s*$",
    re.IGNORECASE,
)
_RESET_ENVIRONMENT = re.compile(r"^\s*RESET\s+ENVIRONMENT\s*$", re.IGNORECASE)
_ADD_OPTION = re.compile(
    r"^(?P<indent>\s*)ADD\s+OPTION\s+(?P<menu>\w+)\s+"
    r"TITLE\s+(?P<title>'(?:[^']|'')*')\s+"
    r"ACTION\s+(?P<action>'(?:[^']|'')*')\s+"
    r"OPERATION\s+(?P<operation>\d+)\s+ACCESS\s+(?P<access>\d+)\s*$",
    re.IGNORECASE,
)
_ALIAS_CALL = re.compile(
    r"\(\s*(?P<alias>[A-Za-z_]\w*)\s*\)\s*->\s*"
    r"\(\s*(?P<method>[A-Za-z_]\w*)\s*\(\s*\)\s*\)"
)
_ALIAS_FIELD = re.compile(
    r"\(\s*(?P<alias>[A-Za-z_]\w*)\s*\)\s*->\s*(?P<field>[A-Za-z_]\w*)"
)
_ALIAS_EXPRESSION_START = re.compile(
    r"(?:(?<![\w.>:])(?P<static>[A-Za-z_]\w*)|\(\s*(?P<dynamic>[A-Za-z_]\w*)\s*\))\s*->\s*\("
)


def _closing_paren(text, open_index):
    """Indice do ')' que fecha o '(' em open_index, ignorando strings."""
    depth, index = 0, open_index
    while index < len(text):
        char = text[index]
        if char in "\"'":
            end = text.find(char, index + 1)
            if end == -1:
                return -1
            index = end
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return -1


def _rewrite_dynamic_alias_calls(line):
    """ALIAS->(expr) e (cAlias)->(expr) viram TestLabInAlias(alias, {|| expr}): como no
    AdvPL, a expressao inteira (inclusive argumentos e chamadas aninhadas, como
    FieldGet(FieldPos(x))) e avaliada com o alias selecionado e a area anterior volta."""
    result, position = [], 0
    while True:
        match = _ALIAS_EXPRESSION_START.search(line, position)
        if not match:
            result.append(line[position:])
            return "".join(result)
        open_index = match.end() - 1
        close_index = _closing_paren(line, open_index)
        if close_index == -1:
            result.append(line[position:])
            return "".join(result)
        inner = _rewrite_dynamic_alias_calls(line[open_index + 1:close_index].strip())
        alias = f"'{match.group('static')}'" if match.group("static") else match.group("dynamic")
        result.append(f"{line[position:match.start()]}TestLabInAlias({alias}, {{|| {inner}}})")
        position = close_index + 1
_STATIC_ALIAS_CALL = re.compile(
    r"\b(?P<alias>[A-Za-z_]\w*)\s*->\s*\(\s*"
    r"(?P<method>[A-Za-z_]\w*)\s*\((?P<args>.*?)\)\s*\)"
)
_STATIC_ALIAS_FIELD = re.compile(
    r"\b(?P<alias>[A-Za-z_]\w*)\s*->\s*(?P<field>[A-Za-z_]\w*)"
)
_POST_INCREMENT = re.compile(r"\b(?P<name>[A-Za-z_]\w*)\s*\+\+")
_CONTAINS = re.compile(
    r"\b(?P<left>[A-Za-z_]\w*)\s+\$\s+"
    r"(?P<right>'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\")"
)
_MULTI_INDEX = re.compile(
    r"\b(?P<array>[A-Za-z_]\w*)\[\s*(?P<first>[A-Za-z_]\w*|\d+)\s*,\s*"
    r"(?P<second>[A-Za-z_]\w*|\d+)\s*\]"
)


def _replace_advpl_operators(line):
    result = []
    quote = None
    index = 0
    while index < len(line):
        char = line[index]
        if quote:
            result.append(char)
            if char == quote:
                if index + 1 < len(line) and line[index + 1] == quote:
                    result.append(line[index + 1])
                    index += 1
                else:
                    quote = None
        elif char in ("'", '"'):
            quote = char
            result.append(char)
        elif char == "!" and not (
            index + 1 < len(line) and line[index + 1] == "="
        ):
            result.append(".NOT.")
        else:
            result.append(char)
        index += 1
    return "".join(result)


def _adapt_advpl_line(line):
    while re.search(r",\s*,", line):
        line = re.sub(r",\s*,", ", NIL,", line)
    # If(cond, a, b) no meio de uma expressao e a funcao IIf; no inicio da
    # linha, "If (cond)" e o comando If.
    line = re.sub(
        r"\bIf\s*\(",
        lambda match: match.group(0) if not line[:match.start()].strip() else "IIf(",
        line,
        flags=re.IGNORECASE,
    )
    line = _MULTI_INDEX.sub(
        lambda match: (
            f"{match.group('array')}[{match.group('first')}]"
            f"[{match.group('second')}]"
        ),
        line,
    )
    line = _CONTAINS.sub(
        lambda match: (
            f"TestLabContains({match.group('left')}, {match.group('right')})"
        ),
        line,
    )
    line = _rewrite_dynamic_alias_calls(line)
    line = _ALIAS_FIELD.sub(
        lambda match: (
            f"TestLabAliasField({match.group('alias')}, "
            f"'{match.group('field')}')"
        ),
        line,
    )
    line = _STATIC_ALIAS_FIELD.sub(
        lambda match: (
            f"TestLabAliasField('{match.group('alias')}', "
            f"'{match.group('field')}')"
        ),
        line,
    )
    line = _POST_INCREMENT.sub(r"\g<name> += 1", line)
    return _replace_advpl_operators(line)


def adapt_headless_ui(source):
    from sql_runtime import _BEGIN as _BEGIN_SQL, adapt_begin_sql
    lines = []
    source_lines = source.splitlines()
    index = 0
    while index < len(source_lines):
        line = source_lines[index]
        if _BEGIN_SQL.match(line):
            generated, index = adapt_begin_sql(source_lines, index)
            lines.extend(generated)
            continue
        dialog = _DEFINE_MSDIALOG.match(line)
        option = _ADD_OPTION.match(line)
        if re.match(r"^\s*DEFINE\s+MSDIALOG\b", line, re.IGNORECASE):
            title_line = line
            if line.rstrip().endswith(";") and index + 1 < len(source_lines):
                title_line = line.rstrip()[:-1] + " " + source_lines[index + 1]
            dialog = _DEFINE_MSDIALOG.match(title_line)
        if dialog:
            lines.append(
                f"{dialog.group('indent')}TestLabMSDialog("
                f"{_adapt_advpl_line(dialog.group('title'))})"
            )
            if title_line != line:
                lines.append("")
                index += 1
        elif option:
            lines.append(
                f"{option.group('indent')}AAdd({option.group('menu')}, "
                f"{{{option.group('title')}, {option.group('action')}, "
                f"{option.group('operation')}, {option.group('access')}}})"
            )
        elif _UI_CONTROL.match(line):
            indent = line[: len(line) - len(line.lstrip())]
            lines.append(f"{indent}TestLabNoOp()")
            while line.rstrip().endswith(";") and index + 1 < len(source_lines):
                index += 1
                line = source_lines[index]
                lines.append("")
        elif _ACTIVATE_DIALOG.match(line) or _ACTIVATE_MSDIALOG.match(line):
            indent = line[: len(line) - len(line.lstrip())]
            lines.append(f"{indent}TestLabActivateDialog()")
        elif environment := _PREPARE_ENVIRONMENT.match(line):
            lines.append(
                f"{environment.group('indent')}TestLabPrepareEnvironment("
                f"{environment.group('company')}, {environment.group('branch')})"
            )
        elif _RESET_ENVIRONMENT.match(line):
            lines.append(f"{line[:len(line) - len(line.lstrip())]}TestLabResetEnvironment()")
        else:
            lines.append(_adapt_advpl_line(line))
        index += 1
    return "\n".join(lines)


def prepare_source(source):
    # O preprocess do LivrePL deixa as linhas de diretiva vazias: os numeros de linha
    # continuam os do fonte original.
    return adapt_headless_ui(preprocess(source))


def compile_sources(source_units, fixture=None, name_profile="modern"):
    fixture = fixture or Fixture()
    parsed_units = []
    for source_name, source in source_units:
        try:
            program = parse_source(prepare_source(source))
        except (ParseError, LexError) as exc:
            raise SourceUnitError(source_name, source, exc) from exc
        for declaration in (*program.functions, *program.methods):
            declaration.source_path = str(source_name)
        parsed_units.append((source_name, source, program))

    combined = Program(
        [function for _, _, program in parsed_units for function in program.functions],
        [class_ for _, _, program in parsed_units for class_ in program.classes],
        [method for _, _, program in parsed_units for method in program.methods],
        {str(name): program.file_statics for name, _, program in parsed_units},
    )
    supported_runtime = FixtureInterpreter(
        combined, fixture=fixture, name_profile=name_profile
    )
    allowed_functions = set(supported_runtime.builtins) | set(fixture.funcoes)
    allowed_functions.update(
        function.name.upper() for function in combined.functions
        if function.kind != "STATIC"
    )
    allowed_functions.update(
        f"U_{function.name.upper()}" for function in combined.functions
        if function.kind == "USER"
    )
    allowed_functions.update(class_.name.upper() for class_ in combined.classes)
    allowed_globals = set(supported_runtime.globals) | set(supported_runtime._full_names)
    for alias_name, table in fixture.tabelas.items():
        if isinstance(table, dict):
            allowed_globals.update(
                field["nome"].upper() for field in table.get("campos", [])
                if "nome" in field
            )
    from rest_runtime import rest_endpoints
    rest_endpoints(combined.functions)
    declared_privates = private_names(combined)
    user_functions = {
        function.name for function in combined.functions
        if function.kind == "USER"
    }
    for source_name, source, program in parsed_units:
        inaccessible_statics = {
            supported_runtime.name_policy.key(function.name): Path(other_name).name
            for other_name, _, other_program in parsed_units
            if other_name != source_name
            for function in other_program.functions
            if function.kind == "STATIC"
        }
        try:
            validate_program(
                program,
                source,
                allowed_globals=allowed_globals,
                allowed_functions=allowed_functions,
                allowed_privates=declared_privates,
                inaccessible_statics=inaccessible_statics,
                name_profile=name_profile,
            )
            validate_mvc_metadata(
                program, source, fixture, user_functions,
                name_profile=name_profile,
            )
        except SemanticError as exc:
            raise SourceUnitError(source_name, source, exc) from exc
    return combined


def compile_source(source, fixture=None, name_profile="modern"):
    try:
        return compile_sources(
            [("<memoria>", source)], fixture=fixture, name_profile=name_profile
        )
    except SourceUnitError as exc:
        raise exc.original from exc


def build_interpreter(
    source,
    fixture=None,
    entry="MAIN",
    source_name="<memoria>",
    name_profile="modern",
):
    fixture = fixture or Fixture()
    program = compile_source(source, fixture=fixture, name_profile=name_profile)
    return FixtureInterpreter(
        program,
        fixture=fixture,
        source_name=source_name,
        entry_name=entry,
        name_profile=name_profile,
    )


def build_interpreter_sources(
    source_units,
    fixture=None,
    entry="MAIN",
    source_name="<memoria>",
    name_profile="modern",
):
    fixture = fixture or Fixture()
    program = compile_sources(
        source_units, fixture=fixture, name_profile=name_profile
    )
    return FixtureInterpreter(
        program,
        fixture=fixture,
        source_name=source_name,
        entry_name=entry,
        name_profile=name_profile,
    )


def run_source(source, fixture=None, entry="MAIN", args=None,
               source_name="<memoria>", name_profile="modern"):
    interpreter = build_interpreter(
        source,
        fixture=fixture,
        entry=entry,
        source_name=source_name,
        name_profile=name_profile,
    )
    return interpreter.run(entry, args)


def run_sources(
    source_units,
    fixture=None,
    entry="MAIN",
    args=None,
    source_name="<memoria>",
    name_profile="modern",
    mvc_case=None,
    state_path=None,
    preview=False,
    api_case=None,
):
    if preview and (state_path is not None or mvc_case is not None):
        raise FixtureError("Preview nao aceita persistencia ou cenario MVC")
    if api_case is not None and (preview or mvc_case is not None):
        raise FixtureError("Cenario API nao combina com preview ou cenario MVC")
    interpreter = build_interpreter_sources(
        source_units,
        fixture=fixture,
        entry=entry,
        source_name=source_name,
        name_profile=name_profile,
    )
    if state_path is not None:
        for alias, records in load_state(state_path, interpreter.fixture.tabelas).items():
            interpreter._aliases[alias].records = [
                interpreter._aliases[alias].hydrate_record(record) for record in records
            ]
            interpreter._aliases[alias].position = 0
        initial_records = {
            alias: copy.deepcopy(interpreter._aliases[alias].records)
            for alias in interpreter.fixture.tabelas
        }
    if mvc_case is not None:
        if mvc_case not in interpreter.fixture.cenarios_mvc:
            raise FixtureError(f"Cenario MVC '{mvc_case}' nao encontrado na fixture")
        interpreter.mvc_case = interpreter.fixture.cenarios_mvc[mvc_case]
    interpreter.preview = preview
    if api_case is not None:
        from rest_runtime import run_api_case
        if api_case not in interpreter.fixture.cenarios_api:
            names = ", ".join(interpreter.fixture.cenarios_api) or "nenhum"
            raise FixtureError(
                f"Cenario API '{api_case}' nao encontrado na fixture (disponiveis: {names})"
            )
        result = run_api_case(interpreter, interpreter.fixture.cenarios_api[api_case])
        _save_state(interpreter, state_path, initial_records if state_path else None)
        return result
    try:
        result = interpreter.run(entry, args)
        for path, status in interpreter.file_changes():
            print(f"[ARQUIVO] {status}: {path}")
    except PreviewComplete:
        if not preview:
            raise
        return interpreter.preview_result
    if preview:
        raise FixtureError('Preview: a entrada nao ativou um browse')
    if mvc_case is not None:
        if interpreter.mvc_result is None:
            raise FixtureError(f"Cenario MVC '{mvc_case}' nao foi executado: entrada nao ativou browse")
        result = interpreter.mvc_result
    _save_state(interpreter, state_path, initial_records if state_path else None)
    return result


def _save_state(interpreter, state_path, initial_records):
    if state_path is None:
        return
    final_records = {
        alias: interpreter._aliases[alias].records
        for alias in interpreter.fixture.tabelas
    }
    if final_records != initial_records:
        save_state(state_path, final_records)


def run_file(source_path, fixture_path, entry="MAIN", args=None,
             name_profile="modern"):
    source_file = Path(source_path)
    with source_file.open(encoding="utf-8", errors="replace") as advpl_file:
        source = advpl_file.read()
    fixture = Fixture.from_file(fixture_path)
    return run_source(
        source,
        fixture=fixture,
        entry=entry,
        args=args,
        source_name=source_file,
        name_profile=name_profile,
    )
