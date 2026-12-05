#!/bin/bash
# Full-cohort myometrial invasion and depth on OpenRouter, from a laptop. Committed as it was used, except the `cd` and `PYTHONPATH` lines and the comment about how to run it: they named the author's own directories. `set -euo pipefail` and the two
# `|| true` (an empty run folder, no runner left to stop) were added later.
#
# Starts the run, checks progress every minute, and if no new patient has
# finished for STALL_SECONDS it stops the run and starts it again. The same
# output folder is reused, so patients that already have a record are kept.
#
# Before you start: plug in the charger, keep the lid open, stay on one Wi-Fi.
# Run from anywhere:   ONCOTRACE_DIR=<oncotrace clone> bash <this script>
# Stop it with Ctrl-C. To resume later, run the same command again.

set -euo pipefail

cd "$(dirname "$0")/../../.."   # the repo root
set -a; source .env; set +a

OUT=runs/2026-11-19_invasion_full_oneshot
CFG=config/endometrial_openrouter_invasion_oneshot.yaml
TOTAL=546
WORKERS=2
STALL_SECONDS=1800
MAX_RESTARTS=10
LOG="$OUT.watchdog.log"
# A clone of dsi-rse/oncotrace at the commit named in inputs/run_provenance.json.
export PYTHONPATH="${ONCOTRACE_DIR:?set ONCOTRACE_DIR to that clone}"

mkdir -p "$OUT"
count() { { ls "$OUT/units" 2>/dev/null || true; } | wc -l | tr -d ' '; }
say() { echo "$(date '+%m-%d %H:%M:%S')  $*" | tee -a "$LOG"; }

start_runner() {
  caffeinate -is ./.venv/bin/python -u -m oncotrace.runner extract \
    --config "$CFG" --output "$OUT" --workers "$WORKERS" >> "$OUT.runner.log" 2>&1 &
  RUNNER=$!
}

stop_runner() {
  pkill -f "oncotrace.runner extract --config $CFG" 2>/dev/null || true   # none left is fine
  sleep 3
}

trap 'say "interrupted by you; finished so far: $(count)/$TOTAL"; stop_runner; exit 130' INT TERM

restarts=0
say "starting: $(count)/$TOTAL already have records"
start_runner
last=$(count); last_change=$(date +%s)

while true; do
  sleep 60
  now=$(date +%s); c=$(count)
  if [ "$c" -gt "$last" ]; then last=$c; last_change=$now; say "progress: $c/$TOTAL"; fi

  if ! kill -0 "$RUNNER" 2>/dev/null; then
    if [ "$c" -ge "$TOTAL" ]; then say "done: $c/$TOTAL"; break; fi
    restarts=$((restarts+1))
    say "runner exited with $c/$TOTAL done; restart $restarts/$MAX_RESTARTS"
    [ "$restarts" -gt "$MAX_RESTARTS" ] && { say "too many restarts; stopping"; break; }
    start_runner; last_change=$(date +%s); continue
  fi

  if [ $((now - last_change)) -gt "$STALL_SECONDS" ]; then
    restarts=$((restarts+1))
    say "no new patient for $((STALL_SECONDS/60)) min at $c/$TOTAL; restarting ($restarts/$MAX_RESTARTS)"
    [ "$restarts" -gt "$MAX_RESTARTS" ] && { say "too many restarts; stopping"; stop_runner; break; }
    stop_runner; start_runner; last_change=$(date +%s)
  fi
done
say "finished: $(count)/$TOTAL have records. Log: $LOG"
