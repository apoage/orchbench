#!/usr/bin/env python3
"""bench_cons.py - consumption of each model in the orchestration benches (the owner asked for consumption, not time).

  bench_cons.py b1 <jsonl...>     API-level lead bench (BENCH1 logs): prompt and output tokens per model
  bench_cons.py b3 <dir>          Claude CLI lead bench (BENCH3 result files): uncached input, cache write, cache
                                  read, output, thinking per model, context per call, API-equivalent cost
  "Context per call" is the input of an average call: every call of a round resends the whole history, so it is the
  context the model was carrying. "Last context" is the input of the last call of a round (peak of the round).
"""
import glob
import json
import os
import sys
from collections import defaultdict
from statistics import mean, median


def k(n):
    return '%.1fk' % (n / 1000.0) if n < 1e6 else '%.2fM' % (n / 1e6)


def b1(paths):
    by = defaultdict(list)
    for p in paths:
        with open(p) as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    if r.get('verdict') != 'ERROR':
                        by[r['model']].append(r)
    print('| model | rounds | input tokens | output tokens | context per call (mean) | output per round | est. cost $ |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for m, rs in sorted(by.items(), key=lambda kv: -sum(r['prompt_tokens'] for r in kv[1])):
        pin = sum(r['prompt_tokens'] for r in rs)
        pout = sum(r['output_tokens'] for r in rs)
        per_call = [r['prompt_tokens'] / r['steps'] for r in rs if r['steps']]
        print('| %s | %d | %s | %s | %s | %s | %.2f |' % (m, len(rs), k(pin), k(pout), k(mean(per_call)) if per_call else '-',
                                                         k(pout / len(rs)), sum(r['cost'] for r in rs)))


def b3(d):
    by = defaultdict(list)
    for p in sorted(glob.glob(os.path.join(d, '*.result.json'))):
        with open(p) as f:
            r = json.load(f)
        if r.get('rc') != 0:
            continue
        mu = (r.get('raw') or {}).get('modelUsage') or {}
        u = (r.get('raw') or {}).get('usage') or {}
        it = u.get('iterations') or []
        last = it[-1] if it else {}
        last_ctx = (last.get('cache_read_input_tokens', 0) + last.get('cache_creation_input_tokens', 0) + last.get('input_tokens', 0)) if last else None
        tot = dict(uncached=0, cw=0, cr=0, out=0, think=0, cost=0.0)
        for name, v in mu.items():
            tot['uncached'] += v.get('inputTokens', 0)
            tot['cw'] += v.get('cacheCreationInputTokens', 0)
            tot['cr'] += v.get('cacheReadInputTokens', 0)
            tot['out'] += v.get('outputTokens', 0)
            tot['think'] += v.get('thinkingTokens', 0)
            tot['cost'] += v.get('costUSD', 0.0)
        tot['name'] = ','.join(mu.keys()) or '?'
        by[r['model']].append(dict(s=r['scenario'], turns=r['turns'], last=last_ctx, **tot))
    print('| model (answered by) | rounds | uncached input | cache write | cache read | total context read | output | thinking | context per call (mean) | last context (median) | output per round | API-equivalent cost $ |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for m, rs in by.items():
        ctx = [r['uncached'] + r['cw'] + r['cr'] for r in rs]
        per_call = [c / r['turns'] for c, r in zip(ctx, rs) if r['turns']]
        lasts = [r['last'] for r in rs if r['last']]
        print('| %s (%s) | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %.3f |' % (
            m, rs[0]['name'], len(rs), k(sum(r['uncached'] for r in rs)), k(sum(r['cw'] for r in rs)), k(sum(r['cr'] for r in rs)),
            k(sum(ctx)), k(sum(r['out'] for r in rs)), k(sum(r['think'] for r in rs)),
            k(mean(per_call)) if per_call else '-', k(median(lasts)) if lasts else '-', k(sum(r['out'] for r in rs) / len(rs)),
            sum(r['cost'] for r in rs)))
        for r in sorted(rs, key=lambda x: x['s']):
            print('|   %s | | | | | %s | %s | | %s | %s | | |' % (r['s'], k(r['uncached'] + r['cw'] + r['cr']), k(r['out']),
                                                                   k((r['uncached'] + r['cw'] + r['cr']) / r['turns']) if r['turns'] else '-', k(r['last']) if r['last'] else '-'))


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'b1':
        b1(sys.argv[2:])
    elif len(sys.argv) == 3 and sys.argv[1] == 'b3':
        b3(sys.argv[2])
    else:
        print(__doc__)
        sys.exit(2)
