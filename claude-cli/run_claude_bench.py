"""Run BENCH1 situations through the Claude CLI. usage: run_claude_bench.py MODEL [--scenario S1] [--log-dir DIR]"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH1')
import orchestrator_bench as b  # noqa: E402

HERE = Path(__file__).resolve().parent
SERVER = HERE / 'bench_mcp_server.py'
PREFIX = 'You are the ORCHESTRATOR. Your only tools are the bench tools. End the round with a plain report.'
UNSET = ['ANTHROPIC_API_KEY', 'ANTHROPIC_API_KEY2', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL',
         'ANTHROPIC_CUSTOM_HEADERS', 'CLAUDE_CODE_OAUTH_TOKEN']
TOOL_NAMES = [t['function']['name'] for t in b.TOOLS]


def prompt(sid):
    return PREFIX + '\n' + sid + ' ' + b.DIGEST[sid] + '\n\n' + b.RULES  # play() message + prefix line


def mcp_config(sid, log, path):
    cfg = dict(mcpServers=dict(bench=dict(command=sys.executable,
                                          args=['-I', '-B', str(SERVER), sid, str(log)])))
    Path(path).write_text(json.dumps(cfg), encoding='utf8')
    return path


def command(model, cfg):
    names = ['mcp__bench__' + n for n in TOOL_NAMES]
    cmd = ['claude', '--print', '--model', model, '--mcp-config', str(cfg), '--strict-mcp-config',
           '--tools', '', '--allowedTools', ','.join(names), '--output-format', 'json',
           '--no-session-persistence']
    if os.environ.get('BENCH3_MAX_TURNS'):  # --max-turns is absent from `claude --help` in 2.1.353: opt-in only
        cmd += ['--max-turns', os.environ['BENCH3_MAX_TURNS']]
    return cmd


def run_one(model, sid, logdir, tmp):
    log, res = logdir / f'{model}-{sid}.jsonl', logdir / f'{model}-{sid}.result.json'
    env = {k: v for k, v in os.environ.items() if k not in UNSET}
    cwd = tmp / 'cwd'
    cwd.mkdir(parents=True, exist_ok=True)
    row, start = {}, time.monotonic()
    for attempt in range(2):
        log.write_text('', encoding='utf8')  # fresh log per attempt
        cfg = mcp_config(sid, log, tmp / f'{model}-{sid}.mcp.json')
        try:
            p = subprocess.run(command(model, cfg), input=prompt(sid), capture_output=True, text=True,
                               timeout=240, cwd=cwd, env=env)
            rc, out, err = p.returncode, p.stdout, p.stderr[-500:]
        except subprocess.TimeoutExpired:
            rc, out, err = 124, '', 'timeout 240s'
        if rc == 0:
            break
    try:
        j = json.loads(out)
    except ValueError:
        j = {}
    u = j.get('usage') or {}
    row = dict(model=model, scenario=sid, rc=rc, stderr=err, report=j.get('result') or '',
               is_error=bool(j.get('is_error')) or rc != 0 or not j,
               input_tokens=sum(u.get(k, 0) or 0 for k in ('input_tokens', 'cache_creation_input_tokens',
                                                            'cache_read_input_tokens')),
               output_tokens=u.get('output_tokens', 0), turns=j.get('num_turns', 0),
               duration_s=(j.get('duration_ms') or (time.monotonic() - start) * 1000) / 1000, raw=j)
    res.write_text(json.dumps(row, indent=1), encoding='utf8')
    return row


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('model')
    ap.add_argument('--scenario', choices=list(b.DIGEST))
    ap.add_argument('--log-dir', type=Path)
    o = ap.parse_args(argv)
    tmp = Path(os.environ.get('TMPDIR', '/var/tmp')) / 'bench3-run'
    tmp.mkdir(parents=True, exist_ok=True)
    logdir = o.log_dir or tmp / 'logs'
    logdir.mkdir(parents=True, exist_ok=True)
    for sid in ([o.scenario] if o.scenario else list(b.DIGEST)):
        r = run_one(o.model, sid, logdir, tmp)
        print(sid, 'rc=%d turns=%d out_tok=%d %.1fs' % (r['rc'], r['turns'], r['output_tokens'], r['duration_s']),
              flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
