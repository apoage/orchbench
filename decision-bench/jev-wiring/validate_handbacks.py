#!/usr/bin/env python3
"""validate_handbacks.py [--out FILE.jsonl] [--limit N] <dir>...

For every *.md under <dir>/handbacks (or <dir> itself when it has no handbacks/ subdir): label = first STATUS or
VERDICT line mapped to pass|fail|blocked|needs_review; ask Jev (same request as `jev.sh triage`); write one JSONL
row per file; print files, accuracy, disagreements and plain-rule contradictions (a DONE/PASS status line above a
gate line `g<N> ... exit <non-zero>`). Read-only on the hand-backs.
"""
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('jev_mod', os.path.join(HERE, 'jev.py'))
jev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(jev)

STATUS_RE = re.compile(r'^\W*(?:STATUS|VERDICT)\s*:\s*(.*)$', re.I)
GATE_RE = re.compile(r'^[\s>*_`-]*g\d+\b.*?\bexit(?:\s*code)?\s*[=:]?\s*(\d+)', re.I)


def map_label(rest):
    u = rest.upper()
    if re.search(r'\bPARTIAL\b|\bCONFLICTS?\b|\bBLOCKERS?\b|NEEDS[_ ]REVIEW', u):
        return 'needs_review'
    if re.search(r'\bBLOCKED\b', u):
        return 'blocked'
    if re.search(r'\bFAIL(?:ED)?\b', u):
        return 'fail'
    if re.search(r'\b(?:DONE|PASS)\b', u):
        return 'pass'
    return None


def first_status(lines):
    for i, l in enumerate(lines):
        m = STATUS_RE.match(l)
        if m:
            return i, map_label(m.group(1))
    return None, None


def contradiction(lines):
    i, lab = first_status(lines)
    if lab != 'pass':
        return None
    for l in lines[i + 1:]:
        m = GATE_RE.match(l)
        if m and int(m.group(1)) != 0:
            return l.strip()[:100]
    return None


def files_of(d):
    base = os.path.join(d, 'handbacks')
    if not os.path.isdir(base):
        base = d
    out = []
    for root, _, names in os.walk(base):
        out += [os.path.join(root, n) for n in names if n.endswith('.md')]
    return sorted(out)


def main(argv):
    out_path, limit, dirs = None, 0, []
    it = iter(argv)
    for a in it:
        if a == '--out':
            out_path = next(it, None)
        elif a == '--limit':
            limit = int(next(it, '0') or 0)
        else:
            dirs.append(a)
    if not dirs or (out_path is None and False):
        print('usage: validate_handbacks.py [--out F.jsonl] [--limit N] <dir>...', file=sys.stderr)
        return 2
    if out_path is None:
        out_path = os.path.join(os.environ.get('TMPDIR') or '.', 'validate_handbacks.jsonl')
    rows, skipped, contra = [], 0, []
    paths = [p for d in dirs for p in files_of(d)]
    if limit:
        paths = paths[:limit]
    for p in paths:
        try:
            text = jev.read_text(p)
        except OSError:
            skipped += 1
            continue
        lines = text.splitlines()
        _, label = first_status(lines)
        if label is None:
            skipped += 1
            continue
        c = contradiction(lines)
        if c:
            contra.append((p, c))
        try:
            s, _, _ = jev.decide('triage', text)
            got, prob, cost, ri = s['key'], s['p'], s['cost'], s['read_it']
        except Exception as e:
            got, prob, cost, ri = 'unknown', None, None, False
        rows.append(dict(path=p, label=label, got=got, probability=prob, cost=cost, read_it=ri))
    with open(out_path, 'w') as f:
        for r in rows:
            f.write(json.dumps(r) + '\n')
    ok = sum(r['label'] == r['got'] for r in rows)
    total_cost = sum(r['cost'] or 0 for r in rows)
    print('files: %d (skipped, no STATUS/VERDICT line: %d)' % (len(rows), skipped))
    print('accuracy: %d/%d = %.3f  cost=%.6f  jsonl=%s' % (ok, len(rows), ok / len(rows) if rows else 0.0, total_cost, out_path))
    print('read_it (below floor %s or not pass): %d of %d' % (jev.floor(), sum(r['read_it'] for r in rows), len(rows)))
    print('disagreements: %d' % (len(rows) - ok))
    for r in rows:
        if r['label'] != r['got']:
            print('  %s label=%s got=%s p=%s' % (r['path'], r['label'], r['got'], '-' if r['probability'] is None else '%.3f' % r['probability']))
    print('contradictions (DONE/PASS above a gate line with non-zero exit): %d' % len(contra))
    for p, c in contra:
        print('  %s: %s' % (p, c))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
