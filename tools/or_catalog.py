#!/usr/bin/env python3
"""or_catalog.py - list OpenRouter model ids matching a regex (names and prices only; no key printed).
usage: or_catalog.py <regex>"""
import json
import os
import re
import sys
import urllib.request

key = os.environ['OPENROUTER_API_KEY']
req = urllib.request.Request('https://openrouter.ai/api/v1/models')
req.add_header('Authorization', 'Bearer ' + key)
with urllib.request.urlopen(req, timeout=60) as r:
    data = json.load(r)['data']
rx = re.compile(sys.argv[1], re.I)
hits = [m for m in data if rx.search(m.get('id', '')) or rx.search(m.get('name', ''))]
print('models in catalog: %d | matching %s: %d' % (len(data), sys.argv[1], len(hits)))
for m in sorted(hits, key=lambda x: x['id'])[:60]:
    p = m.get('pricing') or {}
    print('%-52s in %-9s out %-9s ctx %-8s %s' % (m['id'], p.get('prompt'), p.get('completion'), m.get('context_length'), m.get('name', '')[:40]))
