"""Publish the built site to the gh-pages branch.

`paths.publish_dir` is a checkout of gh-pages: a git worktree on the laptop, a plain clone
on the phone. If it doesn't exist it is cloned from the repo's `origin` remote.
"""
from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

from .core import ROOT, resolve

log = logging.getLogger("calmfeed.publish")


def _git(*args: str, cwd: Path) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def ensure_checkout(cfg: dict) -> Path:
    pub = resolve(cfg["paths"]["publish_dir"])
    if (pub / ".git").exists():
        _git("pull", "--ff-only", "-q", "origin", "gh-pages", cwd=pub)
        return pub
    remote = _git("remote", "get-url", "origin", cwd=ROOT)
    log.info("cloning gh-pages from %s", remote)
    _git("clone", "-q", "--branch", "gh-pages", "--single-branch", remote, str(pub), cwd=ROOT)
    return pub


def publish(ed: dict, cfg: dict) -> None:
    site = resolve(cfg["paths"]["site_dir"])
    pub = resolve(cfg["paths"]["publish_dir"])

    # Mirror site/ into the checkout (everything except .git).
    for child in pub.iterdir():
        if child.name == ".git":
            continue
        shutil.rmtree(child) if child.is_dir() else child.unlink()
    for child in site.iterdir():
        dest = pub / child.name
        shutil.copytree(child, dest) if child.is_dir() else shutil.copy2(child, dest)

    _git("add", "-A", cwd=pub)
    if not _git("status", "--porcelain", cwd=pub):
        print("nothing changed — not publishing")
        return
    _git("commit", "-q", "-m", f"Edition {ed['id']}", cwd=pub)
    _git("push", "-q", "origin", "gh-pages", cwd=pub)
    print(f"published edition {ed['id']} → {cfg['site']['base_url']}")
