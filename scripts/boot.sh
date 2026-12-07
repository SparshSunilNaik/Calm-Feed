#!/data/data/com.termux/files/usr/bin/bash
# Termux:Boot hook — copied to ~/.termux/boot/calmfeed by setup-termux.sh.
# Starts cron after the phone restarts so editions keep coming.
export PREFIX=/data/data/com.termux/files/usr HOME=/data/data/com.termux/files/home
export PATH="$PREFIX/bin:$PATH"
pgrep -x crond >/dev/null || crond
echo "$(date '+%F %T') boot: crond started" >> "$HOME/calmfeed.log"
