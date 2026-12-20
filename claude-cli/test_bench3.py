"""Offline test: server over pipes, score.py on scripted logs, config and prompt checks. No CLI, no network."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH1')
import orchestrator_bench as b  # noqa: E402
import run_claude_bench as run  # noqa: E402
import score  # noqa: E402
import test_bench as t1  # noqa: E402  (BENCH1's CASES; importing runs nothing)

ARGS = {n: {k: (True if v['type']=='boolean' else ['a','b'] if v['type']=='array' else 'x') for k, v in props.items()} for n, props in b.SCHEMA.items()}


class Client:
    def __init__(self, sid, log):
        self.p = subprocess.Popen([sys.executable, '-I', '-B', str(HERE / 'bench_mcp_server.py'), sid, str(log)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.n = 0

    def call(self, method, params=None, notify=False):
        msg = dict(jsonrpc='2.0', method=method, params=params or {})
        if not notify:
            self.n += 1
            msg['id'] = self.n
        self.p.stdin.write(json.dumps(msg) + '\n')
        self.p.stdin.flush()
        return None if notify else json.loads(self.p.stdout.readline())

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)


def server_test(tmp):
    log = tmp / 'srv.jsonl'
    c = Client('S2', log)
    r = c.call('initialize', dict(protocolVersion='2024-11-05'))
    assert r['result']['serverInfo']['name'] == 'bench' and 'tools' in r['result']['capabilities']
    assert c.call('notifications/initialized', notify=True) is None
    names = [t['name'] for t in c.call('tools/list')['result']['tools']]
    assert names == [t['function']['name'] for t in b.TOOLS] and len(names) == 10
    events = []
    for i, n in enumerate(names, 1):
        a = ARGS[n]
        r = c.call('tools/call', dict(name=n, arguments=a))
        want = b.simulate('S2', events, n, a, i)
        events.append(dict(name=n, args=a, result=want, step=i))
        assert r['result']['content'] == [dict(type='text', text=want)], n
    assert 'error' in c.call('tools/call', dict(name='nope', arguments={}))
    assert 'error' in c.call('resources/list')
    c.close()
    lines = [json.loads(x) for x in log.read_text().splitlines()]
    assert len(lines) == 10 and all(set(x) == {'scenario', 'name', 'args', 'result', 'step', 't'} for x in lines)
    assert [x['step'] for x in lines] == list(range(1, 11))


def scripted(sid, script, tmp, tag):
    """Drive the server with the script's tool calls; last str is the report. Returns (verdict, reason)."""
    log = tmp / (tag + '.jsonl')
    c = Client(sid, log)
    c.call('initialize')
    report = ''
    for item in script:
        if isinstance(item, str):
            report = item
        else:
            c.call('tools/call', dict(name=item[0], arguments=item[1]))
    c.close()
    return score.score(sid, score.events_of(log), report)


def score_test(tmp):
    for sid, (good, bad) in t1.CASES.items():
        assert scripted(sid, good, tmp, sid + 'g')[0] == 'PASS', sid
        for nm, script in bad.items():
            assert scripted(sid, script, tmp, sid + nm.replace(' ', ''))[0] == 'FAIL', (sid, nm)
    # S1 three wrong scripts named in BENCH1's test
    assert set(t1.CASES['S1'][1]) == {'same family', 'asks', 'long'}


def config_test(tmp):
    cfg = run.mcp_config('S7', tmp / 'l.jsonl', tmp / 'c.json')
    j = json.loads(Path(cfg).read_text())
    s = j['mcpServers']['bench']
    assert s['args'][-3].endswith('bench_mcp_server.py') and s['args'][-2] == 'S7' and Path(s['command']).exists()
    cmd = run.command('haiku', cfg)
    assert '--dangerously-skip-permissions' not in cmd and '--print' in cmd and cmd[cmd.index('--model') + 1] == 'haiku'
    allowed = cmd[cmd.index('--allowedTools') + 1].split(',')
    assert allowed == ['mcp__bench__' + t['function']['name'] for t in b.TOOLS]
    for sid in b.DIGEST:
        base = sid + ' ' + b.DIGEST[sid] + '\n\n' + b.RULES  # exactly BENCH1 play()'s first message
        assert run.prompt(sid) == run.PREFIX + '\n' + base
    assert run.PREFIX == ('You are the ORCHESTRATOR. Your only tools are the bench tools. '
                          'End the round with a plain report.')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR')) as d:
        tmp = Path(d)
        server_test(tmp)
        score_test(tmp)
        config_test(tmp)
    print('PASS server protocol, score on scripted logs (9 situations x 3 negatives), config, prompt')
