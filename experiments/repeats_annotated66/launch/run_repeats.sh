#!/usr/bin/env bash
# Five repeats of the myometrial invasion task on the 66 annotated patients, in both
# modes, on OpenRouter from a laptop. One new output folder per repeat; none is reused.
#
# Run from anywhere:   ONCOTRACE_DIR=<oncotrace clone at the commit you mean to test> \
#                      bash experiments/repeats_annotated66/launch/run_repeats.sh
# If it stops, running the same command again resumes the unfinished folders
# (a folder that already has records is resumed, not rerun; say so in the results).
cd "$(dirname "$0")/../../.." || exit 1   # the repo root
set -a; source .env; set +a

DAY=${DAY:-$(date +%F)}
REPEATS=${REPEATS:-5}
# START=2 skips repeat 1 (use it after repeat 1 has finished).
WORKERS=5
export PYTHONPATH="${ONCOTRACE_DIR:?set ONCOTRACE_DIR to an oncotrace clone}"

for k in $(seq "${START:-1}" "$REPEATS"); do
  for mode in agentic oneshot; do
    OUT="runs/${DAY}_repeat66_${mode}_r${k}"
    mkdir -p "$OUT"
    echo "$(date '+%H:%M:%S') start $OUT"
    caffeinate -is ./.venv/bin/python -u -m oncotrace.runner extract \
      --config "config/endometrial_openrouter_repeat66_${mode}.yaml" \
      --output "$OUT" --workers "$WORKERS" >> "$OUT.runner.log" 2>&1
    echo "$(date '+%H:%M:%S') done  $OUT: $(ls "$OUT/units" 2>/dev/null | wc -l | tr -d ' ')/66"
  done
done
