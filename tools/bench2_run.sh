#!/usr/bin/env bash
# bench2_run.sh - lead's real-run wrapper for the OrchestrationBench integration (BENCH2/ob).
# Loads the OpenRouter key from the Hermes env file into this process only; never prints it.
# usage: bash bench2_run.sh dry  <N> <models>      (resolve + estimate, no chat call)
#        bash bench2_run.sh run  <N> <models> <max_usd>
#        bash bench2_run.sh show <run_dir>
set -euo pipefail
OB=/home/lukas/orch-kit-staging/BENCH2/ob
PY=$OB/.venv/bin/python
[ -x "$PY" ] || PY=python3.12
set -a; . /home/lukas/.hermes/.env; set +a
cd "$OB"
mode=${1:-dry}; N=${2:-16}; M=${3:-}; MX=${4:-3}
redact() { sed -E 's/sk-[A-Za-z0-9_-]+/<key>/g' | cut -c1-170; }
case "$mode" in
  seq)  # one OrchestrationBench run per model, each under its own time limit; usage: bench2_run.sh seq <N> <models> <judge>
        echo "seq start $(date '+%T') N=$N judge=$4"
        for mm in ${M//,/ }; do
          safe=${mm//\//_}
          echo "=== $mm start $(date '+%T') ==="
          rc=0; timeout -s KILL 2700 "$PY" orch_kit_run.py --models "$mm" --limit "$N" --seed 42 --judge "$4" > "$OB/data/results/seq-$safe.out" 2>&1 || rc=$?
          grep -E '^\| [a-z]|failed calls' "$OB/data/results/seq-$safe.out" | sed -E 's/sk-[A-Za-z0-9_-]+/<key>/g' | cut -c1-330 | head -4
          echo "rc=$rc end $(date '+%T')"
        done ;;
  dry)  timeout -s KILL 120 "$PY" orch_kit_run.py --dry-run --models "$M" --limit "$N" --seed 42 --judge z-ai/glm-5.4 2>&1 | redact | head -50 ;;
  run)  echo "start $(date '+%T') N=$N max_usd=$MX"
        # the harness has no dollar cap of its own: the wrapper watches the run's metered cost
        timeout -s KILL 2400 "$PY" orch_kit_run.py --models "$M" --limit "$N" --seed 42 --judge z-ai/glm-5.4 2>&1 | redact | tail -40
        echo "rc=${PIPESTATUS[0]} end $(date '+%T')" ;;
  show) d=$OB/data/results/$2; echo "$d"; sed -n '1,60p' "$d/report.md" 2>/dev/null | cut -c1-200 ;;
  *) echo "mode dry|run|show"; exit 2 ;;
esac
