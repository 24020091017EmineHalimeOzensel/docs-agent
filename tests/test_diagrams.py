from pathlib import Path

from docsagent.diagrams import class_dot, component_dot, render_svg
from docsagent.extract import ClassInfo, build_classes


def test_component_dot_edges():
    assert '"a" -> "b"' in component_dot({"a": {"b"}, "b": set()})


def test_class_dot_inheritance():
    cs = [ClassInfo("m", "Base", [], ["run"]), ClassInfo("m", "Child", ["Base"], [])]
    assert '"Child" -> "Base"' in class_dot(cs)


def test_build_classes_self():
    names = {c.name for c in build_classes(Path(__file__).parent.parent)}
    assert {"Section", "MarkdownAdapter"} <= names


def test_render_without_dot(monkeypatch, tmp_path):
    monkeypatch.setattr("docsagent.diagrams.shutil.which", lambda _: None)
    assert render_svg("digraph{}", tmp_path / "x.svg") is False
