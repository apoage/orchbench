STATUS: PARTIAL  (offline parts DONE and green; no agy session was run, per g3 -> the live path is UNVERIFIED)
Files: /home/lukas/orch-kit-staging/BENCH5/{run_agy_bench.py, score.py, usage.py, test_bench5.py}. BENCH1-4 untouched. (A run_agy_bench.py from the stopped first run existed; I rewrote it.)

## Invocation (per scenario, cwd = $TMPDIR/bench5-run/cwd, 300 s timeout, one retry on rc!=0)
agy --print <PROMPT> --model <m> [--effort <l>] --output-format stream-json --print-timeout 240s --settings '{"toolPermission": "always-proceed", "trustedWorkspaces": ["<cwd>"]}' --mode auto
- Prompt is the VALUE of --print (as in the owner's `agy -p "..."`), not stdin: whether --print reads stdin is unknown. `--stdin` switches to stdin (untested).
- Permissions: agy changelog says always-proceed "auto-approve[s] MCP tool calls", so NO --dangerously-skip-permissions. --mode auto is my pick (no edit prompts); unverified that it does not override toolPermission. Fallback flag `--skip-permissions` (adds --dangerously-skip-permissions) = owner's open question if the smoke shows prompts/denials.
- MCP, session-local: agy 1.6.1 has NO settings key for MCP servers (binary docs: only ~/.gemini/config/mcp_config.json global, or plugin mcp_config.json). Default `--mcp-mode plugin` writes <cwd>/.agents/plugins/bench/{plugin.json,mcp_config.json} (project customization root, under $TMPDIR; docs-derived, UNTESTED) -> runs BENCH4's control_server.py. Nothing global touched. Fallback `--mcp-mode global`: `agy mcp add bench -- python -I -B control_server.py <ctl>` + `agy mcp remove bench` in finally (touches ~/.gemini/config; kit lanes must not see it; I did NOT use it). `agy mcp list` at end: no bench entry (only blender-mcp).
- agy's own tools (view_file, run_command...) are NOT removable (no allowlist flag): any call not bench-qualified counts as non_bench and FAILS the scenario. A bare `read_file` is treated as agy's own; bench tools are recognised only if the name has "bench" before the tool name (e.g. bench__usage, mcp_bench_usage). Whether plugin MCP tools get that prefix is unknown -> check the first smoke.
- stream-json shapes known only from the changelog (init / step_update{step_type} / result{usage incl cache_read_tokens, finished_reason, status}); parser is tolerant, test FIXTURE IS MY ASSUMPTION. Raw stream kept as LOGDIR/<m>-<S>.stream.jsonl so score.py can re-parse.

## Lead commands (from the owner's login shell, agy signed in; nothing run by me)
usage:   agy usage > $TMPDIR/u0.txt   (also --json if text is odd)
smoke 1: cd $TMPDIR && timeout -s KILL 400 python3 -I -B /home/lukas/orch-kit-staging/BENCH5/run_agy_bench.py gemini-helium --effort low --scenario S7 --log-dir $TMPDIR/b5 ; python3 -I -B /home/lukas/orch-kit-staging/BENCH5/score.py gemini-helium $TMPDIR/b5
smoke 2: same with gemini-4-hydrogen --effort medium --scenario S1.   Then: agy usage > u1.txt; python3 -I -B .../BENCH5/usage.py u0.txt u1.txt
Check after smoke 1: rc=0, "logged=" > 0 (bench server got calls), non_bench=0; look at $TMPDIR/b5/*.stream.jsonl; if calls=0/logged=0 -> plugin discovery failed, rerun with --mcp-mode global (and always `agy mcp list`); if permission prompts/denials -> --skip-permissions.
Full: cd $TMPDIR && for m in gemini-helium gemini-4-hydrogen gemini-4-carbon gemini-4-neon; do for e in low medium; do timeout -s KILL 2900 python3 -I -B /home/lukas/orch-kit-staging/BENCH5/run_agy_bench.py $m --effort $e --log-dir $TMPDIR/b5-$e; python3 -I -B /home/lukas/orch-kit-staging/BENCH5/score.py $m $TMPDIR/b5-$e; done; done
(sequential; `agy models` to confirm the four model ids; usage before/after each model if wanted)
`agy usage`: not run (g3). Cost of smokes: unknown. usage.py parses "label ... N%" lines, "label: N" counts, "reset" lines (text or --json); if agy prints only percentages it says so ("percent of the quota"); parser tested on invented fixtures only.

## Gates
g1 `python3 -I -B test_bench5.py` exit 0 (command line exact; parser: report/tool names/usage/non_bench incl agy-own read_file; control file == BENCH4 write_control, prompt == BENCH3 == BENCH4 for 9 scenarios; plugin files; usage.py via subprocess; score.py incl re-parse from raw stream and non-bench column). Red: same test with MODE='plan' in a copy -> exit 1.
g2 `python3 -I -B -m py_compile run_agy_bench.py score.py usage.py test_bench5.py` exit 0.
g3 no agy session run; only `agy --help`, `agy mcp --help/add --help/list`, `agy usage --help`, `strings` on the binary (settings/doc strings) and reading ~/.gemini settings key NAMES (no values printed except toolPermission/agentMode).
g4 kit md5 (50 files) identical (diff exit 0); diff -r BENCH3, BENCH4 vs start copies exit 0; agy mcp list: no bench.
md5: 2df4b5c8 run_agy_bench.py | 4f6c3631 score.py | 93c1f23e test_bench5.py | b493e9b3 usage.py

## NOT covered / open questions
- Everything live: stream-json event shape, MCP tool naming, plugin discovery in an untrusted/new cwd, whether always-proceed + --mode auto lets bench calls through, prompt via --print value for ~8 KB, token fields, `agy usage` format.
- Owner: if the settings route is denied, accept --dangerously-skip-permissions for bench runs (agy's own shell/file tools then also run unprompted; they fail the scenario but still execute in a neutral $TMPDIR cwd)?
- The owner's settings.json already has toolPermission=always-proceed (interactive default), so agy in an orchestrator lane may also run unprompted: not my scope.
