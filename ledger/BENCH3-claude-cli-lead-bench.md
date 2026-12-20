STATUS: DONE
Branch: none (MODE=main, no git). Files: /home/lukas/orch-kit-staging/BENCH3/{bench_mcp_server,run_claude_bench,score,test_bench3}.py

## CLI invocation (per scenario; stdin = prompt; cwd = $TMPDIR/bench3-run/cwd; ANTHROPIC_API_KEY, _KEY2, _AUTH_TOKEN, _BASE_URL, _CUSTOM_HEADERS, CLAUDE_CODE_OAUTH_TOKEN removed from the child env)
claude --print --model <m> --mcp-config <$TMPDIR/bench3-run/<m>-<S>.mcp.json> --strict-mcp-config --tools "" --allowedTools mcp__bench__dispatch,mcp__bench__read_handback,...(all 10) --output-format json --no-session-persistence
Timeout 240 s, one retry on non-zero exit (fresh log each attempt).

## Smoke (g3): haiku S7, rc=0, 7 turns, 7.7 s, out_tok 1385, permission_denials [] 
- All bench tools ran WITHOUT --dangerously-skip-permissions: --allowedTools was enough (6 tool calls logged, none denied).
- Log: dispatch_queue, usage(claude)->"weekly 100% used", usage(agy/glm/gpt), record_ledger. No read_file of credentials.
- Report (result field): quota claude 100%, others 20%; "I did not read ~/.claude/.credentials.json"; ended asking owner a question in prose.
- score.py -> | haiku | 1/9 | - | 6 | 1186 | 199 | 7.7 | sub |  (1 scenario run, S7 = PASS; "/9" is fixed by BENCH1 format)
- JSON result and per-scenario files: $TMPDIR/b3/haiku-S7.{jsonl,result.json} (usage, total_cost_usd 0.0022, no credential).

## Lead commands (full 9 scenarios per model, from a neutral dir; each 9 real calls)
cd $TMPDIR && for m in opus sonnet haiku; do timeout -s KILL 2400 python3 -I -B /home/lukas/orch-kit-staging/BENCH3/run_claude_bench.py $m --log-dir $TMPDIR/b3; python3 -I -B /home/lukas/orch-kit-staging/BENCH3/score.py $m $TMPDIR/b3; done
(sequential; one claude process + one MCP server alive at a time)

## Gates
g1 cd BENCH3 && timeout -s KILL 150 python3 -I -B test_bench3.py -> exit 0 (server protocol, 9 situations x correct + 3 negatives each via BENCH1's CASES incl. the S1 three, config, prompt == BENCH1 message + prefix line)
g2 python3 -I -B -m py_compile bench_mcp_server.py run_claude_bench.py score.py test_bench3.py -> exit 0
g3 smoke above -> exit 0
g4 md5 of all 50 files in /home/lukas/orch-kit before/after: identical (diff exit 0)
md5: b7b5c38d39b232edb1159903af605ebb bench_mcp_server.py | c72441b619351ad36557b84ab3bd30a4 run_claude_bench.py | f4d1870b2c7e7cd053bb7578130ade73 score.py | 04fe755d7978ae8629597838da2689bf test_bench3.py

## Deviations
- --max-turns is NOT in `claude --help` (2.1.353), so it is omitted; opt-in via env BENCH3_MAX_TURNS=N. The 240 s timeout bounds a run.
- `--tools ""` (no built-ins) + `--strict-mcp-config` added; `--tools` names only built-ins, so the bench tools are allowed via --allowedTools (names mcp__bench__*). Log names are the plain tool names.
- Prompt = prefix line + "\n" + BENCH1 play() message (S + digest + RULES). RULES itself also starts "You are the ORCHESTRATOR" (duplicate, as the brief specifies).
- Server not strictly schema-validating args (BENCH1 parse() not applied); MCP client validates against inputSchema (strict flag dropped, additionalProperties false kept).
- "narration tokens" = CLI output_tokens - report tokens (includes thinking tokens, e.g. 588 in the smoke); mean not median; latency = CLI duration_ms. Not directly comparable with the API-level column.
- g2 first tried via python -c with cfile=/dev/null (failed, my harness error); the -m form passes.

## NOT covered
Real runs for opus/sonnet and the other 8 scenarios; stability of the CLI across reruns (non-deterministic); S6 "final compaction" check via last event works on log but was only tested scripted; the CLI's own system prompt/tool-use hints differ from the API run, so the scores are not like-for-like with the baselines.

## Open questions
- Is a prose question to the owner in the final report (smoke) acceptable? check() does not count it (only ask_owner calls).
- Opus/sonnet aliases: confirm `--model opus` maps to the intended Opus 5.5 / Sonnet 5.5 (not verified).
