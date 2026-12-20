#!/usr/bin/env bash
# b3_run.sh - the lead's real run of BENCH3: Opus, Sonnet, Haiku through the Claude Code CLI on the nine lead
# situations (the owner's Claude subscription). Sequential; one CLI process at a time.
set -uo pipefail
T=/home/lukas/.hermes/cache/scratch; OUT=$T/b3run; B=/home/lukas/orch-kit-staging/BENCH3
mkdir -p "$OUT/cwd"; cd "$OUT/cwd"
for m in opus sonnet haiku; do
  echo "=== $m start $(date '+%T') ==="
  timeout -s KILL 2400 python3 -I -B "$B/run_claude_bench.py" "$m" --log-dir "$OUT" 2>&1 | tail -3 | cut -c1-200
  python3 -I -B "$B/score.py" "$m" "$OUT" 2>&1 | cut -c1-220 | head -24
done
echo "end $(date '+%T')"
