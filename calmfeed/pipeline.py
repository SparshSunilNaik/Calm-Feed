"""fetch → dedupe → embed → rank → (build → publish)."""
from __future__ import annotations

import logging
import time
from zoneinfo import ZoneInfo

from .core import resolve, utcnow
from .embed import make_embedder
from .rank import score_items, select
from .sources import fetch_all
from .store import Store

log = logging.getLogger("calmfeed")


def edition_id(cfg: dict) -> tuple[str, "datetime"]:
    local = utcnow().astimezone(ZoneInfo(cfg["site"].get("timezone", "UTC")))
    return local.strftime("%Y-%m-%d-") + ("am" if local.hour < 13 else "pm"), local


def make_edition(cfg: dict) -> dict:
    t0 = time.time()
    items, status = fetch_all(cfg)
    store = Store(resolve(cfg["paths"]["state_db"]))
    try:
        with make_embedder(cfg.get("embed", {})) as emb:
            score_items(items, cfg, store, emb)
            ranker = emb.name
        picked = select(items, cfg, store.seen_ids())
    finally:
        store.close()
    eid, local = edition_id(cfg)
    return {
        "id": eid, "local": local, "picked": picked, "status": status,
        "fetched": len(items), "ranker": ranker, "seconds": round(time.time() - t0, 1),
    }


def print_edition(ed: dict) -> None:
    print(f"Edition {ed['id']}  ·  {ed['fetched']} fetched  ·  ranker={ed['ranker']}"
          f"  ·  {ed['seconds']}s\n")
    print("TOP PICKS")
    for it in ed["picked"]["top"]:
        print(f"  {it.score:.3f}  [{it.interest}] {it.title}  ({it.source})")
    for key, lst in ed["picked"]["sections"].items():
        print(f"\n{key.upper()}")
        for it in lst:
            print(f"  {it.score:.3f}  [{it.interest}] {it.title[:90]}  ({it.source})")


def main(command: str, cfg: dict, args) -> int:
    ed = make_edition(cfg)
    if command == "rank":
        print_edition(ed)
        return 0

    from .build import build_site
    from .publish import ensure_checkout, publish

    if command == "run" and not args.no_publish:
        ensure_checkout(cfg)          # pull the archive before rebuilding it
    site_dir = build_site(ed, cfg)
    print(f"built edition {ed['id']} → {site_dir}")
    if command == "run" and not args.no_publish:
        publish(ed, cfg)
    if command == "run":
        store = Store(resolve(cfg["paths"]["state_db"]))
        ids = [it.id for it in ed["picked"]["top"]]
        ids += [it.id for lst in ed["picked"]["sections"].values() for it in lst]
        store.mark_seen(ids, ed["id"])
        store.prune()
        store.close()
    return 0
