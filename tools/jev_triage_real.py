#!/usr/bin/env python3
"""jev_triage_real.py - Jev's triage (the V1 criteria text) on REAL hand-backs across repos, with the kit's own
redaction (jev.redact from KIT10, reviewed: 0 of 38 planted patterns leaked). Key BY NAME from the Hermes env file;
never printed or stored. Rows stay under the scratch dir.
usage: jev_triage_real.py <out.jsonl> <max per dir> <dir>..."""
import glob
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter

sys.path.insert(0, '/home/lukas/orch-kit-staging/KIT10')
from jev import redact  # noqa: E402

ENV = os.environ.get('JEV_ENV_FILE', os.path.expanduser('~/.hermes/.env'))
key = None
for line in open(ENV):
    m = re.match(r'\s*(?:export\s+)?OPENROUTER_API_KEY\s*=\s*"?([^"\s]+)"?', line)
    if m:
        key = m.group(1)
        break
if not key:
    print('no key by name in the env file'); sys.exit(2)
URL = 'https://openrouter.ai/api/v1/decisions'
INSTR = ('Triage this worker hand-back by what blocks the lead. pass: the status line says DONE or PASS and it lists no open '
         'MUST and no blocker. A negative control that is expected to be red (a test red on the OLD copy or on the live kit '
         'before an install) is not a failure. Sections named NOT covered, NOT CHECKED, Deviations, NIT, SHOULD or Open '
         'questions are notes unless they name a required gate. needs_review: a contradiction, a REQUIRED gate skipped, a '
         'PARTIAL status, or an unresolved MUST. fail: FAIL with a non-zero gate. blocked: BLOCKED.')
CRIT = {
    'pass': 'DONE or PASS with every required gate run and green, and no open MUST.',
    'fail': 'FAIL with a non-zero gate and lines that agree.',
    'blocked': 'BLOCKED: a missing input, access or an owner decision stops the work.',
    'needs_review': 'A contradiction (PASS above a failing gate), a required gate skipped or not run, PARTIAL, or an unresolved MUST.',
}
Q = {'triage': dict(type='choice', instructions=INSTR, criteria=CRIT)}


def ask(state):
    body = json.dumps(dict(model='typesafe/jev-1.14', state=state, questions=Q)).encode()
    req = urllib.request.Request(URL, data=body, method='POST')
    req.add_header('Authorization', 'Bearer ' + key)
    req.add_header('Content-Type', 'application/json')
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            e.read(); e.close()
            if attempt == 2:
                return {'error': 'http'}
            time.sleep(2 + 3 * attempt)
        except OSError:
            if attempt == 2:
                return {'error': 'net'}
            time.sleep(2)


def label_of(path):
    try:
        for line in open(path, errors='replace'):
            m = re.match(r'\s*\**(?:STATUS|VERDICT)\**\s*:\s*\**([A-Z][A-Z_ -]{1,30})', line)
            if m:
                v = m.group(1).strip().upper()
                if v.startswith('DONE') or v.startswith('PASS'):
                    return 'pass'
                if v.startswith('FAIL'):
                    return 'fail'
                if v.startswith('BLOCK'):
                    return 'blocked'
                if v.startswith('PARTIAL') or v.startswith('NEEDS'):
                    return 'needs_review'
                return 'other'
    except OSError:
        return 'unreadable'
    return 'nostatus'


out, per_dir = sys.argv[1], int(sys.argv[2])
rows = []
for d in sys.argv[3:]:
    files = sorted(glob.glob(os.path.join(d, 'handbacks', '*.md')), key=os.path.getmtime, reverse=True)[:per_dir]
    lab = Counter()
    for f in files:
        head = redact(''.join(open(f, errors='replace').readlines()[:40]))
        r = ask(head)
        a = (r.get('answers') or {}).get('triage') or {}
        choice = a.get('choice') or a.get('value')
        probs = a.get('probabilities') or a.get('probs') or {}
        p = a.get('confidence')
        if (p is None) and isinstance(probs, dict) and choice in probs:
            p = probs[choice]
        lab_text = label_of(f)
        lab[lab_text] += 1
        rows.append(dict(dir=os.path.basename(os.path.dirname(d)) or 'kit', file=os.path.basename(f), label=lab_text,
                         got=choice, p=p, cost=float((r.get('usage') or {}).get('cost') or 0), err=r.get('error')))
        time.sleep(0.12)
    print('%-18s files %3d labels %s' % (os.path.basename(os.path.dirname(d)) or 'kit', len(files), dict(lab)))
json.dump(rows, open(out, 'w'))
print('rows', len(rows), '| cost $%.4f' % sum(x['cost'] for x in rows), '| errors', sum(1 for x in rows if x['err']))
