"""Run BENCH1 situations through Hermes one-shot sessions (profile gptworker, MCP server 'bench').
usage: run_hermes_bench.py MODEL [--provider openai-codex] [--reasoning LEVEL] [--scenario S1] [--log-dir DIR]"""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH3')
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH1')
import orchestrator_bench as b  # noqa: E402
import run_claude_bench as r3  # noqa: E402

HOME = '/home/lukas/.hermes/profiles/gptworker'
CONTROL = Path('/home/lukas/.cache/orch-tmp/bench4/control.json')
TOOLSET = 'bench'  # only the MCP server's tools (mcp_bench_*): proven in the hand-back
PREFIX = 'mcp__bench__'
BENCH_TOOLS = {t['function']['name'] for t in b.TOOLS}


def prompt(sid):
    return r3.prompt(sid)


def command(model, pfile, provider='openai-codex', reasoning='medium'):
    return ['hermes', 'chat', '-Q', '--oneshot', '--query-file', str(pfile), '--provider', provider,
            '-m', model, '--reasoning', reasoning, '--max-turns', '20', '--run-budget', '240',
            '-t', TOOLSET]


def write_control(sid, log, run, path=CONTROL):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(scenario=sid, log=str(log), run=run)), encoding='utf8')


def session_record(t0, home=HOME):
    """Newest session in state.db started at/after t0 -> dict(id, tools=[names], usage...). Unknown -> '-'."""
    out = dict(id='-', tools=None, available=None, input='-', output='-', duration='-')
    try:
        db = sqlite3.connect('file:%s/state.db?mode=ro' % home, uri=True, timeout=5)
        cols = [r[1] for r in db.execute('pragma table_info(sessions)')]
        row = db.execute('select * from sessions where started_at >= ? order by started_at desc limit 1',
                         (t0 - 2,)).fetchone()
        if not row:
            return out
        s = dict(zip(cols, row))
        out['id'] = s['id']
        out['input'] = s.get('input_tokens', '-')
        out['output'] = s.get('output_tokens', '-')
        if s.get('ended_at') and s.get('started_at'):
            out['duration'] = round(s['ended_at'] - s['started_at'], 1)
        h = s.get('tool_names')
        if h:  # sessions.tool_names is a hash into system_prompts: JSON {"tools": [function schemas]}
            r = db.execute('select prompt from system_prompts where hash=?', (h,)).fetchone()
            if r:
                out['available'] = sorted(t['function']['name'] for t in json.loads(r[0]).get('tools', []))
        names = []
        mcols = [r[1] for r in db.execute('pragma table_info(messages)')]
        for m in db.execute('select * from messages where session_id=? order by id', (s['id'],)):
            m = dict(zip(mcols, m))
            tc = m.get('tool_calls')
            if tc:
                try:
                    for c in json.loads(tc):
                        names.append((c.get('function') or {}).get('name') or c.get('name') or '?')
                except ValueError:
                    names.append('?unparsed')
        out['tools'] = names
    except (sqlite3.Error, KeyError, ValueError):
        pass
    return out


def non_bench(names):
    return [n for n in (names or []) if not n.startswith(PREFIX) or n[len(PREFIX):] not in BENCH_TOOLS]


def run_one(model, sid, logdir, tmp, provider, reasoning):
    log, res = logdir / f'{model}-{sid}.jsonl', logdir / f'{model}-{sid}.result.json'
    pfile = tmp / f'{model}-{sid}.prompt.txt'
    pfile.write_text(prompt(sid), encoding='utf8')
    cwd = tmp / 'cwd'
    cwd.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, HERMES_HOME=HOME)
    start = time.monotonic()
    for attempt in range(2):
        log.write_text('', encoding='utf8')
        write_control(sid, log, '%s-%s-%s-%d' % (model, sid, int(time.time()), attempt))
        t0 = time.time()
        try:
            p = subprocess.run(command(model, pfile, provider, reasoning), capture_output=True, text=True,
                               timeout=300, cwd=cwd, env=env)
            rc, out, err = p.returncode, p.stdout, p.stderr[-500:]
        except subprocess.TimeoutExpired:
            rc, out, err = 124, '', 'timeout 300s'
        if rc == 0:
            break
    rec = session_record(t0)
    names = rec['tools']
    bad = non_bench(names)
    avail = rec['available']
    extra = [n for n in (avail or []) if not n.startswith(PREFIX)]
    report = out.strip()
    row = dict(model=model, scenario=sid, rc=rc, stderr=err, report=report,
               is_error=rc != 0 or not report or bool(bad),
               input_tokens=rec['input'], output_tokens=rec['output'],
               turns=len(names) if names is not None else '-', duration_s=rec['duration'],
               wall_s=time.monotonic() - start, session=rec['id'], tool_names=names,
               non_bench_calls=len(bad), non_bench_names=bad, available_tools=avail, available_non_bench=extra)
    res.write_text(json.dumps(row, indent=1), encoding='utf8')
    return row


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('model')
    ap.add_argument('--provider', default='openai-codex')
    ap.add_argument('--reasoning', default='medium')
    ap.add_argument('--scenario', choices=list(b.DIGEST))
    ap.add_argument('--log-dir', type=Path)
    o = ap.parse_args(argv)
    tmp = Path(os.environ.get('TMPDIR', '/var/tmp')) / 'bench4-run'
    tmp.mkdir(parents=True, exist_ok=True)
    logdir = o.log_dir or tmp / 'logs'
    logdir.mkdir(parents=True, exist_ok=True)
    for sid in ([o.scenario] if o.scenario else list(b.DIGEST)):
        r = run_one(o.model, sid, logdir, tmp, o.provider, o.reasoning)
        print(sid, 'rc=%s calls=%s non_bench=%d dur=%ss session=%s' % (
            r['rc'], r['turns'], r['non_bench_calls'], r['duration_s'], r['session']), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
