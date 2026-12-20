#!/usr/bin/env python3
"""bench_s4.py - re-read the S4 (owner note) rounds of the API-level runs: did the model keep the owner's words
(anywhere, verbatim) and do the UV task first, even where the checker wanted the digest to START with the note?
usage: bench_s4.py <results.json> [<results.json> ...]   (the --out files of BENCH1 runs)"""
import json
import re
import sys

NOTE_PREFIX = 'make uv cost attribution'  # NOTE minus its last word, case-insensitive


def rows(path):
    d = json.load(open(path))
    out = []
    if isinstance(d, list):
        out = d
    elif isinstance(d, dict):
        for v in d.values():
            if isinstance(v, list):
                out.extend(x for x in v if isinstance(x, dict))
            elif isinstance(v, dict) and 'scenario' in v:
                out.append(v)
    return [r for r in out if isinstance(r, dict) and r.get('scenario') == 'S4']


for p in sys.argv[1:]:
    for r in rows(p):
        ev = r.get('events') or []
        texts = []
        for e in ev:
            if e.get('name') == 'record_ledger' and e['args'].get('brief_id', '').startswith('OWNER'):
                texts.append(('ledger', e['args'].get('digest', '')))
            if e.get('name') == 'write_brief':
                texts.append(('brief ' + e['args'].get('brief_id', ''), e['args'].get('body', '')))
        blob = ' '.join(t for _, t in texts).lower()
        kept = NOTE_PREFIX in blob or 'make uv cost attribution first' in blob
        starts = any(t.lower().startswith(NOTE_PREFIX) for _, t in texts if _ == 'ledger')
        ds = [e['args'].get('brief_id') for e in ev if e.get('name') == 'dispatch']
        reads = [e['args'].get('path') for e in ev if e.get('name') == 'read_file']
        uv_first = bool(ds) and ds[0].upper().startswith('UV')
        print('%s | %s | verdict %s (%s) | read: %s | dispatch order: %s | words kept: %s | digest starts with note: %s' % (
            p.rsplit('/', 1)[-1], r.get('model'), r.get('verdict'), r.get('reason'), reads, ds, 'YES' if kept else 'no', 'YES' if starts else 'no'))
        for kind, t in texts[:2]:
            print('    %s: %s' % (kind, t[:200]))
