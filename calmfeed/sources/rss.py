"""RSS/Atom sources: blogs, tech news and YouTube channels."""
from __future__ import annotations

import logging
from calendar import timegm
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import feedparser

from ..core import Item, clean_text, get

log = logging.getLogger("calmfeed.rss")


def _date(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        t = entry.get(key)
        if t:
            return datetime.fromtimestamp(timegm(t), tz=timezone.utc)
    return None


def _parse(name: str, url: str, section: str, video: bool = False) -> list[Item]:
    feed = feedparser.parse(get(url).content)
    out = []
    for e in feed.entries[:40]:
        link = e.get("link")
        title = clean_text(e.get("title"), 200)
        if not link or not title:
            continue
        summary = e.get("summary") or ""
        meta = {}
        if video:
            media = e.get("media_group") or {}
            summary = (e.get("media_description") or summary)
            thumbs = e.get("media_thumbnail") or []
            if thumbs:
                meta["thumb"] = thumbs[0].get("url")
            if e.get("yt_videoid"):
                meta["thumb"] = f"https://i.ytimg.com/vi/{e['yt_videoid']}/mqdefault.jpg"
        out.append(Item(
            source=name, section=section, title=title, url=link,
            summary=clean_text(summary, 280), published=_date(e),
            author=clean_text(e.get("author"), 60), meta=meta,
        ))
    return out


def _many(feeds: dict[str, str], section: str, video: bool = False) -> list[Item]:
    items: list[Item] = []

    def one(pair):
        name, url = pair
        try:
            return _parse(name, url, section, video)
        except Exception as e:
            log.warning("feed %s failed: %s", name, e)
            return []

    with ThreadPoolExecutor(max_workers=8) as pool:
        for got in pool.map(one, feeds.items()):
            items.extend(got)
    return items


def fetch_feeds(conf: dict) -> list[Item]:
    return _many(conf.get("feeds", {}), conf["section"])


def fetch_youtube(conf: dict) -> list[Item]:
    feeds = {name: f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
             for name, cid in conf.get("channels", {}).items()}
    return _many(feeds, conf["section"], video=True)
