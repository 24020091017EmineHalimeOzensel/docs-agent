"""Extract aşaması: Python kaynak kodundan modüller arası bağımlılık grafiği (ast)."""
from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

EXCLUDE = {".venv", "venv", "__pycache__", "node_modules", ".git", "site", "tests", "build", "dist", "ornek"}


def py_files(root: Path):
    for p in sorted(root.rglob("*.py")):
        if not (set(p.relative_to(root).parts[:-1]) & EXCLUDE):
            yield p


def _module_name(root: Path, path: Path) -> str:
    parts = list(path.relative_to(root).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _resolve(target: str, known: set[str]):
    """'a.b.c' -> bilinen en uzun önek ('a.b.c', 'a.b', 'a' sırasıyla denenir)."""
    parts = target.split(".")
    for i in range(len(parts), 0, -1):
        cand = ".".join(parts[:i])
        if cand in known:
            return cand
    return None


def _imports(tree: ast.AST, mod: str, is_pkg: bool, known: set[str]) -> set[str]:
    found: set[str] = set()
    pkg = mod if is_pkg else mod.rpartition(".")[0]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if (t := _resolve(a.name, known)):
                    found.add(t)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base_parts = pkg.split(".") if pkg else []
                base_parts = base_parts[: len(base_parts) - (node.level - 1)]
                if node.module:
                    base_parts += node.module.split(".")
                base = ".".join(base_parts)
            else:
                base = node.module or ""
            subs = {f"{base}.{n.name}" if base else n.name for n in node.names}
            sub_hits = {s for s in subs if s in known}
            if sub_hits:                       # from . import x  -> x bir alt modül
                found |= sub_hits
            elif base and (t := _resolve(base, known)):
                found.add(t)
    found.discard(mod)
    return found


def build_graph(root: Path) -> dict[str, set[str]]:
    """{modül: {bağımlı olduğu iç modüller}} — dış kütüphaneler (os, re...) dahil edilmez."""
    files = {_module_name(root, p): p for p in py_files(root)}
    known = set(files)
    graph: dict[str, set[str]] = {}
    for mod, path in files.items():
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            graph[mod] = set()
            continue
        graph[mod] = _imports(tree, mod, path.name == "__init__.py", known)
    return graph


@dataclass
class ClassInfo:
    module: str
    name: str
    bases: list
    methods: list


def build_classes(root: Path) -> list[ClassInfo]:
    """Koddaki sınıfları, miras aldıkları sınıfları ve public metotlarını çıkarır."""
    out: list[ClassInfo] = []
    for p in py_files(root):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for n in tree.body:
            if isinstance(n, ast.ClassDef):
                bases = [b.id if isinstance(b, ast.Name) else b.attr
                         for b in n.bases if isinstance(b, (ast.Name, ast.Attribute))]
                methods = [f.name for f in n.body
                           if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
                           and not f.name.startswith("__")]
                out.append(ClassInfo(_module_name(root, p), n.name, bases, methods))
    return out


def build_exports(root: Path) -> dict:
    """{modül: üst düzey adlar} — tanımlanan ve import edilen fonksiyon, sınıf, değişkenler."""
    out: dict = {}
    for p in py_files(root):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        names: set = set()
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(n.name)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                names |= {(a.asname or a.name).split(".")[0] for a in n.names}
            elif isinstance(n, ast.Assign):
                names |= {t.id for t in n.targets if isinstance(t, ast.Name)}
        out[_module_name(root, p)] = names
    return out
