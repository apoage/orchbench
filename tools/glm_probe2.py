#!/usr/bin/env python3
"""glm_probe2.py - isolate the 429 that BENCH1 gets on z-ai/glm-5.4.
Sends four requests shaped like the harness's own and prints status plus the error body.
The key comes from the environment; nothing prints it."""
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH1')
import orchestrator_bench as ob  # noqa: E402

KEY = os.environ['OPENROUTER_API_KEY']
URL = os.environ.get('OR_BENCH_URL', 'https://openrouter.ai/api/v1').rstrip('/') + '/chat/completions'
MODEL = sys.argv[1] if len(sys.argv) > 1 else 'z-ai/glm-5.4'


def send(label, payload):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(URL, data=data, method='POST')
    req.add_header('Authorization', 'Bearer ' + KEY)
    req.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            d = json.load(r)
        m = d['choices'][0]['message']
        print('%s -> 200 ok | tool_calls %d | provider %s' % (label, len(m.get('tool_calls') or []), d.get('provider')))
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', 'replace')
        e.close()
        body = body.replace(KEY, '<key>')
        print('%s -> HTTP %d | %s' % (label, e.code, body[:500]))


tiny = [dict(role='user', content='Call ping with n=1.')]
s1 = [dict(role='user', content='S1 ' + ob.DIGEST['S1'] + '\n\n' + ob.RULES)]
ping = [dict(type='function', function=dict(name='ping', description='Ping.', parameters=dict(type='object', properties=dict(n=dict(type='integer')))))]
base = dict(model=MODEL, max_tokens=int(sys.argv[2]) if len(sys.argv) > 2 else 400)
print('model:', MODEL, '| max_tokens:', base['max_tokens'], '| tools in the harness:', len(ob.TOOLS), '| S1 message chars:', len(s1[0]['content']))
for i in range(1, 4):
    send('S1 + harness tools, try %d' % i, dict(base, messages=s1, tools=ob.TOOLS))
