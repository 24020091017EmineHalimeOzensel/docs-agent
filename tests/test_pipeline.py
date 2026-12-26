from docsagent.pipeline import Context, Pipeline, Stage, default_pipeline


def make_ctx(tmp_path):
    (tmp_path / "docs").mkdir(exist_ok=True)
    if not (tmp_path / "docs" / "a.md").exists():
        (tmp_path / "docs" / "a.md").write_text("# A\n\nmetin\n", encoding="utf-8")
    pkg = tmp_path / "app"
    pkg.mkdir(exist_ok=True)
    (pkg / "__init__.py").write_text("")
    if not (pkg / "m.py").exists():
        (pkg / "m.py").write_text("class X: pass\n")
    return Context(tmp_path, tmp_path / "docs", tmp_path / "site")


def status(results):
    return {r.name: r.status for r in results}


def test_incremental_runs(tmp_path):
    assert status(default_pipeline(pdf=False).run(make_ctx(tmp_path)))["diagrams"] == "ran"
    assert status(default_pipeline(pdf=False).run(make_ctx(tmp_path)))["diagrams"] == "skipped"

    (tmp_path / "app" / "m.py").write_text("class X: pass\nclass Y: pass\n")   # kod değişti
    assert status(default_pipeline(pdf=False).run(make_ctx(tmp_path)))["diagrams"] == "ran"

    (tmp_path / "docs" / "a.md").write_text("# A\n\nyeni metin\n", encoding="utf-8")  # yalnız belge
    ctx = make_ctx(tmp_path)
    assert status(default_pipeline(pdf=False).run(ctx))["diagrams"] == "skipped"
    # (state kaydedildiği için ctx.previous önceki hali tutar, current yenisini)
    assert ctx.changed("doc") == {"doc:a.md"}


def test_force_reruns(tmp_path):
    default_pipeline(pdf=False).run(make_ctx(tmp_path))
    ctx = make_ctx(tmp_path)
    ctx.force = True
    assert status(default_pipeline(pdf=False).run(ctx))["diagrams"] == "ran"


def test_template_method_failure_stops_and_keeps_state(tmp_path):
    class Boom(Stage):
        name = "boom"

        def execute(self, ctx):
            raise ValueError("kırıldı")

    ctx = make_ctx(tmp_path)
    results = Pipeline([Boom(), default_pipeline(pdf=False).stages[0]]).run(ctx)
    assert [r.status for r in results] == ["failed"]
    assert "ValueError" in results[0].detail
    assert not ctx.state_path.exists()


def test_gate_fails_on_doc_code_drift_but_still_publishes(tmp_path):
    ctx = make_ctx(tmp_path)
    (tmp_path / "docs" / "a.md").write_text("# A\n\n`Ghost` diye bir sınıf yok.\n", encoding="utf-8")
    results = default_pipeline(pdf=False).run(ctx)
    assert [r.name for r in results if r.status == "failed"] == ["gate"]
    assert (tmp_path / "site" / "index.html").exists()
    assert "HATA" in (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert not ctx.state_path.exists()


def test_fail_on_never_and_warning(tmp_path):
    ctx = make_ctx(tmp_path)     # class X belgede geçmiyor -> yalnızca uyarı
    assert not [r for r in default_pipeline(pdf=False).run(ctx) if r.status == "failed"]
    (tmp_path / "docsagent.toml").write_text('[fitness]\nfail_on = "warning"\n')
    res = default_pipeline(pdf=False).run(make_ctx(tmp_path))
    assert [r.name for r in res if r.status == "failed"] == ["gate"]
