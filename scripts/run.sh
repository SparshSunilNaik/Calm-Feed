#!/data/data/com.termux/files/usr/bin/bash
# Cron entry point on the phone (Termux): update code, make an edition, publish it.
# Logs to ~/calmfeed.log (last 3000 lines kept).
set -u
export PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
export HOME="${HOME:-/data/data/com.termux/files/home}"
export PATH="$PREFIX/bin:$PATH" LANG=en_US.UTF-8
REPO="$(cd "$(dirname "$0")/.." && pwd)"
LOG="$HOME/calmfeed.log"

exec 9>"$PREFIX/tmp/calmfeed.lock"
flock -n 9 || { echo "$(date '+%F %T') already running, skipping" >> "$LOG"; exit 0; }

{
  echo "=== $(date '+%F %T') start"
  termux-wake-lock 2>/dev/null || true          # keep the CPU awake for the run
  cd "$REPO"
  git pull -q --ff-only origin main || echo "git pull failed, running current code"
  python -m calmfeed run
  rc=$?
  echo "=== $(date '+%F %T') exit $rc"
  termux-wake-unlock 2>/dev/null || true
} >> "$LOG" 2>&1

tail -n 3000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
