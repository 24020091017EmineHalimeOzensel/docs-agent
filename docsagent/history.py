"""Panel: çalıştırma geçmişi, sürümler arası belge farkı (diff) ve pipeline durumu."""
from __future__ import annotations

import difflib
import json
import shutil
from datetime import datetime

from .render import _wrap, esc

HIST_MAX = 30
BADGE = {"ran": ("ok", "ÇALIŞTI"), "skipped": ("skip", "ATLANDI"), "failed": ("err", "HATA")}


def load_history(ctx) -> list:
    p = ctx.root / ".docs-agent" / "history.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def _diffs(ctx) -> dict:
    out = {}
    for key in sorted(ctx.changed("doc")):
        name = key[4:]
        new_p, old_p = ctx.docs_dir / name, ctx.root / ".docs-agent" / "snapshots" / name
        if not new_p.exists():
            out[name] = {"new": False, "text": "(belge silindi)"}
        elif not old_p.exists():
            out[name] = {"new": True, "text": ""}
        else:
            d = list(difflib.unified_diff(old_p.read_text(encoding="utf-8-sig").splitlines(),
                                          new_p.read_text(encoding="utf-8-sig").splitlines(),
                                          "önceki sürüm", "bu sürüm", lineterm="", n=2))
            out[name] = {"new": False, "text": "\n".join(d[:80] + (["… (kısaltıldı)"] if len(d) > 80 else []))}
    return out


def record(ctx, results: list, ok: bool) -> None:
    """Çalıştırmayı geçmişe yazar, başarılıysa belge anlık görüntülerini günceller, paneli üretir."""
    err = sum(f.level == "error" for f in ctx.findings)
    entry = {"time": datetime.now().strftime("%d.%m.%Y %H:%M:%S"), "status": "ok" if ok else "failed",
             "total_ms": round(sum(r.seconds for r in results) * 1000, 1),
             "stages": [{"name": r.name, "status": r.status, "ms": round(r.seconds * 1000, 1),
                         "detail": r.detail} for r in results],
             "errors": err, "warnings": len(ctx.findings) - err,
             "coverage": round(ctx.coverage, 3), "diffs": _diffs(ctx),
             "findings": [{"level": f.level, "rule": f.rule, "message": f.message, "where": f.where}
                          for f in ctx.findings]}
    hist = load_history(ctx)
    prev = hist[-1].get("version", 0) if hist else 0
    bump = ok and bool(ctx.changed("doc") or ctx.changed("code"))
    entry["version"] = prev + 1 if bump else prev
    hist = (hist + [entry])[-HIST_MAX:]
    d = ctx.root / ".docs-agent"
    d.mkdir(exist_ok=True)
    (d / "history.json").write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
    if ctx.docs:
        for key in ctx.current:
            if key.startswith("doc:"):
                dst = d / "snapshots" / key[4:]
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ctx.docs_dir / key[4:], dst)
    if ctx.site is not None:
        ctx.out_dir.mkdir(parents=True, exist_ok=True)
        if bump:
            _archive(ctx, entry["version"])
        (ctx.out_dir / "panel.html").write_text(render_panel(ctx.site, hist, ctx.out_dir), encoding="utf-8")


def _archive(ctx, version: int) -> None:
    """Sürümlenmiş site: her içerik değişikliğinde sitenin HTML kopyası versions/vN altında saklanır."""
    root = ctx.out_dir / "versions"
    dst = root / f"v{version}"
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    for f in ctx.out_dir.glob("*.html"):
        if f.name not in ("panel.html", "print.html"):
            text = f.read_text(encoding="utf-8").replace('href="panel.html"', 'href="../../panel.html"')
            (dst / f.name).write_text(text, encoding="utf-8")
    shutil.copy2(ctx.out_dir / "style.css", dst / "style.css")
    for old in sorted(root.glob("v*"), key=lambda p: int(p.name[1:]))[:-10]:
        shutil.rmtree(old, ignore_errors=True)


def _diff_html(text: str) -> str:
    out = []
    for line in text.splitlines():
        if line.startswith(("@@", "---", "+++")):
            c = "h"
        else:
            c = "a" if line.startswith("+") else "d" if line.startswith("-") else ""
        out.append(f'<span class="{c}">{esc(line)}</span>')
    return "\n".join(out)


def render_panel(site, hist: list, out_dir) -> str:
    last = hist[-1]
    ok = last["status"] == "ok"
    passed = sum(h["status"] == "ok" for h in hist)
    banner = (f'<span class="badge {"ok" if ok else "err"}">{"BAŞARILI" if ok else "BAŞARISIZ"}</span> '
             )
    stats = [("Son süre", f'{last["total_ms"]:.0f} ms'), ("Çalıştırma", len(hist)),
             ("Başarı oranı", f"%{passed / len(hist) * 100:.0f}"),
             ("Hata / Uyarı", f'{last["errors"]} / {last["warnings"]}')]
    cards = "".join(f'<div class="card"><b>{v}</b><span>{k}</span></div>' for k, v in stats)

    mx = max((s["ms"] for s in last["stages"]), default=1) or 1
    rows = []
    for s in last["stages"]:
        cls, label = BADGE[s["status"]]
        rows.append(f'<tr><td><code>{esc(s["name"])}</code></td><td><span class="badge {cls}">{label}</span></td>'
                    f'<td class="bw"><div class="bar" style="width:{max(s["ms"] / mx * 100, 1):.0f}%"></div></td>'
                    f'<td>{s["ms"]:.1f} ms</td><td>{esc(s["detail"])}</td></tr>')
    stages = ("<table><tr><th>Aşama</th><th>Durum</th><th>Süre</th><th>ms</th><th>Ayrıntı</th></tr>"
              + "".join(rows) + "</table>")

    recent = hist[-12:]
    top = max(h["total_ms"] for h in recent) or 1
    chart = '<div class="hbar">' + "".join(
        f'<div class="{"f" if h["status"] != "ok" else ""}" title="{h["total_ms"]:.0f} ms" '
        f'style="height:{max(h["total_ms"] / top * 100, 3):.0f}%"></div>' for h in recent) + "</div>"

    hrows = []
    for i, h in enumerate(reversed(hist), 1):
        cls = "ok" if h["status"] == "ok" else "err"
        label = "BAŞARILI" if h["status"] == "ok" else "BAŞARISIZ"
        changed = ", ".join(f"<code>{esc(n)}</code>" for n in h["diffs"]) or "—"
        v = h.get("version")
        vcell = "—" if not v else (f'<a href="versions/v{v}/index.html">v{v}</a>'
                                   if (out_dir / "versions" / f"v{v}" / "index.html").exists() else f"v{v}")
        hrows.append(f'<tr><td>{len(hist) - i + 1}</td><td>{vcell}</td>'
                     f'<td><span class="badge {cls}">{label}</span></td><td>{h["total_ms"]:.0f} ms</td>'
                     f'<td>{changed}</td><td>{h["errors"]} / {h["warnings"]}</td></tr>')
    history = ("<table><tr><th>#</th><th>Sürüm</th><th>Durum</th><th>Süre</th><th>Değişen belgeler</th>"
               "<th>Hata / Uyarı</th></tr>" + "".join(hrows) + "</table>")

    items = last.get("findings")
    if items is None:
        findings = '<p class="muted">Bu kayıt bulgu listesini taşımıyor.</p>'
    elif not items:
        findings = '<p class="muted">Sapma yok.</p>'
    else:
        frows = []
        for f in items:
            cls = "err" if f["level"] == "error" else "warn"
            label = "HATA" if f["level"] == "error" else "UYARI"
            frows.append(f'<tr><td><span class="badge {cls}">{label}</span></td>'
                         f'<td>{esc(f["message"])}</td><td>{esc(f["where"])}</td></tr>')
        findings = ("<table><tr><th>Düzey</th><th>Bulgu</th><th>Yer</th></tr>"
                    + "".join(frows) + "</table>")

    diffs = ""
    for name, d in last["diffs"].items():
        body = ('<p class="muted">Yeni belge, karşılaştırılacak önceki sürüm yok.</p>' if d["new"]
                else f'<pre class="diff">{_diff_html(d["text"])}</pre>')
        diffs += f"<h3><code>{esc(name)}</code></h3>{body}"
    diffs = diffs or '<p class="muted">Bu çalıştırmada belgeler değişmedi.</p>'

    body = (f"<h1>Panel</h1><p>{banner}</p><div class=\"cards\">{cards}</div>"
            f"<h2>Pipeline durumu (son çalıştırma)</h2>{stages}"
            f"<h2>Uygunluk</h2>{findings}"
            f"<h2>Süre geçmişi (son {len(recent)} çalıştırma)</h2>{chart}"
            f'<p class="muted">Her çubuk bir çalıştırma (en yüksek {top:.0f} ms, kırmızı = başarısız). Kısa çubuklar artımlı üretimde atlanan aşamaları gösterir.</p>'
            f"<h2>Sürüm farkı (son çalıştırma)</h2>{diffs}<h2>Çalıştırma geçmişi</h2>{history}")
    return _wrap(site, "panel", "Panel", body, "")
