# execauto_runtime.py
# Simulacao de rotinas automaticas (MSExecAuto) sobre as tabelas do mock.
#
# MATA410 (pedido de venda): grava SC5 (cabecalho) e SC6 (itens) em memoria, como a
# rotina faria no banco, para que as consultas seguintes (SQL, DbSeek) encontrem o
# pedido. Operacoes: 3 inclusao, 4 alteracao, 5 exclusao. Itens com
# {"LINPOS", "C6_ITEM", chave} alteram o item existente e {"AUTDELETA", "S"} o exclui.
#
# A simulacao confere o que o mock permite conferir: campos do dicionario ("campos" de
# SC5/SC6, quando declarados) e cadastros relacionados presentes no mock (SA1 cliente,
# SB1 produto, SF4 TES, SE4 condicao). Regras de negocio, gatilhos e calculos fiscais da
# MATA410 real nao sao reproduzidos.
#
# Para forcar recusa: "funcoes": [{"MATA410": {"erro": ["mensagem 1", "mensagem 2"]}}]
# Com erro, lMsErroAuto fica .T. e GetAutoGRLog() devolve as mensagens.

if __package__:
    from .interpreter import AdvPLRuntimeError
else:
    from interpreter import AdvPLRuntimeError


ROUTINES = {
    "MATA410": {"header": "SC5", "items": "SC6", "number": "C5_NUM", "item_number": "C6_NUM",
                "item_key": "C6_ITEM", "description": "pedido de venda"},
}

_RELATED = {
    "C5_CLIENTE": ("SA1", ("A1_COD",), "C5_LOJACLI", "A1_LOJA", "cliente"),
    "C5_CLIENT": ("SA1", ("A1_COD",), "C5_LOJAENT", "A1_LOJA", "cliente de entrega"),
    "C5_CONDPAG": ("SE4", ("E4_CODIGO",), None, None, "condicao de pagamento"),
    "C6_PRODUTO": ("SB1", ("B1_COD",), None, None, "produto"),
    "C6_TES": ("SF4", ("F4_CODIGO",), None, None, "TES"),
}

OPERATIONS = {3: "inclusao", 4: "alteracao", 5: "exclusao"}


def routine_uses_cfop(spec):
    return spec["items"] == "SC6"


def _pairs(rows, where):
    result = []
    for row in rows or []:
        if not isinstance(row, list) or len(row) < 2 or not isinstance(row[0], str):
            raise AdvPLRuntimeError(f"MSExecAuto: {where} espera linhas {{campo, valor, validacao}}")
        result.append((row[0].upper(), row[1], row))
    return result


def _same(a, b):
    return str(a if a is not None else "").rstrip() == str(b if b is not None else "").rstrip()


class ExecAutoSimulator:
    def __init__(self, interpreter):
        self.interpreter = interpreter

    def _table(self, alias):
        runtime = self.interpreter._aliases.get(alias)
        if runtime is None or alias not in self.interpreter.fixture.tabelas:
            raise AdvPLRuntimeError(f"MSExecAuto: declare a tabela {alias} em 'tabelas' do mock")
        return runtime

    def _fields(self, alias):
        table = self.interpreter.fixture.tabelas.get(alias, {})
        fields = table.get("campos", []) if isinstance(table, dict) else []
        return {str(f["nome"]).upper() for f in fields if isinstance(f, dict) and "nome" in f}

    def _filial(self, alias):
        return self.interpreter.builtins["XFILIAL"]([alias])

    def _check(self, alias, pairs, errors, header_values=None):
        known = self._fields(alias)
        values = dict(header_values or {})
        values.update({name: value for name, value, _ in pairs})
        for name, value, _ in pairs:
            if name in ("LINPOS", "AUTDELETA"):
                continue
            if known and name not in known:
                errors.append(f"{name}: campo nao existe no dicionario ({alias}).")
                continue
            related = _RELATED.get(name)
            if related is None or value in (None, "") or not str(value).strip():
                continue
            table, key_fields, store_field, store_key, label = related
            if table not in self.interpreter.fixture.tabelas:
                continue
            records = self.interpreter._aliases[table].records
            store = values.get(store_field) if store_field else None
            found = any(
                not str(r.get("D_E_L_E_T_") or "").strip()
                and _same(r.get(key_fields[0]), value)
                and (store_field is None or _same(r.get(store_key), store))
                for r in records
            )
            if not found:
                code = f"{str(value).strip()}/{str(store).strip()}" if store_field else str(value).strip()
                errors.append(f"{name}: {label} {code} nao cadastrado ({table}).")

    def _lookup(self, alias, **keys):
        if alias not in self.interpreter.fixture.tabelas:
            return None
        return next((r for r in self.interpreter._aliases[alias].records
                     if not str(r.get("D_E_L_E_T_") or "").strip()
                     and all(_same(r.get(k), v) for k, v in keys.items())), None)

    def _cfop(self, head_values, values):
        """CFOP do item como o gatilho da TES: F4_CF, trocando o 5 inicial por 6 quando a
        UF do cliente (C5_CLIENTE/C5_LOJACLI) difere da UF da filial (SM0 M0_ESTENT)."""
        tes = self._lookup("SF4", F4_CODIGO=values.get("C6_TES"))
        if tes is None or not str(tes.get("F4_CF") or "").strip():
            return None
        cfop = str(tes["F4_CF"]).strip()
        client = self._lookup("SA1", A1_COD=head_values.get("C5_CLIENTE"), A1_LOJA=head_values.get("C5_LOJACLI"))
        branch = self._lookup("SM0", M0_CODIGO=self.interpreter.lookup("CEMPANT"),
                              M0_CODFIL=self.interpreter.lookup("CFILANT"))
        if client and branch and cfop[:1] == "5" and \
                str(client.get("A1_EST") or "").strip() != str(branch.get("M0_ESTENT") or "").strip():
            cfop = "6" + cfop[1:]
        return cfop

    def _item(self, spec, filial, number, head_values, values):
        item = {f"{spec['items'][1:]}_FILIAL": filial, spec["item_number"]: number, "D_E_L_E_T_": " "}
        item.update(values)
        if routine_uses_cfop(spec) and not str(item.get("C6_CF") or "").strip():
            cfop = self._cfop(head_values, item)
            if cfop:
                item["C6_CF"] = cfop
        return item

    def _next_number(self, header, spec):
        number_field = spec["number"]
        filial = self._filial(spec["header"])
        width = 6
        for table in (self.interpreter.fixture.tabelas.get(spec["header"], {}),):
            for field in table.get("campos", []) if isinstance(table, dict) else []:
                if str(field.get("nome", "")).upper() == number_field and field.get("tamanho"):
                    width = int(field["tamanho"])
        numbers = [int(str(r.get(number_field)).strip())
                   for r in header.records
                   if _same(r.get(spec["header"][1:] + "_FILIAL"), filial)
                   and str(r.get(number_field) or "").strip().isdigit()]
        return str(max(numbers, default=0) + 1).zfill(width)

    def run(self, routine, header_rows, item_rows, operation):
        spec = ROUTINES[routine]
        configured = self.interpreter.fixture.funcoes.get(routine)
        if isinstance(configured, dict) and configured.get("erro"):
            messages = configured["erro"]
            return [messages] if isinstance(messages, str) else [str(m) for m in messages]
        if operation not in OPERATIONS:
            return [f"{routine}: operacao {operation} nao suportada (use 3, 4 ou 5)."]

        header = self._table(spec["header"])
        items = self._table(spec["items"])
        head_pairs = _pairs(header_rows, "cabecalho")
        item_lists = [_pairs(rows, "item") for rows in (item_rows or [])]
        errors = []
        head_values = {name: value for name, value, _ in head_pairs}
        self._check(spec["header"], head_pairs, errors)
        for pairs in item_lists:
            self._check(spec["items"], pairs, errors, head_values)
        if errors:
            return errors

        prefix_h, prefix_i = spec["header"][1:], spec["items"][1:]
        filial_h, filial_i = self._filial(spec["header"]), self._filial(spec["items"])
        number_field = spec["number"]

        if operation == 3:
            number = head_values.get(number_field) or self._next_number(header, spec)
            record = {f"{prefix_h}_FILIAL": filial_h, number_field: number, "D_E_L_E_T_": " "}
            record.update({k: v for k, v in head_values.items() if k != number_field})
            header.records.append(record)
            for sequence, pairs in enumerate(item_lists, 1):
                values = {k: v for k, v, _ in pairs if k not in ("LINPOS", "AUTDELETA")}
                values.setdefault(spec["item_key"], str(sequence).zfill(2))
                items.records.append(self._item(spec, filial_i, number, head_values, values))
            return self._done(routine, spec, operation, number, len(item_lists))

        number = head_values.get(number_field)
        current = next((r for r in header.records
                        if _same(r.get(f"{prefix_h}_FILIAL"), filial_h) and _same(r.get(number_field), number)
                        and not str(r.get("D_E_L_E_T_") or "").strip()), None)
        if current is None:
            return [f"{routine}: {spec['description']} {str(number or '').strip()} nao encontrado para "
                    f"{OPERATIONS[operation]}."]
        own_items = [r for r in items.records
                     if _same(r.get(f"{prefix_i}_FILIAL"), filial_i) and _same(r.get(spec["item_number"]), number)
                     and not str(r.get("D_E_L_E_T_") or "").strip()]
        if operation == 5:
            current["D_E_L_E_T_"] = "*"
            for item in own_items:
                item["D_E_L_E_T_"] = "*"
            return self._done(routine, spec, operation, number, len(own_items))

        current.update({k: v for k, v in head_values.items() if k != number_field})
        for pairs in item_lists:
            control = {k: (v, row) for k, v, row in pairs}
            values = {k: v for k, v, _ in pairs if k not in ("LINPOS", "AUTDELETA")}
            delete = "AUTDELETA" in control and str(control["AUTDELETA"][0]).strip().upper() == "S"
            if "LINPOS" in control:
                row = control["LINPOS"][1]
                key_field = str(row[1]).upper()
                key = row[2] if len(row) > 2 else None
                target = next((r for r in own_items if _same(r.get(key_field), key)), None)
                if target is None:
                    return [f"{routine}: item {str(key or '').strip()} (LINPOS) nao encontrado."]
                if delete:
                    target["D_E_L_E_T_"] = "*"
                else:
                    target.update(values)
            elif not delete:
                merged = dict(current)
                items.records.append(self._item(spec, filial_i, number, merged, values))
        return self._done(routine, spec, operation, number, len(item_lists))

    def _done(self, routine, spec, operation, number, count):
        print(f"[EXECAUTO] {routine} {OPERATIONS[operation]}: {spec['description']} "
              f"{str(number).strip()} ({count} item(ns))")
        return []
