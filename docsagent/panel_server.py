"""Yerel panel: hattı çalıştırır, sapmayı, belgeyi ve farkı gösterir."""
from __future__ import annotations

import json
import re
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .adapters import get_adapter
from .fitness import load_config
from .model import Section
from .pipeline import Context, default_pipeline
from .render import render_doc, slugify

PAGE = Path(__file__).with_name("panel_page.html")
DOC_EXT = {".md", ".markdown", ".adoc", ".asciidoc"}
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".json": "application/json; charset=utf-8",
    ".dot": "text/plain; charset=utf-8",
}
DIAGRAM_TITLES = {
    "kullanim": "Kullanım durumu",
    "sira": "Sıra",
    "akis": "Akış",
    "sinif": "Sınıf",
    "components": "Bileşen, koddan",
    "classes": "Sınıf, koddan",
}


class Session:
    def __init__(self, root: Path):
        self.root = root.resolve()
        here = Path(__file__).resolve().parents[1]
        self.tool_root = here if (here / "docs").is_dir() else self.root
        self.lock = threading.Lock()


def _under(root: Path, rel: str) -> Path:
    rel = rel.replace("\\", "/").lstrip("/")
    if not rel or any(part == ".." for part in Path(rel).parts) or ":" in rel:
        raise ValueError("Yol geçersiz")
    path = (root / rel).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Yol geçersiz")
    return path


def doc_path(root: Path, name: str) -> Path:
    if not name or name.startswith(("/", "\\")) or ":" in name:
        raise ValueError("Belge yolu geçersiz")
    path = _under(root / "docs", name)
    if path.suffix.lower() not in DOC_EXT:
        raise ValueError("Yalnızca Markdown ve AsciiDoc açılır")
    return path


def list_docs(root: Path) -> list:
    docs = root / "docs"
    if not docs.is_dir():
        return []
    items = []
    for path in sorted(docs.rglob("*")):
        adapter = get_adapter(path) if path.is_file() else None
        if not adapter:
            continue
        name = path.relative_to(docs).as_posix()
        parsed = adapter.parse(path.read_text(encoding="utf-8-sig"), name)
        headings = [{"level": n.level, "title": n.title}
                    for n in parsed.walk() if isinstance(n, Section) and n.level]
        slug = slugify(name)
        items.append({
            "name": name,
            "title": headings[0]["title"] if headings else name,
            "headings": headings,
            "published": (root / "site" / f"{slug}.html").is_file(),
            "slug": slug,
        })
    return items


def preview_html(name: str, text: str) -> str:
    adapter = get_adapter(Path(name))
    if adapter is None:
        raise ValueError("Bu biçim okunamıyor")
    body = render_doc(adapter.parse(text, name)).body
    body = re.sub(r"(?is)<script\b.*?</script>", "", body)
    parent = Path(name).parent.as_posix()
    prefix = "/repo/docs/" if parent == "." else f"/repo/docs/{parent}/"
    return re.sub(r'(src=")(?!/|https?:|data:)', lambda m: m.group(1) + prefix, body)


def read_doc(root: Path, name: str) -> dict:
    path = doc_path(root, name)
    if not path.is_file():
        raise ValueError("Belge bulunamadı")
    text = path.read_text(encoding="utf-8-sig")
    return {"name": name, "text": text, "html": preview_html(name, text)}


def write_doc(root: Path, name: str, text: str) -> None:
    if not isinstance(text, str) or len(text) > 400_000:
        raise ValueError("Belge metni geçersiz")
    path = doc_path(root, name)
    if not path.is_file():
        raise ValueError("Belge bulunamadı")
    path.write_text(text, encoding="utf-8")


def list_diagrams(root: Path) -> list:
    out = []
    folder = root / "docs" / "diyagramlar"
    if folder.is_dir():
        for path in sorted(folder.glob("*.svg")):
            out.append({
                "title": DIAGRAM_TITLES.get(path.stem, path.stem),
                "url": "/repo/docs/diyagramlar/" + path.name,
                "kind": "svg",
            })
    generated = root / "site" / "diagrams"
    for stem in ("components", "classes"):
        svg = generated / f"{stem}.svg"
        dot = generated / f"{stem}.dot"
        if svg.is_file():
            out.append({"title": DIAGRAM_TITLES[stem], "url": f"/site/diagrams/{stem}.svg", "kind": "svg"})
        elif dot.is_file():
            out.append({"title": DIAGRAM_TITLES[stem], "url": f"/site/diagrams/{stem}.dot", "kind": "dot"})
    return out


def presets(session: Session) -> list:
    items = []
    if (session.tool_root / "docs").is_dir():
        items.append({"id": "self", "label": "Ajan", "path": str(session.tool_root)})
    example = session.tool_root / "ornek" / "atolyem"
    if (example / "docs").is_dir():
        items.append({"id": "atolyem", "label": "Atölye", "path": str(example)})
    return items


def status(session: Session) -> dict:
    root = session.root
    hist_path = root / ".docs-agent" / "history.json"
    history = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.is_file() else []
    preset = ""
    for item in presets(session):
        if Path(item["path"]).resolve() == root:
            preset = item["id"]
    return {
        "root": str(root),
        "preset": preset,
        "presets": presets(session),
        "failOn": load_config(root).get("fail_on", "error"),
        "docs": list_docs(root),
        "diagrams": list_diagrams(root),
        "history": history,
        "hasSite": (root / "site" / "index.html").is_file(),
        "hasPdf": (root / "site" / "architecture.pdf").is_file(),
    }


def open_root(session: Session, path_str: str) -> None:
    path = Path(path_str).expanduser().resolve()
    if not path.is_dir():
        raise ValueError("Klasör bulunamadı")
    if not (path / "docs").is_dir():
        raise ValueError("Bu klasörde docs yok")
    session.root = path


def run_pipeline(root: Path, force: bool, pdf: bool, fail_on: str) -> dict:
    if not (root / "docs").is_dir():
        raise ValueError("docs klasörü yok")
    if fail_on not in ("", "error", "warning", "never"):
        raise ValueError("Eşik geçersiz")
    ctx = Context(root, root / "docs", root / "site", force=force, fail_on_override=fail_on)
    results = default_pipeline(pdf=pdf).run(ctx)
    return {
        "ok": not any(r.status == "failed" for r in results),
        "coverage": ctx.coverage,
        "findings": [{"level": f.level, "rule": f.rule, "message": f.message, "where": f.where}
                     for f in ctx.findings],
        "results": [{"name": r.name, "status": r.status, "ms": round(r.seconds * 1000, 1),
                     "detail": r.detail} for r in results],
        "totalMs": round(sum(r.seconds for r in results) * 1000, 1),
    }


def make_handler(session: Session):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            return

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 500_000:
                raise ValueError("İstek çok büyük")
            raw = self.rfile.read(length) if length else b"{}"
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("İstek geçersiz")
            return data

        def _file(self, path: Path) -> None:
            if not path.is_file():
                self._json(404, {"error": "Dosya yok"})
                return
            ctype = TYPES.get(path.suffix.lower(), "application/octet-stream")
            self._send(200, path.read_bytes(), ctype)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            try:
                if parsed.path in ("/", "/index.html"):
                    self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
                elif parsed.path == "/api/status":
                    self._json(200, status(session))
                elif parsed.path == "/api/doc":
                    name = parse_qs(parsed.query).get("name", [""])[0]
                    self._json(200, read_doc(session.root, name))
                elif parsed.path.startswith("/site/"):
                    self._file(_under(session.root / "site", parsed.path[len("/site/"):]))
                elif parsed.path.startswith("/repo/docs/"):
                    self._file(_under(session.root / "docs", parsed.path[len("/repo/docs/"):]))
                else:
                    self._json(404, {"error": "Adres yok"})
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
            except Exception as exc:  # noqa: BLE001
                self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            try:
                data = self._body()
                if parsed.path == "/api/open":
                    with session.lock:
                        open_root(session, str(data.get("path", "")))
                    self._json(200, status(session))
                elif parsed.path == "/api/run":
                    if not session.lock.acquire(blocking=False):
                        self._json(409, {"error": "Hat zaten çalışıyor"})
                        return
                    try:
                        result = run_pipeline(
                            session.root,
                            bool(data.get("force")),
                            bool(data.get("pdf", True)),
                            str(data.get("failOn", "")),
                        )
                    finally:
                        session.lock.release()
                    self._json(200, result)
                else:
                    self._json(404, {"error": "Adres yok"})
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
            except json.JSONDecodeError:
                self._json(400, {"error": "İstek okunamadı"})
            except Exception as exc:  # noqa: BLE001
                self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

        def do_PUT(self) -> None:
            parsed = urlparse(self.path)
            try:
                data = self._body()
                if parsed.path != "/api/doc":
                    self._json(404, {"error": "Adres yok"})
                    return
                with session.lock:
                    write_doc(session.root, str(data.get("name", "")), data.get("text", ""))
                self._json(200, {"ok": True})
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
            except json.JSONDecodeError:
                self._json(400, {"error": "İstek okunamadı"})
            except Exception as exc:  # noqa: BLE001
                self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

    return Handler


def bind(root: Path, port: int = 0) -> ThreadingHTTPServer:
    session = Session(root)
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(session))


def serve(root: Path, port: int = 4173, open_browser: bool = True) -> None:
    last = None
    httpd = None
    for candidate in range(port, port + 15):
        try:
            httpd = bind(root, candidate)
            break
        except OSError as exc:
            last = exc
    if httpd is None:
        raise SystemExit(f"Port açılamadı: {last}")
    url = f"http://127.0.0.1:{httpd.server_address[1]}"
    print(url, flush=True)
    if open_browser:
        threading.Thread(target=lambda: webbrowser.open(url), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        httpd.server_close()
