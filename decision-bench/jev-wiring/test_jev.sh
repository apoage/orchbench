#!/usr/bin/env bash
# Offline test of jev.sh / jev.py / validate_handbacks.py against a loopback stub. No network, fake key.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
T="$(mktemp -d "${TMPDIR:-$HOME/.cache}/jevtest.XXXXXX")"
trap 'kill "${SPID:-0}" 2>/dev/null; rm -rf "$T"' EXIT
FAKE='sk-or-v1-FAKEFAKEFAKEFAKEFAKE0123456789'
printf 'OTHER=1\nOPENROUTER_API_KEY=%s\n' "$FAKE" > "$T/env"
: > "$T/empty.env"
mkdir -p "$T/stub" "$T/hb/handbacks"
python3 -I -B "$HERE/stub_decisions.py" "$T/stub" & SPID=$!
for _ in $(seq 1 50); do [ -s "$T/stub/port" ] && break; sleep 0.1; done
[ -s "$T/stub/port" ] || { echo "stub did not start"; exit 1; }
PORT="$(cat "$T/stub/port")"
run() { local nc=(); [ "${NC:-0}" = 1 ] && nc=(JEV_NO_CACHE=1); env -i PATH=/usr/bin:/bin HOME="$T" XDG_CACHE_HOME="$T/cache" JEV_ENV_FILE="${ENVF:-$T/env}" JEV_URL="http://127.0.0.1:$PORT" "${nc[@]}" "$@"; }
n=0; bad=0
chk() { n=$((n+1)); if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: want [$3] got [$2]"; bad=$((bad+1)); fi; }
has() { n=$((n+1)); case "$2" in *"$3"*) echo "ok   $1";; *) echo "FAIL $1: [$2] lacks [$3]"; bad=$((bad+1));; esac; }
key() { printf '%s' "$1" | sed -n 's/^JEV [a-z]* [^:]*: \([a-z_]*\) p=.*/\1/p'; }

# fixtures
printf 'STATUS: DONE\ng1 exit 0\n' > "$T/h_pass.md"
printf 'STATUS: FAIL\ng1 exit 1\n' > "$T/h_fail.md"
printf 'STATUS: BLOCKED\nmissing input\n' > "$T/h_blocked.md"
printf 'STATUS: PARTIAL\ng1 skipped\n' > "$T/h_review.md"
printf 'lane died: HTTP 429 from the API\n' > "$T/f_tool.md"
printf 'the brief was unclear, worker did other thing\n' > "$T/f_amb.md"
printf 'finished as briefed\n' > "$T/f_none.md"
printf '# T\n\nbatch GPU render of 200 frames\nmore\n' > "$T/c_exp.md"
printf '# T\n\nimplement the parser\n' > "$T/c_med.md"
printf '# T\n\nread-only digest of logs\n' > "$T/c_cheap.md"

o="$(run "$HERE/jev.sh" triage "$T/h_pass.md")";    echo "$o"; chk triage-pass "$(key "$o")" pass
o="$(run "$HERE/jev.sh" triage "$T/h_fail.md")";    echo "$o"; chk triage-fail "$(key "$o")" fail
o="$(run "$HERE/jev.sh" triage "$T/h_blocked.md")"; echo "$o"; chk triage-blocked "$(key "$o")" blocked
o="$(run "$HERE/jev.sh" triage "$T/h_review.md")";  echo "$o"; chk triage-needs_review "$(key "$o")" needs_review
has triage-line-shape "$o" ' p=0.900 runner_up='
has triage-cost "$o" 'cost=0.000020'
# REV-KIT10: triage sends the first 40 lines, failure the WHOLE file and the whole stdin, cost the first 6 non-empty lines
seq 1 60 > "$T/sixty.txt"; { echo 'STATUS: DONE'; cat "$T/sixty.txt"; echo 'g1 exit 0'; } > "$T/long.md"
n0="$(wc -l < "$T/stub/requests.jsonl")"; run "$HERE/jev.sh" triage "$T/long.md" >/dev/null
nl="$(tail -n +$((n0+1)) "$T/stub/requests.jsonl" | head -1 | python3 -I -B -c 'import json,sys; print(len(json.load(sys.stdin)["body"]["state"].splitlines()))')"
chk triage-sends-40-lines "$nl" 40
{ echo 'STATUS: DONE'; echo 'failure probe'; cat "$T/sixty.txt"; echo 'g1 exit 0'; } > "$T/longf.md"
n0="$(wc -l < "$T/stub/requests.jsonl")"; run "$HERE/jev.sh" failure "$T/longf.md" >/dev/null
nl="$(tail -n +$((n0+1)) "$T/stub/requests.jsonl" | head -1 | python3 -I -B -c 'import json,sys; print(len(json.load(sys.stdin)["body"]["state"].splitlines()))')"
chk failure-sends-whole-file "$nl" 63
{ echo 'stdin failure probe'; cat "$T/sixty.txt"; } > "$T/longin.txt"
n0="$(wc -l < "$T/stub/requests.jsonl")"; run "$HERE/jev.sh" failure - < "$T/longin.txt" >/dev/null
nl="$(tail -n +$((n0+1)) "$T/stub/requests.jsonl" | head -1 | python3 -I -B -c 'import json,sys; print(len(json.load(sys.stdin)["body"]["state"].splitlines()))')"
chk failure-sends-whole-stdin "$nl" 61
printf '# T\n\n   \none\ntwo\n\nthree\nfour\nfive\nsix\nseven\n' > "$T/b6.md"
n0="$(wc -l < "$T/stub/requests.jsonl")"; run "$HERE/jev.sh" cost "$T/b6.md" >/dev/null
nl="$(tail -n +$((n0+1)) "$T/stub/requests.jsonl" | head -1 | python3 -I -B -c 'import json,sys; s=json.load(sys.stdin)["body"]["state"].splitlines(); print(",".join(s))')"
chk cost-sends-6-nonempty "$nl" '# T,one,two,three,four,five'
o="$(run "$HERE/jev.sh" failure "$T/f_tool.md")"; echo "$o"; chk failure-tool "$(key "$o")" tool_fault
o="$(run "$HERE/jev.sh" failure "$T/f_amb.md")"; echo "$o"; chk failure-amb "$(key "$o")" ambiguous_delegation
o="$(run "$HERE/jev.sh" failure - < "$T/f_none.md")"; echo "$o"; chk failure-none-stdin "$(key "$o")" none
o="$(run "$HERE/jev.sh" cost "$T/c_exp.md")";   echo "$o"; chk cost-expensive "$(key "$o")" expensive
o="$(run "$HERE/jev.sh" cost "$T/c_med.md")";   echo "$o"; chk cost-medium "$(key "$o")" medium
o="$(run "$HERE/jev.sh" cost "$T/c_cheap.md")"; echo "$o"; chk cost-cheap "$(key "$o")" cheap

# ---- KIT10B ----
# never the real host: every env -i call in this file carries JEV_URL (loopback) and a fake HOME
c="$(grep -n 'env -i' "$HERE/test_jev.sh" | grep -v 'grep -n' | grep -vc 'JEV_URL')"; chk real-host-never-called "$c" 0
grep -q 'openrouter\.ai' "$T/stub/requests.jsonl"; chk real-host-not-in-requests "$((1-$?))" 0
# D3 wording is the new constant; D4 and D5 stay byte-identical to BENCH6 decision_set.py
NEW3='Triage this worker hand-back by what blocks the lead. pass: the status line says DONE or PASS and it lists no open MUST and no blocker. A negative control that is expected to be red (a test red on the OLD copy or on the live kit before an install) is not a failure. Sections named NOT covered, NOT CHECKED, Deviations, NIT, SHOULD or Open questions are notes unless they name a required gate. needs_review: a contradiction, a REQUIRED gate skipped, a PARTIAL status, or an unresolved MUST. fail: FAIL with a non-zero gate. blocked: BLOCKED.'
timeout -s KILL 60 python3 -I -B - "$HERE" "$NEW3" <<'PY'
import importlib.util, os, sys
here, new3 = sys.argv[1], sys.argv[2]
def load(n, p):
    sp = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
jev = load('jev_t', os.path.join(here, 'jev.py'))
ds = load('ds_t', os.path.join(os.path.dirname(here), 'BENCH6', 'decision_set.py'))
assert jev.POINTS['triage']['instructions'] == new3 and '\n' not in new3
assert jev.POINTS['triage']['instructions'] != ds.TRIAGE_Q
assert jev.POINTS['triage']['criteria'] == ds.TRIAGE          # criteria unchanged
assert jev.POINTS['failure']['instructions'] == ds.FAILURE_Q and jev.POINTS['failure']['criteria'] == ds.FAILURE
assert jev.POINTS['cost']['instructions'] == ds.COST_Q and jev.POINTS['cost']['criteria'] == ds.COST
assert jev.FLOOR == 0.6
PY
chk d3-new-wording-d4-d5-bench6 "$?" 0
# READ_IT floor (stub: LOWCONF -> p=0.55, MIDCONF -> p=0.70, else 0.90)
printf 'STATUS: DONE\nLOWCONF\ng1 exit 0\n' > "$T/h_low.md"; printf 'STATUS: DONE\nMIDCONF\ng1 exit 0\n' > "$T/h_mid.md"
o="$(run "$HERE/jev.sh" triage "$T/h_low.md")"; echo "$o"; has pass-p055-p "$o" 'p=0.550 runner_up='; case "$o" in *' READ_IT') chk pass-p055-READ_IT ok ok;; *) chk pass-p055-READ_IT "$o" 'ends READ_IT';; esac
o="$(run "$HERE/jev.sh" triage "$T/h_pass.md")"; echo "$o"; case "$o" in *READ_IT*) chk pass-p090-no-READ_IT "$o" 'no READ_IT';; *) chk pass-p090-no-READ_IT ok ok;; esac
o="$(run "$HERE/jev.sh" triage "$T/h_fail.md")"; echo "$o"; case "$o" in *' READ_IT') chk fail-READ_IT ok ok;; *) chk fail-READ_IT "$o" 'ends READ_IT';; esac
o="$(run "$HERE/jev.sh" triage "$T/h_blocked.md")"; case "$o" in *' READ_IT') chk blocked-READ_IT ok ok;; *) chk blocked-READ_IT "$o" 'ends READ_IT';; esac
o="$(run "$HERE/jev.sh" triage "$T/h_review.md")"; case "$o" in *' READ_IT') chk needs_review-READ_IT ok ok;; *) chk needs_review-READ_IT "$o" 'ends READ_IT';; esac
o="$(run env JEV_FLOOR=0.9 "$HERE/jev.sh" triage "$T/h_mid.md")"; echo "$o"; has floor09-p070-p "$o" 'p=0.700'; case "$o" in *' READ_IT') chk floor09-p070-READ_IT ok ok;; *) chk floor09-p070-READ_IT "$o" 'ends READ_IT';; esac
o="$(run "$HERE/jev.sh" triage "$T/h_mid.md")"; case "$o" in *READ_IT*) chk default-floor-p070-no-READ_IT "$o" 'no READ_IT';; *) chk default-floor-p070-no-READ_IT ok ok;; esac
o="$(run env JEV_FLOOR=0.5 "$HERE/jev.sh" triage "$T/h_low.md")"; case "$o" in *READ_IT*) chk floor05-p055-no-READ_IT "$o" 'no READ_IT';; *) chk floor05-p055-no-READ_IT ok ok;; esac
o="$(run env JEV_FLOOR=banana "$HERE/jev.sh" triage "$T/h_low.md" 2>"$T/floor.err")"
case "$o" in *' READ_IT') chk badfloor-falls-back-0.6 ok ok;; *) chk badfloor-falls-back-0.6 "$o" 'ends READ_IT';; esac
has badfloor-note-on-stderr "$(cat "$T/floor.err")" 'bad JEV_FLOOR'
o="$(run env JEV_FLOOR=0.4 "$HERE/jev.sh" triage "$T/h_low.md" 2>"$T/floor.err")"; case "$o" in *READ_IT*) chk goodfloor-no-stderr-note "$o" 'x';; *) chk goodfloor-no-stderr-note "$(cat "$T/floor.err")" '';; esac
o="$(run env JEV_FLOOR=1.5 "$HERE/jev.sh" triage "$T/h_mid.md" 2>"$T/floor.err")"; has floor-over-1-note "$(cat "$T/floor.err")" 'bad JEV_FLOOR'
o="$(run env JEV_FLOOR=nan "$HERE/jev.sh" triage "$T/h_mid.md" 2>"$T/floor.err")"; has floor-nan-note "$(cat "$T/floor.err")" 'bad JEV_FLOOR'
o="$(run "$HERE/jev.sh" failure "$T/f_tool.md")$(run "$HERE/jev.sh" cost "$T/c_exp.md")$(ENVF="$T/empty.env" run "$HERE/jev.sh" triage "$T/h_new.md")"
case "$o" in *READ_IT*) chk failure-cost-unknown-never-READ_IT "$o" 'no READ_IT';; *) chk failure-cost-unknown-never-READ_IT ok ok;; esac
o="$(run "$HERE/jev.sh" triage "$T/h_low.md" --json)"
printf '%s' "$o" | python3 -I -B -c 'import json,sys; assert json.load(sys.stdin)["read_it"] is True'; chk json-read_it-true "$?" 0
o="$(run "$HERE/jev.sh" triage "$T/h_mid.md" --json)"
printf '%s' "$o" | python3 -I -B -c 'import json,sys; assert json.load(sys.stdin)["read_it"] is False'; chk json-read_it-false "$?" 0
o="$(run "$HERE/jev.sh" failure "$T/f_tool.md" --json)"
printf '%s' "$o" | python3 -I -B -c 'import json,sys; assert "read_it" not in json.load(sys.stdin)'; chk json-failure-no-read_it "$?" 0
# narrowing: three values reach the request unchanged
HX=0123456789abcdef0123456789abcdef
LP=/home/lukas/cache/orch-tmp/orchkit/KIT10B-jev-criteria.1/claude-1000/staging-work/tasks/bi4jpyu2j/output
printf 'STATUS: DONE\ndispatch.sh e9850baea8d0 --dangerously-skip-permissions\nmd5 %s\nlive sha256sum %s\nlog %s\ng1 exit 0\n' "$HX" "${HX}${HX}" "$LP" > "$T/h_narrow.md"
run "$HERE/jev.sh" triage "$T/h_narrow.md" >/dev/null
python3 -I -B - "$T/stub/requests.jsonl" "$HX" "$LP" <<'PY'
import json, sys
st = [json.loads(l) for l in open(sys.argv[1])][-1]['body']['state']
for keep in ('dispatch.sh e9850baea8d0', '--dangerously-skip-permissions', 'md5 ' + sys.argv[2], 'sha256sum ' + sys.argv[2] * 2, sys.argv[3]):
    assert keep in st, keep
assert '***' not in st, st
PY
chk narrowing-reaches-request-unchanged "$?" 0
# 38+ planted patterns: every one must be redacted, the status line must survive
cat > "$T/planted.txt" <<'PLANTED_END'
Authorization: Bearer PLANTEDbearer0123456789abc
authorization: bearer PLANTEDlower0123456789
Bearer PLANTEDbare0123456789
OPENROUTER_API_KEY=sk-or-v1-PLANTEDSECRET1234567890
api_key: PLANTEDapikeyvalue123
token: PLANTEDtokenvalue12345
password=PLANTEDpassword123
secret = PLANTEDsecretvalue12
client_secret: PLANTEDclientsecret01
passwd=PLANTEDpasswd000 and more
export GITHUB_TOKEN=ghp_PLANTEDGHTOKEN0123456789
ghp_PLANTEDTOKEN0123456789abcd
gho_PLANTEDOAUTH0123456789abcd
ghs_PLANTEDSERVER0123456789abc
xoxb-PLANTEDSLACK0123456789
glpat-PLANTEDGITLAB0123456789
AIzaPLANTEDGOOGLEKEY0123456789
AKIAPLANTEDAWSKEY0123
sk-PLANTEDOPENAIKEY0123456789
pk_PLANTEDSTRIPE0123456789
deadbeefdeadbeefdeadbeefdeadbeefdeadbeef
PLANTEDBASE64LONGTOKENxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
?key=PLANTEDquerykey0123
GET https://x.example.com/v1?api_key=PLANTEDapi0123
GET https://x.example.com/v1?access_token=PLANTEDacc0123
GET https://x.example.com/v1?sig=PLANTEDURLSIG40abcdefghij
GET https://x.example.com/v1?X-Amz-Signature=PLANTEDAMZSIG000000000000
POST body a=1&password=PLANTEDformpass0123
jwt: eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJwbGFudGVkIn0.PLANTEDSIGabc-_123
Authorization: Basic dXNlcjpwYXNzPLANTEDBASIC==
Authorization=Basic PLANTEDBASICCCCCCCCC
Proxy-Authorization: PLANTEDproxyauth0123
Cookie: a=1; session=PLANTEDCOOKIE0000000000; other=2
Set-Cookie: sid=PLANTEDSETCOOKIE000000; Path=/
-----BEGIN RSA PRIVATE KEY-----PLANTEDKEYBODYxxxx-----END RSA PRIVATE KEY-----
-----BEGIN OPENSSH PRIVATE KEY-----PLANTEDCUTOFFKEYBODY0000
QkFTRTY0S0VZQk9EWUxJTkVQTExBTlRFRDAwMDA==
  > PLANTEDQUOTEDKEYBODYLINExxxxxxxxxxxxxxxxxxxx
my_service_key=PLANTEDmyservicekey0
PLANTED_END
np=$(wc -l < "$T/planted.txt")
i=0
while IFS= read -r line; do
  i=$((i+1)); printf 'STATUS: DONE\nplanted %d\n%s\ng1 exit 0\n' "$i" "$line" > "$T/h_p$i.md"
  run "$HERE/jev.sh" triage "$T/h_p$i.md" > /dev/null
done < "$T/planted.txt"
python3 -I -B - "$T/stub/requests.jsonl" "$T/planted.txt" <<'PY'
import json, re, sys
lines = [l.rstrip('\n') for l in open(sys.argv[2])]
assert len(lines) >= 38, len(lines)
rows = [json.loads(l)['body']['state'] for l in open(sys.argv[1])][-len(lines):]
leaks = []
for ln, st in zip(lines, rows):
    assert st.startswith('STATUS: DONE') and (st.endswith('g1 exit 0') or 'BEGIN OPENSSH' in ln), st  # a cut-off key block eats to the end by design
    for tok in re.findall(r'PLANTED[A-Za-z0-9]*|dXNlcjpwYXNz\S*|eyJhbGciOiJIUzI1NiJ9\S*|QkFTRTY0S0VZ\S*|deadbeefdeadbeefdeadbeef', ln):
        if tok in st: leaks.append(tok)
assert not leaks, leaks
PY
chk planted-all-redacted "$?" 0

# request body: model, one question, auth header only in the header, brief cut to 6 non-empty lines
python3 -I -B - "$T/stub/requests.jsonl" <<'PY'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
assert all(r['path'] == '/decisions' for r in rows)
assert all(r['body']['model'] == 'typesafe/jev-1.14' for r in rows)
assert all(len(r['body']['questions']) == 1 for r in rows)
assert all(r['auth'].startswith('Bearer ') for r in rows)
PY
chk request-shape "$?" 0

# secrets never reach the body
printf 'STATUS: DONE\nOPENROUTER_API_KEY=sk-or-v1-PLANTEDSECRET1234567890\nAuthorization: Bearer abcdef0123456789xyz\nghp_PLANTEDTOKEN0123456789abcd\ndeadbeefdeadbeefdeadbeefdeadbeefdeadbeef\ng1 exit 0\n' > "$T/h_secret.md"
run "$HERE/jev.sh" triage "$T/h_secret.md" > /dev/null
python3 -I -B - "$T/stub/requests.jsonl" <<'PY'
import json, sys
last = [json.loads(l) for l in open(sys.argv[1])][-1]
b = json.dumps(last['body'])
for bad in ('PLANTED', 'abcdef0123456789xyz', 'deadbeefdeadbeef', 'FAKEFAKE'):
    assert bad not in b, bad
PY
chk secret-redacted "$?" 0
# REV-KIT10 attack wave 2: JWT, Basic auth, Authorization=, cookie, ?sig=, X-Amz-Signature, a cut-off private key
# header. None may reach the body; every status line must survive. (Red on jev.py f7aba55ff637: 9 leaks.)
i=0
while IFS= read -r line; do
  i=$((i+1)); printf 'STATUS: DONE\nwave %d\n%s\ng1 exit 0\n' "$i" "$line" > "$T/h_w$i.md"
  run "$HERE/jev.sh" triage "$T/h_w$i.md" > /dev/null
done <<'EOF'
jwt: eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJwbGFudGVkIn0.PLANTEDSIGabc-_123
Authorization: Basic dXNlcjpwYXNzPLANTEDBASIC==
Authorization=Basic PLANTEDBASICCCCCCCCC
Cookie: a=1; session=PLANTEDCOOKIE0000000000; other=2
GET https://api.example.com/v1/x?sig=PLANTEDURLSIG40abcdefghij
GET https://api.example.com/v1/x?X-Amz-Signature=PLANTEDAMZSIG000000000000
EOF
# the key block as ONE hand-back (header + body), and a bare key-body line with no header at all
printf 'STATUS: DONE\nwave 7\n-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAAplanted0000\ng1 exit 0\n' > "$T/h_w7.md"
printf 'STATUS: DONE\nwave 8\nQkFTRTY0S0VZQk9EWUxJTkVQTExBTlRFRDAwMDA==\ng1 exit 0\n' > "$T/h_w8.md"
run "$HERE/jev.sh" triage "$T/h_w7.md" > /dev/null; run "$HERE/jev.sh" triage "$T/h_w8.md" > /dev/null
python3 -I -B - "$T/stub/requests.jsonl" <<'PY'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])][-8:]
b = json.dumps([r['body'] for r in rows])
for bad in ('eyJhbGciOiJIUzI1NiJ9', 'PLANTEDSIGabc', 'dXNlcjpwYXNzPLANTEDBASIC', 'PLANTEDBASICCCCCCCCC',
            'PLANTEDCOOKIE0000000000', 'PLANTEDURLSIG40abcdefghij', 'PLANTEDAMZSIG000000000000',
            'b3BlbnNzaC1rZXktdjEAAAAAplanted0000', 'QkFTRTY0S0VZQk9EWUxJTkVQTExBTlRFRDAwMDA=='):
    assert bad not in b, bad
assert sum('STATUS: DONE' in r['body']['state'] for r in rows) == 8, 'status lines lost'
PY
chk attack-wave2-redacted "$?" 0
tail -1 "$T/stub/requests.jsonl" | grep -q 'STATUS: DONE' ; chk secret-body-kept-rest "$?" 0
# the key value appears in no output of the tool
o="$(run "$HERE/jev.sh" triage "$T/h_secret.md" --json)"; case "$o" in *FAKEFAKE*) chk key-not-printed leaked clean;; *) chk key-not-printed clean clean;; esac

# no key -> unknown, exit 0
ENVF="$T/empty.env" run "$HERE/jev.sh" triage "$T/h_pass.md" > "$T/nokey.out" 2>&1; rc=$?
chk nokey-exit "$rc" 0
# (cache is shared: use a fresh state so the call is not a hit)
printf 'STATUS: DONE\nuncached one\n' > "$T/h_new.md"
o="$(ENVF="$T/empty.env" run "$HERE/jev.sh" triage "$T/h_new.md")"; echo "$o"; chk nokey-unknown "$o" "JEV triage $T/h_new.md: unknown (no key)"
# network error -> unknown, exit 0
printf 'STATUS: DONE\nuncached two\n' > "$T/h_new2.md"
o="$(env -i PATH=/usr/bin:/bin HOME="$T" XDG_CACHE_HOME="$T/cache" JEV_ENV_FILE="$T/env" JEV_URL="http://127.0.0.1:1" "$HERE/jev.sh" triage "$T/h_new2.md")"; rc=$?
chk neterr-exit "$rc" 0; has neterr-unknown "$o" ': unknown (network'
# missing file -> unknown, exit 0 ; bad args -> exit 2
o="$(run "$HERE/jev.sh" triage "$T/nope.md")"; rc=$?; chk missing-exit "$rc" 0; has missing-unknown "$o" ': unknown (read'
run "$HERE/jev.sh" bogus x >/dev/null 2>&1; chk badargs-exit "$?" 2
run "$HERE/jev.sh" triage >/dev/null 2>&1; chk noargs-exit "$?" 2

# cache: identical call twice -> one request
printf 'STATUS: DONE\ncache probe\n' > "$T/h_cache.md"
before="$(wc -l < "$T/stub/requests.jsonl")"
run "$HERE/jev.sh" triage "$T/h_cache.md" >/dev/null; o2="$(run "$HERE/jev.sh" triage "$T/h_cache.md")"
after="$(wc -l < "$T/stub/requests.jsonl")"
chk cache-one-request "$((after-before))" 1
has cache-hit-cost0 "$o2" 'cost=0.000000'
ls "$T/cache/orch-kit/jev/"*.json >/dev/null 2>&1; chk cache-file "$?" 0
# REV-KIT10 cache: dir 0700; JEV_NO_CACHE=1 neither reads nor writes; poisoned and truncated files ignored; no text stored
m="$(stat -c %a "$T/cache/orch-kit")"; chk cache-dir-0700 "$m" 700
CF="$T/cache/orch-kit/jev/$(python3 -I -B - "$T/stub/requests.jsonl" <<'PY2'
import hashlib, json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
body = next(r["body"] for r in rows if "cache probe" in r["body"]["state"])
print(hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest())
PY2
).json"
[ -f "$CF" ]; chk cache-file-for-probe "$?" 0
grep -q 'cache probe' "$CF"; chk cache-stores-no-text "$((1-$?))" 0
n0="$(wc -l < "$T/stub/requests.jsonl")"; nf0="$(ls "$T/cache/orch-kit/jev/" | wc -l)"
NC=1 run "$HERE/jev.sh" triage "$T/h_cache.md" >/dev/null; NC=1 run "$HERE/jev.sh" triage "$T/h_cache.md" >/dev/null
chk no-cache-always-calls "$(( $(wc -l < "$T/stub/requests.jsonl") - n0 ))" 2
chk no-cache-writes-nothing "$(ls "$T/cache/orch-kit/jev/" | wc -l)" "$nf0"
printf '{{{poison' > "$CF"
n0="$(wc -l < "$T/stub/requests.jsonl")"; o="$(run "$HERE/jev.sh" triage "$T/h_cache.md")"
chk poisoned-cache-one-call "$(( $(wc -l < "$T/stub/requests.jsonl") - n0 ))" 1; case "$o" in *unknown*) chk poisoned-cache-fail-open "$o" bad;; *) chk poisoned-cache-fail-open ok ok;; esac
head -c 20 "$CF" > "$CF.trunc" && mv "$CF.trunc" "$CF"
n0="$(wc -l < "$T/stub/requests.jsonl")"; o="$(run "$HERE/jev.sh" triage "$T/h_cache.md")"
chk truncated-cache-one-call "$(( $(wc -l < "$T/stub/requests.jsonl") - n0 ))" 1; case "$o" in *unknown*) chk truncated-cache-fail-open "$o" bad;; *) chk truncated-cache-fail-open ok ok;; esac

# --json shape
o="$(run "$HERE/jev.sh" triage "$T/h_pass.md" --json)"
printf '%s' "$o" | python3 -I -B -c 'import json,sys; d=json.load(sys.stdin); assert d["answers"]["triage"]["choice"]=="pass"; assert "usage" in d; assert d["cached"] is True'
chk json-shape "$?" 0

# validate_handbacks on a fixture dir
cp "$T/h_pass.md" "$T/hb/handbacks/A-ok.md"
cp "$T/h_fail.md" "$T/hb/handbacks/B-fail.md"
cp "$T/h_blocked.md" "$T/hb/handbacks/C-blocked.md"
printf 'STATUS: PARTIAL\ng1 skipped\n' > "$T/hb/handbacks/D-partial.md"
printf 'STATUS: DONE\ng1 `x` exit 0\ng2 `y` exit 1\n' > "$T/hb/handbacks/E-contra.md"
printf 'no status line here\n' > "$T/hb/handbacks/F-none.md"
o="$(run python3 -I -B "$HERE/validate_handbacks.py" --out "$T/v.jsonl" "$T/hb")"; echo "$o"
has validate-files "$o" 'files: 5'
has validate-read-it-count "$o" 'read_it (below floor 0.6 or not pass): 4 of 5'
has validate-accuracy "$o" 'accuracy: 4/5 = 0.800'
has validate-disagree-named "$o" "E-contra.md label=pass got=needs_review"
has validate-contradiction "$o" 'contradictions (DONE/PASS above a gate line with non-zero exit): 1'
has validate-contra-named "$o" 'E-contra.md: g2'
chk validate-jsonl-rows "$(wc -l < "$T/v.jsonl")" 5
chk validate-jsonl-read_it-col "$(grep -c '"read_it": ' "$T/v.jsonl")" 5

# ---- REV-KIT10B: redaction under the narrowed rules, MIXED lines (keep-word + secret-ish word on one line),
# path-shaped secrets, and 2d values that must be KEPT. Each line goes through the stub; the request body
# is read back. Secret value SH must be gone, evidence value KH must survive. Red on jev.py f0971d7fee1c:
# the keep-word exempted the whole line (6 lines leaked).
KH=0123456789abcdef0123456789abcdef   # evidence (md5/sha-shaped), distinct from
SH=fedcba9876543210fedcba9876543210   # the secret value: same shape, so a survivor is identifiable
SH40=fedcba9876543210fedcba9876543210fedcba98
KS=/home/lukas/cache/orch-tmp/orchkit/KIT10B-jev-criteria.1/claude-1000/staging-work/tasks/bi4jpyu2j/output
SECRET_PATH=/home/x/.creds/abcdefghijklmnopqrstuvwx
mkdir -p "$T/mix"
# MUST-redact: the secret value follows a secret-ish key name on a line that ALSO carries a keep-word
printf 'sha256 checksum (auth): %s\ntoken file: %s\nsession: %s\n' "$SH40" "$SECRET_PATH" "$SH" > "$T/mix/must.txt"
printf 'md5 %s token=%s\nchecksum %s; api_key=%s\nuuid: %s password=%s\n' "$KH" "$SH" "$KH" "$SH" "$KH" "$SH" >> "$T/mix/must.txt"
printf 'id %s authorization: Bearer %s\ndigest %s cookie=%s\nmd5sum %s secret %s\n' "$KH" "$SH" "$KH" "$SH" "$KH" "$SH" >> "$T/mix/must.txt"
printf 'ran sha256sum on file, output %s, then password=%s\nuuid of the api key: %s\nhash: %s password: %s\n' "$KH" "$SH40" "$SH" "$KH" "$SH" >> "$T/mix/must.txt"
# MUST-keep (item 2d): no secret-ish word anywhere on the line
printf 'log %s\njev.py %s test_jev.sh 0cb89968c253794e69f93e7726285062\ncommit 1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d on main\nsession id: %s\ndispatch.sh e9850baea8d0 --dangerously-skip-permissions\nmd5 %s\nclient id: %s\n' "$KS" "$KH" "$KH" "$KH" "$KH" > "$T/mix/keep.txt"
i=0
while IFS= read -r line; do i=$((i+1)); printf 'STATUS: DONE\nmix %d\n%s\ng1 exit 0\n' "$i" "$line" > "$T/mix/h$i.md"; run "$HERE/jev.sh" triage "$T/mix/h$i.md" >/dev/null; done < "$T/mix/must.txt"
while IFS= read -r line; do i=$((i+1)); printf 'STATUS: DONE\nmix %d\n%s\ng1 exit 0\n' "$i" "$line" > "$T/mix/h$i.md"; run "$HERE/jev.sh" triage "$T/mix/h$i.md" >/dev/null; done < "$T/mix/keep.txt"
python3 -I -B "$HERE/mixcheck.py" "$T/stub/requests.jsonl" "$T/mix/must.txt" "$T/mix/keep.txt" "$SH" "$SH40" "$SECRET_PATH" "$KH" "$KS" > "$T/mix/verdict"
echo "exit=$?" >> "$T/mix/verdict"; cat "$T/mix/verdict"
chk mixed-secret-lines-redacted "$(sed -n 's/^MIX-LEAKS \(.*\)$/\1/p' "$T/mix/verdict")" '[]'
chk keep-lines-kept "$(sed -n 's/^KEEP-LOST \(.*\)$/\1/p' "$T/mix/verdict")" '[]'
# a bare key body on its own line is still caught when markdown or quotes wrap it (REV-KIT10B sweep guard)
j=0
while IFS= read -r line; do j=$((j+1)); printf 'STATUS: DONE\nwrap %d\n%s\ng1 exit 0\n' "$j" "$line" > "$T/mix/w$j.md"; run "$HERE/jev.sh" triage "$T/mix/w$j.md" >/dev/null; done <<'WRAP_END'
`deadbeefdeadbeefdeadbeefdeadbeefdeadbeef`
"deadbeefdeadbeefdeadbeefdeadbeefdeadbeef"
- `deadbeefdeadbeefdeadbeefdeadbeefdeadbeef`
deadbeefdeadbeefdeadbeefdeadbeefdeadbeef.
`QkFTRTY0S0VZQk9EWUxJTkVQTExBTlRFRDAwMDA==`
WRAP_END
printf 'STATUS: DONE\nwrap prose\nBase `http://192.168.88.146:11434/v1`, model `qwen38-uncensored`, dummy key `dummy-not-a-key`. `/v1/models` -> max_model_len\nexport DB_PASSWORD=*** && ./migrate\n- `~/.ssh/id_rsa`, relative `../../../etc/passwd`, `home/lukas/...` (leading slash dropped)\ng1 exit 0\n' > "$T/mix/w6.md"
run "$HERE/jev.sh" triage "$T/mix/w6.md" >/dev/null
python3 -I -B - "$T/stub/requests.jsonl" <<'PY'
import json, sys
rows = [json.loads(l)['body']['state'] for l in open(sys.argv[1])][-6:]
for st in rows[:5]:
    assert 'deadbeef' not in st and 'QkFTRTY0' not in st, st
st = rows[5]
for keep in ('/v1/models', './migrate', '../../../etc/passwd', 'home/lukas/...'):
    assert keep in st, (keep, st)
assert 'DB_PASSWORD=***' in st and 'migrate' in st, st
PY
chk wrapped-bare-key-body-redacted-and-prose-kept "$?" 0

echo "tests: $n, failed: $bad"
[ "$bad" -eq 0 ]
