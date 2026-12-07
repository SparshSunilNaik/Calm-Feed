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

## Running on the phone (Termux)

The live site is built by an old Samsung A71 at **07:00 and 19:00 IST**.

1. Install **Termux** and **Termux:Boot** from the same source (both from GitHub releases here),
   open each once.
2. In Termux: `git clone` this repo to `~/Calm-Feed`, copy the GGUF model into `models/`,
   then `bash scripts/setup-termux.sh` (packages, Python deps, crontab, boot hook).
3. Publishing uses an SSH **deploy key** (`~/.ssh/calmfeed_deploy`, write access to this repo
   only) and `origin = git@github.com:SparshSunilNaik/Calm-Feed.git`.
4. `scripts/run.sh` is what cron calls: `git pull` (so config/code changes pushed from the
   laptop reach the phone), `python -m calmfeed run`, log to `~/calmfeed.log`.
5. Exempt Termux from battery optimisation and keep Samsung's *Protect battery* (85%) on.

`~/.bashrc` also starts `crond` whenever Termux opens, as a fallback if a boot start is blocked.

## Embeddings

`config.yaml → embed` points at a llama.cpp `llama-server` binary and a small GGUF embedding model
(default: `bge-small-en-v1.5`). The server is started on demand and stopped after the run.
If it is unavailable, ranking falls back to keyword matching so an edition is still produced.

See [PLAN.md](PLAN.md) for the full design.
