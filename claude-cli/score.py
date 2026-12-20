"""usage: score.py MODEL LOGDIR  -> BENCH1-style table. Reads LOGDIR/MODEL-Sx.jsonl and .result.json."""
import json
from pathlib import Path
from statistics import mean
import sys

sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH1')
import orchestrator_bench as b  # noqa: E402


def events_of(log):
    p = Path(log)
    if not p.exists():
        return []
    rows = [json.loads(x) for x in p.read_text(encoding='utf8').splitlines() if x.strip()]
    return [dict(name=r['name'], args=r['args'], result=r['result'], step=r['step']) for r in rows]


def score(sid, events, report):
    reason = b.check(sid, events, report)
    return ('FAIL' if reason else 'PASS'), reason or 'ok'


def main(model, logdir):
    d, rows = Path(logdir), []
    for sid in b.DIGEST:
        res = d / f'{model}-{sid}.result.json'
        if not res.exists():
            continue
        r = json.loads(res.read_text(encoding='utf8'))
        ev = events_of(d / f'{model}-{sid}.jsonl')
        if r.get('is_error') and not r.get('report'):
            verdict, reason = 'ERROR', 'cli error rc=%s %s' % (r.get('rc'), r.get('stderr', ''))
        else:
            verdict, reason = score(sid, ev, r.get('report', ''))
            # BENCH1 S6 rule: a last-call compact also passes with an empty report; check() handles it
        rep = b.tokens(r.get('report', ''))
        rows.append(dict(sid=sid, verdict=verdict, reason=reason, steps=len(ev), report=rep,
                         narr=max(0, r.get('output_tokens', 0) - rep), lat=r.get('duration_s', 0)))
    n = len(rows)
    print('| model | passed/9 | failed situations | avg steps | narration tokens | report tokens | latency s | cost |')
    print('|---|---:|---|---:|---:|---:|---:|---:|')
    if n:
        bad = ','.join(r['sid'] for r in rows if r['verdict'] != 'PASS') or '-'
        print('|', model, '| %d/9 |' % sum(r['verdict'] == 'PASS' for r in rows), bad, '|',
              round(mean(r['steps'] for r in rows), 2), '|', round(mean(r['narr'] for r in rows)), '|',
              round(mean(r['report'] for r in rows)), '| %.1f | sub |' % mean(r['lat'] for r in rows))
    for r in rows:
        if r['verdict'] != 'PASS':
            print(r['sid'], model, r['verdict'], r['reason'])
    return rows


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
