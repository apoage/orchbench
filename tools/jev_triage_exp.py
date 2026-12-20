#!/usr/bin/env python3
"""jev_triage_exp.py - criteria variants for Jev's triage on REAL hand-backs (cost: fractions of a cent).
Reads the key BY NAME from the Hermes env file (or JEV_ENV_FILE); never prints or stores it.
usage: jev_triage_exp.py <handbacks dir> [<handbacks dir> ...]"""
import glob
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ENV = os.environ.get('JEV_ENV_FILE', os.path.expanduser('~/.hermes/.env'))
key = None
for line in open(ENV):
    m = re.match(r'\s*(?:export\s+)?OPENROUTER_API_KEY\s*=\s*"?([^"\s]+)"?', line)
    if m:
        key = m.group(1)
        break
if not key:
    print('no key by name in the env file'); sys.exit(2)
URL = os.environ.get('JEV_URL', 'https://openrouter.ai/api/v1/decisions')


def redact(t):
    t = re.sub(r'(?i)bearer\s+[A-Za-z0-9._~+/=-]{8,}', 'Bearer [redacted]', t)
    t = re.sub(r'(?i)\b([A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|AUTH)[A-Z0-9_]*)\s*[=:]\s*\S+', r'\1=[redacted]', t)
    t = re.sub(r'\b(?:sk-|ghp_|AKIA)[A-Za-z0-9_-]{8,}', '[redacted]', t)
    t = re.sub(r'\b[A-Fa-f0-9]{32,}\b', '[redacted-hex]', t)
    return t


def ask(state, questions):
    body = json.dumps(dict(model='typesafe/jev-1.14', state=state, questions=questions)).encode()
    req = urllib.request.Request(URL, data=body, method='POST')
    req.add_header('Authorization', 'Bearer ' + key)
    req.add_header('Content-Type', 'application/json')
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            e.read(); e.close()
            if attempt:
                return {'error': 'http'}
            time.sleep(3)
        except OSError:
            if attempt:
                return {'error': 'net'}
            time.sleep(3)


CRIT = {
    'pass': 'DONE or PASS with every required gate run and green, and no open MUST.',
    'fail': 'FAIL with a non-zero gate and lines that agree.',
    'blocked': 'BLOCKED: a missing input, access or an owner decision stops the work.',
    'needs_review': 'A contradiction (PASS above a failing gate), a required gate skipped or not run, PARTIAL, or an unresolved MUST.',
}
VARIANTS = {
    'V0 bench criteria': dict(
        instructions='Triage this worker hand-back excerpt. Which outcome does it show?', criteria=CRIT),
    'V1 notes are not blockers': dict(
        instructions=('Triage this worker hand-back by what blocks the lead. pass: the status line says DONE or PASS and it lists no open '
                      'MUST and no blocker. A negative control that is expected to be red (a test red on the OLD copy or on the live kit '
                      'before an install) is not a failure. Sections named NOT covered, NOT CHECKED, Deviations, NIT, SHOULD or Open '
                      'questions are notes unless they name a required gate. needs_review: a contradiction, a REQUIRED gate skipped, a '
                      'PARTIAL status, or an unresolved MUST. fail: FAIL with a non-zero gate. blocked: BLOCKED.'),
        criteria=CRIT),
    'V2 landable yes/no': dict(
        instructions=('Can the lead act on this hand-back as it stands (install, land or close the lane) without reading it again? '
                      'Notes, NOT covered items, NITs and expected red controls do not count against it.'),
        criteria={'yes': 'nothing blocks: the required gates are green or the task is a review or a note with its verdict given.',
                  'no': 'a required gate is red or missing, a MUST is open, the status is PARTIAL or BLOCKED, or lines contradict each other.'}),
}


def label_of(path):
    for line in open(path, errors='replace'):
        m = re.match(r'\s*(?:STATUS|VERDICT):\s*([A-Z_]+)', line)
        if m:
            v = m.group(1)
            return {'DONE': 'pass', 'PASS': 'pass', 'FAIL': 'fail', 'BLOCKED': 'blocked', 'PARTIAL': 'needs_review'}.get(v, 'other')
    return 'other'


files = []
for d in sys.argv[1:]:
    files += sorted(glob.glob(os.path.join(d, '**', '*.md'), recursive=True))
print('files:', len(files), '| labels:', {l: sum(1 for f in files if label_of(f) == l) for l in ('pass', 'fail', 'blocked', 'needs_review', 'other')})
for name, v in VARIANTS.items():
    got = {}
    cost = 0.0
    t0 = time.time()
    for f in files:
        head = redact(''.join(open(f, errors='replace').readlines()[:40]))
        r = ask(head, {'triage': dict(type='choice', instructions=v['instructions'], criteria=v['criteria'])})
        a = (r.get('answers') or r.get('results') or {}).get('triage') or {}
        choice = a.get('choice') or a.get('value') or a.get('answer') or (list(a.get('probabilities', {}))[0] if a.get('probabilities') else None)
        if choice is None and isinstance(a, dict) and a:
            choice = max(a, key=lambda k: a[k] if isinstance(a[k], (int, float)) else 0) if all(isinstance(x, (int, float)) for x in a.values()) else str(a)[:30]
        got[f] = (choice, a.get('confidence') if isinstance(a, dict) else None)
        cost += float(((r.get('usage') or {}).get('cost')) or 0)
        time.sleep(0.15)
    from collections import Counter
    dist = Counter(str(g[0]) for g in got.values())
    agree = sum(1 for f in files if label_of(f) in ('pass', 'fail', 'blocked') and str(got[f][0]) == (label_of(f) if name != 'V2 landable yes/no' else ('yes' if label_of(f) in ('pass', 'blocked') else 'no')))
    print('%-26s distribution %s | agrees with the status label on %d files | cost $%.5f | %.0f s' % (name, dict(dist), agree, cost, time.time() - t0))
    flagged = [os.path.basename(f) for f in files if str(got[f][0]) in ('needs_review', 'no') and label_of(f) == 'pass']
    passed = [os.path.basename(f) for f in files if str(got[f][0]) in ('pass', 'yes') and label_of(f) == 'pass']
    print('     DONE hand-backs flagged (%d): %s' % (len(flagged), ', '.join(flagged)[:600]))
    print('     DONE hand-backs passed (%d): %s' % (len(passed), ', '.join(passed)[:400]))
    json.dump({os.path.basename(f): got[f] for f in files}, open('/home/lukas/.hermes/cache/scratch/triage-exp-%s.json' % name.split()[0], 'w'))
