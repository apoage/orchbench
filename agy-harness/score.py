"""usage: score.py MODEL LOGDIR -> BENCH4's table (BENCH3 columns + non-bench tool calls). A non-bench call fails the scenario.
Tool names come from MODEL-Sx.result.json tool_names, else are re-parsed from MODEL-Sx.stream.jsonl (agy stream-json)."""
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH3')
sys.path.insert(0, '/home/lukas/orch-kit-staging/BENCH1')
import orchestrator_bench as b  # noqa: E402
from run_agy_bench import non_bench, parse_events  # noqa: E402


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


s4 = _load('/home/lukas/orch-kit-staging/BENCH4/score.py', 'bench4_score')


def tool_names(d, model, sid):
    res = d / f'{model}-{sid}.result.json'
    r = json.loads(res.read_text(encoding='utf8'))
    names = r.get('tool_names')
    if names is None:
        raw = d / f'{model}-{sid}.stream.jsonl'
        names = parse_events(raw.read_text(encoding='utf8'))['tool_names'] if raw.exists() else []
    return names


def main(model, logdir):
    d = Path(logdir)
    s3 = s4.s3
    extra = {}
    for sid in b.DIGEST:
        if (d / f'{model}-{sid}.result.json').exists():
            extra[sid] = len(non_bench(tool_names(d, model, sid)))
    orig = s3.score

    def score(sid, events, report):
        v, reason = orig(sid, events, report)
        if extra.get(sid):
            return 'FAIL', 'non-bench tool calls: %d; %s' % (extra[sid], reason)
        return v, reason
    s3.score = score
    import contextlib
    import io
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rows = s3.main(model, logdir)
    finally:
        s3.score = orig
    lines = buf.getvalue().splitlines()
    total = sum(extra.values())
    for i, ln in enumerate(lines):
        if i == 0:
            lines[i] = ln + ' non-bench tool calls |'
        elif i == 1:
            lines[i] = ln + '---:|'
        elif i == 2:
            lines[i] = ln + ' %d |' % total
    print('\n'.join(lines))
    return rows


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
