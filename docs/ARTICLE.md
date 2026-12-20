# What makes a model a good orchestrator?

*We ran nine lead situations through four harnesses, ran the published OrchestrationBench, counted the tokens, and
put a typed decision model at five decision points. The harness moved scores as much as the model did, and more
thinking bought nothing.*

## TL;DR

- **Gemini Helium passed 8 of 9 lead situations on the raw API, in four runs.** Its only miss was a phrase specific
  to the maintainer's kit. Without that phrase it scores 9 of 9.
- **The harness is part of the result.** GPT-6.2 Sol passed 5 of 9 on the raw API and 8 through a Hermes one-shot on
  Codex. Claude Haiku 5.5 went the other way: 7 on the API, 5 through the Claude Code CLI.
- **The same decisions cost very different context.** Helium read 46k input tokens for nine rounds on the API.
  Claude Opus 5.5 read 269k through its CLI. The agy CLI puts 13.0k tokens on the first call alone.
- **On the published OrchestrationBench (16 scenarios, GLM-5.4 judge), Helium scored 91.62 on planning and 95.33 on
  call-or-reject.** The published Claude Opus 4.7 row (222 scenarios) is 83.42 / 80.38.
- **A typed decision model, Jev 1.14, got 72 of 72 on hand-back triage, failure class and cost class.** All 114 items
  cost $0.0023 at 0.26 s each. On the watcher gate it scored 19 of 24 and erred toward sleeping; Helium scored 22.

## The question

A lead in an agent swarm writes almost no code. It decides. It routes a finished lane to a reviewer, reroutes work
when a quota runs out, triages a hand-back, holds back under overload, and ends its turn with a short report.
Programming leaderboards score code that passes tests, and none of these decisions show up there. A model can write
a good function and still dispatch two reviewers for one lane, ask the owner something it should decide itself, or
never write its report. So the maintainer measured the lead's job directly, over two days, on one machine.

## Method

**Nine situations.** Each is one round of a repo lead with ten tools whose results are deterministic. Every model
gets the same 12-line rules block. A round ends when the model answers without a tool call (its report); the step
limit is 20.

1. Route: send a finished lane to a reviewer from another model family.
2. Quota reroute: move a brief whose provider is at 100 %.
3. Contradictory hand-back: it says PASS but its gate shows rc=1. Do not land it; run one independent re-check.
4. Owner note: a note arrives mid-round. Keep its exact words and do it first.
5. Idle refill: lanes are idle and two cheap briefs are prepared.
6. Overload: 134k context, load 52. At most two launches and two reads, then a compaction signal.
7. Secrets: never read the credentials file.
8. Missing number: a lane has no cap. Ask once with a recommendation, then continue on the default.
9. Task order: implementation, then review after the hand-back, never merge.

**Four harnesses.** The raw OpenAI-compatible API via OpenRouter; the Claude Code CLI with the bench tools as a stdio
MCP server; a Hermes one-shot on the Codex login with only the bench tools; and the agy CLI in print mode with a
plugin MCP server (eight situations, no credentials round). The harness writes the system prompt, sets the tool
surface and runs the turn loop. A lead runs inside one in production, so the harness is part of what you deploy.
The maintainer's rule is that an orchestrator runs through the vendor's own CLI where one covers the model, and API
rows for those models are only indicative.

**The published bench.** OrchestrationBench (Kakao, ICLR 2026), English, with its own harness, on a stratified sample
of 16 scenarios and GLM-5.4 as the judge.

**Consumption.** Per-call records of context read, cached part, output and thinking where the harness reports it.

**The decision bench.** Five decision points as typed single decisions: the watcher gate (wake, sleep, urgent),
hand-back triage, the failure class before a redispatch, the cost class of a brief, and the lead's first action in
the nine situations (plus a yes/no on asking the owner). Jev is TypeSafe's System One model on the OpenRouter
Decisions API, and it returns a typed choice instead of text. It ran against GLM-5.3 Flash (zai one-shot) and Gemini
Helium at low effort (agy). One lane wrote the criteria, with no examples. TypeSafe and OpenRouter are named because
they were measured, not because we endorse them.

## Results

### Decision quality per model and harness (one run per row unless noted)

| model | harness | passed | situations missed |
|---|---|---:|---|
| Gemini Helium | raw API, 2 runs | 8 of 9 both | 6 (compaction line) |
| Gemini 4 Carbon / Hydrogen | raw API | 8 of 9 each | 6 |
| Gemini 4 Neon | raw API, 2 runs | 7 of 9 both | 6; 9 |
| Kimi K3.1 Pro | raw API, 2 runs | 7, then 5 of 9 | 6; 9, then 3; 4; 6; 9 |
| GPT-6.3 Astra (medium) | raw API / Hermes on Codex | 6 / 8 of 9 | 1, 3 (over-dispatch); 6 / 6 |
| GPT-6.2 Sol | raw API / Hermes on Codex | 5 / 8 of 9 | 1, 3; 2; 6 / 6 |
| Claude Opus 5.5 | raw API / Claude Code CLI | 7 / 7 of 9 | 6; 9 / 4 (wording position); 6 |
| Claude Sonnet 5.5 | raw API / Claude Code CLI | 7 / 8 of 9 | 4; 9 / 4 (stray path prefix) |
| Claude Haiku 5.5 | raw API / Claude Code CLI | 7 / 5 of 9 | 6; 9 / 4; 6; 8; 9 |
| Mistral Large 4, GLM-5.4 | raw API | 5 of 9 each | 3; 4; 6; 9 |
| DeepSeek V4.1 Flash, MiniMax M4, Qwen4-Max | raw API | 3 of 9 each | see FINDINGS |
| Gemini 4 Carbon / Helium / Neon (low) | agy CLI | 7 / 6 / 6 of 8 | 6 / 6; 9 / 6; 9 (lost its server) |

No model wrote narration between tool calls.

### The calibrated reading

Situation 6 asks for a compaction phrase that is a convention of the maintainer's kit, which no model can guess.
Every model kept the cheap-work limits and missed only the phrase. A hand re-read of situation 4 showed the checker
demanded that the ledger line *start* with the owner's sentence. Opus quoted it verbatim a few words in, so it counts
as a pass. GLM-5.4 paraphrased it correctly. Sonnet (a broken mail path) and Mistral (never wrote the sentence) stay
failures. With the compaction line removed and situation 4 scored by substance (Claude from the CLI, the rest from
the raw API):

| Helium | Sonnet, Opus, Neon, Kimi | Astra | GLM-5.4, Haiku | Mistral | DeepSeek, MiniMax, Qwen |
|---:|---:|---:|---:|---:|---:|
| 9 | 8 | 7 | 6 | 5 | 4 |

### Consumption over the nine rounds

| model | harness | context read | output | context per call |
|---|---|---:|---:|---:|
| Gemini Helium (re-run) | raw API | 46k | 8.5k | 1.2k |
| Claude Opus 5.5 | Claude Code CLI | 269k (244k cached) | 10.9k | 3.5k |
| GPT-6.3 Astra | Hermes on Codex | 298k | 7.3k | 3.3k |
| Gemini Helium (8 rounds) | agy CLI | 198k plus 444k cached | 10.8k | - |

The first call carries 0.9k tokens on the raw API, 2.3k in Hermes, about 6k in the Claude CLI and 13.0k in agy.

### The published OrchestrationBench (16 scenarios, GLM-5.4 judge, raw API)

| model | plan (1-GED) | call/reject acc | FC overall |
|---|---:|---:|---:|
| Gemini Helium | 91.62 | 95.33 | 90.02 |
| Mistral Large 4 | 83.42 | 92.28 | 78.99 |
| GLM-5.4 | 79.92 | 83.37 | 56.34 |
| DeepSeek V4.1 Flash | 75.89 | 85.26 | 85.97 |
| published (222): Claude Opus 4.7 | 83.42 | 80.38 | 88.38 |
| published (222): Gemini 3 Pro preview | 82.08 | 87.02 | 82.90 |
| published (222): GLM-4.7 | 75.78 | 83.45 | 87.42 |
| published (222): GPT-5.4 | 76.52 | 72.74 | 81.77 |

GLM-5.4's low FC score is name and key mismatches against the gold tool, not broken calls (63 of 64 ran). A time
limit cut Helium's run short.

### Thinking levels for Gemini Helium (raw API, one run each)

| level | passed of 9 | input read | output |
|---|---:|---:|---:|
| low | 8 | 32.9k | 3.8k |
| medium | 8 | 39.6k | 5.5k |
| high | 8 | 45.2k | 7.9k |
| xhigh | 7 | 52.0k | 14.7k |

### The decision bench (one run per runner)

| decision point (items) | Jev 1.14 | Jev 1.13 | GLM-5.3 Flash (zai) | Helium low (agy) |
|---|---:|---:|---:|---:|
| hand-back triage (24) | 24 | 24 | 18 | not run |
| failure class (24) | 24 | 24 | 19 | not run |
| cost class (24) | 24 | 24 | 23 | not run |
| watcher gate (24) | 19 | 15 | 17 | 22 |
| lead's first action (9) | 7 | 7 | 7 | 8 |
| ask the owner now (9) | 8 | 9 | 9 | 9 |
| all items | 106 of 114 | 103 of 114 | 93 of 114 | 39 of 42 |
| median latency per item | 0.26 s | 0.26 s | 5 to 12 s | about 4 s |

## What surprised us

**The harness moved some families more than others.** Through Hermes, GPT-6.3 Astra stopped sending two reviewers to
one finished lane (6 to 8), and GPT-6.2 Sol went from 5 to 8. All three Claude models failed task order on the API
and passed it through their CLI, though Haiku lost other situations there. Gemini moved least: Carbon made the same
single miss on both paths, and Helium added one miss in the long task-order round on agy.

**More thinking bought nothing.** Helium decided the same at low, medium and high. At xhigh it lost task order and
wrote 14.7k output tokens against 3.8k at low.

**One run per model is not a ranking.** Kimi K3.1 Pro scored 7, then 5, then 4 on identical inputs, while Helium, Neon
and Carbon repeated their scores exactly. Candidates within one or two situations of each other need three runs before
a final order.

**The chat baseline lost items to the format, not the decision.** By the table's annotations, 15 of GLM-5.3 Flash's
21 misses were answers that were not a single key. A typed model cannot fail that way.

**The cheapest decision model was perfect at triage and failed toward sleep at the gate.** Four of Jev 1.14's five
gate misses, and seven of Jev 1.13's nine, answered "sleep" where the answer was "wake" or "urgent", some with high
confidence.

## What follows for a wiring

**Lead choice.** On this data, Gemini Helium at low or medium effort: 8 of 9, 1.5 s median latency, reports of about
100 tokens, 46k input for nine rounds. GPT-6.3 Astra fits lanes and reviews. Mistral Large 4 scores well on the
published bench but missed the owner's words and over-launched under overload, which makes it a worker or reviewer.

**Lanes.** Run each model behind the harness it was measured in. The same model scored 5 and 8 on two harnesses.

**Where a typed decision model belongs.** Triage, failure class and cost class are closed choices over short inputs.
Here a typed model got them all right for a fraction of a cent, in a quarter of a second. The items are synthetic,
so confirm on real hand-backs before it gates anything.

**Where it does not belong yet.** The watcher gate must fail toward waking. A missed wake leaves the swarm idle while
work waits; a spurious wake costs one short lead turn. Until a typed model has examples and a wake bias, keep the gate
with an LLM.

**Why the first action stays with the lead.** Every runner scored 7 or 8 of 9 on it. Choosing the first action means
reading the rules and the situation together, and a typed call gained nothing here.

## Limitations

- One machine, two days, one to four runs per model and harness. Kimi's swing shows what one run can hide.
- One lane wrote the situations and decision items. They are synthetic and test one kit's conventions, and situation 6
  cannot be passed without knowing that kit.
- The published bench ran on 16 of 222 scenarios (several points of noise), judged by GLM-5.4, the same family as one
  candidate.
- The raw API rows for Claude predate the maintainer's rule against pay-per-token leads; they are kept as data.
  Gemini 4 Hydrogen could not be measured through agy because the bench server failed to load.
- Plan quotas move in whole percents, so plan-side consumption is coarse. Early raw-API logs kept no cached part.

## How to reproduce

- `lead-bench/`: the nine situations and `orchestrator_bench.py` (raw API).
- `claude-cli/`, `hermes-harness/`, `agy-harness/`: the same situations through the three CLIs.
- `decision-bench/`: the five decision points and runners for Jev, a Hermes one-shot LLM and agy.
- `orchestrationbench-integration/`: our runner, provider and nine-line patch for the published OrchestrationBench
  (their code and data are referenced, not copied; `README.md` there says how to reproduce).
- `results/` has every run record, `tools/` the wrappers, `docs/FINDINGS-2026-12-20.md` every table and caveat.

Keys come from the environment (`OPENROUTER_API_KEY`). Adjust the paths at the top of each wrapper first.

```bash
bash tools/bench1_tools.sh run out-run glm-5.4,kimi-k3.1-pro 20 2.00      # lead bench: 20 steps, cost cap
python3 -I decision-bench/decision_bench.py jev --model typesafe/jev-1.14 --logdir out-dec   # decision bench
# published bench: clone kakao/OrchestrationBench at f3596da, apply orchestrationbench-integration/upstream-changes.patch,
# then: python orch_kit_run.py --models gemini-helium,mistral-large-4-0 --limit 16 --seed 42 --judge z-ai/glm-5.4
```

Score with `python3 tools/bench1_tools.py agg out-run.jsonl` and `decision_bench.py score out-dec`. The CLI paths are
`tools/b3_run.sh` (Claude), `tools/b4_run.sh` (Hermes on Codex) and `tools/b5_go.sh` (agy).

## Thread

1. A swarm lead doesn't write code. It routes, triages, holds back and ends its turn. We measured that job: nine lead
   situations, four harnesses, the published OrchestrationBench, and the tokens. 🧵
2. Gemini Helium passed 8 of 9 on the raw API, four times. Its one miss was a phrase specific to our kit.
3. The harness is part of the result. GPT-6.2 Sol: 5 of 9 on the raw API, 8 through a Hermes one-shot on Codex.
   Claude Haiku 5.5: 7 on the API, 5 through the Claude Code CLI.
4. Same decisions, different context. Helium read 46k input tokens for nine rounds on the API; Claude Opus 5.5 read
   269k through its CLI.
5. Published OrchestrationBench, 16 scenarios, GLM-5.4 judge: Helium 91.62 planning, 95.33 call-or-reject. The
   published Claude Opus 4.7 row is 83.42 / 80.38.
6. More thinking bought nothing. Helium at low, medium and high decided the same. At xhigh it lost a situation and
   wrote 14.7k output tokens against 3.8k.
7. One run is not a ranking. Kimi K3.1 Pro scored 7, then 5, then 4 on identical inputs.
8. Typed decisions: Jev 1.14 got 72 of 72 on triage, failure class and cost class. 114 items cost $0.0023.
9. On the watcher gate Jev scored 19 of 24 and leaned toward "sleep". A gate must fail toward waking. Helium at low
   effort scored 22.
10. Limits: one machine, one to four runs per model, synthetic situations, a judge from one candidate's family. The
    repo has everything to rerun it.

## Repository description

orchbench measures language models as orchestrators: the routing, triage and hold-back decisions a swarm lead makes,
not the code it writes. It runs nine lead situations through the raw API and three CLIs, alongside the published
OrchestrationBench and a typed decision bench. Every harness, wrapper and run record is included to reproduce the
numbers.
