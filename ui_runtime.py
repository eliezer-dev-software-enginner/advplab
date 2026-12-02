# ui_runtime.py
# Telas montadas com objetos (MSDialog():New, FWLayer, TWBrowse, TSay, TBitmap, TMultiGet,
# TFont) sem SmartClient.
#
# Os objetos guardam o que o fonte informa (titulo, grade, blocos de evento, pai) e aceitam
# qualquer atributo ou metodo de layout sem efeito. No Activate de um MSDialog, o AdvPLab
# imprime o estado da tela ([TELA]: linhas de cada grade via bLine e o texto de cada
# TMultiGet) e executa as acoes do mock, na ordem, como se o usuario clicasse:
#
#   "dialogos": [{"fonte": "NFCOMA01.prw", "titulo": "Monitor de Importação NFCom", "acoes": [
#       {"selecionar": "Com erro (ERRO)", "linha": 1},   // foco + bChange da grade da janela
#       {"duploClique": "Com erro (ERRO)", "linha": 1},  // bLDblClick
#       {"clicar": "Reprocessar"}                         // bLClicked do TSay com esse texto
#   ]}]
#
# A grade e achada pelo titulo da janela do FWLayer (ou do dialogo) onde foi criada. Sem
# acoes, o dialogo e mostrado e fechado. oDlg:End() encerra as acoes restantes.

if __package__:
    from .interpreter import (AdvPLBlock, AdvPLRuntimeError, NativeObject, to_display)
else:
    from interpreter import AdvPLBlock, AdvPLRuntimeError, NativeObject, to_display

UI_CLASSES = ("MSDIALOG", "TDIALOG", "FWLAYER", "TWBROWSE", "TSAY", "TBITMAP", "TMULTIGET",
              "TFONT", "TBUTTON", "TPANEL", "TGET", "TCHECKBOX", "TCOMBOBOX")

# Atributos que o fonte costuma ler ou atribuir antes de qualquer metodo.
_DEFAULTS = {
    "TWBROWSE": {"NAT": 1, "AARRAY": [], "BLINE": None, "BGOTFOCUS": None, "BCHANGE": None,
                 "BLDBLCLICK": None, "AHEADERS": [], "ALIGN": 0, "LVISIBLE": True},
    "TSAY": {"BLCLICKED": None, "ALIGN": 0},
    "TBITMAP": {"BLCLICKED": None, "ALIGN": 0},
    "TMULTIGET": {"LREADONLY": False, "ALIGN": 0, "BSETGET": None},
    "MSDIALOG": {"CCAPTION": "", "LEND": False},
}
_RENDER_LINES = 8


class UIObject(NativeObject):
    def __init__(self, runtime, class_name):
        super().__init__(class_name)
        self.runtime = runtime
        self.parent = None
        self.title = ""
        self.attrs.update({key: list(value) if isinstance(value, list) else value
                           for key, value in _DEFAULTS.get(class_name, {}).items()})
        runtime.ui_objects.append(self)

    def native_call(self, interpreter, method_name, args):
        method = method_name.upper()
        handler = getattr(self, "m_" + method.lower(), None)
        if handler is not None:
            return handler(args)
        return None  # layout, cores, Refresh, SetFocus...: sem efeito sem interface

    @staticmethod
    def arg(args, index):
        return args[index] if len(args) > index else None

    def m_new(self, args):
        kind = self.class_name
        if kind in ("MSDIALOG", "TDIALOG"):
            self.title = self.arg(args, 4) or ""
            self.attrs["CCAPTION"] = self.title
        elif kind == "TWBROWSE":
            self.attrs["AHEADERS"] = self.arg(args, 5) or []
            self.parent = self.arg(args, 7)
            self.attrs["BCHANGE"] = self.arg(args, 11)
            self.attrs["BLDBLCLICK"] = self.arg(args, 12)
        elif kind == "TSAY":
            self.attrs["BTEXT"] = self.arg(args, 2)
            self.parent = self.arg(args, 3)
        elif kind == "TBITMAP":
            self.title = self.arg(args, 4) or ""
            self.parent = self.arg(args, 7)
            self.attrs["BLCLICKED"] = self.arg(args, 8)
        elif kind == "TMULTIGET":
            self.attrs["BSETGET"] = self.arg(args, 2)
            self.parent = self.arg(args, 3)
        return self

    # --- FWLayer ---
    def m_init(self, args):
        self.parent = self.arg(args, 0)
        self.attrs["WINDOWS"] = {}
        return None

    def m_addwindow(self, args):
        window, title = self.arg(args, 1), self.arg(args, 2)
        self.attrs.setdefault("WINDOWS", {})[str(window).upper()] = title or ""
        return None

    def m_getwinpanel(self, args):
        panel = UIObject(self.runtime, "TPANEL")
        panel.parent = self.parent
        panel.title = self.attrs.get("WINDOWS", {}).get(str(self.arg(args, 1)).upper(), "")
        return panel

    # --- TWBrowse ---
    def m_setarray(self, args):
        self.attrs["AARRAY"] = self.arg(args, 0) or []
        self.attrs["NAT"] = 1
        return None

    def m_gotop(self, args):
        self.attrs["NAT"] = 1
        return None

    # --- MSDialog ---
    def m_end(self, args):
        self.attrs["LEND"] = True
        return True

    def m_activate(self, args):
        self.runtime.activate_ui_dialog(self)
        return None

    # --- consultas ---
    def window_title(self):
        node, seen = self, set()
        while node is not None and id(node) not in seen:
            seen.add(id(node))
            if node.title and node.class_name in ("TPANEL", "MSDIALOG", "TDIALOG"):
                return node.title
            node = node.parent
        return ""

    def dialog(self):
        node, seen = self, set()
        while node is not None and id(node) not in seen:
            seen.add(id(node))
            if node.class_name in ("MSDIALOG", "TDIALOG"):
                return node
            node = node.parent if isinstance(node.parent, UIObject) else None
        return None


def _call_block(runtime, block, args=()):
    if isinstance(block, AdvPLBlock):
        return runtime.invoke_block(block, list(args))
    return None


def _render(runtime, dialog):
    widgets = [obj for obj in runtime.ui_objects if obj.dialog() is dialog]
    for browse in (w for w in widgets if w.class_name == "TWBROWSE"):
        rows = browse.attrs.get("AARRAY") or []
        print(f"[TELA] {browse.window_title() or 'grade'}: {len(rows)} linha(s)")
        block = browse.attrs.get("BLINE")
        current = browse.attrs.get("NAT", 1)
        for index in range(1, len(rows) + 1):
            browse.attrs["NAT"] = index
            values = _call_block(runtime, block) if block else rows[index - 1]
            if not isinstance(values, list):
                values = [values]
            marker = ">" if index == current else " "
            print(f"  {marker} " + " | ".join(to_display(value) for value in values))
        browse.attrs["NAT"] = current
    for memo in (w for w in widgets if w.class_name == "TMULTIGET"):
        text = _call_block(runtime, memo.attrs.get("BSETGET"))
        lines = str(text or "").replace("\r", "").split("\n")
        print(f"[TELA] {memo.window_title() or 'texto'}: {len(lines)} linha(s)")
        for line in lines[:_RENDER_LINES]:
            print(f"    {line}")
        if len(lines) > _RENDER_LINES:
            print(f"    ... (+{len(lines) - _RENDER_LINES} linha(s))")


def _find_browse(runtime, dialog, window):
    for obj in runtime.ui_objects:
        if obj.class_name == "TWBROWSE" and obj.dialog() is dialog and obj.window_title() == window:
            return obj
    raise AdvPLRuntimeError(f"Acao do dialogo '{dialog.title}': grade da janela '{window}' nao encontrada")


def _find_clickable(runtime, dialog, label):
    for obj in runtime.ui_objects:
        if obj.dialog() is not dialog or obj.class_name not in ("TSAY", "TBITMAP", "TBUTTON"):
            continue
        text = _call_block(runtime, obj.attrs.get("BTEXT")) if obj.class_name == "TSAY" else obj.title
        if str(text or "").strip() == label and isinstance(obj.attrs.get("BLCLICKED"), AdvPLBlock):
            return obj
    raise AdvPLRuntimeError(f"Acao do dialogo '{dialog.title}': nada clicavel com o texto '{label}'")


def run_actions(runtime, dialog, actions):
    print(f"[MSDIALOG] {dialog.title}")
    _render(runtime, dialog)
    for action in actions:
        if dialog.attrs.get("LEND"):
            print("[ACAO] dialogo encerrado; acoes restantes ignoradas")
            break
        if "clicar" in action:
            print(f"[ACAO] clicar '{action['clicar']}'")
            _call_block(runtime, _find_clickable(runtime, dialog, action["clicar"]).attrs["BLCLICKED"])
        else:
            event = "selecionar" if "selecionar" in action else "duploClique"
            browse = _find_browse(runtime, dialog, action[event])
            line = int(action.get("linha", 1))
            rows = browse.attrs.get("AARRAY") or []
            if not 1 <= line <= len(rows):
                raise AdvPLRuntimeError(
                    f"Acao '{event}' em '{action[event]}': linha {line} fora da grade ({len(rows)})")
            print(f"[ACAO] {event} '{action[event]}' linha {line}")
            browse.attrs["NAT"] = line
            _call_block(runtime, browse.attrs.get("BGOTFOCUS"))
            _call_block(runtime, browse.attrs.get("BCHANGE"))
            if event == "duploClique":
                _call_block(runtime, browse.attrs.get("BLDBLCLICK"))
        if not dialog.attrs.get("LEND"):
            _render(runtime, dialog)
    dialog.attrs["LEND"] = True


def validate_actions(title, actions):
    """Confere o formato de 'acoes' de um dialogo do mock (mensagem de erro ou None)."""
    if not isinstance(actions, list):
        return f"Dialogo '{title}': 'acoes' deve ser uma lista"
    for action in actions:
        if not isinstance(action, dict):
            return f"Dialogo '{title}': cada acao deve ser um objeto"
        kinds = [key for key in ("clicar", "selecionar", "duploClique") if key in action]
        extra = set(action) - {"clicar", "selecionar", "duploClique", "linha"}
        if len(kinds) != 1 or extra or not isinstance(action[kinds[0]], str):
            return (f"Dialogo '{title}': acao deve ter um de 'clicar', 'selecionar' ou "
                    f"'duploClique' (texto) e, nas grades, 'linha'")
        if "linha" in action and (kinds[0] == "clicar" or type(action["linha"]) is not int):
            return f"Dialogo '{title}': 'linha' e inteiro e vale so para grades"
    return None


def ms_adv_size(args):
    # Area de trabalho de uma tela cheia de referencia; os valores so servem de coordenadas.
    return [0, 30, 953, 434, 1906, 868, 0, 5]


def build_ui_builtins(runtime):
    builtins = {name: (lambda kind: lambda args: UIObject(runtime, kind))(name) for name in UI_CLASSES}
    builtins["MSADVSIZE"] = ms_adv_size
    return builtins
