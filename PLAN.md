# 📰 Calm Feed — Plan

A personal, AI-ranked tech feed. The old Samsung A71 (192.168.29.253) fetches content
twice a day, ranks it against my interests with a **local embedding model**, builds a
static website and pushes it to **GitHub Pages**.

---

## 1. Requirements

| Item | Decision |
|---|---|
| Sources | Top GitHub repos · arXiv · Hacker News · YouTube channels · Blogs/newsletters · Big tech news |
| Interests | Big tech news · LLMs / NLP · Computer vision · ML engineering / MLOps |
| Ranking | Local embeddings (no cloud API, free, private) |
| Schedule | Twice a day — morning (07:00 IST) and evening (19:00 IST) editions |
| Output | Static website on GitHub Pages |
| Runs on | The A71 (Termux), in the background — phone stays normal Android for Mom |

## 2. Architecture

```
A71 · Termux · cron (07:00, 19:00)
 └─ python -m calmfeed run
     1. FETCH    sources/*.py  → list of Items (title, url, source, summary, date, extras)
     2. DEDUPE   SQLite (state.db) — skip anything already shown in a past edition
     3. EMBED    llama.cpp embedding server (small GGUF model, e.g. bge-small / nomic-embed)
     4. RANK     cosine similarity vs. interest profiles + freshness + source quota
     5. BUILD    Jinja2 → HTML (today's edition + archive pages)
     6. PUBLISH  git commit + push to `gh-pages` branch → GitHub Pages
```

### Sources (all free, no API keys)
| Source | How |
|---|---|
| **GitHub top repos** | GitHub Search API: new repos (last 7 days) sorted by stars, + topics like `llm`, `machine-learning`. Optional: parse github.com/trending |
| **arXiv** | arXiv API / RSS for `cs.CL`, `cs.CV`, `cs.LG`, `cs.AI` |
| **Hacker News** | Official HN Firebase API (top stories) or Algolia API |
| **YouTube** | Channel RSS: `youtube.com/feeds/videos.xml?channel_id=…` |
| **Blogs / newsletters** | RSS/Atom via `feedparser` |
| **Big tech news** | RSS from tech news sites (e.g. The Verge, TechCrunch, Ars Technica) |

All feeds/channels live in `config.yaml` so adding a source = one line.

### Ranking (v1)
- Each interest = a short paragraph describing it → embedded once ("interest vectors").
- Each item's `title + summary` → embedded.
- `score = max cosine(item, interests) × freshness_decay + small source bonus`
- Per-section quotas (e.g. 10 papers, 8 repos, 10 news, 6 videos) so one source can't flood the feed.
- Every card shows **"why picked"** (best-matching interest + score).

### Embeddings — portability plan
- **Primary:** `llama.cpp` (`llama-server --embedding`) with a small GGUF embedding model.
  llama.cpp is packaged in Termux and has Windows builds, so PC and phone use the **same backend**.
- Python talks to it over local HTTP → swappable `Embedder` interface.
- **Fallback:** `onnxruntime` / `fastembed` if llama.cpp is a problem; last resort keyword scoring.
- Embedding cache in SQLite so items are never embedded twice.

### Website
- Plain static HTML + CSS (no framework), light/dark mode, mobile friendly.
- Sections: 🔥 Top picks · 📄 Papers · ⭐ Repos · 📰 News · 🎥 Videos · ✍️ Blogs.
- Read/unread marks stored in the browser (`localStorage`).
- Archive: one page per edition (`/2026-12-06-am.html`), index lists past editions.
- `noindex` meta + `robots.txt` so search engines don't list it.

## 3. Repo layout

```
calm-feed/                  (public GitHub repo — no secrets in it)
├─ calmfeed/
│  ├─ sources/   github.py arxiv.py hn.py youtube.py rss.py
│  ├─ embed.py   rank.py   store.py   build.py   publish.py   __main__.py
│  └─ templates/ base.html edition.html index.html  + static/style.css
├─ config.yaml             sources, interests, quotas, schedule
├─ requirements.txt
├─ scripts/                setup-termux.sh, run.sh (used by cron)
└─ PLAN.md
```
- `main` branch = code · `gh-pages` branch = generated site only.
- `state.db` (history + embedding cache) and the model file stay **on the phone**, never committed.

## 4. Build phases

| # | Phase | Where | Done when |
|---|---|---|---|
| 1 | ✅ Create GitHub repo, enable Pages (`gh-pages`) | PC | Empty site live at `https://<user>.github.io/calm-feed` |
| 2 | ✅ Fetchers for all 6 sources | PC | `python -m calmfeed fetch` prints items from each source |
| 3 | ✅ Embeddings + ranking | PC | Ranked list with "why picked" looks sensible |
| 4 | ✅ HTML site generator | PC | Nice-looking edition opens locally |
| 5 | ✅ Publish to GitHub Pages | PC | First real edition online 🎉 |
| 6 | ✅ Phone setup: USB → adb → Termux (GitHub build) → Python, git, llama.cpp | A71 | `python -m calmfeed run` works on the phone (68 s) |
| 7 | ✅ Deploy key (push access to this repo only) + cron 07:00/19:00 + wake-lock + Termux:Boot | A71 | Editions appear automatically twice a day |
| 8 | Polish: archive, read marks, failure alert, logs | both | Runs for a week without babysitting |

## 5. Risks & safety
- **Pages is public**: site URL is visible to anyone who has it. Content is public anyway; `noindex` hides it from search.
- **Free Pages needs a public repo** → repo is public, so **never commit secrets**. Phone pushes using an SSH **deploy key** scoped to this one repo.
- **Android killing background jobs** → `termux-wake-lock`, disable battery optimisation for Termux, Termux:Boot.
- **Battery** → keep "Protect battery" (85%) on; check for swelling occasionally.
- **Rate limits** → GitHub API unauthenticated limit is enough for 2 runs/day; arXiv asks for ≥3s between calls.
- **Embedding model on phone** → small model (~30–150 MB), runs on CPU; expected a few minutes per run at most.

## 6. Open items (decide during build)
- [ ] GitHub username + repo name (default: `calm-feed`)
- [ ] Which YouTube channels and blogs (start with a default list, edit later)
- [ ] Python on PC — check version, create venv
- [ ] Exact embedding model (pick after testing speed on the A71)
