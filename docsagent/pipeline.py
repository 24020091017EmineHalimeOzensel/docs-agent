"""Pipeline mimari stili: her aşama ayrı sınıf; ortak iskelet Template Method ile tanımlı.

Artımlı üretim: girdi dosyalarının SHA-256 parmak izi .docs-agent/state.json'da saklanır;
pahalı aşamalar yalnızca girdisi değiştiyse yeniden çalışır.
"""
from __future__ import annotations

import hashlib
import json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from .adapters import get_adapter, load_docs
from .diagrams import generate
from .fitness import check, load_config
from .history import record
from .extract import build_classes, build_exports, build_graph, py_files
from .publishers import HtmlPublisher, PdfPublisher
from .render import TEMPLATE_FINGERPRINT, build_site


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class Context:
    """Aşamalar arasında taşınan ortak veri."""
    root: Path
    docs_dir: Path
    out_dir: Path
    force: bool = False
    current: dict = field(default_factory=dict)    # şimdiki parmak izleri
    previous: dict = field(default_factory=dict)   # önceki çalıştırmanın parmak izleri
    docs: list = field(default_factory=list)
    graph: dict = field(default_factory=dict)
    classes: list = field(default_factory=list)
    exports: dict = field(default_factory=dict)
    site: object = None
    findings: list = field(default_factory=list)
    coverage: float = 1.0
    fail_on: str = "error"
    fail_on_override: str = ""

    @property
    def state_path(self) -> Path:
        return self.root / ".docs-agent" / "state.json"

    def scan(self) -> None:
        cur = {}
        for p in sorted(self.docs_dir.rglob("*")):
            if p.is_file() and get_adapter(p):
                cur["doc:" + p.relative_to(self.docs_dir).as_posix()] = _sha(p)
        for p in py_files(self.root):
            cur["code:" + p.relative_to(self.root).as_posix()] = _sha(p)
        cfg = self.root / "docsagent.toml"
        if cfg.exists():
            cur["cfg:docsagent.toml"] = _sha(cfg)
        cur["tpl:site"] = TEMPLATE_FINGERPRINT   # şablon/CSS değişince tüm sayfalar yenilenir
        self.current = cur
        if self.state_path.exists() and not self.force:
            self.previous = json.loads(self.state_path.read_text(encoding="utf-8"))
        else:
            self.previous = {}

    def changed(self, kind: str) -> set:
        """kind='doc' veya 'code': eklenen, değişen ya da silinen girdiler."""
        keys = {k for k in self.current.keys() | self.previous.keys() if k.startswith(kind + ":")}
        return {k for k in keys if self.current.get(k) != self.previous.get(k)}

    def save_state(self) -> None:
        self.state_path.parent.mkdir(exist_ok=True)
        self.state_path.write_text(json.dumps(self.current, indent=1), encoding="utf-8")


@dataclass
class StageResult:
    name: str
    status: str          # ran | skipped | failed
    seconds: float
    detail: str = ""


class Stage(ABC):
    """TEMPLATE METHOD: run() iskeleti sabit; alt sınıflar should_run() ve execute()'u doldurur."""
    name = "stage"
    skip_detail = "girdi değişmedi"

    def should_run(self, ctx: Context) -> bool:      # kanca (hook)
        return True

    @abstractmethod
    def execute(self, ctx: Context) -> str: ...      # aşamanın asıl işi

    def run(self, ctx: Context) -> StageResult:      # şablon metot
        if not self.should_run(ctx):
            return StageResult(self.name, "skipped", 0.0, self.skip_detail)
        t0 = time.perf_counter()
        try:
            detail = self.execute(ctx)
        except Exception as exc:                      # noqa: BLE001
            return StageResult(self.name, "failed", time.perf_counter() - t0,
                               f"{type(exc).__name__}: {exc}")
        return StageResult(self.name, "ran", time.perf_counter() - t0, detail)


class CollectStage(Stage):
    name = "collect"

    def execute(self, ctx: Context) -> str:
        ctx.docs = load_docs(ctx.docs_dir)
        return f"{len(ctx.docs)} belge"


class ExtractStage(Stage):
    name = "extract"

    def execute(self, ctx: Context) -> str:
        ctx.graph = build_graph(ctx.root)
        ctx.classes = build_classes(ctx.root)
        ctx.exports = build_exports(ctx.root)
        return f"{len(ctx.graph)} modül, {len(ctx.classes)} sınıf"


class FitnessStage(Stage):
    """Mimari uygunluk kontrolü: belge-kod sapmasını bulgu olarak toplar (karar GateStage'de)."""
    name = "fitness"

    def execute(self, ctx: Context) -> str:
        cfg = load_config(ctx.root)
        ctx.fail_on = ctx.fail_on_override or cfg.get("fail_on", "error")
        ctx.findings, ctx.coverage = check(ctx.docs, ctx.graph, ctx.classes, cfg.get("ignore", []), ctx.exports)
        err = sum(f.level == "error" for f in ctx.findings)
        return f"{err} hata, {len(ctx.findings) - err} uyarı, kapsama %{ctx.coverage * 100:.0f}"


class DiagramStage(Stage):
    name = "diagrams"
    skip_detail = "kod değişmedi"

    def should_run(self, ctx: Context) -> bool:
        out = ctx.out_dir / "diagrams"
        missing = not (out / "components.dot").exists() or not (out / "classes.dot").exists()
        return missing or bool(ctx.changed("code"))

    def execute(self, ctx: Context) -> str:
        files = generate(ctx.graph, ctx.classes, ctx.out_dir / "diagrams")
        return f"{len(files)} dosya"


class MergeStage(Stage):
    name = "merge"

    def execute(self, ctx: Context) -> str:
        ctx.site = build_site(ctx.docs, ctx.graph, ctx.classes, ctx.out_dir / "diagrams",
                              ctx.findings, ctx.coverage)
        shown = sum(1 for s in ctx.site.diagrams.values() if s)
        return f"{len(ctx.site.pages)} sayfa, {shown} diyagram"


class PublishStage(Stage):
    """Yayın biçimleri Strategy olarak verilir; aşama hangi biçimler olduğunu bilmez."""
    name = "publish"

    def __init__(self, publishers: list):
        self.publishers = publishers

    def should_run(self, ctx: Context) -> bool:
        return any(p.needs_run(ctx) for p in self.publishers)

    def execute(self, ctx: Context) -> str:
        return "; ".join(p.publish(ctx) for p in self.publishers if p.needs_run(ctx))


class BuildFailed(Exception):
    pass


class GateStage(Stage):
    """Son kapı: site yayınlandıktan sonra bulgular eşiği aşıyorsa derlemeyi başarısız yapar."""
    name = "gate"

    def execute(self, ctx: Context) -> str:
        if ctx.fail_on == "never":
            return "kapı kapalı (fail_on=never)"
        bad = [f for f in ctx.findings if f.level == "error" or ctx.fail_on == "warning"]
        if bad:
            raise BuildFailed(f"{len(bad)} bulgu eşiği aşıyor (fail_on={ctx.fail_on})")
        return "geçti"


class Pipeline:
    def __init__(self, stages: list):
        self.stages = stages

    def run(self, ctx: Context) -> list:
        ctx.scan()
        results = []
        for stage in self.stages:
            res = stage.run(ctx)
            results.append(res)
            if res.status == "failed":
                break                     # hata varsa dur, parmak izlerini kaydetme
        ok = not any(r.status == "failed" for r in results)
        if ok:
            ctx.save_state()
        record(ctx, results, ok)          # geçmiş + panel (başarısız çalıştırmalar da kaydedilir)
        return results


def default_pipeline(pdf: bool = True) -> Pipeline:
    publishers = [HtmlPublisher()] + ([PdfPublisher()] if pdf else [])
    return Pipeline([CollectStage(), ExtractStage(), FitnessStage(), DiagramStage(), MergeStage(),
                     PublishStage(publishers), GateStage()])
