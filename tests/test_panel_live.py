import json
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from docsagent.panel_server import bind
from docsagent.pipeline import Context, default_pipeline


def _start(root: Path):
    httpd = bind(root, 0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


def test_panel_roundtrip(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "a.md").write_text("# A\n\n`YokSinif` kodda yok.\n", encoding="utf-8")
    pkg = tmp_path / "app"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("class Gorunen:\n    def calis(self):\n        return 1\n", encoding="utf-8")
    httpd, base = _start(tmp_path)
    try:
        page = urlopen(base + "/").read().decode("utf-8")
        assert "Çalıştır" in page and "Uygunluk" in page
        status = json.loads(urlopen(base + "/api/status").read())
        assert status["docs"][0]["name"] == "a.md"
        bad = Request(base + "/api/doc", data=json.dumps({"name": "../x.md", "text": "a"}).encode(),
                      method="PUT", headers={"Content-Type": "application/json"})
        try:
            urlopen(bad)
            raise AssertionError("yol kabul edildi")
        except HTTPError as exc:
            assert exc.code == 400
        missing = Request(base + "/api/open", data=json.dumps({"path": str(tmp_path / "yok")}).encode(),
                          method="POST", headers={"Content-Type": "application/json"})
        try:
            urlopen(missing)
            raise AssertionError("olmayan klasör kabul edildi")
        except HTTPError as exc:
            assert exc.code == 400
        run = Request(base + "/api/run", data=json.dumps({"force": True, "pdf": False, "failOn": "error"}).encode(),
                      method="POST", headers={"Content-Type": "application/json"})
        body = json.loads(urlopen(run).read())
        assert body["ok"] is False
        assert any("YokSinif" in f["message"] for f in body["findings"])
        assert any("Gorunen" in f["message"] for f in body["findings"])
        put = Request(base + "/api/doc", data=json.dumps({
            "name": "a.md",
            "text": "# A\n\n`Gorunen` çalışır. `Gorunen.calis()` vardır.\n",
        }).encode(), method="PUT", headers={"Content-Type": "application/json"})
        assert json.loads(urlopen(put).read())["ok"] is True
        again = json.loads(urlopen(run).read())
        assert again["ok"] is True
        assert (tmp_path / "site" / "index.html").is_file()
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_atolyem_drift():
    root = Path(__file__).resolve().parents[1] / "ornek" / "atolyem"
    ctx = Context(root, root / "docs", root / "site")
    results = default_pipeline(pdf=False).run(ctx)
    assert results[-1].status == "failed"
    text = " ".join(f.message for f in ctx.findings)
    assert "GarantiMasasi" in text
    assert "ParcaDeposu" in text
