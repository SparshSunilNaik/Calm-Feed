"""Shared types, config loading and HTTP helpers."""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
USER_AGENT = "CalmFeed/0.1 (+https://github.com/SparshSunilNaik/Calm-Feed)"

_session: requests.Session | None = None


def http() -> requests.Session:
    global _session
    if _session is None:
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry

        _session = requests.Session()
        _session.headers["User-Agent"] = USER_AGENT
        retry = Retry(total=3, backoff_factor=1.5, status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=("GET",))
        adapter = HTTPAdapter(max_retries=retry, pool_maxsize=16)
        _session.mount("https://", adapter)
        _session.mount("http://", adapter)
    return _session


def get(url: str, **kw: Any) -> requests.Response:
    kw.setdefault("timeout", 30)
    r = http().get(url, **kw)
    r.raise_for_status()
    return r


def load_config(path: str | Path | None = None) -> dict:
    p = Path(path) if path else ROOT / "config.yaml"
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def resolve(p: str) -> Path:
    path = Path(p)
    return path if path.is_absolute() else ROOT / path


_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def clean_text(s: str | None, limit: int = 320) -> str:
    """Strip HTML, collapse whitespace, trim to `limit` chars on a word boundary."""
    if not s:
        return ""
    s = html.unescape(_TAG.sub(" ", s))
    s = _WS.sub(" ", s).strip()
    if len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
    return s


@dataclass
class Item:
    source: str            # e.g. "arxiv", "github", "The Verge"
    section: str           # key in config.sections
    title: str
    url: str
    summary: str = ""
    published: datetime | None = None
    author: str = ""
    meta: dict = field(default_factory=dict)   # stars, points, language, comments url...
    # filled in by the ranker
    score: float = 0.0
    interest: str = ""

    @property
    def id(self) -> str:
        key = re.sub(r"^https?://(www\.)?", "", self.url).rstrip("/").lower()
        return hashlib.sha1(key.encode()).hexdigest()[:16]

    @property
    def embed_text(self) -> str:
        return f"{self.title}. {self.summary}"[:1000]

    def to_dict(self) -> dict:
        return {
            "id": self.id, "source": self.source, "section": self.section,
            "title": self.title, "url": self.url, "summary": self.summary,
            "published": self.published.isoformat() if self.published else None,
            "author": self.author, "meta": self.meta,
            "score": round(self.score, 4), "interest": self.interest,
        }


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
