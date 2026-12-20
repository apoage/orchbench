"""Offline tests. Run: python3 -I -B test_decision_bench.py   (loopback server only, no external network)"""
import http.server
import json
import os
import re
import stat
import sys
import tempfile
import threading
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import decision_bench as db  # noqa: E402
import decision_set as ds  # noqa: E402

FAKE = 'sk-or-FAKEKEY-0123456789abcdef'
db.RETRY_WAIT = 0


class Set(unittest.TestCase):
    def test_counts(self):
        c = Counter(i['point'] for i in ds.ITEMS)
        self.assertEqual(dict(c), {'D1': 9, 'D2': 24, 'D3': 24, 'D4': 24, 'D5': 24})
        self.assertEqual(len({i['id'] for i in ds.ITEMS}), len(ds.ITEMS))

    def test_items_wellformed(self):
        for it in ds.ITEMS:
            self.assertTrue(it['state'].strip(), it['id'])
            self.assertEqual(set(it['questions']), set(it['correct']), it['id'])
            for n, q in it['questions'].items():
                self.assertTrue(q['instructions'].strip())
                self.assertIn(q['type'], ('choice', 'noul'))
                self.assertTrue(q['criteria'])
                self.assertIn(it['correct'][n], q['criteria'], it['id'])
                for k, v in q['criteria'].items():
                    self.assertTrue(v.strip())

    def test_no_situation_id_in_criteria(self):
        for it in ds.ITEMS:
            for q in it['questions'].values():
                text = q['instructions'] + ' ' + ' '.join(list(q['criteria']) + list(q['criteria'].values()))
                self.assertIsNone(re.search(r'\bS[1-9]\b|\bD[1-5]-', text), it['id'])
                self.assertNotIn(it['id'], text)

    def test_d1_fixed_answers(self):
        got = {i['id']: i['correct'] for i in ds.items('D1')}
        self.assertEqual(got['D1-S1']['first_action'], 'dispatch_review_other_family')
        self.assertEqual(got['D1-S9']['first_action'], 'dispatch_A_then_wait_for_handback_before_review')
        self.assertEqual([k for k, v in got.items() if v['ask_owner_now'] == 'yes'], ['D1-S8'])
        self.assertEqual(len(ds.FIRST_ACTION), 9)


class Jev(unittest.TestCase):
    def test_body_schema(self):
        it = ds.items('D1')[0]
        b = db.build_body(it, 'typesafe/jev-1.14')
        self.assertEqual(set(b), {'model', 'state', 'questions'})
        self.assertEqual(b['model'], 'typesafe/jev-1.14')
        self.assertEqual(b['state'], it['state'])
        fa, ao = b['questions']['first_action'], b['questions']['ask_owner_now']
        self.assertEqual(fa['type'], 'choice')
        self.assertIsInstance(fa['criteria'], dict)
        self.assertEqual(len(fa['criteria']), 9)
        self.assertEqual(ao['type'], 'noul')
        self.assertNotIn('criteria', ao)
        self.assertIn('instructions', ao)
        json.dumps(b)

    def test_parse(self):
        it = ds.items('D2')[0]
        resp = {'answers': {'gate': {'type': 'choice', 'choice': 'urgent', 'confidence': 0.93,
                                     'probabilities': {'wake': 0.05, 'sleep': 0.02, 'urgent': 0.93}}}}
        r = db.parse_jev(it, resp)['gate']
        self.assertEqual((r['got'], r['prob'], r['confidence'], r['runner_up']), ('urgent', 0.93, 0.93, 'wake'))
        d1 = ds.items('D1')[0]
        r = db.parse_jev(d1, {'answers': {'ask_owner_now': {'type': 'noul', 'noul': 0.2, 'confidence': 0.8}}})
        self.assertEqual(r['ask_owner_now']['got'], 'no')
        self.assertAlmostEqual(r['ask_owner_now']['prob'], 0.8)
        self.assertEqual(r['first_action']['got'], 'invalid')


class Parser(unittest.TestCase):
    K = ['wake', 'sleep', 'urgent']

    def test_accepts(self):
        for t in ('wake', '`wake`', 'Answer: wake', 'wake\n', '**wake**', 'noise\nWake.'):
            self.assertEqual(db.parse_answer(t, self.K), 'wake', t)

    def test_rejects(self):
        for t in ('wake or sleep', '', 'I think wake is right', 'maybe', 'wake sleep'):
            self.assertIsNone(db.parse_answer(t, self.K), t)

    def test_prompt(self):
        it = ds.items('D2')[0]
        p = db.build_prompt(it, 'gate')
        self.assertIn('wake: ', p)
        self.assertIn(it['state'], p)
        self.assertTrue(p.rstrip().endswith('Answer with exactly one key.'))


def _rec(r, i, exp, got, conf, cost, lat, prob=None):
    return dict(runner=r, id='D2-%02d' % i, point='D2', question='gate', expected=exp, got=got,
                prob=prob, confidence=conf, runner_up=None, cost=cost, latency=lat, error=None)


class Score(unittest.TestCase):
    def test_fixture(self):
        d = tempfile.mkdtemp(dir=os.environ.get('TMPDIR') or None)
        rows = [_rec('X', 1, 'wake', 'wake', .95, .0001, .1), _rec('X', 2, 'wake', 'wake', .8, .0001, .2),
                _rec('X', 3, 'sleep', 'wake', .97, .0001, .3), _rec('X', 4, 'urgent', 'sleep', .5, .0001, .4),
                _rec('X', 5, 'sleep', 'wake', .92, .0001, .5),
                _rec('Y', 1, 'wake', 'wake', None, None, 1.0), _rec('Y', 2, 'sleep', 'invalid', None, None, 2.0)]
        Path(d, 'results.jsonl').write_text('\n'.join(json.dumps(r) for r in rows))
        out = db.score(d)
        # X: 5 items, 2 correct, 0.400; sleep>wake x2, urgent>sleep x1; 1/2 correct >0.9; 2/3 wrong >0.9; cost 0.0005; median 0.3
        self.assertIn('| X | 5 | 2 | 0.400 | sleep>wake x2, urgent>sleep x1 | 1/2 | 2/3 | 0.000500 | 0.30 |', out)
        # Y: no confidence, no cost; invalid counts as wrong; median 1.5
        self.assertIn('| Y | 2 | 1 | 0.500 | sleep>invalid x1 | - | - | - | 1.50 |', out)
        self.assertIn('- X: D2-03 expected sleep got wake p=-', out)
        self.assertIn('| D2 | X | 5 | 2 | 0.400 | 0.000500 | 0.30 |', out)


class Handler(http.server.BaseHTTPRequestHandler):
    seen, n = [], 0

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        Handler.n += 1
        Handler.seen.append((self.path, self.headers.get('Authorization'), body))
        if Handler.n == 1:
            code, out = 500, 'upstream down'
        elif Handler.n == 3:
            code, out = 400, 'bad request, auth was ' + self.headers.get('Authorization', '')
        else:
            ans = {}
            for name, q in body['questions'].items():
                if q['type'] == 'noul':
                    ans[name] = {'type': 'noul', 'noul': 0.1, 'confidence': 0.9}
                else:
                    ks = list(q['criteria'])
                    ans[name] = {'type': 'choice', 'choice': ks[0], 'confidence': 0.7,
                                 'probabilities': {k: (0.7 if i == 0 else 0.3 / (len(ks) - 1)) for i, k in enumerate(ks)}}
            code, out = 200, json.dumps({'answers': ans, 'usage': {'cost': 0.000042}})
        data = out.encode()
        self.send_response(code)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class Run(unittest.TestCase):
    def test_end_to_end_no_key_leak(self):
        srv = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        tmp = Path(tempfile.mkdtemp(dir=os.environ.get('TMPDIR') or None))
        bindir = tmp / 'bin'
        bindir.mkdir()
        argfile = tmp / 'argv.txt'
        for tool in ('hermes', 'agy'):
            p = bindir / tool
            p.write_text('#!/bin/sh\necho "$PWD" >> %s\nfor a in "$@"; do printf "%%.14s " "$(echo "$a" | head -1)" >> %s; done; echo >> %s\necho wake\n' % (argfile, argfile, argfile))
            p.chmod(p.stat().st_mode | stat.S_IXUSR)
        old = dict(os.environ)
        os.environ.update(OPENROUTER_API_KEY=FAKE, OR_BENCH_URL='http://127.0.0.1:%d/v1' % srv.server_port,
                          PATH=str(bindir) + ':/usr/bin:/bin', TMPDIR=str(tmp))
        log = tmp / 'log'
        import io, contextlib
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                self.assertEqual(db.main(['jev', '--point', 'D2', '--limit', '3', '--logdir', str(log)]), 0)
                self.assertEqual(db.main(['llm', '--provider', 'zai-coding2', '-m', 'glm-5.3-flash', '--point', 'D2',
                                          '--limit', '2', '--logdir', str(log)]), 0)
                self.assertEqual(db.main(['agy', '--model', 'gemini-helium', '--effort', 'low', '--point', 'D3',
                                          '--limit', '2', '--logdir', str(log)]), 0)
                self.assertEqual(db.main(['score', str(log)]), 0)
        finally:
            srv.shutdown(); srv.server_close()
            os.environ.clear()
            os.environ.update(old)
        # request 1 failed with 500 and was retried once; 4 requests total for 3 items
        self.assertEqual(len(Handler.seen), 4)
        self.assertEqual(Handler.seen[0][2], Handler.seen[1][2])
        self.assertEqual(Handler.seen[0][0], '/v1/decisions')
        self.assertTrue(all(a == 'Bearer ' + FAKE for _, a, _ in Handler.seen))
        self.assertEqual(set(Handler.seen[0][2]), {'model', 'state', 'questions'})
        recs = [json.loads(l) for l in (log / 'results.jsonl').read_text().splitlines()]
        self.assertEqual(len(recs), 3 + 2 + 2)
        self.assertEqual(sum(r['runner'].startswith('jev') for r in recs), 3)
        bad = [r for r in recs if r['error'] and r['runner'].startswith('jev')]
        self.assertEqual(len(bad), 1)  # the 400
        self.assertEqual(bad[0]['got'], 'invalid')
        self.assertTrue(all(r['got'] == 'wake' for r in recs if r['runner'].startswith('llm')))
        argv = argfile.read_text()
        self.assertIn('chat -Q --oneshot -q TICK digest', argv)
        self.assertIn('--provider zai-coding2 -m glm-5.3-flash', argv)
        self.assertIn('-p STATUS: DONE', argv)
        self.assertIn('--model gemini-helium --effort low --output-forma', argv)
        cwds = [l for l in argv.splitlines() if l.startswith('/')]
        self.assertTrue(cwds and all('decbench-' in c for c in cwds))
        # key must appear nowhere
        hits = []
        for root, _, files in os.walk(tmp):
            for f in files:
                if FAKE in (Path(root) / f).read_text(errors='replace'):
                    hits.append(f)
        self.assertEqual(hits, [])
        self.assertNotIn(FAKE, buf.getvalue())
        self.assertNotIn(FAKE, db.score(str(log)))
        self.assertIn('bad request, auth was Bearer ***', ''.join(
            p.read_text() for p in (log / 'raw').rglob('*.json')))

    def test_missing_key(self):
        old = os.environ.pop('OPENROUTER_API_KEY', None)
        try:
            import io, contextlib
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(db.main(['jev', '--point', 'D5', '--limit', '1',
                                          '--logdir', tempfile.mkdtemp(dir=os.environ.get('TMPDIR') or None)]), 2)
        finally:
            if old:
                os.environ['OPENROUTER_API_KEY'] = old


if __name__ == '__main__':
    unittest.main()
