"""Decision bench: typed single decisions of an orchestrator. Jev (OpenRouter Decisions API) vs cheap LLMs.

  decision_bench.py jev [--model typesafe/jev-1.14] [--point D1..D5] [--logdir DIR] [--limit N]
  decision_bench.py llm --provider P -m M [--point ..]
  decision_bench.py agy --model M --effort E [--point ..]
  decision_bench.py score LOGDIR
The API key comes from OPENROUTER_API_KEY and is never printed or written.
"""
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decision_set  # noqa: E402

DEFAULT_BASE = 'https://openrouter.ai/api/v1'
TIMEOUT = 30
RETRY_WAIT = 2.0
HIGH = 0.9
SUFFIX = 'Answer with exactly one key.'


# ---------- shared helpers ----------
def redact(text, key):
    text = str(text)
    return text.replace(key, '***') if key else text


def slug(name):
    return re.sub(r'[^A-Za-z0-9._-]+', '_', name)


def noul_keys(q):
    return list(q.get('criteria') or {'yes': '', 'no': ''})


def keys_of(q):
    return list(q['criteria']) if q['type'] == 'choice' else noul_keys(q)


# ---------- Jev ----------
def build_body(item, model):
    qs = {}
    for name, q in item['questions'].items():
        d = {'type': q['type'], 'instructions': q['instructions']}
        if q['type'] == 'choice':
            d['criteria'] = dict(q['criteria'])
        qs[name] = d
    return {'model': model, 'state': item['state'], 'questions': qs}


def post(url, body, key, timeout=TIMEOUT):
    """-> (status, text). One retry on 429/5xx. Key only goes into the header."""
    data = json.dumps(body).encode()
    status, text = 0, ''
    for attempt in range(2):
        req = urllib.request.Request(url, data=data, method='POST', headers={
            'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            status, text = e.code, e.read().decode('utf-8', 'replace')
        except Exception as e:  # timeout, DNS, reset: no retry
            return 0, '%s: %s' % (type(e).__name__, e)
        if status == 429 or status >= 500:
            if attempt == 0:
                time.sleep(RETRY_WAIT)
                continue
        break
    return status, text


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def parse_jev(item, resp):
    """-> {question: record fields}. Missing/odd answers become invalid."""
    out = {}
    answers = resp.get('answers') if isinstance(resp, dict) else None
    answers = answers if isinstance(answers, dict) else {}
    for name, q in item['questions'].items():
        a = answers.get(name)
        rec = dict(got='invalid', prob=None, confidence=None, runner_up=None)
        if isinstance(a, dict):
            rec['confidence'] = _num(a.get('confidence'))
            if q['type'] == 'noul' and _num(a.get('noul')) is not None:
                p = a['noul']
                rec['got'] = 'yes' if p >= 0.5 else 'no'
                rec['prob'] = max(p, 1 - p)
                rec['runner_up'] = 'no' if p >= 0.5 else 'yes'
            elif q['type'] == 'choice' and isinstance(a.get('probabilities'), dict) and a['probabilities']:
                pr = {k: v for k, v in a['probabilities'].items() if _num(v) is not None}
                ranked = sorted(pr, key=lambda k: -pr[k])
                top = a.get('choice') if a.get('choice') in q['criteria'] else (ranked[0] if ranked else None)
                if top in q['criteria']:
                    rec['got'] = top
                    rec['prob'] = pr.get(top)
                    rec['runner_up'] = next((k for k in ranked if k != top), None)
            elif q['type'] == 'choice' and a.get('choice') in q['criteria']:
                rec['got'] = a['choice']
        out[name] = rec
    return out


def run_jev(items, model, logdir, key, base=None):
    base = (base or os.environ.get('OR_BENCH_URL') or DEFAULT_BASE).rstrip('/')
    url = base + '/decisions'
    runner = 'jev:' + model
    rawdir = Path(logdir) / 'raw' / slug(runner)
    rawdir.mkdir(parents=True, exist_ok=True)
    recs = []
    for it in items:
        t0 = time.monotonic()
        status, text = post(url, build_body(it, model), key)
        lat = time.monotonic() - t0
        (rawdir / (it['id'] + '.json')).write_text(redact(text, key))
        resp, err = None, None
        if status == 200:
            try:
                resp = json.loads(text)
            except ValueError:
                err = 'bad json'
        else:
            err = 'http %s' % status
        cost = None
        if isinstance(resp, dict) and isinstance(resp.get('usage'), dict):
            cost = _num(resp['usage'].get('cost'))
        parsed = parse_jev(it, resp)
        for n, (name, f) in enumerate(parsed.items()):
            recs.append(dict(runner=runner, id=it['id'], point=it['point'], question=name,
                             expected=it['correct'][name], cost=cost if n == 0 else 0.0,
                             latency=round(lat, 3), error=err and redact(err, key), **f))
    return recs


# ---------- LLM / agy ----------
def build_prompt(item, name):
    q = item['questions'][name]
    lines = ['%s: %s' % (k, v) for k, v in q['criteria'].items()]
    return '%s\n\n%s\n\n%s\n%s\n\n%s' % (item['state'], q['instructions'], 'Keys:', '\n'.join(lines), SUFFIX)


def parse_answer(text, keys):
    """A single key on the last non-empty line (optionally `quoted` or 'Answer: key'); else None."""
    if '\u2624 Hermes' in text:
        text = text.rsplit('\u2624 Hermes', 1)[1]
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if not lines:
        return None
    w = lines[-1].strip('`*_"\' \t.')
    w = re.sub(r'^(answer|key)\s*[:\-]\s*', '', w, flags=re.I).strip('`*_"\' \t.')
    for k in keys:
        if w.lower() == k.lower():
            return k
    return None


def neutral_dir():
    return tempfile.mkdtemp(prefix='decbench-', dir=os.environ.get('TMPDIR') or None)


def run_cli(items, runner, argv_for, logdir, timeout=120):
    cwd = neutral_dir()
    rawdir = Path(logdir) / 'raw' / slug(runner)
    rawdir.mkdir(parents=True, exist_ok=True)
    recs = []
    for it in items:
        for name, q in it['questions'].items():
            t0 = time.monotonic()
            err = None
            try:
                p = subprocess.run(['timeout', '-s', 'KILL', str(timeout)] + argv_for(build_prompt(it, name)),
                                   cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                   timeout=timeout + 10)
                out = p.stdout
                if p.returncode:
                    err = 'rc %s' % p.returncode
            except Exception as e:
                out, err = '', type(e).__name__
            lat = time.monotonic() - t0
            (rawdir / ('%s.%s.txt' % (it['id'], name))).write_text(out)
            got = parse_answer(out, keys_of(q)) or 'invalid'
            recs.append(dict(runner=runner, id=it['id'], point=it['point'], question=name,
                             expected=it['correct'][name], got=got, prob=None, confidence=None,
                             runner_up=None, cost=None, latency=round(lat, 3), error=err))
    return recs


# ---------- scoring ----------
def _conf(r):
    return r['confidence'] if r.get('confidence') is not None else r.get('prob')


def score(logdir):
    rows = []
    with open(Path(logdir) / 'results.jsonl') as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    by = defaultdict(list)
    for r in rows:
        by[(r['point'], r['question'], r['runner'])].append(r)
    out, summary = [], defaultdict(lambda: [0, 0, 0.0, False, []])
    for (pt, qn) in sorted({(p, q) for p, q, _ in by}):
        out += ['', '## %s %s' % (pt, qn), '',
                '| runner | items | correct | accuracy | top confusions (expected>got) | correct >0.9 | wrong >0.9 | cost | median s |',
                '|---|---|---|---|---|---|---|---|---|']
        wrong_lines = []
        for runner in sorted({r for p, q, r in by if (p, q) == (pt, qn)}):
            rs = by[(pt, qn, runner)]
            ok = [r for r in rs if r['got'] == r['expected']]
            bad = [r for r in rs if r['got'] != r['expected']]
            conf = Counter('%s>%s' % (r['expected'], r['got']) for r in bad)
            top3 = ', '.join('%s x%d' % c for c in conf.most_common(3)) or '-'

            def share(sub):
                have = [r for r in sub if _conf(r) is not None]
                if not have:
                    return '-'
                return '%d/%d' % (sum(_conf(r) > HIGH for r in have), len(sub))
            costs = [r['cost'] for r in rs if r.get('cost') is not None]
            cost = sum(costs) if costs else None
            lat = statistics.median([r['latency'] for r in rs]) if rs else 0
            out.append('| %s | %d | %d | %.3f | %s | %s | %s | %s | %.2f |' % (
                runner, len(rs), len(ok), len(ok) / len(rs), top3, share(ok), share(bad),
                '-' if cost is None else '%.6f' % cost, lat))
            s = summary[(pt, runner)]
            s[0] += len(rs); s[1] += len(ok)
            if cost is not None:
                s[2] += cost; s[3] = True
            s[4] += [r['latency'] for r in rs]
            for r in bad:
                p = r.get('prob')
                wrong_lines.append('- %s: %s expected %s got %s p=%s' % (
                    runner, r['id'], r['expected'], r['got'], '-' if p is None else '%.3f' % p))
        if wrong_lines:
            out += ['', 'Wrong items:'] + wrong_lines
    head = ['# Decision bench', '', '## Summary', '',
            '| point | runner | items | correct | accuracy | cost | median s |', '|---|---|---|---|---|---|---|']
    for (pt, runner), s in sorted(summary.items()):
        head.append('| %s | %s | %d | %d | %.3f | %s | %.2f |' % (
            pt, runner, s[0], s[1], s[1] / s[0], ('%.6f' % s[2]) if s[3] else '-', statistics.median(s[4])))
    return '\n'.join(head + out) + '\n'


# ---------- main ----------
def select(point, limit):
    its = decision_set.items(point)
    return its[:limit] if limit else its


def write(logdir, recs):
    with open(Path(logdir) / 'results.jsonl', 'a') as f:
        for r in recs:
            f.write(json.dumps(r) + '\n')


def summarize(recs, runner):
    n = len(recs)
    ok = sum(r['got'] == r['expected'] for r in recs)
    print('%s: %d/%d correct' % (runner, ok, n))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('jev', 'llm', 'agy'):
        p = sub.add_parser(name)
        p.add_argument('--point', choices=decision_set.POINTS)
        p.add_argument('--logdir')
        p.add_argument('--limit', type=int, default=0, help='first N items only (smoke test)')
        if name == 'jev':
            p.add_argument('--model', default='typesafe/jev-1.14')
        elif name == 'llm':
            p.add_argument('--provider', required=True)
            p.add_argument('-m', '--model', required=True)
        else:
            p.add_argument('--model', required=True)
            p.add_argument('--effort', required=True)
    sc = sub.add_parser('score')
    sc.add_argument('logdir')
    a = ap.parse_args(argv)
    if a.cmd == 'score':
        sys.stdout.write(score(a.logdir))
        return 0
    logdir = a.logdir or os.path.join(str(Path(__file__).resolve().parent), 'logs', time.strftime('%Y%m%d-%H%M%S'))
    Path(logdir).mkdir(parents=True, exist_ok=True)
    its = select(a.point, a.limit)
    if a.cmd == 'jev':
        key = os.environ.get('OPENROUTER_API_KEY')
        if not key:
            print('OPENROUTER_API_KEY is not set', file=sys.stderr)
            return 2
        recs, runner = run_jev(its, a.model, logdir, key), 'jev:' + a.model
    elif a.cmd == 'llm':
        runner = 'llm:%s/%s' % (a.provider, a.model)
        recs = run_cli(its, runner, lambda pr: ['hermes', 'chat', '-Q', '--oneshot', '-q', pr, '--provider', a.provider, '-m', a.model], logdir)
    else:
        runner = 'agy:%s@%s' % (a.model, a.effort)
        recs = run_cli(its, runner, lambda pr: ['agy', '-p', pr, '--model', a.model, '--effort', a.effort, '--output-format', 'text'], logdir)
    write(logdir, recs)
    summarize(recs, runner)
    print('log dir:', logdir)
    return 0


if __name__ == '__main__':
    sys.exit(main())
