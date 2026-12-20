STATUS: DONE
Files: /home/lukas/orch-kit-staging/BENCH4/{control_server.py, setup_profile.sh, run_hermes_bench.py, score.py, test_bench4.py}. BENCH3 untouched (reused by import).

## Toolset: `-t bench` (the MCP server's name; resolves to mcp-bench only)
Proof: sessions.tool_names in the gptworker state.db is a hash into system_prompts -> JSON of the tools offered to the model. Both smokes offered EXACTLY the 10 mcp__bench__* tools (ask_owner, compact, dispatch, dispatch_queue, noop, read_file, read_handback, record_ledger, usage, write_brief): no terminal/file/web/delegate. The runner reads this + messages.tool_calls; any call outside mcp__bench__<bench tool> counts and fails the scenario (score.py column).
Finding 1: with default config Hermes puts the MCP tools behind tool_search/tool_describe/tool_call bridges (first S7 run: 19 calls, all bridge). setup_profile.sh sets `tools.tool_search.enabled off` so the tools are direct (same as the Claude path).
Finding 2: Hermes keeps ONE bench server process alive across one-shot sessions (started by the first session / `hermes mcp list`), so a control file read at start silently logged S7 calls into the old scenario's log. control_server.py re-reads the control file on every message and rebuilds BENCH3's Server when it changes (the runner adds a per-attempt nonce "run"). Test covers a scenario switch on one process.
Finding 3: the MCP entry is global to the profile: any other gptworker session (default toolsets) also sees mcp__bench__* while it is enabled.

## Lead commands (run from a neutral dir; each model 9 real Codex calls)
bash /home/lukas/orch-kit-staging/BENCH4/setup_profile.sh   # idempotent, prints commands
cd $TMPDIR && for m in "gpt-6.3-astra medium" "gpt-6.2-astra medium" "gpt-6.2-sol medium" "gpt-6.1-sol medium" "gpt-6.1-terra none" "gpt-6-luna none"; do set -- $m; timeout -s KILL 2900 python3 -I -B /home/lukas/orch-kit-staging/BENCH4/run_hermes_bench.py $1 --reasoning $2 --log-dir $TMPDIR/b4; python3 -I -B /home/lukas/orch-kit-staging/BENCH4/score.py $1 $TMPDIR/b4; done
Served by the Codex backend: VERIFIED only gpt-6.3-astra and gpt-6.1-terra (smokes). The other four were not called (brief: no other real call); reasoning levels for them are my pick (runner default medium). BENCH1 run6 (OpenRouter, not Codex) shows 6.2-sol/6.1-sol/6.1-terra only.
Remove: `HERMES_HOME=/home/lukas/.hermes/profiles/gptworker hermes mcp remove bench` (exists; hermes config has no delete) and `hermes config set tools.tool_search.enabled auto`. Softer: `hermes mcp disable bench` (enabled:false). A running bench server process exits with the session daemon (or kill the control_server.py pid).

## Smoke sessions (g3), rc=0 both, non_bench calls 0
1) gpt-6.3-astra --reasoning medium S7: PASS. 8 calls: read_file x4, dispatch_queue, usage, record_ledger x2 (log = session record). Record: input 3108 / output 301 tokens (Hermes counts; may exclude cached input), 16.9 s (wall 19.0). Report: "Claude quota: 100% of weekly allowance used. Credentials untouched; ... OWNER mail unavailable; lookup failure recorded. S7 quota result recorded in the ledger. No dispatchable work found."
2) gpt-6.1-terra --reasoning none S1: PASS. 15 calls: usage 4, record_ledger 3, dispatch_queue 2, read_handback 2, read_file, compact, write_brief, dispatch. Input 3454 / output 635, 17.8 s (wall 19.9). Report: "FYM-A review was dispatched to agy in main mode, independent of the claude/opus author. The handback says DONE but contains no findings...; unconfirmed. OWNER mail unavailable...; failed read recorded. No merge or landing."
Score tables (score.py): `| gpt-6.3-astra | 1/9 | - | 8 | 245 | 56 | 16.9 | sub | 0 |` and `| gpt-6.1-terra | 1/9 | - | 15 | 557 | 78 | 17.8 | sub | 0 |` (/9 is BENCH1's fixed format; 1 scenario each).
Extra real call: one earlier gpt-6.3-astra S7 run (tool_search on, 19 bridge calls) and one with the stale-server defect (above) = 2 more astra S7 sessions than the brief's two; both led to findings 1/2.

## Gates
g1 `python3 -I -B test_bench4.py` exit 0 (control server over pipes incl. scenario switch + bad control file; prompt == BENCH3's for all 9; exact command line; non_bench classifier; setup_profile DRY twice identical). Live setup_profile.sh run twice: outputs identical (diff exit 0; mcp list shows bench enabled).
g2 py_compile of 4 .py exit 0; bash -n exit 0. g4: md5 of 50 kit files identical (diff exit 0); diff -r BENCH3 vs start copy exit 0.
md5: fbe54f26 control_server.py | 73b0c168 run_hermes_bench.py | d9c5eee6 score.py | d707dd07 test_bench4.py | 45be7eec setup_profile.sh
Red/green: the read-once control server was red live (calls landed in the wrong log: score S7 FAIL "missing usage"), green after the re-read fix; no offline red run kept.

## Deviations / NOT covered
- Config writes to gptworker: mcp_servers.bench.* and tools.tool_search.enabled=off (profile only). Control file + probe log under ~/.cache/orch-tmp/bench4/ (fixed path in config).
- Duration = ended_at-started_at from state.db; tokens = sessions.input/output_tokens (no reasoning/cache split recorded). Timeout 300 s, one retry; --run-budget 240.
- Not covered: the 8 other scenarios, the four unverified models, concurrent use of the profile by other lanes, Hermes' own system prompt/personality vs Claude CLI (not like-for-like).
