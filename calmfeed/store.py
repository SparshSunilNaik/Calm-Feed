"""SQLite state: which items were already shown, and an embedding cache."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import numpy as np

from .core import utcnow

SCHEMA = """
CREATE TABLE IF NOT EXISTS seen (
    id TEXT PRIMARY KEY, edition TEXT NOT NULL, shown_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS emb (
    key TEXT PRIMARY KEY, vec BLOB NOT NULL, created TEXT NOT NULL
);
"""


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    # --- seen ---------------------------------------------------------------
    def seen_ids(self) -> set[str]:
        return {r[0] for r in self.db.execute("SELECT id FROM seen")}

    def mark_seen(self, ids: list[str], edition: str) -> None:
        now = utcnow().isoformat()
        self.db.executemany("INSERT OR IGNORE INTO seen VALUES (?,?,?)",
                            [(i, edition, now) for i in ids])
        self.db.commit()

    # --- embedding cache ----------------------------------------------------
    @staticmethod
    def _key(model: str, text: str) -> str:
        return hashlib.sha1(f"{model}\0{text}".encode()).hexdigest()

    def embed_cached(self, embedder, texts: list[str]) -> np.ndarray:
        keys = [self._key(embedder.name, t) for t in texts]
        found: dict[str, np.ndarray] = {}
        for i in range(0, len(keys), 500):
            chunk = keys[i:i + 500]
            q = f"SELECT key, vec FROM emb WHERE key IN ({','.join('?' * len(chunk))})"
            for k, blob in self.db.execute(q, chunk):
                found[k] = np.frombuffer(blob, dtype=np.float32)
        missing = [i for i, k in enumerate(keys) if k not in found]
        if missing:
            vecs = embedder.embed([texts[i] for i in missing])
            now = utcnow().isoformat()
            rows = []
            for i, v in zip(missing, vecs):
                found[keys[i]] = v
                rows.append((keys[i], v.astype(np.float32).tobytes(), now))
            self.db.executemany("INSERT OR REPLACE INTO emb VALUES (?,?,?)", rows)
            self.db.commit()
        return np.stack([found[k] for k in keys])

    def prune(self, days: int = 30) -> None:
        cutoff = utcnow().timestamp() - days * 86400
        from datetime import datetime
        iso = datetime.fromtimestamp(cutoff).isoformat()
        self.db.execute("DELETE FROM emb WHERE created < ?", (iso,))
        self.db.commit()

    def close(self) -> None:
        self.db.close()
