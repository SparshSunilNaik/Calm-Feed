"""Source fetchers. Each returns a list[Item]; failures are logged, never fatal."""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from ..core import Item
from . import arxiv, github, hackernews, rss

log = logging.getLogger("calmfeed.sources")

FETCHERS = {
    "arxiv": arxiv.fetch,
    "github": github.fetch,
    "hackernews": hackernews.fetch,
    "youtube": rss.fetch_youtube,
    "blogs": rss.fetch_feeds,
    "news": rss.fetch_feeds,
}


def fetch_all(cfg: dict) -> tuple[list[Item], dict[str, str]]:
    """Fetch every configured source in parallel.

    Returns (items, status) where status maps source name -> "ok (n)" or error text.
    """
    jobs = {name: conf for name, conf in cfg["sources"].items() if name in FETCHERS}
    items: list[Item] = []
    status: dict[str, str] = {}

    def run(name: str):
        try:
            return name, FETCHERS[name](jobs[name]), None
        except Exception as e:  # one broken source must not kill the edition
            return name, [], f"{type(e).__name__}: {e}"

    with ThreadPoolExecutor(max_workers=6) as pool:
        for name, got, err in pool.map(run, jobs):
            if err:
                log.warning("source %s failed: %s", name, err)
                status[name] = f"error: {err}"
            else:
                status[name] = f"ok ({len(got)})"
                items.extend(got)
    return items, status
