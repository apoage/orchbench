"""Offline test: control server over pipes (fake stdio client), prompt == BENCH3's, command line, setup_profile idempotence."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH3')
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH1')
import orchestrator_bench as b  # noqa: E402
import run_claude_bench as r3  # noqa: E402
import run_hermes_bench as r4  # noqa: E402


class Client:
    def __init__(self, ctl):
        self.p = subprocess.Popen([sys.executable, '-I', '-B', str(HERE / 'control_server.py'), str(ctl)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.n = 0

    def call(self, method, params=None):
        self.n += 1
        self.p.stdin.write(json.dumps(dict(jsonrpc='2.0', id=self.n, method=method, params=params or {})) + '\n')
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)


def server_test(tmp):
    ctl, log1, log2 = tmp / 'ctl.json', tmp / 'l1.jsonl', tmp / 'l2.jsonl'
    r4.write_control('S2', log1, 'a', ctl)
    c = Client(ctl)
    r = c.call('initialize', dict(protocolVersion='2024-11-05'))
    assert r['result']['serverInfo']['name'] == 'bench'
    names = [t['name'] for t in c.call('tools/list')['result']['tools']]
    assert names == [t['function']['name'] for t in b.TOOLS] and len(names) == 10
    r = c.call('tools/call', dict(name='usage', arguments=dict(lane='claude')))
    want = b.simulate('S2', [], 'usage', dict(lane='claude'), 1)
    assert r['result']['content'] == [dict(type='text', text=want)]
    assert 'error' in c.call('tools/call', dict(name='nope', arguments={}))
    # control file changes between sessions on the SAME server process: new scenario, new log, fresh history
    r4.write_control('S7', log2, 'b', ctl)
    r = c.call('tools/call', dict(name='usage', arguments=dict(lane='claude')))
    assert r['result']['content'] == [dict(type='text', text=b.simulate('S7', [], 'usage', dict(lane='claude'), 1))]
    c.close()
    l1 = [json.loads(x) for x in log1.read_text().splitlines()]
    l2 = [json.loads(x) for x in log2.read_text().splitlines()]
    assert [(x['scenario'], x['step']) for x in l1] == [('S2', 1)] and [(x['scenario'], x['step']) for x in l2] == [('S7', 1)]
    # bad control file -> error reply, process survives
    ctl.write_text('not json')
    c = Client(ctl)
    assert 'error' in c.call('tools/list')
    c.close()


def prompt_test(tmp):
    for sid in b.DIGEST:
        assert r4.prompt(sid) == r3.prompt(sid)


def command_test():
    got = r4.command('gpt-6.3-astra', '/p/prompt.txt', 'openai-codex', 'medium')
    want = ['hermes', 'chat', '-Q', '--oneshot', '--query-file', '/p/prompt.txt', '--provider', 'openai-codex',
            '-m', 'gpt-6.3-astra', '--reasoning', 'medium', '--max-turns', '20', '--run-budget', '240', '-t', 'bench']
    assert got == want, got
    assert r4.non_bench(['mcp__bench__usage', 'terminal', 'mcp__bench__nope', 'tool_call']) == ['terminal', 'mcp__bench__nope', 'tool_call']
    assert r4.non_bench(['mcp__bench__' + t['function']['name'] for t in b.TOOLS]) == []


def setup_test(tmp):
    env = dict(os.environ, DRY='1', BENCH4_CONTROL=str(tmp / 'c.json'), PATH='/usr/bin:/bin')
    outs = [subprocess.run(['bash', str(HERE / 'setup_profile.sh')], capture_output=True, text=True, env=env, timeout=60)
            for _ in range(2)]
    assert all(o.returncode == 0 for o in outs), outs[0].stderr
    assert outs[0].stdout == outs[1].stdout and outs[0].stdout.count('+ hermes config set') >= 6
    assert not (tmp / 'c.json').exists()  # dry run writes nothing
    assert 'mcp_servers.bench.command /usr/bin/python3' in outs[0].stdout and 'tools.tool_search.enabled off' in outs[0].stdout


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR')) as d:
        tmp = Path(d)
        server_test(tmp)
        prompt_test(tmp)
        command_test()
        setup_test(tmp)
    print('OK')
