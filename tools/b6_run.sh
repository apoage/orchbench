#!/usr/bin/env bash
# b6_run.sh - the lead's real run of BENCH6 (decision points only). Key from the Hermes env file, never printed.
# usage: bash b6_run.sh jev114|jev113|glm|agy|score <logdir>
set -uo pipefail
B=/home/lukas/orch-kit-staging/BENCH6
L=${2:-/home/lukas/.hermes/cache/scratch/b6/run1}; mkdir -p "$L"
set -a; . /home/lukas/.hermes/.env; set +a
cd "$B"
case "$1" in
  jev114) timeout -s KILL 900 python3 -I -B decision_bench.py jev --model typesafe/jev-1.14 --logdir "$L" 2>&1 | sed -E 's/sk-[A-Za-z0-9_-]+/<key>/g' | tail -6 | cut -c1-200 ;;
  jev113) timeout -s KILL 900 python3 -I -B decision_bench.py jev --model typesafe/jev-1.13 --logdir "$L" 2>&1 | sed -E 's/sk-[A-Za-z0-9_-]+/<key>/g' | tail -6 | cut -c1-200 ;;
  glm)    timeout -s KILL 1700 python3 -I -B decision_bench.py llm --provider zai-coding2 -m glm-5.3-flash --logdir "$L" 2>&1 | tail -4 | cut -c1-200 ;;
  agy)    timeout -s KILL 1700 python3 -I -B decision_bench.py agy --model gemini-helium --effort low --point D1 --logdir "$L" 2>&1 | tail -3 | cut -c1-200
          timeout -s KILL 1700 python3 -I -B decision_bench.py agy --model gemini-helium --effort low --point D2 --logdir "$L" 2>&1 | tail -3 | cut -c1-200 ;;
  score)  python3 -I -B decision_bench.py score "$L" 2>&1 | cut -c1-220 ;;
  *) echo "jev114|jev113|glm|agy|score <logdir>"; exit 2 ;;
esac
