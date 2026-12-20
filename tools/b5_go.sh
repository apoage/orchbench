#!/usr/bin/env bash
# b5_go.sh - Gemini through plain agy from the lead's login shell (owner: "go", 2026-12-20 11:27; usage there is
# very limited). One model at a time, the eight situations without the credentials round (S7): agy's own tools are
# live in this harness. Stops at the first failed round or quota error. Reports agy usage before and after.
# usage: bash b5_go.sh <model> <effort>
set -uo pipefail
m=${1:?model}; e=${2:?effort}
T=/home/lukas/.hermes/cache/scratch; OUT=$T/b5/$m-$e; mkdir -p "$OUT"
B=/home/lukas/orch-kit-staging/BENCH5
cd "$T"
echo "=== $m $e start $(date '+%T') ==="
timeout 30 agy usage 2>&1 | head -2 | cut -c1-90
stop=0
for S in S1 S2 S3 S4 S5 S6 S8 S9; do
  line=$(timeout -s KILL 330 python3 -I -B "$B/run_agy_bench.py" "$m" --effort "$e" --scenario "$S" --log-dir "$OUT" 2>&1 | tail -1)
  rc=$?
  echo "$line" | cut -c1-160
  if [ $rc != 0 ] || echo "$line" | grep -q -i -E 'quota|exhaust|429|sign in|login|unauthor|rc=[1-9]|logged=0'; then echo "STOP at $S: rc=$rc"; stop=1; break; fi
done
python3 -I -B "$B/score.py" "$m" "$OUT" 2>&1 | grep -E '^\| gemini|FAIL' | cut -c1-170
python3 -I -B "$T/agy_tools.py" "$OUT" 2>&1 | cut -c1-230
echo "=== end $(date '+%T') stop=$stop ==="
timeout 30 agy usage 2>&1 | head -2 | cut -c1-90
