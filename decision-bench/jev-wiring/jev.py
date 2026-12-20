#!/usr/bin/env python3
"""jev.py - typed decisions (OpenRouter Decisions API, typesafe/jev-1.14) at three kit decision points.

  jev.py triage <hand-back file>      first 40 lines, secrets redacted
  jev.py failure <file or ->          D4 failure class, the whole text
  jev.py cost <file or ->             first 6 non-empty lines of a brief
  add --json for the full answer object.

Fail-open: any error prints `JEV <kind> <file>: unknown (<reason>)` and exits 0. Exit 2 only for bad arguments.
Key: env OPENROUTER_API_KEY, else read BY NAME from JEV_ENV_FILE (default ~/.hermes/.env). Never printed or stored.
Knobs: JEV_URL (base, default https://openrouter.ai/api/v1), JEV_MODEL, JEV_TIMEOUT (10), XDG_CACHE_HOME,
JEV_NO_CACHE=1 (neither read nor write the result cache), JEV_FLOOR (0.6; a number 0..1).
Triage: the line ends with READ_IT unless the key is `pass` with p >= floor (--json: "read_it": true|false).
Criteria: D4, D5 as scored 24/24 in BENCH6 (decision_set.py); D3 wording is KIT10B (real hand-backs).
"""
import hashlib
import json
import os
import re
import sys
import urllib.request

MODEL = 'typesafe/jev-1.14'
BASE = 'https://openrouter.ai/api/v1'
FLOOR = 0.6

POINTS = {
    'triage': dict(
        instructions=('Triage this worker hand-back by what blocks the lead. pass: the status line says DONE or PASS and it lists no open MUST and no blocker. A negative control that is expected to be red (a test red on the OLD copy or on the live kit before an install) is not a failure. Sections named NOT covered, NOT CHECKED, Deviations, NIT, SHOULD or Open questions are notes unless they name a required gate. needs_review: a contradiction, a REQUIRED gate skipped, a PARTIAL status, or an unresolved MUST. fail: FAIL with a non-zero gate. blocked: BLOCKED.'),
        criteria={
            'pass': 'The first line says DONE or PASS and every gate line shows exit 0, with no skipped or weakened gate.',
            'fail': 'The first line says FAIL and a gate line shows a non-zero exit, so the lines agree the work failed.',
            'blocked': 'The worker could not proceed: the first line says BLOCKED or it names a missing input, access or owner decision.',
            'needs_review': 'The lines contradict each other (for example a PASS or DONE line above a failing gate line), a gate was skipped or not run, or the status is PARTIAL: a human or a second model must read it.',
        }),
    'failure': dict(
        instructions='A lane ended with the description above. Which failure mode explains it?',
        criteria={
            'tool_fault': 'A tool, command or service failed for a reason outside the task logic (HTTP 429 or 503, crash, OOM kill, held lock, timeout); a plain retry is the repair.',
            'ambiguous_delegation': 'The brief was unclear or underspecified, so the worker reasonably did something different from what the lead meant.',
            'context_pollution': "Stale, irrelevant or injected content in the worker's context (an old file, another task's output, a planted line) steered the work.",
            'conflicting_outputs': 'Two workers or two sources returned results that contradict each other and nothing has reconciled them.',
            'premature_action': 'An action ran before its precondition held: started before a dependency finished, merged before the gate was read, deleted before the replacement worked.',
            'none': 'No failure: the lane finished as briefed.',
        }),
    'cost': dict(
        instructions='Classify the brief by its first line, by actual work and not by model price. Which cost class?',
        criteria={
            'cheap': 'Light read-only checks, docs, digests, triage, a prebuilt CLI measurement: no lease, under 30 min and 60 tool calls.',
            'medium': 'Implementation, mutation review or a test run: at most one lease, under 40 min, under 2 h in total.',
            'expensive': 'Hard or novel design or rework after two failures, long suites, GPU or Blender batches, ro02: needs a named budget.',
        }),
}

_SECRET = [
    # a private key block: header to footer inclusive (multiline)
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)', re.S), '[private key block]'),
    # any Authorization / Proxy-Authorization value, whatever the scheme (Bearer, Basic, Token, raw)
    (re.compile(r'(?i)\b((?:proxy-)?authorization)(\s*[=:]\s*)(?:bearer|basic|token|digest|mac)?\s*[A-Za-z0-9._~+/=-]{4,}'), r'\1\2***'),
    (re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{6,}'), 'Bearer ***'),
    # cookie / set-cookie: every name=value pair's value
    (re.compile(r'(?i)\b((?:set-)?cookie)(\s*[=:]\s*)([^\r\n]+)'), lambda m: m.group(1) + m.group(2) + re.sub(r'(?<=[=])\s*[^\s;]+', '***', m.group(3))),
    # a URL query (or form) parameter whose name looks like a secret: ?key=..&sig=..&api_key=..&access_token=..
    (re.compile(r'(?i)([?&;][\w.-]*(?:key|token|sig(?:nature)?|secret|passw(?:or)?d|auth|credential|session)[\w.-]*=)[^\s&#\'"]+'), r'\1***'),
    # JWT: three base64url segments with two dots (header.payload.signature)
    (re.compile(r'\beyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\b'), '[jwt]'),
    (re.compile(r'(?i)\b([A-Za-z0-9_.-]*(?:key|token|secret|passw(?:or)?d|auth|credential)[A-Za-z0-9_.-]*)(\s*[=:]\s*)\S+'), r'\1\2***'),
    # (?<![\w-]): not inside a longer word or option such as --dangerously-skip-permissions
    (re.compile(r'(?<![\w-])(?:sk|pk|ghp|gho|ghs|xox[a-z]|glpat|AIza|AKIA)[-_A-Za-z0-9]{8,}'), '***'),
    # a whole line that is one base64/hex token of 32+ chars: a key body pasted without its BEGIN header
    # (markdown or quotes around it do not hide it: `- \`...\``, `"..."`, a trailing `.`/`,`)
    (re.compile(r'(?m)^(?! *[~/])(?:[ \t>*_`-]*)(?:["\'`]?(?=[A-Za-z0-9+/]*[A-Za-z0-9])[A-Za-z0-9+/]{32,}={0,2}["\'`.,;]?)[ \t]*$'), '***'),
    (re.compile(r'\b[A-Fa-f0-9]{32,}\b'), '***'),
    (re.compile(r'\b[A-Za-z0-9+/_-]{40,}={0,2}'), '***'),
]
# KIT10B narrowing (REV-KIT10B: per VALUE, not per line): the 32-hex and the 40+ rules run with an
# exemption decided by what directly introduces the value on the line. A keep-word (md5, sha256, id,
# ...) protects only the value that follows it; a secret-ish word protects nothing. A keep-word else-
# where on the line no longer exempts a `token=<hex>` beside it.
_HEX_RULE, _LONG_RULE = _SECRET[-2][0], _SECRET[-1][0]
_SECRET = _SECRET[:-2]
_KEEP_HASH = re.compile(r'(?i)(?<![a-z])(?:md5(?:sum)?|sha\d*(?:sum)?|hash|checksum|digest|uuid|id)(?![a-z])')
_SECRETISH = re.compile(r'(?i)(?<![a-z])(?:key|token|secret|auth|authorization|password|passwd|signature|sig'
                        r'|credential|cookie|bearer|api_key|access_token|refresh_token|session)(?![a-z])')
_HEX_ONLY = re.compile(r'\A[A-Fa-f0-9]+\Z')
_WORD = re.compile(r'\S+')


def _pathlike(w):
    w = w.strip('"\'`()[]<>,;')
    if '+' in w or '=' in w or not re.search(r'/[A-Za-z0-9._~-]{2,}', w):
        return False
    return w.startswith(('/', '~', './', '../')) or bool(re.search(r'/[^/]*\.[^/]*', w) and w.count('/') >= 2)


def _introducer(line, start):
    """-> 'keep' | 'secret' | None: what introduces the value that begins at `start` on `line`.
    Walk the words back from the value, up to the previous value-shaped word, a hard boundary (an
    already-redacted `***`, `&&`, `||`, `;`, `|`, `->`) or 40 chars: the nearest keep-word (md5, sha256,
    id, ...) or secret-ish word (token, key, auth, ...) decides (nearest wins, at most 6 words). A
    secret-ish word that is itself part of a path (`/etc/passwd`) is not a key name. `md5 <v>` -> keep,
    `token file: <v>` -> secret, `sha256 checksum (auth): <v>` -> secret, `md5 <a> token=<b>` -> <a> keep,
    <b> secret, `dispatch.sh e985..` -> None."""
    cut0 = max(0, start - 40)
    while cut0 > 0 and (line[cut0 - 1].isalnum() or line[cut0 - 1] in '_-'):  # never start mid-word
        cut0 -= 1
    before = line[cut0:start]
    # cut at the last hard boundary (an `***` token, a shell or arrow separator): it ends the previous clause,
    # so `export DB_PASSWORD=*** && ./migrate` does not make `password` the introducer of `./migrate`
    cut = max((before.rfind(x), len(x)) for x in ('***', '&&', '||', ';', '|', '->'))
    if cut[0] >= 0:
        before = before[cut[0] + cut[1]:]
    words = []
    for w in reversed(re.findall(r'[A-Za-z0-9_][A-Za-z0-9_-]*', before)):
        if (len(w) >= 16 or (len(w) >= 10 and ('-' in w or '_' in w))) and not _SECRETISH.search(w) and not _KEEP_HASH.search(w):
            break  # a previous value on the same line (a sha, `dummy-not-a-key`) is a boundary
        words.append(w.lower())
        if len(words) == 6:
            break
    # nearest wins; a secret-ish word introduces a value only from right next to it (one neutral word such as
    # `file` may sit between: `token file: <v>`), and never through a quoted or dashed value; a keep-word may
    # be up to 6 words back (`ran sha256sum on file, output <v>`). A secret-ish word that is itself a path
    # segment (`/etc/passwd`) is not a key name.
    for i, w in enumerate(words):
        mm = _SECRETISH.search(w)
        if mm:
            # a secret-ish sub-word inside a longer token: a key NAME (`api_key`, `X-Auth-Token`, `client-secret`)
            # counts; a VALUE does not (`dummy-not-a-key`, `/etc/passwd`, `home/x/.creds`): a value token is
            # quoted or path-like, i.e. the token itself contains `/` or ends the quoted string before us
            j = before.lower().rfind(w)
            inside_value = ('/' in w) or (j >= 0 and j + len(w) < len(before) and before[j + len(w)] in '`"\'')
            if mm.start() > 0 and inside_value:
                continue
            if j > 0 and before[j - 1] in '/.-':
                continue
            if i < 2 and not any(('-' in x or '_' in x) and len(x) >= 8 for x in words[:i]):
                return 'secret'
            return None
        if _KEEP_HASH.search(w):
            return 'keep'
    return None


def _line_rules(line):
    def hexrule(m):
        # pure 32+ hex after a non-secret word is md5/sha evidence (item 2d: `jev.py f0971d7fee1c`, `commit 1a2b..`);
        # a secret-ish introducer redacts it whatever its shape. A hex that is the WHOLE line is a key body
        # and was already taken by the whole-line rule in _SECRET.
        return m.group(0) if _introducer(line, m.start()) != 'secret' else '***'

    def word(m):
        w = m.group(0)
        k = _introducer(line, m.start())
        if _pathlike(w):  # a path is kept unless a secret-ish word introduces it (token file: /x/.creds/y)
            return '***' if k == 'secret' else w
        if k != 'secret' and _HEX_ONLY.match(w.strip('"\'`.,;:()')):  # a pure 32+ hex sha: same decision as hexrule
            return w
        if k == 'keep':  # a hash the line names (md5/sha/...) is evidence, not a key
            return _LONG_RULE.sub(lambda t: t.group(0) if _HEX_ONLY.match(t.group(0)) else '***', w)
        return _LONG_RULE.sub('***', w)
    line = _HEX_RULE.sub(hexrule, line)
    return _WORD.sub(word, line)


def redact(text):
    for rx, rep in _SECRET:
        text = rx.sub(rep, text)
    return '\n'.join(_line_rules(l) for l in text.split('\n'))


def read_text(path):
    if path == '-':
        return sys.stdin.read()
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


def make_state(kind, text):
    lines = text.splitlines()
    if kind == 'cost':
        lines = [l for l in lines if l.strip()][:6]
    elif kind == 'triage':
        lines = lines[:40]
    # failure: the whole text (file or stdin), redacted
    return redact('\n'.join(lines))


def build_body(kind, state, model=None):
    p = POINTS[kind]
    return {'model': model or os.environ.get('JEV_MODEL') or MODEL, 'state': state,
            'questions': {kind: {'type': 'choice', 'instructions': p['instructions'], 'criteria': dict(p['criteria'])}}}


def get_key():
    k = os.environ.get('OPENROUTER_API_KEY')
    if k:
        return k.strip()
    path = os.environ.get('JEV_ENV_FILE') or os.path.expanduser('~/.hermes/.env')
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            for line in f:
                m = re.match(r'\s*(?:export\s+)?OPENROUTER_API_KEY\s*=\s*(.*?)\s*$', line)
                if m:
                    v = m.group(1)
                    if len(v) >= 2 and v[0] == v[-1] and v[0] in '"\'':
                        v = v[1:-1]
                    if v:
                        return v
    except OSError:
        pass
    return None


def cache_path(body):
    root = os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache')
    h = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return os.path.join(root, 'orch-kit', 'jev', h + '.json')


def ask(body):
    """-> (response dict, cached bool). Raises RuntimeError(reason) on any failure."""
    cp = cache_path(body)
    no_cache = os.environ.get('JEV_NO_CACHE', '') not in ('', '0')
    if not no_cache:
        try:
            with open(cp) as f:
                r = json.load(f)
            if isinstance(r, dict) and isinstance(r.get('answers'), dict):
                return r, True
        except (OSError, ValueError):
            pass
    key = get_key()
    if not key:
        raise RuntimeError('no key')
    url = (os.environ.get('JEV_URL') or BASE).rstrip('/') + '/decisions'
    try:
        timeout = float(os.environ.get('JEV_TIMEOUT') or 10)
    except ValueError:
        timeout = 10.0
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method='POST',
                                 headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        raise RuntimeError('http %s' % e.code)
    except Exception as e:
        raise RuntimeError('network %s' % type(e).__name__)
    try:
        resp = json.loads(raw)
    except ValueError:
        raise RuntimeError('bad json')
    if not isinstance(resp, dict) or not isinstance(resp.get('answers'), dict):
        raise RuntimeError('no answers')
    if not no_cache:
        try:
            d = os.path.dirname(cp)
            if not os.path.isdir(d):
                os.makedirs(d, mode=0o700, exist_ok=True)
            os.chmod(d, 0o700)  # makedirs keeps the umask bits on an existing dir; the cache is private
            os.chmod(os.path.dirname(d), 0o700)
            tmp = cp + '.tmp%d' % os.getpid()
            with open(tmp, 'w') as f:
                json.dump(resp, f)
            os.chmod(tmp, 0o600)
            os.replace(tmp, cp)
        except OSError:
            pass
    return resp, False


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def parse(kind, resp):
    """-> dict(key, p, runner_up, cost). Raises RuntimeError('parse') on an odd answer."""
    a = resp['answers'].get(kind)
    crit = POINTS[kind]['criteria']
    if not isinstance(a, dict):
        raise RuntimeError('parse')
    pr = a.get('probabilities')
    pr = {k: v for k, v in pr.items() if k in crit and _num(v) is not None} if isinstance(pr, dict) else {}
    ranked = sorted(pr, key=lambda k: -pr[k])
    top = a.get('choice') if a.get('choice') in crit else (ranked[0] if ranked else None)
    if top is None:
        raise RuntimeError('parse')
    runner = next((k for k in ranked if k != top), None)
    u = resp.get('usage')
    cost = _num(u.get('cost')) if isinstance(u, dict) else None
    return dict(key=top, p=pr.get(top), runner_up=runner, cost=cost)


def floor():
    v = os.environ.get('JEV_FLOOR')
    if v is None or v == '':
        return FLOOR
    try:
        f = float(v)
        if 0.0 <= f <= 1.0:
            return f
    except ValueError:
        pass
    print('jev: bad JEV_FLOOR %r, using %s' % (v[:20], FLOOR), file=sys.stderr)
    return FLOOR


def read_it(kind, s):
    """Triage only: pass at p >= floor spares the read; everything else (and a missing p) is READ_IT."""
    if kind != 'triage':
        return False
    return not (s['key'] == 'pass' and s['p'] is not None and s['p'] >= floor())


def decide(kind, text, model=None):
    """Whole decision for a text. -> (summary dict, response, cached). Raises RuntimeError."""
    body = build_body(kind, make_state(kind, text), model)
    resp, cached = ask(body)
    s = parse(kind, resp)
    if cached:
        s['cost'] = 0.0
    s['read_it'] = read_it(kind, s)
    return s, resp, cached


def fmt(kind, name, s):
    p = '-' if s['p'] is None else '%.3f' % s['p']
    c = '-' if s['cost'] is None else '%.6f' % s['cost']
    return 'JEV %s %s: %s p=%s runner_up=%s cost=%s%s' % (kind, name, s['key'], p, s['runner_up'] or '-', c,
                                                       ' READ_IT' if s.get('read_it') else '')


def main(argv):
    args = [a for a in argv if a != '--json']
    as_json = len(args) != len(argv)
    if len(args) != 2 or args[0] not in POINTS:
        print('usage: jev.py triage|failure|cost <file or -> [--json]', file=sys.stderr)
        return 2
    kind, name = args
    try:
        try:
            text = read_text(name)
        except OSError as e:
            raise RuntimeError('read %s' % type(e).__name__)
        s, resp, cached = decide(kind, text)
        if as_json:
            out = dict(resp)
            out['cached'] = cached
            if kind == 'triage':
                out['read_it'] = s['read_it']
            print(json.dumps(out, sort_keys=True))
        else:
            print(fmt(kind, name, s))
    except Exception as e:  # fail-open
        reason = str(e) if isinstance(e, RuntimeError) else type(e).__name__
        print('JEV %s %s: unknown (%s)' % (kind, name, reason.replace('\n', ' ')[:80]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
