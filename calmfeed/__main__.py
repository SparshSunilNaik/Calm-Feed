"""CLI: python -m calmfeed {fetch,rank,build,run}"""
from __future__ import annotations

import argparse
import logging
import sys
from collections import Counter

from .core import load_config


def cmd_fetch(cfg: dict, args) -> None:
    from .sources import fetch_all

    items, status = fetch_all(cfg)
    for name, st in status.items():
        print(f"  {name:<11} {st}")
    by_source = Counter(i.source for i in items)
    print(f"\n{len(items)} items from {len(by_source)} feeds")
    for src, n in by_source.most_common():
        print(f"  {n:>4}  {src}")
    if args.verbose:
        for i in items[:: max(1, len(items) // 25)]:
            print(f"\n[{i.section}] {i.title}\n  {i.url}\n  {i.summary[:120]}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="calmfeed", description="Calm Feed")
    p.add_argument("command", choices=["fetch", "rank", "build", "run"])
    p.add_argument("-c", "--config", help="path to config.yaml")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--no-publish", action="store_true", help="run: build but skip git push")
    args = p.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_config(args.config)

    if args.command == "fetch":
        cmd_fetch(cfg, args)
    else:
        from . import pipeline
        return pipeline.main(args.command, cfg, args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
