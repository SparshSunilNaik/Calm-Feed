# Calm Feed

A personal, AI-ranked tech feed that runs on an old Android phone.

Twice a day it pulls **GitHub repos, arXiv papers, Hacker News, YouTube, blogs and tech news**,
ranks everything against my interests with a **local embedding model** (llama.cpp),
and publishes a quiet, single-page edition to GitHub Pages.

No algorithmic feed, no infinite scroll — one edition in the morning, one in the evening.

## How it works

```
fetch  →  dedupe (SQLite)  →  embed (llama.cpp)  →  rank  →  build HTML  →  push to gh-pages
```

## Run it

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m calmfeed fetch      # fetch + print items per source
python -m calmfeed rank       # fetch + rank, print top picks
python -m calmfeed build      # full edition into ./site (no publish)
python -m calmfeed run        # build + publish to gh-pages
```

Configuration lives in [`config.yaml`](config.yaml): sources, interests, quotas and the embedding backend.

## Embeddings

`config.yaml → embed` points at a llama.cpp `llama-server` binary and a small GGUF embedding model
(default: `bge-small-en-v1.5`). The server is started on demand and stopped after the run.
If it is unavailable, ranking falls back to keyword matching so an edition is still produced.

See [PLAN.md](PLAN.md) for the full design.
