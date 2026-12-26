import json

from docsagent.pipeline import Context, default_pipeline


def ctx_for(tmp_path):
    (tmp_path / "docs").mkdir(exist_ok=True)
    pkg = tmp_path / "app"
    pkg.mkdir(exist_ok=True)
    (pkg / "__init__.py").write_text("")
    return Context(tmp_path, tmp_path / "docs", tmp_path / "site")


def run(tmp_path):
    return default_pipeline(pdf=False).run(ctx_for(tmp_path))


def history(tmp_path):
    return json.loads((tmp_path / ".docs-agent" / "history.json").read_text(encoding="utf-8"))


def test_history_diff_and_panel(tmp_path):
    doc = tmp_path / "docs" / "a.md"
    (tmp_path / "docs").mkdir()
    doc.write_text("# A\n\neski satir\n", encoding="utf-8")
    run(tmp_path)
    assert history(tmp_path)[0]["diffs"]["a.md"]["new"] is True
    doc.write_text("# A\n\nyeni satir\n", encoding="utf-8")
    run(tmp_path)
    h = history(tmp_path)
    assert len(h) == 2 and "+yeni satir" in h[1]["diffs"]["a.md"]["text"]
    panel = (tmp_path / "site" / "panel.html").read_text(encoding="utf-8")
    assert "BAŞARILI" in panel and "yeni satir" in panel and "ÇALIŞTI" in panel


def test_failed_run_is_recorded(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text("# A\n\n`Ghost` yok.\n", encoding="utf-8")
    run(tmp_path)
    assert history(tmp_path)[-1]["status"] == "failed"
    assert "BAŞARISIZ" in (tmp_path / "site" / "panel.html").read_text(encoding="utf-8")


def test_versions_are_archived_only_on_content_change(tmp_path):
    (tmp_path / "docs").mkdir()
    doc = tmp_path / "docs" / "a.md"
    doc.write_text("# A\n\nbir\n", encoding="utf-8")
    run(tmp_path)
    run(tmp_path)                                   # değişiklik yok -> yeni sürüm yok
    doc.write_text("# A\n\niki\n", encoding="utf-8")
    run(tmp_path)
    assert [h["version"] for h in history(tmp_path)] == [1, 1, 2]
    v1 = (tmp_path / "site" / "versions" / "v1" / "a-md.html").read_text(encoding="utf-8")
    v2 = (tmp_path / "site" / "versions" / "v2" / "a-md.html").read_text(encoding="utf-8")
    assert "bir" in v1 and "iki" in v2 and "../../panel.html" in v2
    assert 'href="versions/v2/index.html"' in (tmp_path / "site" / "panel.html").read_text(encoding="utf-8")
