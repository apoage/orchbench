STATUS: DONE
Staged under /home/lukas/orch-kit-staging/KIT10 (live kit untouched). Branch: none (MODE=main, no git); tip n/a.
## Changed (md5 before -> after, first 12)
jev.py 3b802b9d2941 -> f0971d7fee1c | test_jev.sh 136bebffdc00 -> 0cb89968c253 | validate_handbacks.py 8f8c9698b2bb -> 297ce50d7561
stub_decisions.py b686b8772402 -> 7b699d93849d (LOWCONF/MIDCONF keywords -> p=0.55/0.70; scope: test support) | ORCH-BASE.md fc7cd696f29c -> e76801bab61f
Unchanged: jev.sh 8dcb6079e3e9, install.sh 43fa61a2a447, ORCH-ECONOMY.md b3cb62f96598.
## What
A1 triage instructions = the exact one-string wording; criteria, D4, D5 untouched. A2 FLOOR=0.6, JEV_FLOOR (0..1, else 0.6 + stderr note),
 READ_IT suffix + `"read_it"` in --json (triage only; pass>=floor false, else true incl. missing p); failure/cost/unknown never. A3 sk- rule needs
 (?<![\w-]); 32-hex and 40+ rules now run per line/word: skipped on lines naming md5/sha/hash/checksum/digest/id/uuid/session (hex only) and on path-like words.
B validate_handbacks: `read_it` JSONL column + summary line. D ORCH-BASE paragraph: first sentence replaced, rest of the line unchanged, still one line after WAKE RULE.
## Gates
g1 `timeout -s KILL 150 bash KIT10/test_jev.sh` exit 0, tests: 74, failed: 0 (was 48; +26)
g2 `bash -n jev.sh test_jev.sh install.sh` exit 0; `python3 -I -B -m py_compile jev.py validate_handbacks.py stub_decisions.py` exit 0
g3 md5 of all 50 files of /home/lukas/orch-kit identical before/after (cmp exit 0); `bash test/curve.sh /home/lukas/orch-kit` exit 0, 78 PASS, 0 failed
Real host: every `env -i` call has JEV_URL=loopback and HOME=$T (asserted by check real-host-never-called); no network, no model call.
## Negative control: previous jev.py (rebuilt from the current one; md5 3b802b9d2941 verified), same test: 74 tests, 18 failed
 d3-new-wording-d4-d5-bench6, pass-p055-READ_IT, fail/blocked/needs_review-READ_IT, floor09-p070-READ_IT, badfloor-falls-back-0.6,
 badfloor/floor-over-1/floor-nan note, json-read_it-true/false, narrowing-reaches-request-unchanged (one check for all three values),
 validate-read-it-count (+4 validate checks hit by the changed summary: accuracy/disagree/contradiction/contra-named, same
 cause: an old validate output is not reachable as the old validate imports the old jev). Stay green on old by design: planted-all-redacted (guard), pass-p090/default-floor no-READ_IT.
## Sample lines (stub, paths shortened)
pass high: JEV triage h_pass.md: pass p=0.900 runner_up=fail cost=0.000000
pass low : JEV triage h_low.md: pass p=0.550 runner_up=fail cost=0.000020 READ_IT
fail     : JEV triage h_fail.md: fail p=0.900 runner_up=pass cost=0.000020 READ_IT
## Deviations
- The 38 planted patterns of REV-KIT10 (its attack.py) are not on disk; I planted 38 of my own (same classes as the review table + wave 2) in test_jev.sh, all redacted.
  One I had first, bare `passwd <v>`, leaks: it is the review's named leftover limit, not fixed (out of scope), replaced with passwd=<v>.
- The old test_jev.sh had no D3 equality check against decision_set.py; added one (D3 = constant, D4/D5 = BENCH6 decision_set.py, criteria equal).
- The 40+ rule also skips pure-hex tokens on a line that names sha/md5/..., else a 40-char git sha would still be eaten. Path-like = starts with / ~ ./ ../ or has >=2 slashes and a dotted segment; no + or =.
- The brief's sample `dispatch.sh e9850baea8d0` was not redacted by the old rules either (12 hex), so that sub-check is no red on its own.
## NOT covered
Real API / real 0.6 precision on real hand-backs; a hex value on a line with the word "id" is kept (e.g. client id: <32hex>); a path-shaped secret starting with "/" is kept;
validate_handbacks on real dirs; install/rollback blocks (lead installs; files as in KIT10 hand-back, same file set).
