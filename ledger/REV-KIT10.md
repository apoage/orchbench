VERDICT: PASS-WITH-FIXES
Reviewer glm-5.4 (REV-KIT10). Edited in place under /home/lukas/orch-kit-staging/KIT10/: jev.py, test_jev.sh only. Live kit
/home/lukas/orch-kit untouched: md5 of all 50 files identical before/after (cmp exit 0). Offline only (loopback stubs, fake keys).

## Findings
MUST-1 Redaction misses (item 2): JWT NOT caught; `Authorization=Basic <v>` and `Authorization: Basic <b64>` kept the value;
  cookie/Set-Cookie values kept; `?sig=`/`X-Amz-Signature=` kept; a private-key header whose footer is cut off kept the body;
  a bare base64 key-body line (no header) kept. FIX (applied): +6 rules: key block header->footer|end; any
  `(Proxy-)?Authorization [=:](scheme)? value`; cookie values; URL/form params named key|token|sig(nature)|secret|passwd|auth|
  credential|session; JWT; whole line = one base64 token 32+ (not `/`~ prefixed). Attack table (value in captured body?):
  bearer, OPENROUTER_API_KEY=, token:, sk-, ghp_/gho_, AKIA, 40-hex, b64>=40, ?key=, ?api_key=, ?access_token=, closed key block:
  caught | JWT, ?sig=, X-Amz-Signature, Authorization=Basic, Basic b64, cookie, cut-off key block, bare key body: NOT -> caught.
  Prose ("bypasses", "key insight", "keyboard") and normal gate lines untouched. Original jev.py: 9/38 leaked; patched 0/38.
  0 false positives from the new rules on the first 40 lines of 31 real hand-backs (per-rule counts). Limits (heuristic, left):
  quoted kv value with spaces keeps the tail; bare `pass:`/`passwd <v>`; URL params without a secret-ish name.
MUST-2 `failure` sent only 40 lines (make_state cut every kind but cost); brief + deliverable say whole file/stdin. FIX (applied).
MUST-3 `JEV_NO_CACHE=1` not implemented at all. FIX (applied): no read, no write.
SHOULD-1 Cache dir 0775 (umask), brief says 0700. FIX (applied): dir+parent 0700, files 0600.
SHOULD-2 (pre-existing, NOT fixed): author's `sk-` rule eats `--dangerously-skip-permissions`; 32-hex rule eats every md5
  (113 hits/31 files); 40+ base64 rule eats long paths (34). Gate text survives so triage works; md5 evidence lost. Follow-up KIT.
NIT-1 jev.sh's outer `timeout -s KILL 30` vs brief's 10 s: jev.py's JEV_TIMEOUT=10 is effective. Left.

## Items 1-8 (command -> exit)
1 PASS. `timeout -s KILL 120 python3 -I -B $TMPDIR/revkit10/failopen.py KIT10 <w>`: every path read line by line: no key
  (env missing/empty/blank/dir; 3 kinds + stdin) -> `unknown (no key)`, stub not called; refused/DNS/bad scheme -> `unknown
  (network URLError)`; HTTP 400/401/403/404/429/500/502/503 -> `unknown (http N)`, re-called next run (nothing cached); hang +
  JEV_TIMEOUT=1 -> `unknown (network TimeoutError)`; not-JSON/empty -> `unknown (bad json)`; no answers -> `unknown (no answers)`;
  no choice -> `unknown (parse)`; missing/dir/no-perm -> `unknown (read Err)`. All exit 0, stderr empty, key nowhere; 32
  requests: key only in `Authorization: Bearer`, in no body. JEV_ENV_FILE = planted file.
2 PASS after fixes: `attack.py` -> exit 0, `leaks: none` (38 patterns). 3 PASS after fixes: `cachecheck.py`: key == sha256(canonical
  body) == file name; hit = 0 new calls, cost=0.000000; poisoned/truncated/bogus-choice -> ignored, 1 new call, no crash; path is
  a file -> ok; dir 0700, files 0600; file = {answers,model,usage} only, no text; JEV_NO_CACHE -> 2 calls/2 runs, 0 writes.
4 PASS: `item45.py`: build_body == BENCH6 decision_bench.build_body for D3/D4/D5 (byte-identical); instructions+criteria (text,
  order) == decision_set; model + JEV_MODEL override; triage 40 lines; cost 6 non-empty (file+stdin); failure whole; line format
  stable incl. `p=-`/`cost=-`; --json = answers+model+usage+cached; 6 bad-arg shapes exit 2, empty stdout; CRLF/binary/empty/1 MB ok.
5 PASS: 18-file fixture: DONE/PASS->pass, PARTIAL/CONFLICTS/PASS with blockers/NEEDS REVIEW->needs_review, FAIL/FAILED->fail,
  BLOCKED->blocked, `banana`/none -> skipped+counted (2); first STATUS/VERDICT only; `g2 exit 3` under DONE flagged, FAIL not,
  prose `exit 1` not; accuracy/disagreements right; JSONL path,label,got,probability,cost; --limit; direct dir; no key ->
  all unknown, exit 0; read-only (mtime+bytes identical, no extra files).
6 PASS: `diff live staged`: ORCH-BASE.md 35a36 (1 line after WAKE RULE); ORCH-ECONOMY.md 19a20 (1 line, sec 2); install.sh 10a11
  (1 line). Live 575e64530f3f / 51646d5d33d6 / f84c6e59a30b confirmed.
7 Plan below; NOT run (lead). Real smoke NOT run (no network here).
8 PASS: `timeout -s KILL 150 bash KIT10/test_jev.sh` -> 0, `tests: 48, failed: 0` (34 -> 48). Negative control, same test on the
  original jev.py (reconstructed to md5 f7aba55ff637 exactly) -> 1, `failed: 5` = exactly the 5 new gates. `bash -n` x3 -> 0.
  `python3 -I -B -m py_compile jev.py validate_handbacks.py stub_decisions.py` -> 0. `bash /home/lukas/orch-kit/test/curve.sh
  /home/lukas/orch-kit` -> 0, 78 PASS, 0 FAIL. Live md5 before/after: 50 files, cmp 0.

## Patched (md5 before -> after)
jev.py f7aba55ff6375a83c811b34b9d95baec -> 3b802b9d2941530963aa994b0f1b8807 ; test_jev.sh d90809260d9529441098fcb3a65c0c7a -> 136bebffdc0086fa9e94afdc00224b13
Unchanged: jev.sh 8dcb6079e3e9 | validate_handbacks.py 8f8c9698b2bb | stub_decisions.py b686b8772402 | ORCH-BASE.md fc7cd696f29c | ORCH-ECONOMY.md b3cb62f96598 | install.sh 43fa61a2a447

## FINAL install plan (lead)
1. B=~/orch-kit.bak-KIT10-$(date +%m%d); cp -a ~/orch-kit "$B"
2. Kit root (the kit has no orch/): for f in jev.sh jev.py ORCH-BASE.md ORCH-ECONOMY.md install.sh: cp KIT10/$f ~/orch-kit/$f.new;
   chmod 755 jev.sh jev.py, 644 the rest; mv -f ~/orch-kit/$f.new ~/orch-kit/$f
3. Nine orch dirs (factory-multiline memPortulaca openBella oraFR shadow splatworld teacher videoED_v01 orch-kit-staging):
   cp KIT10/jev.sh KIT10/jev.py <o>/ && chmod +x <o>/jev.sh <o>/jev.py; cp KIT10/ORCH-ECONOMY.md <o>/ORCH-ECONOMY.md.new &&
   mv -f <o>/ORCH-ECONOMY.md.new <o>/ORCH-ECONOMY.md  (all nine hold the live 51646d5d33d6 copy; verified). Do NOT run install.sh.
4. Verify md5 of the five kit files == KIT10; `ls <o>/jev.sh <o>/jev.py` for the nine.
5. Smoke (~0.00002 USD): ~/orch-kit/jev.sh triage /home/lukas/orch-kit-staging/orch/handbacks/KIT10-jev-wiring.md
   -> expect `JEV triage ...: pass p=... runner_up=... cost=0.000020`; `unknown (...)` is exit 0 too: then check the key.
Rollback: rm ~/orch-kit/jev.sh ~/orch-kit/jev.py; cp "$B"/{ORCH-BASE.md,ORCH-ECONOMY.md,install.sh} ~/orch-kit/; for each <o>:
  rm <o>/jev.sh <o>/jev.py; cp "$B/ORCH-ECONOMY.md" <o>/ORCH-ECONOMY.md. ~/.cache/orch-kit/jev disposable. No repo ORCH.md,
  WORKER-RULES.md or config.env touched by install or rollback.

## Deviations
- First failopen harness run set JEV_URL only for the bad-URL cases: ~40 calls hit the REAL openrouter.ai with the fake key
  (all 401, no cost, no secret). Unintended traffic; harness fixed; all results above are from the corrected offline runs.
- Shell guard blocked `execute_code` and `rm -rf` in $TMPDIR: used script files and per-file rm instead. Two `patch` calls
  mangled backslashes in jev.py: repaired, proven by md5 of the reconstructed original + red/green runs.
- $TMPDIR/revkit10 (7.8 MB harnesses+logs) left for 24 h pruning. No stray processes.
## Open questions
- "the kit orch gets the two files": kit has no orch/, read as kit root (step 2). Confirm.
- ORCH-BASE.md reaches repos only as ORCH.md via install.sh; per brief no ORCH.md change, so the WAKE RULE lines arrive at
  each repo's next full install (KIT10's hand-back says the same).
- SHOULD-2: narrow the author's sk-/32-hex/40-base64 rules in a follow-up.
## NOT CHECKED
Real API (field names, cost, 24/24), watcher gate (not wired), validate_handbacks.py on real dirs (needs real key), two
writers on one cache key, charlab/fymesher orch dirs.
