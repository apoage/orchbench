#!/usr/bin/env python3
"""bench_calls.py - per-call consumption of an API-level lead-bench run from its calls record (BENCH1_CALL_LOG).
usage: bench_calls.py <calls.jsonl> [...]"""
import json
import sys
from collections import defaultdict
from statistics import mean

by = defaultdict(list)
for p in sys.argv[1:]:
    for line in open(p):
        if line.strip():
            r = json.loads(line)
            if r.get('in_'):
                by[r['model']].append((r['in_'], r.get('cached') or 0, r.get('out') or 0))


def k(n):
    return '%.1fk' % (n / 1000.0)


print('| model | calls | input (all) | cached part | output | context per call (mean) | first call | largest call |')
print('|---|---:|---:|---:|---:|---:|---:|---:|')
for m, cs in by.items():
    ins = [c[0] for c in cs]
    print('| %s | %d | %s | %s | %s | %s | %s | %s |' % (m, len(cs), k(sum(ins)), k(sum(c[1] for c in cs)), k(sum(c[2] for c in cs)),
                                                     k(mean(ins)), k(ins[0]), k(max(ins))))
