#!/usr/bin/env bash
# jev.sh triage|failure|cost <file or -> [--json]  - typed decision via Jev; fail-open (always exit 0 unless args wrong).
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec timeout -s KILL 30 python3 -I -B "$D/jev.py" "$@"
