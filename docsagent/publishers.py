"""Strategy deseni: aynı site modelini farklı çıktı biçimlerine (HTML, PDF) yayınlar."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path

from .render import CSS, render_doc_page, render_index, render_print

BROWSER_PATHS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def _anything_changed(ctx) -> bool:
    return bool(ctx.changed("doc") or ctx.changed("code") or ctx.changed("tpl") or ctx.changed("cfg"))


class Publisher(ABC):
    """Strateji arayüzü: pipeline hangi biçime yayınlandığını bilmez."""

    @abstractmethod
    def needs_run(self, ctx) -> bool: ...

    @abstractmethod
    def publish(self, ctx) -> str: ...


class HtmlPublisher(Publisher):
    def needs_run(self, ctx) -> bool:
        return _anything_changed(ctx) or not (ctx.out_dir / "index.html").exists()

    def publish(self, ctx) -> str:
        site, out = ctx.site, ctx.out_dir
        out.mkdir(parents=True, exist_ok=True)
        (out / "style.css").write_text(CSS, encoding="utf-8")
        names = lambda d: {k for k in d if k.startswith("doc:")}   # noqa: E731
        rewrite_all = (bool(ctx.changed("tpl")) or names(ctx.previous) != names(ctx.current)
                       or any(not (out / f"{p.slug}.html").exists() for p in site.pages))
        changed = {k[4:] for k in ctx.changed("doc")}
        written = 0
        for p in site.pages:
            if rewrite_all or p.name in changed:
                (out / f"{p.slug}.html").write_text(render_doc_page(site, p), encoding="utf-8")
                written += 1
        (out / "index.html").write_text(render_index(site), encoding="utf-8")
        for asset in ctx.docs_dir.rglob("*"):
            if asset.is_file() and asset.suffix.lower() in {".svg", ".png", ".jpg", ".jpeg", ".webp"}:
                dest = out / asset.relative_to(ctx.docs_dir)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(asset, dest)
        expected = {"index.html", "print.html", "panel.html"} | {f"{p.slug}.html" for p in site.pages}
        for stale in out.glob("*.html"):
            if stale.name not in expected:
                stale.unlink()
        return f"HTML: {written} sayfa yazıldı, {len(site.pages) - written} değişmedi"


def find_browser():
    for name in ("msedge", "chrome", "google-chrome", "chromium", "chromium-browser"):
        path = shutil.which(name)
        if path:
            return path
    return next((p for p in BROWSER_PATHS if Path(p).exists()), None)


def pdf_command(browser: str, html_file: Path, pdf_file: Path, profile: Path) -> list:
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
           f"--user-data-dir={profile}", f"--print-to-pdf={pdf_file}"]
    if os.environ.get("CI"):
        cmd.append("--no-sandbox")
    return cmd + [html_file.resolve().as_uri()]


class PdfPublisher(Publisher):
    """HTML'i başsız (headless) Edge/Chrome ile PDF'e basar — ek kütüphane gerekmez."""
    filename = "architecture.pdf"

    def needs_run(self, ctx) -> bool:
        if find_browser() is None:
            return False
        return _anything_changed(ctx) or not (ctx.out_dir / self.filename).exists()

    def publish(self, ctx) -> str:
        browser = find_browser()
        if browser is None:
            return "PDF: Edge/Chrome bulunamadı, atlandı"
        out = ctx.out_dir
        out.mkdir(parents=True, exist_ok=True)
        (out / "style.css").write_text(CSS, encoding="utf-8")
        page, pdf = out / "print.html", out / self.filename
        page.write_text(render_print(ctx.site), encoding="utf-8")
        pdf.unlink(missing_ok=True)
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run(pdf_command(browser, page, pdf.resolve(), Path(profile)),
                           capture_output=True, timeout=120)
        if not pdf.exists() or pdf.stat().st_size == 0:
            raise RuntimeError("tarayıcı PDF üretemedi")
        return f"PDF: {self.filename} ({pdf.stat().st_size // 1024} KB)"
