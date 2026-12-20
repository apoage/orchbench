"""Run BENCH1 situations through the agy CLI in print mode (stream-json). Third harness after BENCH3 (claude) / BENCH4 (hermes).
usage: run_agy_bench.py MODEL [--effort LEVEL] [--scenario S1] [--log-dir DIR] [--mcp-mode plugin|global] [--skip-permissions]

Bench tools reach agy as an MCP server (BENCH4's control_server.py, re-reads the control file per message):
  plugin (default, session-local): <neutral cwd>/.agents/plugins/bench/{plugin.json,mcp_config.json} -- agy docs: a plugin
         under a customization root's plugins/ dir ships mcp_config.json; the project root's .agents/ is a root. No file
         outside $TMPDIR is written. cwd is listed in --settings trustedWorkspaces (session only).
  global (fallback): `agy mcp add bench ...` before, `agy mcp remove bench` in a finally block (touches ~/.gemini/config).
agy 1.6.1 has NO settings key for MCP servers (settings.json keys seen: agentMode, toolPermission, permissions, model,
trustedWorkspaces, ...)."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH3')
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH4')
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH1')
import orchestrator_bench as b  # noqa: E402
import run_claude_bench as r3  # noqa: E402
import run_hermes_bench as r4  # noqa: E402

SERVER = Path('/home/lukas/orch-kit-staging/BENCH4/control_server.py')
BENCH_TOOLS = {t['function']['name'] for t in b.TOOLS}
# toolPermission always-proceed: agy changelog "auto-approve MCP tool calls and page reads as well" -> bench tools run
# without --dangerously-skip-permissions. --mode auto = no file-edit prompts. (Smoke must confirm; fallback flag below.)
MODE = 'auto'
PRINT_TIMEOUT = '240s'
RUN_TIMEOUT = 300
TOOL_STEP_WORDS = ('tool', 'mcp', 'command', 'file', 'search', 'browser', 'web', 'read', 'write', 'edit', 'list',
                   'grep', 'plan', 'task', 'agent', 'url', 'fetch', 'shell', 'terminal', 'view', 'find')


def prompt(sid):
    return r3.prompt(sid)


def write_control(sid, log, run, path):
    r4.write_control(sid, log, run, path)


def settings_for(cwd):
    return dict(toolPermission='always-proceed', trustedWorkspaces=[str(cwd)])


def command(model, prompt_text, settings, effort=None, mode=MODE, skip_permissions=False, via_stdin=False):
    cmd = ['agy', '--print'] + ([] if via_stdin else [prompt_text]) + ['--model', model]
    if effort:
        cmd += ['--effort', effort]
    cmd += ['--output-format', 'stream-json', '--print-timeout', PRINT_TIMEOUT,
            '--settings', json.dumps(settings, sort_keys=True), '--mode', mode]
    if skip_permissions:
        cmd.append('--dangerously-skip-permissions')
    return cmd


def plugin_files(cwd, control, server=SERVER):
    """Session-local MCP: project .agents/plugins/bench plugin. Returns the two files written."""
    d = Path(cwd) / '.agents' / 'plugins' / 'bench'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'plugin.json').write_text(json.dumps(dict(name='bench')), encoding='utf8')
    (d / 'mcp_config.json').write_text(json.dumps(dict(mcpServers=dict(bench=dict(
        command=sys.executable, args=['-I', '-B', str(server), str(control)])))), encoding='utf8')
    return d


def mcp_add_cmd(control, server=SERVER):
    return ['agy', 'mcp', 'add', 'bench', '--', sys.executable, '-I', '-B', str(server), str(control)]


MCP_REMOVE = ['agy', 'mcp', 'remove', 'bench']


def bench_name(name):
    """Plain bench tool name if `name` is the bench MCP server's tool (bench-qualified), else None.
    A bare 'read_file' is agy's own tool, not the bench's."""
    n = name or ''
    low = n.lower()
    for t in BENCH_TOOLS:
        if low.endswith(t) and len(n) > len(t) and 'bench' in low[:-len(t)]:
            return t
    return None


def non_bench(names):
    return [n for n in (names or []) if bench_name(n) is None]


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _find(d, keys):
    """first str value under any of `keys`, searching nested dicts breadth-first."""
    q = [d]
    while q:
        x = q.pop(0)
        if isinstance(x, dict):
            for k in keys:
                if isinstance(x.get(k), str) and x[k]:
                    return x[k]
            q += [v for v in x.values() if isinstance(v, (dict, list))]
        elif isinstance(x, list):
            q += [v for v in x if isinstance(v, (dict, list))]
    return None


def _sid(e):
    for k in ('step_id', 'stepId', 'step_index', 'stepIndex', 'index', 'id'):
        v = e.get(k)
        if v is None and isinstance(e.get('step'), dict):
            v = e['step'].get(k)
        if v is not None:
            return str(v)
    return None


def parse_events(text):
    """stream-json stdout -> dict(report, tool_names, usage{input,output,cache_read}, errors, n_events, finished_reason).
    Event shapes of agy 1.6.1 are only known from its changelog (init / step_update with step_type / result); the
    parser is tolerant and the lead should read the raw stream (kept as MODEL-Sx.stream.jsonl) on the first smoke."""
    ev = []
    for ln in text.splitlines():
        ln = ln.strip()
        if ln.startswith('{'):
            try:
                ev.append(json.loads(ln))
            except ValueError:
                pass
    out = dict(report='', tool_names=[], usage={}, errors=[], n_events=len(ev), finished_reason=None)
    seen, order = {}, []
    for e in ev:
        t = str(e.get('type', e.get('event', '')))
        if t == 'result':
            r = e.get('result') if 'result' in e else e.get('response', e.get('text'))
            if isinstance(r, dict):
                r = r.get('text') or r.get('response') or ''
            if isinstance(r, str):
                out['report'] = r.strip()
            if e.get('finished_reason'):
                out['finished_reason'] = e['finished_reason']
            if str(e.get('status', '')).upper() == 'ERROR' or e.get('is_error'):
                out['errors'].append(str(e.get('error') or e.get('status'))[:300])
            elif e.get('error'):
                out['errors'].append(str(e['error'])[:300])
        elif t == 'error':
            out['errors'].append(str(e.get('error') or e.get('message') or e)[:300])
        elif t == 'step_update' or 'step_type' in e or 'step_type' in (e.get('step') or {}):
            st = str(e.get('step_type') or (e.get('step') or {}).get('step_type') or '')
            low = st.lower()
            if low and any(w in low for w in TOOL_STEP_WORDS) and 'planner' not in low and 'response' not in low:
                name = _find(e, ('tool_name', 'toolName', 'tool', 'name'))
                server = _find(e, ('server_name', 'serverName', 'server', 'mcp_server'))
                nm = name or st
                if server and name and 'mcp' in low:
                    nm = '%s__%s' % (server, name)
                key = _sid(e) or 'anon%d' % len(order)
                if key not in seen:
                    order.append(key)
                if key not in seen or (name and seen[key] == st):
                    seen[key] = nm
            elif low in ('response', 'text', 'planner_response', 'model_response') and not out['report']:
                tx = _find(e, ('text', 'response', 'content'))
                if tx:
                    out.setdefault('_chunks', []).append(tx)
        u = e.get('usage') or e.get('usageMetadata') or e.get('token_usage')
        if not isinstance(u, dict) and isinstance(e.get('result'), dict):
            u = e['result'].get('usage')
        if isinstance(u, dict):
            i = _num(u.get('input_tokens', u.get('inputTokens', u.get('prompt_tokens', u.get('promptTokenCount')))))
            o = _num(u.get('output_tokens', u.get('outputTokens', u.get('completion_tokens', u.get('candidatesTokenCount')))))
            c = _num(u.get('cache_read_tokens', u.get('cacheReadTokens')))
            if i is not None:
                out['usage']['input'] = i
            if o is not None:
                out['usage']['output'] = o
            if c is not None:
                out['usage']['cache_read'] = c
    out['tool_names'] = [seen[k] for k in order]
    chunks = out.pop('_chunks', [])
    if not out['report'] and chunks:
        out['report'] = chunks[-1].strip()
    return out


def run_agy(cmd, cwd, env, stdin_text=None, timeout=RUN_TIMEOUT):
    try:
        p = subprocess.run(cmd, input=stdin_text, stdin=None if stdin_text is not None else subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env)
        return p.returncode, p.stdout, p.stderr[-500:]
    except subprocess.TimeoutExpired:
        return 124, '', 'timeout %ss' % timeout


def run_one(model, effort, sid, logdir, tmp, control, skip_permissions=False, via_stdin=False):
    log, res = logdir / f'{model}-{sid}.jsonl', logdir / f'{model}-{sid}.result.json'
    raw = logdir / f'{model}-{sid}.stream.jsonl'
    pfile = tmp / f'{model}-{sid}.prompt.txt'
    cwd = tmp / 'cwd'
    cwd.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    for attempt in range(2):  # one retry on a non-zero exit, fresh log + nonce each attempt
        log.write_text('', encoding='utf8')
        write_control(sid, log, '%s-%s-%s-%d' % (model, sid, int(time.time()), attempt), control)
        pfile.write_text(prompt(sid), encoding='utf8')
        text = pfile.read_text(encoding='utf8')
        cmd = command(model, text, settings_for(cwd), effort, MODE, skip_permissions, via_stdin)
        rc, out, err = run_agy(cmd, cwd, dict(os.environ), text if via_stdin else None)
        if rc == 0:
            break
    raw.write_text(out, encoding='utf8')
    pe = parse_events(out)
    logged = []
    if log.exists():  # the bench server's own log is the authority for bench calls
        logged = [json.loads(x)['name'] for x in log.read_text(encoding='utf8').splitlines() if x.strip()]
    bad = non_bench(pe['tool_names'])
    u = pe['usage']
    row = dict(model=model, scenario=sid, effort=effort, rc=rc, stderr=err, report=pe['report'],
               is_error=rc != 0 or not pe['report'] or bool(bad) or bool(pe['errors']),
               errors=pe['errors'], finished_reason=pe['finished_reason'],
               input_tokens=u.get('input', '-'), output_tokens=u.get('output', 0), cache_read_tokens=u.get('cache_read', '-'),
               turns=len(pe['tool_names']), duration_s=time.monotonic() - start, tool_names=pe['tool_names'],
               bench_logged_calls=len(logged), non_bench_calls=len(bad), non_bench_names=bad, n_events=pe['n_events'])
    res.write_text(json.dumps(row, indent=1), encoding='utf8')
    return row


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('model')
    ap.add_argument('--effort', choices=['none', 'low', 'medium', 'high', 'xhigh', 'max'])
    ap.add_argument('--scenario', choices=list(b.DIGEST))
    ap.add_argument('--log-dir', type=Path)
    ap.add_argument('--mcp-mode', choices=['plugin', 'global'], default='plugin')
    ap.add_argument('--skip-permissions', action='store_true', help='add --dangerously-skip-permissions (only if the settings route fails)')
    ap.add_argument('--stdin', action='store_true', help='prompt on stdin instead of as the --print value (untested in agy 1.6.1)')
    o = ap.parse_args(argv)
    tmp = Path(os.environ.get('TMPDIR', '/var/tmp')) / 'bench5-run'
    tmp.mkdir(parents=True, exist_ok=True)
    logdir = o.log_dir or tmp / 'logs'
    logdir.mkdir(parents=True, exist_ok=True)
    control = tmp / 'control.json'
    write_control('S1', logdir / 'unused.jsonl', 'init', control)
    (tmp / 'cwd').mkdir(parents=True, exist_ok=True)
    added = False
    if o.mcp_mode == 'plugin':
        plugin_files(tmp / 'cwd', control)
    else:
        print('NOTE: agy mcp add bench (temporary, ~/.gemini/config/mcp_config.json); removed at exit', flush=True)
        add = subprocess.run(mcp_add_cmd(control), capture_output=True, text=True, timeout=60, cwd=tmp)
        if add.returncode != 0:
            print('mcp add failed', add.stderr[-300:], file=sys.stderr)
            return 2
        added = True
    try:
        for sid in ([o.scenario] if o.scenario else list(b.DIGEST)):
            r = run_one(o.model, o.effort, sid, logdir, tmp, control, o.skip_permissions, o.stdin)
            print(sid, 'rc=%s calls=%s logged=%s non_bench=%d out_tok=%s %.1fs' % (
                r['rc'], r['turns'], r['bench_logged_calls'], r['non_bench_calls'], r['output_tokens'],
                r['duration_s']), flush=True)
    finally:
        if added:
            rm = subprocess.run(MCP_REMOVE, capture_output=True, text=True, timeout=60, cwd=tmp)
            print('agy mcp remove bench rc=%d' % rm.returncode, flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
