#!/usr/bin/env bash
# b4_run.sh - the lead's real run of BENCH4: the OpenAI family through a Hermes one-shot session on the owner's
# Codex login (gptworker profile), nine lead situations each. Sequential.
# After the run the bench MCP entry is REMOVED from the profile again (it would otherwise show in every gpt lane).
set -uo pipefail
T=/home/lukas/.hermes/cache/scratch; OUT=$T/b4; B=/home/lukas/orch-kit-staging/BENCH4
P=/home/lukas/.hermes/profiles/gptworker
mkdir -p "$OUT/cwd"; cd "$OUT/cwd"
bash "$B/setup_profile.sh" > "$OUT/setup.log" 2>&1; echo "setup rc=$? | $(tail -1 "$OUT/setup.log" | cut -c1-100)"
for pair in "gpt-6.3-astra medium" "gpt-6.2-astra medium" "gpt-6.2-sol medium" "gpt-6.1-sol medium" "gpt-6.1-terra none" "gpt-6-luna none"; do
  set -- $pair
  echo "=== $1 ($2) start $(date '+%T') ==="
  timeout -s KILL 2900 python3 -I -B "$B/run_hermes_bench.py" "$1" --reasoning "$2" --log-dir "$OUT" 2>&1 | tail -2 | cut -c1-200
  python3 -I -B "$B/score.py" "$1" "$OUT" 2>&1 | cut -c1-220 | head -22
done
echo "=== removing the bench MCP entry from the gptworker profile ==="
HERMES_HOME=$P hermes mcp remove bench 2>&1 | tail -1 | cut -c1-120
HERMES_HOME=$P hermes config set tools.tool_search.enabled auto 2>&1 | tail -1 | cut -c1-120
HERMES_HOME=$P hermes mcp list 2>&1 | grep -c -i bench | awk '{print "bench entries left in the profile:", $1}'
pgrep -af control_server.py | awk '{print "control server still running:", $1}' | head -3
echo "end $(date '+%T')"
