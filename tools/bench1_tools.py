#!/usr/bin/env python3
"""bench1_tools.py - the lead's two utilities around BENCH1/orchestrator_bench.py (no changes to the harness).

  agg   [jsonl...]      per-model and per-scenario table from a results log
  trace MODEL SCENARIO  one real round with every step logged (what the model saw last, what it answered)
The key comes from the environment; nothing here prints it.
"""
import json
import os
import sys
from collections import defaultdict
from statistics import median

HERE = '/home/lukas/orch-kit-staging/BENCH1'
sys.path.insert(0, HERE)


def agg(paths):
    rows = []
    for p in paths:
        with open(p) as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    by = defaultdict(list)
    for r in rows:
        by[r['model']].append(r)
    print('| model | scored | pass | S1 | S2 | S3 | S4 | S5 | S6 | S7 | S8 | S9 | avg steps | med narration tok | med report tok | med latency s | cost $ |')
    print('|---|---:|---:|---|---|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|')
    for m, rs in by.items():
        rs = [r for r in rs if r['scenario'] != 'S10']
        v = {r['scenario']: r['verdict'][0] for r in rs}
        npass = sum(r['verdict'] == 'PASS' for r in rs)
        cost = sum(r['cost'] for r in rs)
        print('| %s | %d | %d | %s | %.1f | %.0f | %.0f | %.1f | %.3f |' % (
            m, len(rs), npass, ' | '.join(v.get(s, '-') for s in ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7', 'S8', 'S9')),
            sum(r['steps'] for r in rs) / max(1, len(rs)),
            median([r['narration_tokens'] for r in rs]) if rs else 0,
            median([r['report_tokens'] for r in rs]) if rs else 0,
            median([r['latency_s'] for r in rs]) if rs else 0, cost))
    print()
    reasons = defaultdict(list)
    for r in rows:
        if r['verdict'] != 'PASS':
            reasons[(r['scenario'], r['reason'])].append(r['model'].split('/')[-1])
    for (s, why), ms in sorted(reasons.items()):
        print('%s | %s | %s' % (s, why, ', '.join(ms)))


class Capped:
    """Client wrapper: sends max_tokens (default 4000) so OpenRouter reserves a small output price
    instead of the model's full output window (402 otherwise on an expensive model with low credit)."""

    def __init__(self, c, cap=4000):
        self.c = c
        self.cap = cap

    def chat(self, payload):
        payload.setdefault('max_tokens', self.cap)
        # optional thinking level for models that take OpenRouter's reasoning.effort (usage: BENCH1_EFFORT=low|medium|high|xhigh)
        effort = os.environ.get('BENCH1_EFFORT')
        if effort and 'reasoning' not in payload:
            payload['reasoning'] = {'effort': effort}
        # consumption record per call (the owner asked for consumption, not time): input, cached part, output
        side = os.environ.get('BENCH1_CALL_LOG')
        # OpenRouter's shared pool for a model can answer 429 on about every second call for minutes
        # (seen with z-ai/glm-5.4 on the Amazon Bedrock pool at 01:35): retry with a short backoff.
        import time
        import orchestrator_bench as ob
        for attempt in range(6):
            try:
                r = self.c.chat(payload)
                if side:
                    u = r.get('usage') or {}
                    d = u.get('prompt_tokens_details') or {}
                    with open(side, 'a') as f:
                        f.write(json.dumps(dict(model=payload.get('model'), in_=u.get('prompt_tokens'),
                                                 cached=u.get('cached_tokens') or d.get('cached_tokens'),
                                                 out=u.get('completion_tokens'))) + '\n')
                return r
            except ob.Failure as err:
                if '429' not in str(err) or attempt == 5:
                    raise
                time.sleep(min(60, 8 * (attempt + 1)))

    def models(self):
        return self.c.models()


def trace(model_name, sid, limit=12):
    import orchestrator_bench as ob
    client = Capped(ob.Client())
    models = ob.resolve([model_name], client.models())
    if not models:
        print('unknown model', model_name)
        return 2

    class Tracer:
        def __init__(self, c):
            self.c = c
            self.log = []

        def chat(self, payload):
            r = self.c.chat(payload)
            last = payload['messages'][-1]
            m = r['choices'][0]['message']
            self.log.append(dict(
                step=len(self.log) + 1,
                saw=str(last.get('content'))[:160],
                said=str(m.get('content'))[:240],
                calls=[(c['function']['name'], c['function']['arguments'][:220]) for c in (m.get('tool_calls') or [])],
                out=(r.get('usage') or {}).get('completion_tokens')))
            return r

    t = Tracer(client)
    row = ob.play(t, models[0], sid, limit, 1)
    print('%s %s -> %s: %s (steps %d, cost $%.4f)' % (models[0]['id'], sid, row['verdict'], row['reason'], row['steps'], row['cost']))
    for e in t.log:
        print(json.dumps(e, ensure_ascii=False)[:700])
    print('REPORT:', row['report'][:600])
    return 0


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'agg':
        agg(sys.argv[2:] or [os.path.join(HERE, 'bench1-run1.jsonl')])
    elif len(sys.argv) == 4:
        sys.exit(trace(sys.argv[2], sys.argv[3]))
    elif len(sys.argv) >= 2 and sys.argv[1] == 'run':
        import orchestrator_bench as ob
        sys.exit(ob.main(sys.argv[2:], client=Capped(ob.Client())))
    else:
        print(__doc__)
        sys.exit(2)
