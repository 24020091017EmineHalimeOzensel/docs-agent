"""Diagram aşaması: bağımlılık/sınıf bilgisinden DOT üretir; Graphviz varsa SVG'ye çevirir."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .extract import ClassInfo

C4_STYLE = ('rankdir=LR; node [shape=box, style="rounded,filled", fillcolor="#438DD5", '
            'fontcolor=white, fontname="Helvetica", margin="0.25,0.15"]; edge [color="#555555", arrowsize=0.8, fontname="Helvetica"];')
TITLE = 'labelloc=t; fontsize=20; fontname="Helvetica"; label="%s";'


def _short(mod: str) -> str:
    return mod.rpartition(".")[2] or mod


def component_dot(graph: dict) -> str:
    """C4 bileşen (component) diyagramı: her modül bir bileşen, ok = 'kullanır'."""
    lines = ["digraph components {", C4_STYLE, TITLE % "C4 Bileşen Diyagramı"]
    connected = {m for m, ds in graph.items() if ds} | {d for ds in graph.values() for d in ds}
    for mod in sorted(graph):
        if connected and mod not in connected:
            continue                      # hiçbir ilişkisi olmayan paket (__init__) gösterilmez
        entry = _short(mod) == "__main__"
        extra = ', fillcolor="#6B7280"' if entry else ""
        tag = "Entry point" if entry else "Component"
        lines.append(f'  "{mod}" [label="{_short(mod)}\\n[{tag}]"{extra}];')
    for mod, deps in sorted(graph.items()):
        for d in sorted(deps):
            lines.append(f'  "{mod}" -> "{d}" ;')
    lines.append("}")
    return "\n".join(lines)


def class_dot(classes: list) -> str:
    """UML sınıf diyagramı: sınıf adı, public metotlar ve miras okları."""
    names = {c.name for c in classes}
    linked = ({c.name for c in classes if any(b in names for b in c.bases)}
              | {b for c in classes for b in c.bases if b in names})
    classes = [c for c in classes if c.name in linked] or classes
    lines = ["digraph classes {", TITLE % "UML Sınıf Diyagramı (kalıtım hiyerarşileri)",
             "rankdir=LR; nodesep=0.2; ranksep=0.7; "
             'node [shape=record, fontname="Helvetica", fontsize=11, style=filled, fillcolor="#FFF8DC"];'
             " edge [arrowhead=empty];"]
    by_mod: dict = {}
    for c in classes:
        by_mod.setdefault(c.module, []).append(c)
    for i, (mod, group) in enumerate(sorted(by_mod.items())):
        lines.append(f'  subgraph cluster_{i} {{ label="{_short(mod)}"; fontname="Helvetica"; fontsize=12; '
                     'style="rounded,filled"; fillcolor="#F3F4F6"; color="#D1D5DB";')
        for c in group:
            body = "".join(f"+ {m}()\\l" for m in c.methods)
            lines.append(f'    "{c.name}" [label="{{{c.name}|{body}}}"];')
        lines.append("  }")
    for c in classes:
        for b in c.bases:
            if b in names:
                lines.append(f'  "{c.name}" -> "{b}";')
    lines.append("}")
    return "\n".join(lines)


def render_svg(dot_src: str, out: Path) -> bool:
    exe = shutil.which("dot")
    if not exe:
        return False
    r = subprocess.run([exe, "-Tsvg", "-o", str(out)], input=dot_src.encode("utf-8"),
                       capture_output=True)
    return r.returncode == 0


def generate(graph: dict, classes: list, out_dir: Path) -> list:
    out_dir.mkdir(parents=True, exist_ok=True)
    sources = {"components": component_dot(graph), "classes": class_dot(classes)}
    written: list = []
    for name, src in sources.items():
        dot = out_dir / f"{name}.dot"
        dot.write_text(src, encoding="utf-8")
        written.append(dot)
        svg = out_dir / f"{name}.svg"
        if render_svg(src, svg):
            written.append(svg)
    return written
