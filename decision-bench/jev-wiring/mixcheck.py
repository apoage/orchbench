#!/usr/bin/env python3
"""mixcheck.py - verifier for the REV-KIT10B block of test_jev.sh (test support, ships with the test only).

mixcheck.py <requests.jsonl> <must.txt> <keep.txt> <SH> <SH40> <SECRET_PATH> <KH> <KS>
The last (nm + nk) stub requests are the mixed lines, in file order. Prints `MIX-LEAKS [...]` (a secret
value that reached a body) and `KEEP-LOST [...]` (an evidence value that was redacted, or a `***` on a
keep line). Exit 1 when either list is non-empty."""
import json
import sys

jl, must_p, keep_p, SH, SH40, SPATH, KH, KS = sys.argv[1:9]
must = [l.rstrip('\n') for l in open(must_p)]
keep = [l.rstrip('\n') for l in open(keep_p)]
rows = [json.loads(l)['body']['state'] for l in open(jl)][-(len(must) + len(keep)):]
leaks = [ln for ln, st in zip(must, rows) if any(s in st for s in (SH, SH40, SPATH))]
leaks += ['status lost: ' + ln for ln, st in zip(must, rows) if not (st.startswith('STATUS: DONE') and 'g1 exit 0' in st)]
KEEPS = (KH, KS, '1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d', 'e9850baea8d0', '--dangerously-skip-permissions', '0cb89968c253794e69f93e7726285062')
lost = [ln for ln, st in zip(keep, rows[len(must):]) if '***' in st or any(k in ln and k not in st for k in KEEPS)]
print('MIX-LEAKS %r' % leaks)
print('KEEP-LOST %r' % lost)
sys.exit(1 if leaks or lost else 0)
