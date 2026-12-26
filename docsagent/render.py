"""Merge aşaması modeli + HTML üretimi: belge ağacı, diyagramlar ve kod bilgisi tek site modelinde birleşir."""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass, field
from pathlib import Path
from string import Template

from .adapters import adapter_for
from .model import Paragraph, Section

CSS = """*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}
html{background:#e7e2d6}
body{margin:0;font:16px/1.6 "Segoe UI",system-ui,sans-serif;color:#1b1916;background:#f6f3ec;display:flex;min-height:100vh}
.sidebar{width:248px;flex:none;background:#1b1916;color:#d4cdc2;padding:28px 16px;position:sticky;top:0;height:100vh;overflow:auto}
.sidebar h1{font:600 18px/1.3 "Palatino Linotype",Palatino,Georgia,serif;color:#f6f3ec;margin:0 0 4px}
.sidebar small{display:block;color:#9a9286;margin-bottom:22px;font-size:12px}
.sidebar a{display:block;color:#d4cdc2;text-decoration:none;padding:7px 10px;font-size:14px}
.sidebar a:hover{background:#2a2622}
.sidebar a.active{background:#1e4638;color:#f6f3ec}
.sidebar a.toc{font-size:13px;color:#9a9286;padding:4px 10px 4px 20px}
.sidebar a.toc.l3{padding-left:32px}
main{flex:1;min-width:0;padding:36px 48px 64px;max-width:980px}
h1{font:600 34px/1.15 "Palatino Linotype",Palatino,Georgia,serif;margin:0 0 .55em}
h2{font:600 22px/1.3 "Palatino Linotype",Palatino,Georgia,serif;margin:1.6em 0 .45em;padding-bottom:.2em;border-bottom:1px solid #d5cec2}
h3{font-size:17px;margin:1.3em 0 .35em}
a{color:#1e4638}
code{font-family:Consolas,"Cascadia Mono",monospace;background:#efeae1;padding:.1em .35em;font-size:.9em}
pre{background:#221f1b;color:#f0ebe3;padding:14px 16px;overflow:auto}
pre code{background:none;padding:0;color:inherit}
table{border-collapse:collapse;width:100%;margin:1em 0;font-size:14.5px}
th,td{border-bottom:1px solid #d5cec2;padding:8px 10px;text-align:left;vertical-align:top}
th{font-weight:600;border-bottom:1px solid #1b1916}
.cards{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0 8px}
.card{flex:1;min-width:120px;border:1px solid #d5cec2;padding:14px 16px;background:#fffdf8}
.card b{display:block;font:600 28px/1.1 "Palatino Linotype",Palatino,Georgia,serif;color:#1e4638}
.card span{color:#6e675e;font-size:13px}
.diagram{border:1px solid #d5cec2;padding:12px;margin:14px 0;overflow:auto;background:#fff}
.diagram svg{max-width:100%;height:auto}
main img{max-width:100%;height:auto;background:#fff;border:1px solid #d5cec2;display:block;margin:12px 0}
.muted{color:#6e675e;font-size:13px}
.badge{display:inline-block;padding:2px 8px;font-size:11px;font-weight:600;letter-spacing:.04em}
.err{background:#f3ddd8;color:#6e261e}.warn{background:#f3e6c8;color:#6d4a10}.ok{background:#dce8e2;color:#1e4638}
footer{margin-top:48px;padding-top:12px;border-top:1px solid #d5cec2;color:#6e675e;font-size:12px}
.skip{background:#e6e1d6;color:#3f3a34}.bw{width:28%}.bar{height:8px;background:#1e4638}
.hbar{display:flex;align-items:flex-end;gap:6px;height:100px;border-bottom:1px solid #1b1916;margin:12px 0}
.hbar div{flex:1;background:#8aa89a}.hbar div.f{background:#c47b70}
.diff{font:13px/1.5 Consolas,monospace;white-space:pre}.diff .a{color:#8fceab}.diff .d{color:#f0a598}.diff .h{color:#d7c4a3}
@media (max-width:800px){body{flex-direction:column}.sidebar{position:static;width:auto;height:auto}main{padding:24px}}
@media print{.sidebar{display:none}main{padding:0;max-width:none;background:#fff}.doc{break-before:page}.diagram,img{break-inside:avoid}html,body{background:#fff}}
"""

PAGE = Template("""<!doctype html>
<html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$title · $site</title><link rel="stylesheet" href="style.css"></head>
<body><aside class="sidebar"><h1>$site</h1><small>Docs-as-Code Pipeline</small>$nav</aside>
<main>$body$footer</main></body></html>""")

TEMPLATE_FINGERPRINT = hashlib.sha256((CSS + PAGE.template).encode("utf-8")).hexdigest()
DIAGRAMS = (("components", "components.svg"), ("classes", "classes.svg"))
esc = html.escape


def slugify(text: str) -> str:
    return re.sub(r"[^\w]+", "-", text.lower()).strip("-") or "x"


@dataclass
class Page:
    name: str        # kaynak dosya
    slug: str        # çıktı dosya adı (uzantısız)
    title: str
    body: str
    toc: list        # (seviye, başlık, anchor)


@dataclass
class Site:
    pages: list
    diagrams: dict   # ad -> satır içi SVG ya da None
    graph: dict
    classes: list
    findings: list = field(default_factory=list)
    coverage: float = 1.0
    title: str = "Mimari Dokümantasyon"


def render_doc(doc: Section) -> Page:
    seen: dict = {}
    toc: list = []

    def anchor(t: str) -> str:
        base = slugify(t)
        n = seen.get(base, 0)
        seen[base] = n + 1
        return base if n == 0 else f"{base}-{n}"

    def walk(sec: Section) -> str:
        out = []
        for c in sec.children:
            if isinstance(c, Paragraph):
                out.append(adapter_for(c.fmt).to_html(c.text))
            else:
                a = anchor(c.title)
                toc.append((c.level, c.title, a))
                n = min(c.level, 6)
                out.append(f'<h{n} id="{a}">{esc(c.title)}</h{n}>')
                out.append(walk(c))
        return "\n".join(out)

    body = walk(doc)
    title = next((t for lvl, t, _ in toc if lvl == 1), doc.title)
    return Page(doc.title, slugify(doc.title), title, body, toc)


def _load_svg(path: Path):
    if not path.exists():
        return None
    s = path.read_text(encoding="utf-8")
    return s[s.index("<svg"):]


def build_site(docs: list, graph: dict, classes: list, diagram_dir: Path,
               findings: list = (), coverage: float = 1.0) -> Site:
    return Site(pages=[render_doc(d) for d in docs],
                diagrams={n: _load_svg(diagram_dir / f) for n, f in DIAGRAMS},
                graph=graph, classes=classes, findings=list(findings), coverage=coverage)


def _nav(site: Site, current: str) -> str:
    act = lambda s: ' class="active"' if s == current else ""   # noqa: E731
    items = [f'<a{act("index")} href="index.html">Genel Bakış</a>']
    for p in site.pages:
        items.append(f'<a{act(p.slug)} href="{p.slug}.html">{esc(p.title)}</a>')
        if p.slug == current:
            items += [f'<a class="toc l{lvl}" href="#{a}">{esc(t)}</a>'
                      for lvl, t, a in p.toc if 2 <= lvl <= 3]
    items.append(f'<a{act("panel")} href="panel.html">Panel</a>')
    return "".join(items)


def _wrap(site: Site, current: str, title: str, body: str, footer: str) -> str:
    return PAGE.safe_substitute(title=esc(title), site=esc(site.title),
                                nav=_nav(site, current), body=body,
                                footer=f"<footer>{footer}</footer>" if footer else "")


def _fitness(site: Site) -> str:
    if not site.findings:
        return ('<h2>Mimari Uygunluk</h2><p><span class="badge ok">GEÇTİ</span> '
                "Belgeler ve kod birbiriyle tutarlı.</p>")
    rows = []
    for f in site.findings:
        cls, label = ("err", "HATA") if f.level == "error" else ("warn", "UYARI")
        msg = re.sub(r"`([^`]+)`", r"<code>\1</code>", esc(f.message))
        rows.append(f'<tr><td><span class="badge {cls}">{label}</span></td><td>{esc(f.where)}</td><td>{msg}</td></tr>')
    return ("<h2>Mimari Uygunluk</h2><table><tr><th>Seviye</th><th>Kaynak</th><th>Bulgu</th></tr>"
            + "".join(rows) + "</table>")


def _overview(site: Site) -> str:
    stats = [("Belge", len(site.pages)), ("Modül", len(site.graph)), ("Sınıf", len(site.classes)),
             ("Bağımlılık", sum(len(v) for v in site.graph.values())),
             ("Belge kapsama", f"%{site.coverage * 100:.0f}")]
    cards = "".join(f'<div class="card"><b>{n}</b><span>{k}</span></div>' for k, n in stats)
    docs = "".join(f'<li><a href="{p.slug}.html">{esc(p.title)}</a> '
                   f'<span class="muted">— {esc(p.name)}</span></li>' for p in site.pages)
    figs = "".join(f'<div class="diagram">{svg}</div>' if svg else
                   '<p class="muted">Diyagram yok (Graphviz kurulu değil).</p>'
                   for svg in site.diagrams.values())
    rows = []
    for mod, deps in sorted(site.graph.items()):
        cell = ", ".join(f"<code>{esc(d)}</code>" for d in sorted(deps)) or "—"
        rows.append(f"<tr><td><code>{esc(mod)}</code></td><td>{cell}</td></tr>")
    return (f"<h1>{esc(site.title)}</h1><div class=\"cards\">{cards}</div>"
            f"{_fitness(site)}<h2>Belgeler</h2><ul>{docs}</ul><h2>Diyagramlar</h2>{figs}"
            f"<h2>Bağımlılıklar</h2><table><tr><th>Modül</th><th>Kullandığı modüller</th></tr>"
            f"{''.join(rows)}</table>")


def render_index(site: Site) -> str:
    return _wrap(site, "index", "Genel Bakış", _overview(site), "")


def render_doc_page(site: Site, page: Page) -> str:
    return _wrap(site, page.slug, page.title,
                 f"<article>{page.body}</article>", f"Kaynak: <code>{esc(page.name)}</code>")


def render_print(site: Site) -> str:
    """PDF için tüm site tek sayfada: genel bakış + her belge ayrı sayfada."""
    parts = [_overview(site)] + [f'<section class="doc"><article>{p.body}</article></section>'
                                 for p in site.pages]
    return _wrap(site, "print", site.title, "\n".join(parts), "")
