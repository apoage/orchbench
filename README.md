# orchbench

Measurements of models as ORCHESTRATORS: decision quality, tool calling and consumption on the job a repo lead does,
plus the published OrchestrationBench (Kakao, ICLR 2026) run on today's models. Built 2026-12-19/20 by worker lanes
of the `orchkit` orch (GPT-6.3 Astra and Claude Sonnet builders, GLM-5.4 reviews) and run for real by the hermes lead.

The full write-up with every table, caveat and raw-file path is `docs/FINDINGS-2026-12-20.md`. The publishable
article is `docs/ARTICLE.md` ("What makes a model a good orchestrator?").

## What is here

| dir | what | harness |
|---|---|---|
| `lead-bench/` | nine lead situations (route, quota reroute, contradictory hand-back, owner note, idle refill, overload, secrets, missing number, task order) with ten tools and deterministic tool results; `orchestrator_bench.py` | raw API, OpenAI-compatible |
| `claude-cli/` | the same situations through the Claude Code CLI with the bench tools as a stdio MCP server | Claude subscription |
| `hermes-harness/` | the same behind a Hermes one-shot session (`-t bench`: only the bench tools) | Codex subscription |
| `agy-harness/` | the same through the agy CLI in print mode (session-local plugin MCP) | Gemini plan |
| `decision-bench/` | the decision points alone as typed single decisions: watcher gate, hand-back triage, failure class, cost class, lead's first action; runners for Jev (Decisions API), a Hermes one-shot LLM and plain agy | OpenRouter Decisions API, zai, Gemini plan |
| `orchestrationbench/` | the published benchmark, vendored (`kakao/OrchestrationBench` f3596da, Apache-2.0, LICENSE and NOTICE kept) plus `config/openrouter.yaml`, `openrouter_provider.py`, `orch_kit_run.py` (sampler, judge argument, report); see `ORCH-KIT.md` there | raw API |
| `results/` | the real run records: API logs (`*.jsonl`, per-call `*.calls.jsonl`), CLI and Hermes result files, agy logs, published-bench reports | |
| `tools/` | the lead's wrappers: run, trace, aggregate, consumption tables, catalog lookups | |
| `ledger/` | the lanes' hand-backs and the kit ledger rows | |

## Headline findings (2026-12-20)

- Decision quality (nine situations, raw pass counts): Gemini Helium 8 in four runs, Hydrogen 8 and 7, Carbon 8 and 7;
  Sonnet 5.5 and Opus 5.5 8 through their CLI; GPT-6.2 Sol 8 and GPT-6.3 Astra 8 through Codex; GPT-6.3 Astra 7 on
  the API. One round (the compaction signal) is a kit convention that no model guesses; without it the Gemini models
  are 9.
- The harness moves the OpenAI and Claude families by one or two situations; Gemini barely moves.
- Consumption: Helium reads about 46k tokens for nine rounds on the API against 269k for Opus through its CLI and
  about 198k plus 444k cached through agy. The agy harness alone puts 13k on the first call.
- Published OrchestrationBench (16 scenarios, GLM-5.4 judge): Gemini Helium plans 91.6 and decides call-or-reject
  95.3; Mistral Large 4 83.4 / 92.3; GLM-5.4 79.9 / 83.4; DeepSeek V4.1 Flash 75.9 / 85.3. Published frontier for
  comparison: Opus 4.7 83.4 / 80.4.
- More thinking does not make a better lead: Helium at low, medium and high decide the same; xHigh lost a situation.
- Jev (TypeSafe, a System One decision model on the OpenRouter Decisions API): perfect on hand-back triage,
  failure class and cost class (24 of 24 each, $0.0023 for 114 decisions, 0.26 s), weaker on the watcher gate (19 of
  24, failing toward sleep) where Gemini Helium at low effort through agy scores 22 of 24. See FINDINGS section 3.

## Rules of the owner that bind these benches

- An orchestrator never runs on a paid API when a subscription covers the model: Gemini through `agy`, Claude through
  its CLI, GPT through Codex. OpenRouter is only indicative for models without a subscription.
- Never call an undocumented provider API (the kit's old Claude usage probe was removed for that reason).
- Keys come from the environment (`OPENROUTER_API_KEY` in the Hermes env file); nothing in this repo holds one.

## Running

```bash
# lead bench, raw API (from tools/): resolve and price first
bash tools/bench1_tools.sh dry glm-5.4,kimi-k3.1-pro
bash tools/bench1_tools.sh run out-run glm-5.4,kimi-k3.1-pro 20 2.00      # 20-step limit, 2 dollar cap
python3 tools/bench1_tools.py agg out-run.jsonl                             # score table
python3 tools/bench_cons.py b1 out-run.jsonl                                # consumption

# published bench (python 3.12 venv: uv sync --frozen --no-dev in orchestrationbench/)
bash tools/bench2_run.sh dry 16 mistralai/mistral-large-4-0
bash tools/bench2_run.sh seq 16 mistralai/mistral-large-4-0 z-ai/glm-5.4

# subscription paths
bash tools/b3_run.sh                                   # Claude: opus, sonnet, haiku through the CLI
bash tools/b4_run.sh                                   # OpenAI through Hermes one-shots (gptworker profile)
bash tools/b5_go.sh gemini-4-carbon low                # Gemini through plain agy (eight situations)
```

The tools assume the staging layout of 2026-12-20 (`/home/lukas/orch-kit-staging/BENCH*`); adjust the paths at the
top of each script. The harness code itself has no such assumption.
