"""arXiv: newest submissions in the configured categories (export API)."""
from __future__ import annotations

import re
from calendar import timegm
from datetime import datetime, timezone

import feedparser

from ..core import Item, clean_text, get

API = "https://export.arxiv.org/api/query"


def fetch(conf: dict) -> list[Item]:
    cats = conf.get("categories", ["cs.CL", "cs.CV", "cs.LG", "cs.AI"])
    query = " OR ".join(f"cat:{c}" for c in cats)
    r = get(API, params={
        "search_query": query, "sortBy": "submittedDate", "sortOrder": "descending",
        "start": 0, "max_results": conf.get("max_results", 200),
    }, timeout=60)
    feed = feedparser.parse(r.content)
    items = []
    for e in feed.entries:
        # https://arxiv.org/abs/2512.01234v2 -> https://arxiv.org/abs/2512.01234
        abs_url = re.sub(r"v\d+$", "", e.get("link", "").replace("http://", "https://"))
        authors = [a.get("name", "") for a in e.get("authors", [])]
        author = authors[0] + (" et al." if len(authors) > 1 else "") if authors else ""
        t = e.get("published_parsed")
        tags = [t_["term"] for t_ in e.get("tags", []) if t_.get("term", "").startswith("cs.")]
        items.append(Item(
            source="arXiv", section=conf["section"],
            title=clean_text(e.get("title"), 220), url=abs_url,
            summary=clean_text(e.get("summary"), 300),
            published=datetime.fromtimestamp(timegm(t), tz=timezone.utc) if t else None,
            author=author,
            meta={"cats": tags[:3], "pdf": abs_url.replace("/abs/", "/pdf/")},
        ))
    return items
