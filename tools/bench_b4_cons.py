#!/usr/bin/env python3
"""bench_b4_cons.py - consumption of the Hermes one-shot bench runs (BENCH4) from Hermes' own per-call records.
usage: bench_b4_cons.py <b4 log dir> [agent.log ...]
Each result file names its session; every `API call #` line of that session in agent.log carries the full input of
that call (in=) and its output (out=). Context per call is the mean input over a round's calls (Hermes' own system
prompt and the tool schemas are part of it: about 4k on the first call); peak is the largest input of a round."""
import glob
import json
import os
import re
import sys
from collections import defaultdict
from statistics import mean

d = sys.argv[1]
logs = sys.argv[2:] or [os.path.expanduser('~/.hermes/logs/agent.log'), os.path.expanduser('~/.hermes/logs/agent.log.1')]
rx = re.compile(r'\[(local-[0-9a-f]+)\].*API call #\d+:.*?\bin=(\d+) out=(\d+)')
calls = defaultdict(list)
for p in logs:
    if not os.path.exists(p):
        continue
    with open(p, errors='replace') as f:
        for line in f:
            m = rx.search(line)
            if m:
                calls[m.group(1)].append((int(m.group(2)), int(m.group(3))))


def k(n):
    return '%.1fk' % (n / 1000.0) if n < 1e6 else '%.2fM' % (n / 1e6)


by = defaultdict(list)
for p in sorted(glob.glob(os.path.join(d, '*.result.json'))):
    r = json.load(open(p))
    if r.get('rc') != 0 or not r.get('session'):
        continue
    cs = calls.get(r['session'], [])
    by[r['model']].append(dict(s=r['scenario'], n=len(cs), pin=sum(c[0] for c in cs), pout=sum(c[1] for c in cs),
                               first=cs[0][0] if cs else 0, last=cs[-1][0] if cs else 0, peak=max([c[0] for c in cs] or [0]),
                               found=bool(cs)))
print('| model | rounds | calls | input read (all calls) | output | first call | context per call (mean) | last call (median) | peak context (max) | rounds with a log record |')
print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for m, rs in by.items():
    tot_in = sum(x['pin'] for x in rs)
    tot_out = sum(x['pout'] for x in rs)
    per_call = [x['pin'] / x['n'] for x in rs if x['n']]
    lasts = sorted(x['last'] for x in rs if x['n'])
    print('| %s | %d | %d | %s | %s | %s | %s | %s | %s | %d |' % (
        m, len(rs), sum(x['n'] for x in rs), k(tot_in), k(tot_out), k(rs[0]['first']) if rs else '-',
        k(mean(per_call)) if per_call else '-', k(lasts[len(lasts) // 2]) if lasts else '-', k(max(x['peak'] for x in rs)), sum(x['found'] for x in rs)))
    print('|   per round: %s |' % ' '.join('%s:%s->%s' % (x['s'], k(x['first']), k(x['last'])) for x in sorted(rs, key=lambda y: y['s'])))
