#!/usr/bin/env python3
"""or_model.py - print the catalog facts of one OpenRouter model that matter for comparability:
supported parameters (reasoning levels among them), architecture, context length, top providers.
usage: or_model.py <model id>"""
import json
import os
import sys
import urllib.request

key = os.environ['OPENROUTER_API_KEY']
req = urllib.request.Request('https://openrouter.ai/api/v1/models')
req.add_header('Authorization', 'Bearer ' + key)
with urllib.request.urlopen(req, timeout=60) as r:
    data = json.load(r)['data']
m = next((x for x in data if x['id'] == sys.argv[1]), None)
if not m:
    print('not in catalog'); sys.exit(1)
print('id:', m['id'], '| name:', m.get('name'))
print('context:', m.get('context_length'), '| architecture:', m.get('architecture'))
print('supported_parameters:', ', '.join(m.get('supported_parameters') or []))
d = m.get('description') or ''
print('description:', d[:500])
print('pricing per token:', {k: (m.get('pricing') or {}).get(k) for k in ('prompt', 'completion', 'input_cache_read')})
