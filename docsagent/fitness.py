"""Mimari uygunluk (fitness function): belge ile kod arasındaki sapmayı otomatik yakalar.

Kural 1 (HATA)  : belgede `Kod` biçiminde geçen sınıf / metot / modül kodda yoksa.
Kural 2 (UYARI) : kodda public bir sınıf var ama hiçbir belgede geçmiyor.
Eşik (fail_on) docsagent.toml ile ayarlanır; varsayılan: HATA derlemeyi başarısız yapar.
"""
from __future__ import annotations

import builtins
import re
from dataclasses import dataclass
from pathlib import Path

from .model import Paragraph, Section

# Belgede kod biçiminde geçebilen ama bu deponun sınıfı olmayan yaygın adlar
DEFAULT_IGNORE = frozenset({"GitHub", "Python", "Markdown", "AsciiDoc", "Graphviz", "Windows",
                            "Linux", "Edge", "Chrome", "Actions", "Docker", "Path", "Template"})
FILE_EXT = frozenset({"toml", "md", "adoc", "json", "html", "pdf", "svg", "css", "yml", "yaml", "txt", "py", "dot"})
CLASS_RE = re.compile(r"^[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*$")
MODULE_PART = re.compile(r"^[a-z_][a-z0-9_]*$")
CODE_BLOCK = re.compile(r"```.*?```|~~~.*?~~~|^-{4,}$.*?^-{4,}$", re.S | re.M)
SPAN = re.compile(r"`([^`\n]+)`")


@dataclass
class Finding:
    level: str       # error | warning
    rule: str        # doc-ref-missing | code-undocumented
    message: str
    where: str = ""


def load_config(root: Path) -> dict:
    p = root / "docsagent.toml"
    if not p.exists():
        return {}
    try:
        import tomllib
    except ImportError:          # Python < 3.11
        return {}
    return tomllib.loads(p.read_text(encoding="utf-8")).get("fitness", {})


def _paragraphs(doc: Section) -> list:
    return [n.text for n in doc.walk() if isinstance(n, Paragraph)]


def _spans(doc: Section):
    for text in _paragraphs(doc):
        for m in SPAN.finditer(CODE_BLOCK.sub("", text)):
            yield m.group(1).strip()


def check(docs: list, graph: dict, classes: list, ignore=(), exports=None) -> tuple:
    """(bulgular, kapsama) döndürür. kapsama = belgede geçen public sınıf oranı."""
    ignore = set(DEFAULT_IGNORE) | set(ignore)
    methods: dict = {}
    for c in classes:
        methods.setdefault(c.name, set()).update(c.methods)
    parents: dict = {}
    for c in classes:
        parents.setdefault(c.name, set()).update(c.bases)

    def known_methods(name: str, seen: tuple = ()) -> set:
        out = set(methods.get(name, ()))
        for b in parents.get(name, ()):
            if b in methods and b not in seen:
                out |= known_methods(b, seen + (name,))
        return out

    mods = set(graph)
    tops = {m.split(".")[0] for m in mods}
    ancestors = {".".join(m.split(".")[:k]) for m in mods for k in range(1, m.count(".") + 2)}
    findings: list = []
    seen: set = set()

    def add(level: str, rule: str, msg: str, where: str) -> None:
        if (rule, msg, where) not in seen:
            seen.add((rule, msg, where))
            findings.append(Finding(level, rule, msg, where))

    for doc in docs:
        for raw in _spans(doc):
            is_call = raw.endswith("()")
            tok = raw[:-2] if is_call else raw
            head, _, rest = tok.partition(".")
            if CLASS_RE.match(head) and head not in ignore and not hasattr(builtins, head):
                if head not in methods:
                    add("error", "doc-ref-missing",
                        f"`{head}` belgede geçiyor ama kodda böyle bir sınıf yok", doc.title)
                elif is_call and rest and rest not in known_methods(head):
                    add("error", "doc-ref-missing",
                        f"`{head}.{rest}()` belgede geçiyor ama sınıfta böyle bir metot yok", doc.title)
            elif (head in tops and tok.rsplit(".", 1)[-1] not in FILE_EXT
                  and all(MODULE_PART.match(p) for p in tok.split("."))):
                cur = ""
                for part in tok.split("."):
                    nxt = f"{cur}.{part}" if cur else part
                    if nxt in ancestors:
                        cur = nxt
                        continue
                    if part in (exports or {}).get(cur, ()):   # paketin dışa aktardığı üye (ör. httpx.get)
                        break
                    leaf = cur in mods and not any(m.startswith(cur + ".") for m in mods)
                    if not leaf:          # yaprak modül ise sonrası üye (fonksiyon vb.) sayılır
                        add("error", "doc-ref-missing",
                            f"`{tok}` belgede geçiyor ama `{nxt}` modülü kodda yok", doc.title)
                    break

    alltext = "\n".join(t for d in docs for t in _paragraphs(d))
    alltext += "\n" + "\n".join(n.title for d in docs for n in d.walk() if isinstance(n, Section))
    public: dict = {}
    for c in classes:
        if not c.name.startswith("_"):
            public.setdefault(c.name, c.module)
    documented = 0
    for name, mod in sorted(public.items()):
        if re.search(rf"\b{re.escape(name)}\b", alltext):
            documented += 1
        else:
            add("warning", "code-undocumented", f"`{name}` ({mod}) sınıfı hiçbir belgede geçmiyor", "kod")
    return findings, (documented / len(public) if public else 1.0)
