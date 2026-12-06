"""GitHub: the most-starred repositories created in the last N days (Search API)."""
from __future__ import annotations

import os
from datetime import datetime, timedelta

from ..core import Item, clean_text, get, utcnow

API = "https://api.github.com/search/repositories"


def fetch(conf: dict) -> list[Item]:
    since = (utcnow() - timedelta(days=conf.get("created_within_days", 7))).date().isoformat()
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = get(API, headers=headers, params={
        "q": f"created:>{since} stars:>={conf.get('min_stars', 25)}",
        "sort": "stars", "order": "desc", "per_page": min(conf.get("max_results", 60), 100),
    })
    items = []
    for repo in r.json().get("items", []):
        desc = repo.get("description") or ""
        topics = repo.get("topics") or []
        summary = desc + (" — " + ", ".join(topics[:6]) if topics else "")
        items.append(Item(
            source="GitHub", section=conf["section"],
            title=repo["full_name"], url=repo["html_url"],
            summary=clean_text(summary, 260),
            published=datetime.fromisoformat(repo["created_at"].replace("Z", "+00:00")),
            author=repo["owner"]["login"],
            meta={"stars": repo["stargazers_count"], "lang": repo.get("language") or "",
                  "topics": topics[:4]},
        ))
    return items
