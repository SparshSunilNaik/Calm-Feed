"""Hacker News: well-voted stories from the last 48h (Algolia API)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..core import Item, clean_text, get, utcnow

API = "https://hn.algolia.com/api/v1/search_by_date"


def fetch(conf: dict) -> list[Item]:
    since = int((utcnow() - timedelta(hours=48)).timestamp())
    r = get(API, params={
        "tags": "story",
        "numericFilters": f"points>={conf.get('min_points', 80)},created_at_i>{since}",
        "hitsPerPage": 100,
    })
    items = []
    for h in r.json().get("hits", []):
        hn_url = f"https://news.ycombinator.com/item?id={h['objectID']}"
        url = h.get("url") or hn_url
        domain = url.split("/")[2].removeprefix("www.") if "://" in url else "news.ycombinator.com"
        items.append(Item(
            source="Hacker News", section=conf["section"],
            title=clean_text(h.get("title"), 200), url=url,
            summary=clean_text(h.get("story_text") or "", 240),
            published=datetime.fromtimestamp(h["created_at_i"], tz=timezone.utc),
            author=h.get("author", ""),
            meta={"points": h.get("points", 0), "comments": h.get("num_comments", 0),
                  "discuss": hn_url, "domain": domain},
        ))
    return items
