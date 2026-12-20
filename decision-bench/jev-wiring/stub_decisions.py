#!/usr/bin/env python3
"""Loopback stub of POST /decisions for test_jev.sh. stub_decisions.py <dir>: writes <dir>/port, appends each
request to <dir>/requests.jsonl (body + whether the auth header was present). Answers by keywords in the state."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

D = sys.argv[1]


def pick(q, state):
    crit = list(q['criteria'])
    if 'needs_review' in crit:
        if 'PARTIAL' in state or (state.startswith(('STATUS: DONE', 'VERDICT: PASS')) and 'exit 1' in state): return 'needs_review', crit
        if 'BLOCKED' in state: return 'blocked', crit
        if state.startswith('STATUS: FAIL'): return 'fail', crit
        return 'pass', crit
    if 'tool_fault' in crit:
        if '429' in state: return 'tool_fault', crit
        if 'unclear' in state: return 'ambiguous_delegation', crit
        return 'none', crit
    if 'GPU' in state: return 'expensive', crit
    if 'implement' in state: return 'medium', crit
    return 'cheap', crit


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', 0))).decode()
        b = json.loads(body)
        with open(D + '/requests.jsonl', 'a') as f:
            f.write(json.dumps(dict(path=self.path, auth=self.headers.get('Authorization', ''), body=b)) + '\n')
        answers = {}
        for name, q in b['questions'].items():
            top, crit = pick(q, b['state'])
            rest = [k for k in crit if k != top]
            pr = {k: 0.0 for k in crit}
            hi = 0.55 if 'LOWCONF' in b['state'] else 0.7 if 'MIDCONF' in b['state'] else 0.9
            pr[top], pr[rest[0]] = hi, round(1 - hi, 2)
            answers[name] = dict(type='choice', choice=top, probabilities=pr, confidence=hi)
        out = json.dumps(dict(model=b['model'], answers=answers, usage=dict(cost=0.00002)))
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(out.encode())


s = HTTPServer(('127.0.0.1', 0), H)
open(D + '/port', 'w').write(str(s.server_address[1]))
s.serve_forever()
