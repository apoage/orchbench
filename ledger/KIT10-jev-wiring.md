STATUS: DONE
Branch: - (MODE=main, no git). Staged under /home/lukas/orch-kit-staging/KIT10/. No network/model call, no real key read.

## Files (md5)
8dcb6079e3e95c5429f5b1063fe180ac jev.sh | f7aba55ff6375a83c811b34b9d95baec jev.py | 8f8c9698b2bbb15a6e673aff33999f42 validate_handbacks.py
d90809260d9529441098fcb3a65c0c7a test_jev.sh | b686b8772402215b570468904e797bcd stub_decisions.py (test helper, loopback stub)
fc7cd696f29ca77c8a8aac0a66f4cfb8 ORCH-BASE.md (+3 lines after the WAKE RULE paragraph) | b3cb62f96598d111d0b030439a12ab5c ORCH-ECONOMY.md (+1 sentence, sec 2)
43fa61a2a447ef120347ddf0b6aad8cd install.sh (+1 line: copies jev.sh jev.py into every orch dir)
Live kit md5 (sampled, before): see g2.

## Stub output lines (basenames shortened)
JEV triage h_pass.md: pass p=0.900 runner_up=fail cost=0.000020
JEV triage h_fail.md: fail p=0.900 runner_up=pass cost=0.000020
JEV failure f_tool.md: tool_fault p=0.900 runner_up=ambiguous_delegation cost=0.000020
(cache hit prints cost=0.000000; failure: `JEV triage <f>: unknown (no key)`; bad args exit 2)

## Gates
g1 `timeout -s KILL 150 bash KIT10/test_jev.sh` exit 0 (34 checks, 0 failed); `bash -n jev.sh test_jev.sh install.sh` exit 0;
   `python3 -I -B -m py_compile jev.py validate_handbacks.py stub_decisions.py` exit 0.
   Negative control: copy with redact() neutered -> test_jev.sh exit 1 (secret-redacted FAIL). First run also caught 2 of my own stub/test bugs, fixed.
   Also ran the staged install.sh on a kit copy into a temp repo: exit 0, orch/jev.sh+jev.py present+executable, ORCH.md and ORCH-ECONOMY.md carry the new text.
g2 `md5sum /home/lukas/orch-kit/*` (28 files) before vs after: cmp exit 0, identical.
g3 validation commands for the lead (read-only on hand-backs; needs OPENROUTER_API_KEY in env or ~/.hermes/.env; ~1 request/file, cached):
   cd /home/lukas/orch-kit-staging/KIT10 && timeout -s KILL 600 python3 -I -B validate_handbacks.py --out $TMPDIR/vh.jsonl \
     /home/lukas/orch-kit-staging/orch /home/lukas/factory-multiline/orch /home/lukas/memPortulaca/orch /home/lukas/openBella/orch \
     /home/lukas/oraFR/orch /home/lukas/shadow/orch /home/lukas/splatworld/orch /home/lukas/teacher/orch /home/lukas/videoED_v01/orch \
     /home/lukas/fymesher/orch/handbacks
   (a dir with a handbacks/ subdir uses it, else the dir itself; repo paths assumed under ~/ - not verified here)

## Install plan (lead)
1. B=~/orch-kit.bak-KIT10-$(date +%m%d); cp -a ~/orch-kit $B
2. for f in jev.sh jev.py ORCH-BASE.md ORCH-ECONOMY.md install.sh: cp KIT10/$f ~/orch-kit/$f.new && chmod +x (sh/py) && mv -f ~/orch-kit/$f.new ~/orch-kit/$f
3. each of the nine orch dirs: cp KIT10/jev.sh KIT10/jev.py <orch>/ (chmod +x) and KIT10/ORCH-ECONOMY.md <orch>/ORCH-ECONOMY.md. Do NOT run install.sh (it would overwrite ORCH.md/WORKER-RULES.md/config.env).
4. smoke: ~/orch-kit/jev.sh triage <any hand-back> (real call, ~0.00002 USD).
Rollback: for f in jev.sh jev.py: rm ~/orch-kit/$f and each <orch>/$f; cp $B/{ORCH-BASE.md,ORCH-ECONOMY.md,install.sh} ~/orch-kit/ ; restore <orch>/ORCH-ECONOMY.md from $B. Cache dir ~/.cache/orch-kit/jev is disposable.

## Deviations / design notes
- Criteria copied into jev.py (no import of BENCH6), identical text to decision_set D3/D4/D5; model typesafe/jev-1.14, question name = triage|failure|cost, type choice.
- Extra knobs: JEV_URL (stub), JEV_ENV_FILE, JEV_MODEL, JEV_TIMEOUT. jev.sh wraps in `timeout -s KILL 30` and runs `python3 -I -B`.
- Redaction: Bearer values, name=value for key/token/secret/password/auth names, sk-/ghp_/AKIA-like prefixes, hex >=32, base64-ish >=40. Heuristic, not proof.
- Contradiction rule: first STATUS/VERDICT is DONE/PASS and a later line starting `g<N>` has `exit <non-zero>`. Hand-backs saying "red on the live file, exit 1" on a g-line would flag as contradiction (false positive possible).
- Label map: PARTIAL/CONFLICT/BLOCKER(S)/NEEDS REVIEW -> needs_review first, then BLOCKED, FAIL, DONE|PASS. Files without STATUS/VERDICT are skipped and counted.
- Cache stores the raw response; a hit reports cost 0.

## Open questions
- ORCH-BASE.md ships to repos as ORCH.md only via install.sh; per brief repos' ORCH.md is untouched, so the new WAKE RULE lines reach a repo only at its next full install. Recommend: do that per repo when convenient.
- Real repo orch paths (charlab etc.) not verified.

## NOT covered
Real API behaviour (response field names taken from the doc example and bench parser), the 24/24 accuracy claim, the watcher gate (not wired), validate_handbacks on real hand-backs, concurrency of two writers on one cache key (atomic rename used, untested).
