#!/bin/bash
# Idempotent: adds/updates mcp_servers.bench in the gptworker profile ONLY. Prints each command before it runs.
# DRY=1 prints the commands without running them (used by the test).
set -eu
export HERMES_HOME="${BENCH4_HOME:-/home/lukas/.hermes/profiles/gptworker}"
HERE="$(cd "$(dirname "$0")" && pwd)"
CTL="${BENCH4_CONTROL:-/home/lukas/.cache/orch-tmp/bench4/control.json}"
run() { printf '+ %s\n' "$*"; [ "${DRY:-0}" = 1 ] || timeout -s KILL 150 "$@"; }
[ "${DRY:-0}" = 1 ] || mkdir -p "$(dirname "$CTL")"
run hermes config set mcp_servers.bench.command /usr/bin/python3
run hermes config set mcp_servers.bench.args "[\"-I\", \"-B\", \"$HERE/control_server.py\", \"$CTL\"]"
run hermes config set mcp_servers.bench.enabled true
run hermes config set mcp_servers.bench.timeout 60
run hermes config set mcp_servers.bench.connect_timeout 30
run hermes config set mcp_servers.bench.sampling.enabled false
run hermes config set tools.tool_search.enabled off
if [ "${DRY:-0}" != 1 ]; then
  [ -s "$CTL" ] || printf '{"scenario": "S1", "log": "%s/probe.jsonl"}\n' "$(dirname "$CTL")" > "$CTL"
  run hermes mcp list
fi
