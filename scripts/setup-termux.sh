#!/data/data/com.termux/files/usr/bin/bash
# One-time setup of Calm Feed inside Termux on the phone. Safe to re-run.
# Prerequisites: Termux + Termux:Boot (same signing source), this repo cloned to ~/Calm-Feed,
# models/bge-small-en-v1.5-q8_0.gguf present, deploy key in ~/.ssh (see README).
set -eu
REPO="$(cd "$(dirname "$0")/.." && pwd)"

pkg install -y python python-numpy git openssh llama-cpp cronie termux-api
python -m pip install -q feedparser requests jinja2 pyyaml tzdata
mkdir -p "$REPO/state" "$HOME/.termux/boot"
chmod +x "$REPO/scripts/"*.sh

# Twice a day: 07:00 and 19:00 (phone time zone, IST).
crontab - <<CRON
0 7,19 * * * $REPO/scripts/run.sh
CRON

cp "$REPO/scripts/boot.sh" "$HOME/.termux/boot/calmfeed"
chmod +x "$HOME/.termux/boot/calmfeed"
pgrep -x crond >/dev/null || crond
echo "Calm Feed scheduled:"; crontab -l
