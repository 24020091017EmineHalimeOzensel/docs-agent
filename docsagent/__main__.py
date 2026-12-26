import argparse
import sys
from pathlib import Path

from .pipeline import Context, default_pipeline


def main() -> None:
    ap = argparse.ArgumentParser(prog="docsagent", description="Sürekli Dokümantasyon Ajanı (Docs-as-Code)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="pipeline'ı çalıştır (artımlı)")
    run.add_argument("--root", default=".", help="kaynak kod deposunun kökü")
    run.add_argument("--docs", default="docs", help="belge klasörü (kök içinde)")
    run.add_argument("--out", default="site", help="çıktı klasörü (kök içinde)")
    run.add_argument("--force", action="store_true", help="önbelleği yok say, hepsini yeniden üret")
    run.add_argument("--no-pdf", action="store_true", help="PDF üretimini atla")
    run.add_argument("--fail-on", choices=["error", "warning", "never"], help="derlemeyi bozan eşik")

    panel = sub.add_parser("panel", help="yerel paneli aç")
    panel.add_argument("--root", default=".", help="açılacak depo")
    panel.add_argument("--port", type=int, default=4173)
    panel.add_argument("--no-browser", action="store_true")

    args = ap.parse_args()
    if args.cmd == "panel":
        from .panel_server import serve
        serve(Path(args.root), args.port, not args.no_browser)
        return

    root = Path(args.root)
    ctx = Context(root, root / args.docs, root / args.out, force=args.force,
                  fail_on_override=args.fail_on or "")
    results = default_pipeline(pdf=not args.no_pdf).run(ctx)
    for r in results:
        print(f"[{r.status:7}] {r.name:9} {r.seconds * 1000:8.1f} ms  {r.detail}")
    print(f"toplam: {sum(x.seconds for x in results) * 1000:.1f} ms")
    for f in ctx.findings:
        print(f"  {f.level.upper():7} {f.where}: {f.message}")
    sys.exit(1 if any(x.status == "failed" for x in results) else 0)


if __name__ == "__main__":
    main()
