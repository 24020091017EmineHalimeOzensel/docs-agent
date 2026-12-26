from pathlib import Path

from docsagent.extract import build_graph


def test_internal_edges_only(tmp_path):
    pkg = tmp_path / "app"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "a.py").write_text("import os\nfrom . import b\nfrom app.c import f\n")
    (pkg / "b.py").write_text("from .c import f\n")
    (pkg / "c.py").write_text("import json\n")
    g = build_graph(tmp_path)
    assert g["app.a"] == {"app.b", "app.c"}
    assert g["app.b"] == {"app.c"}
    assert g["app.c"] == set()


def test_self_analysis():
    g = build_graph(Path(__file__).parent.parent)
    assert "docsagent.model" in g["docsagent.adapters"]
    assert not any(k.startswith("atolyem") for k in g)
