"""Embeddings via a local llama.cpp server, with a keyword fallback.

The server is started on demand (and stopped afterwards) so nothing runs between editions.
"""
from __future__ import annotations

import hashlib
import logging
import re
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np
import requests

from .core import resolve

log = logging.getLogger("calmfeed.embed")


class Embedder:
    name = "base"

    def embed(self, texts: list[str]) -> np.ndarray:  # (n, d), L2-normalised
        raise NotImplementedError

    def close(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class KeywordEmbedder(Embedder):
    """Hashed bag-of-words. Crude, but needs nothing and keeps the pipeline alive."""

    name = "keyword"
    DIM = 4096
    _tok = re.compile(r"[a-z0-9]{3,}")
    _stop = set("the and for with from that this are was were you your our their into about "
                "new using use how what why can not have has its via based".split())

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.DIM), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in self._tok.findall(t.lower()):
                if w in self._stop:
                    continue
                h = int(hashlib.md5(w.encode()).hexdigest()[:8], 16)
                out[i, h % self.DIM] += 1.0
        return _normalise(out)


class LlamaCppEmbedder(Embedder):
    def __init__(self, conf: dict):
        self.conf = conf
        self.port = conf.get("port", 8089)
        self.base = f"http://127.0.0.1:{self.port}"
        self.model_path = resolve(conf["model"])
        self.name = "llamacpp:" + self.model_path.stem
        self.batch = conf.get("batch_size", 32)
        self.proc: subprocess.Popen | None = None
        if not self._healthy():
            self._start()

    def _bin(self) -> str:
        cand = self.conf.get("server_bin", "llama-server")
        p = resolve(cand)
        for path in (p, p.with_suffix(".exe")):
            if path.exists():
                return str(path)
        found = shutil.which(Path(cand).name)
        if not found:
            raise FileNotFoundError(f"llama-server not found ({cand})")
        return found

    def _healthy(self) -> bool:
        try:
            return requests.get(self.base + "/health", timeout=2).status_code == 200
        except requests.RequestException:
            return False

    def _start(self) -> None:
        if not self.model_path.exists():
            raise FileNotFoundError(f"embedding model missing: {self.model_path}")
        cmd = [self._bin(), "-m", str(self.model_path), "--embedding", "--pooling", "cls",
               "--host", "127.0.0.1", "--port", str(self.port),
               "-c", "512", "-b", "512", "-ub", "512", "-np", "1", "--log-disable"]
        log.info("starting %s", " ".join(cmd))
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 90
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"llama-server exited with code {self.proc.returncode}")
            if self._healthy():
                return
            time.sleep(0.5)
        self.close()
        raise TimeoutError("llama-server did not become healthy in 90s")

    def embed(self, texts: list[str]) -> np.ndarray:
        vecs = []
        for i in range(0, len(texts), self.batch):
            chunk = [t[:1500] for t in texts[i:i + self.batch]]
            r = requests.post(self.base + "/v1/embeddings",
                              json={"input": chunk, "model": "embed"}, timeout=300)
            r.raise_for_status()
            data = sorted(r.json()["data"], key=lambda d: d["index"])
            vecs.extend(d["embedding"] for d in data)
        return _normalise(np.asarray(vecs, dtype=np.float32))

    def close(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None


def _normalise(m: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return m / n


def make_embedder(conf: dict) -> Embedder:
    if conf.get("backend", "llamacpp") == "llamacpp":
        try:
            return LlamaCppEmbedder(conf)
        except Exception as e:
            log.warning("llama.cpp unavailable (%s) — falling back to keyword ranking", e)
    return KeywordEmbedder()
