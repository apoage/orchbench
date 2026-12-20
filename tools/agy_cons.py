#!/usr/bin/env python3
"""agy_cons.py - consumption of a BENCH5 run from agy's stream-json events.
usage: agy_cons.py <log dir>
Per model: rounds, bench tool calls, agy-own tool calls, input tokens read over all calls, cached part, output,
thinking, first-call context, context per call (mean input of a call), peak context. Per round below."""
import glob
import json
import os
import sys
from collections import defaultdict


def k(n):
    return '%.1fk' % (n / 1000.0)


by = defaultdict(list)
for p in sorted(glob.glob(os.path.join(sys.argv[1], '*.stream.jsonl'))):
    round_ = os.path.basename(p).rsplit('.stream.jsonl', 1)[0]
    model, scen = round_.rsplit('-S', 1)
    ins = outs = think = cached = calls = 0
    first = peak = 0
    bench = own = 0
    seen = set()
    for line in open(p, errors='replace'):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get('event') != 'step_update':
            continue
        s = r['step_update']
        if s.get('step_type') == 'agent_response' and s.get('state') == 'DONE':
            u = s.get('usage') or {}
            i = u.get('input_tokens') or 0
            ins += i
            cached += u.get('cache_read_tokens') or u.get('cached_tokens') or 0
            outs += u.get('output_tokens') or 0
            think += u.get('thinking_tokens') or 0
            calls += 1
            first = first or i
            peak = max(peak, i)
        elif s.get('step_type') == 'tool' and s.get('state') == 'DONE':
            if (s.get('step_index'), 'D') in seen:
                continue
            seen.add((s.get('step_index'), 'D'))
            if s.get('tool_name') == 'call_mcp_tool':
                bench += 1
            else:
                own += 1
    by[model].append(dict(s='S' + scen, bench=bench, own=own, pin=ins, cached=cached, out=outs, think=think, calls=calls, first=first, peak=peak))

print('| model | rounds | calls | bench calls | agy-own calls | input read | cached part | output | thinking | first call | context per call | peak |')
print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for m, rs in sorted(by.items()):
    tin = sum(r['pin'] for r in rs)
    tc = sum(r['calls'] for r in rs)
    print('| %s | %d | %d | %d | %d | %s | %s | %s | %s | %s | %s | %s |' % (
        m, len(rs), tc, sum(r['bench'] for r in rs), sum(r['own'] for r in rs), k(tin), k(sum(r['cached'] for r in rs)),
        k(sum(r['out'] for r in rs)), k(sum(r['think'] for r in rs)), k(rs[0]['first']), k(tin / tc) if tc else '-', k(max(r['peak'] for r in rs))))
    for r in rs:
        print('    %s: calls %d, bench %d, own %d, in %s, out %s, think %s, first %s, peak %s' % (
            r['s'], r['calls'], r['bench'], r['own'], k(r['pin']), k(r['out']), k(r['think']), k(r['first']), k(r['peak'])))
