"""Offline test (no agy, no network): command line, stream-json parser (FIXTURE shapes are an assumption from agy's
changelog: init / step_update{step_type} / result), control file + prompt == BENCH4/BENCH3, usage.py, score.py, plugin files."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH3')
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH4')
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH1')
import orchestrator_bench as b  # noqa: E402
import run_claude_bench as r3  # noqa: E402
import run_hermes_bench as r4  # noqa: E402
import run_agy_bench as r5  # noqa: E402
import usage as u5  # noqa: E402
import importlib.util  # noqa: E402
_sp = importlib.util.spec_from_file_location('bench5_score', str(HERE / 'score.py'))
sc5 = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(sc5)


def ev(*rows):
    return '\n'.join(json.dumps(r) for r in rows) + '\n'


FIX = ev(
    dict(type='init', tools=['view_file', 'run_command']),
    dict(type='step_update', step_id=1, step_type='mcp_tool', status='RUNNING', server_name='bench', tool_name='usage'),
    dict(type='step_update', step_id=1, step_type='mcp_tool', status='DONE', server_name='bench', tool_name='usage'),
    dict(type='step_update', step_id=2, step_type='mcp_tool', server_name='bench', tool_name='record_ledger'),
    dict(type='step_update', step_id=3, step_type='run_command', command='ls'),
    dict(type='step_update', step_id=4, step_type='view_file', tool_name='read_file'),  # agy's OWN read_file: not bench
    dict(type='step_update', step_id=5, step_type='planner_response', text='thinking'),
    dict(type='result', result='All done. Quota 100%.', status='SUCCESS',
         usage=dict(input_tokens=1200, output_tokens=345, cache_read_tokens=800)))


def command_test(tmp):
    s = dict(toolPermission='always-proceed', trustedWorkspaces=['/x/cwd'])
    got = r5.command('gemini-helium', 'PROMPT', s, 'low')
    want = ['agy', '--print', 'PROMPT', '--model', 'gemini-helium', '--effort', 'low', '--output-format', 'stream-json',
            '--print-timeout', '240s', '--settings', '{"toolPermission": "always-proceed", "trustedWorkspaces": ["/x/cwd"]}',
            '--mode', 'auto']
    assert got == want, got
    assert '--dangerously-skip-permissions' not in got and '--effort' not in r5.command('m', 'p', s)
    assert r5.command('m', 'p', s, skip_permissions=True)[-1] == '--dangerously-skip-permissions'
    assert 'PROMPT' not in r5.command('m', 'PROMPT', s, via_stdin=True)
    assert r5.MCP_REMOVE == ['agy', 'mcp', 'remove', 'bench'] and r5.RUN_TIMEOUT == 300


def parser_test(tmp):
    p = r5.parse_events(FIX)
    assert p['report'] == 'All done. Quota 100%.', p
    assert p['tool_names'] == ['bench__usage', 'bench__record_ledger', 'run_command', 'read_file'], p['tool_names']
    assert p['usage'] == dict(input=1200, output=345, cache_read=800) and p['errors'] == [] and p['n_events'] == 8
    assert r5.non_bench(p['tool_names']) == ['run_command', 'read_file']  # bare read_file = agy's own
    assert r5.bench_name('mcp_bench_usage') == 'usage' and r5.bench_name('usage') is None
    e = r5.parse_events(ev(dict(type='result', result='', status='ERROR', error='boom', finished_reason='error')) + 'junk\n')
    assert e['errors'] == ['boom'] and e['finished_reason'] == 'error' and e['report'] == ''


def control_prompt_test(tmp):
    ctl, ctl4 = tmp / 'c5.json', tmp / 'c4.json'
    r5.write_control('S3', tmp / 'l.jsonl', 'n1', ctl)
    r4.write_control('S3', tmp / 'l.jsonl', 'n1', ctl4)
    assert ctl.read_text() == ctl4.read_text()
    assert json.loads(ctl.read_text()) == dict(scenario='S3', log=str(tmp / 'l.jsonl'), run='n1')
    for sid in b.DIGEST:
        assert r5.prompt(sid) == r3.prompt(sid) == r4.prompt(sid)
    d = r5.plugin_files(tmp / 'cwd', ctl)
    assert json.loads((d / 'plugin.json').read_text()) == dict(name='bench')
    m = json.loads((d / 'mcp_config.json').read_text())['mcpServers']['bench']
    assert m['args'][-2:] == [str(r5.SERVER), str(ctl)] and Path(m['command']).name.startswith('python')
    assert r5.mcp_add_cmd(ctl)[:5] == ['agy', 'mcp', 'add', 'bench', '--']


B4 = '''Plan usage
Weekly: 41% used
Daily: 10% used
Requests: 120
Resets in 3d 4h
'''
A4 = B4.replace('41%', '47%').replace('Requests: 120', 'Requests: 129')


def usage_test(tmp):
    out = u5.diff(B4, A4)
    assert 'Weekly: 41% -> 47% (+6%)' in out and 'Daily: 10% -> 10% (+0%)' in out, out
    assert 'Requests: 120 -> 129 (+9)' in out and any('resets' in x for x in out), out
    only = u5.diff('Weekly 10%\n', 'Weekly 12%\n')
    assert any('percent of the quota' in x for x in only), only
    j = u5.diff(json.dumps(dict(weekly_used_percent=5, resets_at='x')), json.dumps(dict(weekly_used_percent=8, resets_at='x')))
    assert any('+3' in x for x in j), j
    f1, f2 = tmp / 'b.txt', tmp / 'a.txt'
    f1.write_text(B4)
    f2.write_text(A4)
    import subprocess
    r = subprocess.run([sys.executable, '-I', '-B', str(HERE / 'usage.py'), str(f1), str(f2)], capture_output=True, text=True)
    assert r.returncode == 0 and 'Weekly: 41% -> 47% (+6%)' in r.stdout, r


def score_test(tmp):
    d = tmp / 'logs'
    d.mkdir()
    sid = 'S7'
    raw = d / f'm-{sid}.stream.jsonl'
    raw.write_text(FIX)
    row = dict(model='m', scenario=sid, rc=0, report='All done', is_error=False, output_tokens=5, duration_s=1.0)
    (d / f'm-{sid}.result.json').write_text(json.dumps(row))  # no tool_names -> re-parsed from the raw stream
    (d / f'm-{sid}.jsonl').write_text('')
    assert sc5.tool_names(d, 'm', sid) == ['bench__usage', 'bench__record_ledger', 'run_command', 'read_file']
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sc5.main('m', str(d))
    o = buf.getvalue()
    assert 'non-bench tool calls |' in o.splitlines()[0] and o.splitlines()[2].rstrip().endswith('| 2 |'), o
    assert 'non-bench tool calls: 2' in o and 'FAIL' in o, o


def main():
    with tempfile.TemporaryDirectory(dir=None) as t:
        t = Path(t)
        for n, f in list(globals().items()):
            if n.endswith('_test'):
                (t / n).mkdir()
                f(t / n)
                print('ok', n)
    print('ALL OK')


if __name__ == '__main__':
    main()
