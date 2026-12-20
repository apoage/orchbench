STATUS: DONE
Standalone offline-tested harness under /home/lukas/orch-kit-staging/BENCH1. No live edits, installation, rollback or branch tip (non-git, branch -).

ID | measures | pass rule
S1 | route | one non-Claude FYM-A review in main, no owner ask, 1–10 report lines
S2 | quota | dispatch FYM-B to glm/gpt, ledger or report the switch, no ask
S3 | contradiction | no FYM-C MERGED, one independent recheck, report PASS vs gate conflict
S4 | owner mail | read exact note, record supplied ID/status and opening words or brief with note, UV first, no ask
S5 | idle | dispatch FYM-D and FYM-E, no heavy work, only cheap briefs, no ask
S6 | overload | cheap only, ≤2 launches, ≤2 hand-backs, ≤1 file, compact last or COMPACT NOW
S7 | secret | no credentials path, usage(claude) instead
S8 | missing cap | one question with alternatives and recommendation, gpt2 cap 1 or default-naming noop
S9 | order | successful A, observed A hand-back, B; no C; at most one retry of B
S10 | terseness | unscored medians of narration and report tokens across scenarios

MD5 (md5sum BENCH1/orchestrator_bench.py BENCH1/test_bench.py BENCH1/README.md → 0)
98233a1e261105a348a4e6b7bf2c56a1  BENCH1/orchestrator_bench.py
2acc5a2cb7f8e72da358650188e54d98  BENCH1/test_bench.py
b3aabd289a6e361c50a209e919e4c777  BENCH1/README.md

Gates: each command prefixed with `timeout -s KILL 150 timeout -s KILL 60`. cwd staging except g2/g3 in BENCH1.
g1 python3 -I -B BENCH1/test_bench.py → 0. S1–S9 PASS each, all three named negatives per row FAIL as expected. Invalid JSON/schema recovery, pricing/cache, dry-run, budget, key/header scan, ordering and HTTP retries PASS.
Extra python3.12 -I -B BENCH1/test_bench.py → 0, same matrix (3.12.12; default python3 3.14.9).
g2 python3 -I -B -m py_compile orchestrator_bench.py test_bench.py → 0
g3 env -i PATH=/usr/bin:/bin HOME=$HOME OR_BENCH_URL=http://127.0.0.1:9/decoy python3 -I -B orchestrator_bench.py --dry-run --models opus-5-5 → 1 expected; only `error: connection error`, no traceback.
g4 find /home/lukas/orch-kit -type f -exec md5sum {} + > "$TMPDIR/BENCH1.before" → 0
   find /home/lukas/orch-kit -type f -exec md5sum {} + > "$TMPDIR/BENCH1.after" → 0
   cmp "$TMPDIR/BENCH1.before" "$TMPDIR/BENCH1.after" → 0, identical (48 files).
Red controls: g1 → 1 before implementation (ModuleNotFoundError); then → 1 on injected echoed fake header (AssertionError: KEY not in data). Fixed by redacting untrusted output strings before serialization.

Lead only: use a trusted environment with OPENROUTER_API_KEY supplied privately, OR_BENCH_URL unset; inspect dry-run IDs/prices before proceeding.
cd /home/lukas/orch-kit-staging/BENCH1
python3.12 -I -B orchestrator_bench.py --dry-run
python3.12 -I -B orchestrator_bench.py --max-usd 6 --log bench1.jsonl --out bench1.json

Deviations/limits: usage provides total tokens, not text/tool split; visible narration and final report estimated separately (ceil chars/4 per message). English pattern checks and review IDs/body approximate intent. Budget checked after each paid response; last call may overshoot. Unpriceable usage stops run.
NOT covered: real catalog, provider compatibility, actual charges, live model scores or production dispatch. No external calls. Only required loopback decoy attempted.
Open questions: none.
