#!/usr/bin/env python3
"""vh_real_summary.py - agreement of Jev's triage with each hand-back's own status line, per repo.
usage: vh_real_summary.py <triage-v1.jsonl>"""
import json
import sys
from collections import Counter, defaultdict

rows = json.load(open(sys.argv[1]))
by = defaultdict(list)
for r in rows:
    by[r['dir']].append(r)
MAP = {'pass': 'pass', 'fail': 'fail', 'blocked': 'blocked', 'needs_review': 'needs_review'}
print('| repo | with status line | agree | pass->pass | pass flagged | fail found | blocked found | errors |')
print('|---|---:|---:|---:|---:|---:|---:|---:|')
tot = Counter()
for d, rs in sorted(by.items()):
    st = [r for r in rs if r['label'] in MAP]
    agree = sum(1 for r in st if r['got'] == r['label'])
    pp = sum(1 for r in st if r['label'] == 'pass' and r['got'] == 'pass')
    pf = sum(1 for r in st if r['label'] == 'pass' and r['got'] in ('needs_review', 'fail'))
    ff = sum(1 for r in st if r['label'] == 'fail' and r['got'] == 'fail')
    bb = sum(1 for r in st if r['label'] == 'blocked' and r['got'] == 'blocked')
    ns = Counter(r['got'] for r in rs if r['label'] == 'nostatus')
    tot.update(dict(st=len(st), agree=agree, pp=pp, pf=pf, ff=ff, bb=bb))
    print('| %s | %d | %d | %d | %d | %d of %d | %d of %d | %d |' % (d, len(st), agree, pp, pf, ff, sum(1 for r in st if r['label'] == 'fail'), bb, sum(1 for r in st if r['label'] == 'blocked'), sum(1 for r in rs if r['err'])))
    print('    without a status line (%d): Jev said %s' % (sum(ns.values()), dict(ns)))
print('TOTAL with status line %d | agree %d (%.1f%%) | pass->pass %d | pass flagged %d | fail found %d | blocked found %d' % (
    tot['st'], tot['agree'], 100.0 * tot['agree'] / max(1, tot['st']), tot['pp'], tot['pf'], tot['ff'], tot['bb']))
# confidence of disagreements
dis = [r for r in rows if r['label'] in MAP and r['got'] != r['label']]
hi = [r for r in dis if (r['p'] or 0) >= 0.6]
print('disagreements %d | of which Jev confident (p>=0.6): %d' % (len(dis), len(hi)))
fl = [r for r in rows if r['label'] == 'pass' and r['got'] == 'pass' and (r['p'] or 1) < 0.6]
print('pass->pass below the 0.6 floor (lead reads them anyway): %d of %d' % (len(fl), tot['pp']))
kinds = Counter((r['label'], r['got']) for r in dis)
print('disagreement kinds:', dict(kinds.most_common(8)))
