"""Score items against interest profiles and pick each section's best."""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import timedelta

import numpy as np

from .core import Item, utcnow

# Max items from a single feed inside one section, so one blog can't take over.
PER_SOURCE_CAP = {"blogs": 2, "videos": 2, "news": 4}


def score_items(items: list[Item], cfg: dict, store, embedder) -> None:
    """Fill item.score / item.interest in place."""
    interests = cfg["interests"]
    prefix = cfg.get("embed", {}).get("query_prefix", "") if embedder.name != "keyword" else ""
    q = store.embed_cached(embedder, [prefix + i["text"].strip() for i in interests])
    v = store.embed_cached(embedder, [it.embed_text for it in items])
    sims = v @ q.T                                     # (items, interests)

    now = utcnow()
    for it, row in zip(items, sims):
        best = int(np.argmax(row))
        s = float(row[best])
        if it.published:                               # gentle freshness decay
            age_h = max(0.0, (now - it.published).total_seconds() / 3600)
            s *= 0.85 + 0.15 * 0.5 ** (age_h / 48)
        pop = it.meta.get("points") or it.meta.get("stars") or 0
        if pop:                                         # small popularity nudge
            s += 0.015 * math.log10(1 + pop)
        it.score, it.interest = s, interests[best]["name"]


def select(items: list[Item], cfg: dict, seen: set[str]) -> dict:
    """Return {"top": [...], "sections": {key: [...]}} of the edition's items."""
    now = utcnow()
    default_lb = cfg.get("lookback_hours", 72)
    cutoffs = {k: now - timedelta(hours=s.get("lookback_hours", default_lb))
               for k, s in cfg["sections"].items()}
    min_score = cfg.get("min_score", 0.0)

    uniq: dict[str, Item] = {}
    for it in items:
        if it.id in seen or it.score < min_score:
            continue
        cutoff = cutoffs.get(it.section)
        if it.published and cutoff and it.published < cutoff:
            continue
        if it.id not in uniq or it.score > uniq[it.id].score:
            uniq[it.id] = it

    by_section: dict[str, list[Item]] = defaultdict(list)
    for it in sorted(uniq.values(), key=lambda x: x.score, reverse=True):
        by_section[it.section].append(it)

    sections: dict[str, list[Item]] = {}
    for key, sconf in cfg["sections"].items():
        cap = PER_SOURCE_CAP.get(key)
        per_src: dict[str, int] = defaultdict(int)
        chosen = []
        for it in by_section.get(key, []):
            if cap and per_src[it.source] >= cap:
                continue
            per_src[it.source] += 1
            chosen.append(it)
            if len(chosen) >= sconf["quota"]:
                break
        sections[key] = chosen

    # Top picks: best overall, then removed from their sections to avoid repeats.
    # At most 2 per section so the top isn't five arXiv papers.
    pool = sorted((it for lst in sections.values() for it in lst),
                  key=lambda x: x.score, reverse=True)
    top, per_sec = [], defaultdict(int)
    for it in pool:
        if per_sec[it.section] < 2:
            top.append(it)
            per_sec[it.section] += 1
        if len(top) >= cfg.get("top_picks", 5):
            break
    top_ids = {it.id for it in top}
    sections = {k: [it for it in v if it.id not in top_ids] for k, v in sections.items()}
    return {"top": top, "sections": sections}
