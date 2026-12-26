from docsagent.adapters import AsciiDocAdapter, MarkdownAdapter, load_docs
from docsagent.model import Section

MD = "# Mimari\n\nmetin\n\n## Bileşenler\n\n```\n# başlık değil\n```\n\n## Dağıtım\n\nCI\n"
ADOC = "= Kılavuz\n\nmetin\n\n== Kurulum\n\n----\n= başlık değil\n----\n"


def titles(root):
    return [n.title for n in root.walk() if isinstance(n, Section)]


def test_markdown_tree_and_fence():
    assert titles(MarkdownAdapter().parse(MD, "a.md")) == ["a.md", "Mimari", "Bileşenler", "Dağıtım"]


def test_asciidoc_same_model():
    assert titles(AsciiDocAdapter().parse(ADOC, "g.adoc")) == ["g.adoc", "Kılavuz", "Kurulum"]


def test_load_docs_reads_both_formats(tmp_path):
    (tmp_path / "a.md").write_text(MD, encoding="utf-8")
    (tmp_path / "g.adoc").write_text(ADOC, encoding="utf-8")
    assert [d.title for d in load_docs(tmp_path)] == ["a.md", "g.adoc"]
