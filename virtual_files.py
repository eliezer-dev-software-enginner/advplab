# virtual_files.py
# Arquivos e pastas do servidor simulados em memoria, a partir da secao "arquivos" do mock.
#
# O AdvPLab nunca le nem grava o disco a pedido do fonte: Directory, File, ExistDir,
# MakeDir/FWMakeDir, MemoRead/MemoWrite, FRename, FErase, FOpen/FSeek/FRead e
# FCreate/FWrite/FClose operam
# sobre este sistema de arquivos. Caminhos sao comparados sem diferenciar maiusculas e com
# "/" ou "\", como no servidor Windows do Protheus.
#
# Mock:
#   "arquivos": [
#     {"caminho": "\\importadorxml\\nfcom\\inn\\nota1.xml", "conteudo": "<nfcomProc>...</nfcomProc>"},
#     {"caminho": "\\importadorxml\\nfcom\\inn\\nota2.xml", "arquivo": "dados/nota2.xml"},
#     {"pasta": "\\importadorxml\\nfcom\\lidos\\"}
#   ]
# "arquivo" e lido do disco, relativo a pasta do mock, uma vez, ao carregar o mock.

import fnmatch
from pathlib import Path

if __package__:
    from .interpreter import AdvPLRuntimeError, VariableReference
else:
    from interpreter import AdvPLRuntimeError, VariableReference


class VirtualFileError(ValueError):
    pass


def normalize(path):
    """Caminho com "\\", sem barras repetidas; pastas terminam em "\\"."""
    text = str(path).replace("/", "\\")
    while "\\\\" in text:
        text = text.replace("\\\\", "\\")
    return text


def _key(path):
    return normalize(path).upper()


def _parent(path):
    text = normalize(path).rstrip("\\")
    index = text.rfind("\\")
    return text[:index + 1] if index >= 0 else ""


def _read_entry_file(entry, base_dir):
    relative = entry["arquivo"]
    if base_dir is None:
        raise VirtualFileError(f"arquivos: '{relative}' precisa do mock lido de um arquivo")
    path = (Path(base_dir) / relative).resolve()
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise VirtualFileError(f"arquivos: nao foi possivel ler '{relative}': {exc.strerror}") from exc
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def load_entries(entries, base_dir=None):
    """Valida a secao "arquivos" e devolve (arquivos, pastas)."""
    if not isinstance(entries, list):
        raise VirtualFileError("'arquivos' deve ser uma lista JSON")
    files, folders = {}, set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise VirtualFileError("Cada item de 'arquivos' deve ser um objeto")
        if "pasta" in entry:
            if set(entry) != {"pasta"} or not isinstance(entry["pasta"], str) or not entry["pasta"].strip():
                raise VirtualFileError("arquivos: {'pasta': ...} nao aceita outras chaves")
            folders.add(normalize(entry["pasta"].rstrip("\\/") + "\\"))
            continue
        path = entry.get("caminho")
        if not isinstance(path, str) or not path.strip() or path.rstrip().endswith(("\\", "/")):
            raise VirtualFileError("arquivos: cada arquivo precisa de 'caminho' com o nome do arquivo")
        if ("conteudo" in entry) == ("arquivo" in entry) or not set(entry) <= {"caminho", "conteudo", "arquivo"}:
            raise VirtualFileError(f"arquivos: '{path}' precisa de 'conteudo' ou 'arquivo' (um dos dois)")
        content = entry["conteudo"] if "conteudo" in entry else _read_entry_file(entry, base_dir)
        if not isinstance(content, str):
            raise VirtualFileError(f"arquivos: 'conteudo' de '{path}' deve ser texto")
        files[normalize(path)] = content
    return files, folders


class VirtualFileSystem:
    def __init__(self, files=None, folders=None):
        self._files = {}    # chave maiuscula -> (caminho original, conteudo)
        self._folders = {}  # chave maiuscula -> caminho original
        for folder in folders or ():
            self.make_dir(folder)
        for path, content in (files or {}).items():
            self.make_dir(_parent(path))
            self._files[_key(path)] = (normalize(path), content)
        self._initial = self.snapshot()

    # --- consultas ---
    def snapshot(self):
        return {path: content for path, content in self._files.values()}

    def changes(self):
        """Arquivos criados, alterados ou removidos desde o mock: [(caminho, situacao)]."""
        current = self.snapshot()
        initial_keys = {_key(path): path for path in self._initial}
        current_keys = {_key(path): path for path in current}
        result = []
        for key, path in current_keys.items():
            if key not in initial_keys:
                result.append((path, "criado"))
            elif current[path] != self._initial[initial_keys[key]]:
                result.append((path, "alterado"))
        for key, path in initial_keys.items():
            if key not in current_keys:
                result.append((path, "removido"))
        return sorted(result, key=lambda item: item[0].upper())

    def exists(self, path):
        return _key(path) in self._files

    def dir_exists(self, path):
        key = _key(normalize(path).rstrip("\\") + "\\")
        if key in ("\\", ""):
            return True
        return key in self._folders or any(file_key.startswith(key) for file_key in self._files)

    def read(self, path):
        entry = self._files.get(_key(path))
        return None if entry is None else entry[1]

    def list(self, mask):
        folder = _parent(mask) if ("\\" in normalize(mask)) else ""
        pattern = normalize(mask)[len(folder):].upper() or "*"
        folder_key = _key(folder)
        names = []
        for key, (path, content) in self._files.items():
            if _key(_parent(path)) == folder_key:
                name = path[len(_parent(path)):]
                if fnmatch.fnmatchcase(name.upper(), pattern):
                    names.append((name, len(content.encode("cp1252", errors="replace"))))
        return sorted(names, key=lambda item: item[0].upper())

    # --- alteracoes ---
    def make_dir(self, path):
        text = normalize(path).rstrip("\\")
        parts = text.split("\\")
        for size in range(1, len(parts) + 1):
            folder = "\\".join(parts[:size]) + "\\"
            if folder.strip("\\"):
                self._folders.setdefault(_key(folder), folder)

    def write(self, path, content):
        """Grava o arquivo; falha (False) se a pasta nao existe, como no servidor."""
        if not self.dir_exists(_parent(path)):
            return False
        self._files[_key(path)] = (normalize(path), content)
        return True

    def append(self, path, content):
        key = _key(path)
        original, current = self._files[key]
        self._files[key] = (original, current + content)

    def rename(self, source, target):
        if not self.exists(source) or self.exists(target) or not self.dir_exists(_parent(target)):
            return False
        _, content = self._files.pop(_key(source))
        self._files[_key(target)] = (normalize(target), content)
        return True

    def erase(self, path):
        return self._files.pop(_key(path), None) is not None


def build_file_builtins(runtime, fs):
    """Builtins de arquivo do Protheus sobre o sistema de arquivos virtual."""

    def text(name, value, position=1):
        if not isinstance(value, str):
            raise AdvPLRuntimeError(f"{name}: argumento {position} deve ser texto")
        return value

    def count(name, args, low, high=None):
        high = low if high is None else high
        if not low <= len(args) <= high:
            raise AdvPLRuntimeError(f"{name} espera de {low} a {high} argumentos")

    def b_directory(args):
        count("Directory", args, 1, 3)
        mask = text("Directory", args[0])
        date = runtime.builtins["DATE"]([])
        time = runtime.builtins["TIME"]([])
        return [[name, size, date, time, "A"] for name, size in fs.list(mask)]

    def b_file(args):
        count("File", args, 1, 3)
        return fs.exists(text("File", args[0]))

    def b_existdir(args):
        count("ExistDir", args, 1, 3)
        return fs.dir_exists(text("ExistDir", args[0]))

    def b_makedir(args):
        count("MakeDir", args, 1, 3)
        fs.make_dir(text("MakeDir", args[0]))
        return 0

    def b_fwmakedir(args):
        count("FWMakeDir", args, 1, 2)
        fs.make_dir(text("FWMakeDir", args[0]))
        return True

    def b_memoread(args):
        count("MemoRead", args, 1, 2)
        content = fs.read(text("MemoRead", args[0]))
        return "" if content is None else content

    def b_memowrite(args):
        count("MemoWrite", args, 2)
        return fs.write(text("MemoWrite", args[0]), text("MemoWrite", args[1], 2))

    def b_frename(args):
        count("FRename", args, 2, 3)
        return 0 if fs.rename(text("FRename", args[0]), text("FRename", args[1], 2)) else -1

    positions = {}  # handle do FOpen -> posicao atual (caracteres)

    def b_fopen(args):
        # FOpen(cArquivo, [nModo]): o modo (FO_READ, FO_SHARED...) nao restringe nada aqui.
        count("FOpen", args, 1, 2)
        path = text("FOpen", args[0])
        if not fs.exists(path):
            return -1
        runtime._file_sequence += 1
        handle = runtime._file_sequence
        runtime._file_handles[handle] = path
        positions[handle] = 0
        return handle

    def opened(name, value):
        handle = int(value) if isinstance(value, (int, float)) else None
        if handle not in runtime._file_handles:
            raise AdvPLRuntimeError(f"{name}: handle {value} nao esta aberto")
        return handle, runtime._file_handles[handle]

    def b_fseek(args):
        # FSeek(nHandle, nDeslocamento, [nOrigem]): 0 FS_SET, 1 FS_RELATIVE, 2 FS_END
        count("FSeek", args, 2, 3)
        handle, path = opened("FSeek", args[0])
        origin = int(args[2]) if len(args) > 2 and args[2] is not None else 0
        size = len(fs.read(path) or "")
        base = {0: 0, 1: positions.get(handle, 0), 2: size}.get(origin)
        if base is None:
            raise AdvPLRuntimeError("FSeek: origem deve ser 0 (FS_SET), 1 (FS_RELATIVE) ou 2 (FS_END)")
        positions[handle] = max(0, base + int(args[1]))
        return positions[handle]

    def b_fread(args):
        # FRead(nHandle, @cBuffer, nQtd): grava o trecho lido no buffer e devolve a quantidade
        count("FRead", args, 3)
        handle, path = opened("FRead", args[0])
        if not isinstance(args[1], VariableReference):
            raise AdvPLRuntimeError("FRead: passe o buffer por referencia (@cBuffer)")
        start = positions.get(handle, 0)
        chunk = (fs.read(path) or "")[start:start + max(0, int(args[2]))]
        positions[handle] = start + len(chunk)
        args[1].set(chunk)
        return len(chunk)

    b_fread.accepts_references = True

    def b_ferase(args):
        count("FErase", args, 1, 2)
        return 0 if fs.erase(text("FErase", args[0])) else -1

    return {
        "DIRECTORY": b_directory, "FILE": b_file, "EXISTDIR": b_existdir,
        "MAKEDIR": b_makedir, "FWMAKEDIR": b_fwmakedir,
        "MEMOREAD": b_memoread, "MEMOWRITE": b_memowrite,
        "FRENAME": b_frename, "FERASE": b_ferase,
        "FOPEN": b_fopen, "FSEEK": b_fseek, "FREAD": b_fread,
    }
