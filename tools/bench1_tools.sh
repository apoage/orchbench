#!/usr/bin/env bash
# bench1_tools.sh - loads the OpenRouter key from the Hermes env file for this process only (never printed).
# usage: bash bench1_tools.sh agg | trace <model> <scenario> | run <logfile> <models>
set -euo pipefail
T=/home/lukas/.hermes/cache/scratch
set -a; . /home/lukas/.hermes/.env; set +a
cd /home/lukas/orch-kit-staging/BENCH1
case "${1:-}" in
  cat)   timeout -s KILL 90 python3 -I -B "$T/or_catalog.py" "$2" 2>&1 | cut -c1-170 | head -40 ;;
  dry)   python3 -I -B "$T/bench1_tools.py" run --dry-run --models "$2" 2>&1 | sed -E 's/sk-[A-Za-z0-9_-]+/<key>/g' | cut -c1-200 ;;
  probe2) timeout -s KILL 400 python3 -I -B "$T/glm_probe2.py" "${2:-z-ai/glm-5.4}" 2>&1 | sed -E 's/sk-[A-Za-z0-9_-]+/<key>/g' | cut -c1-600 ;;
  credit) curl -s --max-time 20 -H "Authorization: Bearer $OPENROUTER_API_KEY" https://openrouter.ai/api/v1/credits | cut -c1-200; echo ;;
  agg)   python3 -I -B "$T/bench1_tools.py" agg ;;
  trace) timeout -s KILL 280 python3 -I -B "$T/bench1_tools.py" trace "$2" "$3" 2>&1 | sed -E 's/sk-[A-Za-z0-9_-]+/<key>/g' | cut -c1-720 ;;
  run)   echo "start $(date '+%T') models=$3"
         export BENCH1_CALL_LOG="$2.calls.jsonl"   # per-call consumption record (input, cached part, output)
         timeout -s KILL 1700 python3 -I -B "$T/bench1_tools.py" run --models "$3" --max-steps "${4:-20}" --max-usd "${5:-1.50}" --log "$2.jsonl" --out "$2.json" 2>&1 | sed -E 's/sk-[A-Za-z0-9_-]+/<key>/g' | cut -c1-200 | tail -30
         echo "rc=${PIPESTATUS[0]} end $(date '+%T')" ;;
  *) echo "agg | trace <model> <scenario> | run <logfile> <models>"; exit 2 ;;
esac
