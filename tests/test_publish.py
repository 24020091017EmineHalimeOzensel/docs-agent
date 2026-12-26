from pathlib import Path

from docsagent.adapters import AsciiDocAdapter, adapter_for
from docsagent.pipeline import Context, default_pipeline
from docsagent.publishers import HtmlPublisher, PdfPublisher, Publisher, pdf_command
from docsagent.render import render_doc, slugify
from docsagent.adapters import MarkdownAdapter


def test_slugify_and_adapter_lookup():
    assert slugify("architecture.md") == "architecture-md"
    assert isinstance(adapter_for("adoc"), AsciiDocAdapter)


def test_adoc_to_html():
    out = AsciiDocAdapter().to_html("* *kalın* madde\n* `kod`\n\n----\nx < y\n----")
    assert "<strong>kalın</strong>" in out and "<code>kod</code>" in out
    assert "x &lt; y" in out and "<pre>" in out


def test_render_doc_headings_and_markdown_table():
    doc = MarkdownAdapter().parse("# Başlık\n\n## Alt\n\n| a | b |\n|---|---|\n| 1 | 2 |\n", "x.md")
    page = render_doc(doc)
    assert '<h1 id="başlık">' in page.body and "<table>" in page.body
    assert page.title == "Başlık" and page.toc[1][1] == "Alt"


def stage(results, name):
    return next(r for r in results if r.name == name)


def make_ctx(tmp_path):
    d = tmp_path / "docs"
    d.mkdir(exist_ok=True)
    for n in ("a", "b"):
        if not (d / f"{n}.md").exists():
            (d / f"{n}.md").write_text(f"# {n.upper()}\n\nmetin\n", encoding="utf-8")
    pkg = tmp_path / "app"
    pkg.mkdir(exist_ok=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "m.py").write_text("class X: pass\n")
    return Context(tmp_path, d, tmp_path / "site")


def test_incremental_html_publish(tmp_path):
    r = default_pipeline(pdf=False).run(make_ctx(tmp_path))
    assert "2 sayfa yazıldı" in stage(r, "publish").detail
    assert (tmp_path / "site" / "index.html").exists() and (tmp_path / "site" / "a-md.html").exists()

    r = default_pipeline(pdf=False).run(make_ctx(tmp_path))
    assert stage(r, "publish").status == "skipped"

    (tmp_path / "docs" / "a.md").write_text("# A\n\nyeni\n", encoding="utf-8")
    r = default_pipeline(pdf=False).run(make_ctx(tmp_path))
    assert "1 sayfa yazıldı, 1 değişmedi" in stage(r, "publish").detail

    (tmp_path / "docs" / "b.md").unlink()
    default_pipeline(pdf=False).run(Context(tmp_path, tmp_path / "docs", tmp_path / "site"))
    assert not (tmp_path / "site" / "b-md.html").exists()


def test_strategies_share_interface():
    assert all(issubclass(c, Publisher) for c in (HtmlPublisher, PdfPublisher))


def test_pdf_command_and_missing_browser(monkeypatch, tmp_path):
    cmd = pdf_command("edge.exe", tmp_path / "p.html", tmp_path / "o.pdf", tmp_path / "prof")
    assert "--headless=new" in cmd and any(a.startswith("--print-to-pdf=") for a in cmd)
    assert cmd[-1].startswith("file://")
    monkeypatch.setattr("docsagent.publishers.find_browser", lambda: None)
    assert not PdfPublisher().needs_run(make_ctx(tmp_path))
    assert "bulunamadı" in PdfPublisher().publish(make_ctx(tmp_path))
