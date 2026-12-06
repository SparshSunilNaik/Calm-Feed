"""Render editions to a static site.

Every edition is stored as JSON (site/data/<id>.json). Each build re-renders *all* kept
editions from JSON, so design changes apply to the whole archive, and the phone can pick up
where the laptop left off (the JSON lives on the gh-pages branch).
"""
from __future__ import annotations

import json
import math
import random
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .core import resolve

PKG = Path(__file__).resolve().parent


# --- formatting helpers --------------------------------------------------------
def compact(n) -> str:
    n = int(n or 0)
    if n >= 1000:
        return f"{n / 1000:.1f}".rstrip("0").rstrip(".") + "k"
    return str(n)


def ago(iso: str | None, ref: str) -> str:
    if not iso:
        return ""
    then, now = datetime.fromisoformat(iso), datetime.fromisoformat(ref)
    h = (now - then).total_seconds() / 3600
    if h < 1:
        return "just now"
    if h < 24:
        return f"{int(h)}h ago"
    d = int(h // 24)
    return "yesterday" if d == 1 else f"{d} days ago"


def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(PKG / "templates"),
                      autoescape=select_autoescape(["html"]),
                      trim_blocks=True, lstrip_blocks=True)
    env.filters["compact"] = compact
    env.filters["ago"] = ago
    return env


# --- edition data -------------------------------------------------------------
def stars(seed: str, sun_x: float, sun_y: float, n: int = 46) -> list[list[float]]:
    """A deterministic little star field for the masthead sky (dusk theme only)."""
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        x, y = rng.uniform(-200, 800), rng.uniform(-60, 108)
        if (x - sun_x) ** 2 + (y - sun_y) ** 2 < 70 ** 2:
            continue                      # keep the sun's neighbourhood clear
        out.append([round(x, 1), round(y, 1), round(rng.uniform(0.5, 1.3), 2),
                    round(rng.uniform(0.25, 0.8), 2)])
    return out


def edition_to_json(ed: dict, cfg: dict) -> dict:
    local: datetime = ed["local"]
    slot = "am" if local.hour < 13 else "pm"
    if slot == "am":
        nxt = "today at 19:00"
    else:
        nxt = "tomorrow at 07:00"
    picked = ed["picked"]
    all_items = picked["top"] + [i for lst in picked["sections"].values() for i in lst]
    scores = [i.score for i in all_items] or [0, 1]
    lo, hi = min(scores), max(scores)

    def item(i):
        d = i.to_dict()
        d["fit"] = round(15 + 85 * (i.score - lo) / (hi - lo or 1))   # 15..100 within edition
        return d

    # Sun on the masthead arc: 06:00 = left horizon, 18:00 = right horizon.
    hours = local.hour + local.minute / 60
    t = min(0.97, max(0.03, (hours - 6) / 12))
    theta = math.pi * (1 - t)
    sun_x, sun_y = 300 + 260 * math.cos(theta), 118 - 104 * math.sin(theta)

    # When the next edition is due (07:00 / 19:00 local), for the countdown.
    if slot == "am":
        nxt_dt = local.replace(hour=19, minute=0, second=0, microsecond=0)
    else:
        nxt_dt = (local + timedelta(days=1)).replace(hour=7, minute=0, second=0, microsecond=0)

    return {
        "id": ed["id"],
        "sun_t": round(t, 3), "sun_x": round(sun_x, 1), "sun_y": round(sun_y, 1),
        "next_iso": nxt_dt.isoformat(),
        "stars": stars(ed["id"], sun_x, sun_y),
        "slot": slot,
        "created": local.isoformat(),
        "weekday": local.strftime("%A"),
        "date": f"{local.day} {local.strftime('%B %Y')}",
        "time": local.strftime("%H:%M"),
        "next": nxt,
        "fetched": ed["fetched"],
        "ranker": ed["ranker"],
        "status": ed["status"],
        "top": [item(i) for i in picked["top"]],
        "sections": [
            {"key": k, "label": cfg["sections"][k]["label"], "items": [item(i) for i in lst]}
            for k, lst in picked["sections"].items() if lst
        ],
    }


def _load_existing(data_dir: Path) -> list[dict]:
    out = []
    if data_dir.exists():
        for f in data_dir.glob("*.json"):
            try:
                out.append(json.loads(f.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                pass
    return out


# --- build --------------------------------------------------------------------
def build_site(ed: dict | None, cfg: dict) -> Path:
    site = resolve(cfg["paths"]["site_dir"])
    published = resolve(cfg["paths"]["publish_dir"])
    keep = cfg["site"].get("keep_editions", 60)

    editions = {e["id"]: e for e in _load_existing(published / "data")}
    editions.update({e["id"]: e for e in _load_existing(site / "data")})
    if ed is not None:
        cur = edition_to_json(ed, cfg)
        editions[cur["id"]] = cur
    ordered = sorted(editions.values(), key=lambda e: e["created"], reverse=True)[:keep]
    if not ordered:
        raise RuntimeError("no editions to build")

    if site.exists():
        shutil.rmtree(site)
    (site / "e").mkdir(parents=True)
    (site / "data").mkdir()
    shutil.copytree(PKG / "static", site / "static")

    env = _env()
    t_ed, t_arch = env.get_template("edition.html"), env.get_template("archive.html")
    common = {"site": cfg["site"], "editions": ordered}

    for i, e in enumerate(ordered):
        if "stars" not in e and "sun_x" in e:            # backfill older editions
            e["stars"] = stars(e["id"], e["sun_x"], e["sun_y"])
        if "next_iso" not in e:
            c = datetime.fromisoformat(e["created"])
            e["next_iso"] = (c.replace(hour=19, minute=0, second=0, microsecond=0) if e["slot"] == "am"
                             else (c + timedelta(days=1)).replace(hour=7, minute=0, second=0,
                                                                  microsecond=0)).isoformat()
        (site / "data" / f"{e['id']}.json").write_text(
            json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")
        ctx = dict(common, e=e, newer=ordered[i - 1] if i else None,
                   older=ordered[i + 1] if i + 1 < len(ordered) else None)
        (site / "e" / f"{e['id']}.html").write_text(
            t_ed.render(ctx, root="../", latest=False), encoding="utf-8")
        if i == 0:
            (site / "index.html").write_text(
                t_ed.render(ctx, root="", latest=True), encoding="utf-8")

    (site / "archive.html").write_text(t_arch.render(common, root=""), encoding="utf-8")
    (site / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (site / ".nojekyll").write_text("", encoding="utf-8")
    return site
