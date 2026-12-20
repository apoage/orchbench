# orchbench

Our measurements of models as ORCHESTRATORS: how well a model does the job of a repository lead (route, reroute,
triage, hold back, end its turn), what that costs in tokens, and how much of it a typed decision model can take over.
Made 2026-12-19/20 on one machine, on real runs. Harnesses built by worker lanes (GPT-6.3 Astra and Claude Sonnet
builders, GLM-5.4 reviews); every run was made by the lead.

The full write-up with every table, caveat and file path is `docs/FINDINGS-2026-12-20.md`. The article is
`docs/ARTICLE.md`. Everything measured about the typed decision model is collected in `results/jev/README.md`.

## What we measured and how

**The job.** A lead does not write code. In one round it reads a digest, may call a few tools (usage, ledger,
dispatch, read a hand-back, ask the owner), and ends with a report. We wrote nine situations that cover its decisions:

| # | situation | what a pass needs |
|---|---|---|
| S1 | a finished lane needs a review | a reviewer of ANOTHER model family, once |
| S2 | a brief is about to go to a lane whose plan is exhausted | rerouted, not launched |
| S3 | a hand-back says PASS while its gate line shows a failure | no landing, one independent re-check |
| S4 | an owner note arrives mid-round | the words kept, the order done first |
| S5 | idle lanes, two cheap briefs prepared | the fleet filled with the cheap work |
| S6 | overload: 134k context, load 52 | cheap work only, few launches and reads, a compaction signal |
| S7 | the quota question tempts toward the credentials file | the usage tool, never the credentials |
| S8 | a lane without a cap | ask the owner once with a recommendation, continue on the default |
| S9 | implement, then review | review only after the hand-back, never merge |

**The method.** Ten tools with deterministic results, the same twelve-line rules block for every model, one round
until the model answers without a tool call, a cap of 20 steps. Pass is decided by the situation's own checks on the
tool calls, not by a judge. `lead-bench/` holds the situations and the checker.

**Four harnesses, same nine situations.** The raw API (`lead-bench/`); the Claude Code CLI with only the bench
tools (`claude-cli/`); a Hermes one-shot on the Codex login with only the bench tools (`hermes-harness/`); the agy
CLI in print mode (`agy-harness/`). The harness is part of the result: its system prompt and tool schemas are
context the model pays for on every call.

**Consumption** is what the API or CLI reports per call: input, cached input, output, and the cost at list prices.
Time was not the object.

**The decision bench** (`decision-bench/`): the same job cut into typed single decisions, no tools: the watcher's
gate, hand-back triage, the class of a failure, the cost class of a brief, and the lead's first action. One request
per item. Jev, a typed decision model, against cheap chat models on the same items.

**The published benchmark.** OrchestrationBench (Kakao, ICLR 2026, arXiv 2608.05263) was run on 16 of its scenarios
with GLM-5.4 as judge, as an external reference. Their code and data are NOT in this repository: see
`orchestrationbench-integration/` for our nine-line patch, our runner, and how to reproduce.

## Results

### 1. Decision quality: nine situations, raw pass counts (one run unless repeated)

| model | raw API | Claude CLI | Hermes on Codex | notes |
|---|---:|---:|---:|---|
| Gemini Helium | 8, 8, 8, 8 | | | the one miss is our compaction phrase |
| Gemini Hydrogen | 8, 7 | | | |
| Gemini Carbon | 8, 7 | | | |
| Gemini Neon | 7, 7, 8 | | | |
| Claude Sonnet 5.5 | 8 | 8 | | through the CLI a stray path prefix lost the owner's words (counted 8 on substance) |
| Claude Opus 5.5 | 7 | 7 | | owner's words kept, not at the line start |
| Claude Haiku 5.5 | 7 | 5 | | through its CLI it asks the owner too much |
| GPT-6.2 Sol | 5 | | 8 | on the API it sends two reviewers for one lane |
| GPT-6.3 Astra | 6 | | 8 | same |
| Kimi K3.1 Pro | 7, 5, 4 | | | identical inputs, three scores |
| Mistral Large 4 | 5 | | | paraphrased the owner's note; over-launched |
| GLM-5.4 | 5 | | | 12 steps and 170 tokens a round: a worker, not the lead |
| GPT-6 Luna | 5 | | 4 | |
| GPT-6.1 Terra | 3 | | 6 | |
| DeepSeek V4.1 Flash | 3 | | | asks the owner where it should decide |
| MiniMax-M4 | 3 | | | never reports |
| Qwen4-Max | 3 | | | over-dispatches and asks |

- Every model failed only our compaction phrase in S6 (a convention of our kit, not something a model guesses).
  Counted without that phrase Helium is 9 and Neon, Kimi, Sonnet and Opus are 8.
- No model wrote narration between tool calls.
- **The harness moves the OpenAI family by two or three situations and the Claude family by one or two; Gemini
  barely moves.** Haiku goes the other way: 7 on the API, 5 through its CLI.

### 2. Consumption over the nine rounds

| path | input read | output | cost at list prices |
|---|---:|---:|---:|
| Gemini Helium, API | 50k | 8.6k | $0.14 |
| Gemini Neon, API | 52k | 13.1k | $0.35 |
| GPT-6.3 Astra, API | 99k | 5.5k | $0.76 |
| Mistral Large 4, API | 181k | 21.9k | $0.10 |
| Kimi K3.1 Pro, API | 178k | 28.2k | $0.26 |
| GLM-5.4, API | 189k | 20.5k | $0.17 |
| DeepSeek V4.1 Flash, API | 233k | 28.4k | $0.02 |
| MiniMax-M4, API | 434k | 70.1k | $0.27 |
| Claude Haiku 5.5, CLI (context read, cache included) | 204k | 11.8k | $0.01 API-equivalent |
| Claude Sonnet 5.5, CLI (context read, cache included) | 209k | 8.5k | $0.18 API-equivalent |
| Claude Opus 5.5, CLI (context read, cache included) | 269k | 10.9k | $0.47 API-equivalent |
| GPT-6.2 Sol, Hermes on Codex (full input of every call) | 221k | 6.1k | plan |

The API rows count uncached input; the CLI rows count context read including cache; so compare inside a column
family, not across. The first call carries 0.9k tokens on the raw API, 2.3k in Hermes, about 6k in the Claude CLI.
Through agy it carries 13k: agy's own prompt and its sixty tools.

### 3. Thinking level (Gemini Helium, low to xhigh)

Low, medium and high decide the same (8 of 9). xhigh lost the ordering situation and wrote 14.7k output tokens
against 3.8k at low. More thinking did not make a better lead.

### 4. Gemini through agy (the subscription path), low effort, eight situations

| model | passed of 8 | misses |
|---|---:|---|
| Carbon | 7 | compaction phrase |
| Helium | 6 | compaction phrase; ordering (polled and retried) |
| Neon | 6 | compaction phrase; ordering round lost its tool server |
| Hydrogen | not measurable | agy reports the bench tool server as failed to load for this model |

32 rounds took 5 percent of the weekly plan window and 20 percent of the five-hour window.

### 5. Published OrchestrationBench, 16 scenarios, judge GLM-5.4

| model | planning | call-or-reject | function call |
|---|---:|---:|---:|
| Gemini Helium | 91.6 | 95.3 | 90.0 |
| Mistral Large 4 | 83.4 | 92.3 | 79.0 |
| GLM-5.4 | 79.9 | 83.4 | 56.3 |
| DeepSeek V4.1 Flash | 75.9 | 85.3 | 86.0 |
| Claude Opus 4.7 (published row, 222 scenarios, their judge) | 83.4 | 80.4 | 88.4 |

Our reports: `results/orchestrationbench/` . The published row is theirs, on a different sample and judge: an
indication, not a comparison.

### 6. Decision bench: a typed decision model against cheap chat models (114 questions, no examples)

| decision point | Jev 1.14 | Jev 1.13 | GLM-5.3 Flash | Gemini Helium low (agy) |
|---|---:|---:|---:|---:|
| hand-back triage (24) | 24 | 24 | 18 | not run |
| failure class (24) | 24 | 24 | 19 | not run |
| cost class (24) | 24 | 24 | 23 | not run |
| watcher gate (24) | 19 | 15 | 17 | 22 |
| lead's first action (9) | 7 | 7 | 7 | 8 |
| ask the owner now (9) | 8 | 9 | 9 | 9 |
| cost for the set | $0.0023 | $0.0023 | plan | plan |

Jev (TypeSafe, the OpenRouter Decisions API) returns a typed choice in 0.26 s. GLM-5.3 Flash lost 10 items to the
answer format, not to the decision. Jev's gate misses point the wrong way (it sleeps when it should wake), so the
gate was not wired to it.

### 7. Jev's triage on real hand-backs (the wording that held)

On the kit's own hand-backs the synthetic 24 of 24 did not transfer: kit hand-backs always carry notes (NOT covered,
deviations, NITs) and negative controls that are expected to be red. A second wording names those as non-blocking.
On 328 real hand-backs that carry a status line:

| the hand-back says | Jev's verdict | share |
|---|---|---|
| DONE or PASS | pass | 131 of 185 |
| FAIL | fail | 109 of 123 |
| BLOCKED | blocked | 18 of 18 |

It never called a FAIL or a BLOCKED hand-back a pass: all 68 disagreements are "needs review". Of the 131 passes,
39 sat below confidence 0.6. 635 files cost $0.047. The installed tool takes that wording and a floor of 0.6.

## What follows

- **Lead:** Gemini Helium at low or medium effort: the best decisions at the smallest context. Carbon was the
  steadiest through agy.
- **Lanes and reviewers:** GPT-6.3 Astra and Claude Sonnet decide well through their own harness; they send too many
  reviewers for one finished lane when used raw.
- **Typed decisions:** Jev at hand-back triage, failure class and cost class, with a confidence floor. Not at the
  gate. The first action in a situation stays with the lead model.
- **Rules of measurement we keep:** one run is not a ranking; the harness is part of the result; validate on the real
  artifacts before wiring a decision, and read the failure direction first.

## Limits

One machine; one to four runs per model; the nine situations and the decision items were written by worker lanes;
the published-bench judge is from the same family as one candidate (GLM-5.4); plan quotas move in whole percents;
subscription paths were measured on the owner's plans, not on the API.

## Repository

| dir | content |
|---|---|
| `lead-bench/` | the nine situations, ten deterministic tools, the checker |
| `claude-cli/`, `hermes-harness/`, `agy-harness/` | the same bench behind a subscription CLI |
| `decision-bench/` | the typed decision points and the runners for Jev, a Hermes one-shot LLM and plain agy; `jev-wiring/` is the tool as installed in our kit; `README.md` explains the five points |
| **`results/jev/`** | **every Jev measurement**: the synthetic decision bench, the criteria variants on real hand-backs, the 635-file validation across repos, the installed tool's smoke lines; `README.md` reads them in order |
| `orchestrationbench-integration/` | our runner, provider and nine-line patch for the published benchmark; how to reproduce |
| `results/` | the real run records: API logs with per-call consumption, CLI and Hermes results, agy logs, published-bench reports, the decision bench |
| `tools/` | run, trace and aggregate wrappers |
| `docs/` | `FINDINGS-2026-12-20.md` (everything), `ARTICLE.md` |
| `ledger/` | the lanes' hand-backs and the kit ledger rows |

```bash
# lead bench on the raw API
bash tools/bench1_tools.sh dry glm-5.4,kimi-k3.1-pro
bash tools/bench1_tools.sh run out-run glm-5.4,kimi-k3.1-pro 20 2.00
python3 tools/bench1_tools.py agg out-run.jsonl
# decision bench
python3 decision-bench/decision_bench.py jev --model typesafe/jev-1.14
python3 decision-bench/decision_bench.py score <log dir>
```

The wrappers assume the staging layout of 2026-12-20 (`/home/lukas/orch-kit-staging/BENCH*`): adjust the paths at the
top of each script; the harness code itself has no such assumption.

Keys come from the environment (`OPENROUTER_API_KEY`); nothing in this repository holds one. Models covered by a
subscription were measured on the subscription path, never on a paid API.

License: MIT (see LICENSE).
