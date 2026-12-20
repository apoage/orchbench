# OrchestrationBench: how we ran the published benchmark

OrchestrationBench (Kakao, ICLR 2026) is theirs: the paper is arXiv 2608.05263 and the code and data are at
https://github.com/kakao/OrchestrationBench (Apache-2.0). This directory holds only what we added to run it on our
models through OpenRouter. Nothing of their tree is copied here.

## Our files

| file | what it is |
|---|---|
| `orch_kit_run.py` | our runner: a stratified sample of N scenarios from the English set, our models as the system under test, one judge model given as an argument, a report with planning, call-or-reject and function-call scores |
| `openrouter_provider.py` | a provider that speaks the OpenRouter chat-completions API |
| `config/openrouter.yaml` | the provider and model configuration the runner loads |
| `upstream-changes.patch` | nine added lines in three upstream files (the model factory and the loaders) so the runner can inject our provider |
| `ORCH-KIT.md` | the lane's notes on the run and its limits |

## Reproduce

```bash
git clone https://github.com/kakao/OrchestrationBench && cd OrchestrationBench
git checkout f3596dadffad5eebf5abb281e51e5a239cfbd131      # the commit we ran against
git apply <this directory>/upstream-changes.patch
cp <this directory>/{orch_kit_run.py,openrouter_provider.py} .
mkdir -p config && cp <this directory>/config/openrouter.yaml config/
uv sync --frozen --no-dev
export OPENROUTER_API_KEY=...                               # never commit it
uv run --no-sync python orch_kit_run.py --list-sample --limit 16 --seed 42
uv run --no-sync python orch_kit_run.py --dry-run --models gemini-helium,mistral-large-4-0 --limit 16 --seed 42
uv run --no-sync python orch_kit_run.py --models gemini-helium,mistral-large-4-0 --limit 16 --seed 42 --judge z-ai/glm-5.4
```

`--limit` is the number of scenarios, `--seed` fixes the stratified sample, `--judge` names the judge model with its
OpenRouter prefix; `--models` takes the model ids of the configuration.

## What we ran and found

16 stratified scenarios from the English set, judge GLM-5.4, one run per model. The reports are in
`../results/orchestrationbench/` (three runs with a report; the others are launch records).

| model | planning | call-or-reject | function call | input read | cost |
|---|---:|---:|---:|---:|---:|
| Gemini Helium | 91.6 | 95.3 | 90.0 | 728k / 147k out | $1.79 |
| Mistral Large 4 | 83.4 | 92.3 | 79.0 | 740k / 178k out | $0.87 |
| GLM-5.4 | 79.9 | 83.4 | 56.3 | | |
| DeepSeek V4.1 Flash | 75.9 | 85.3 | 86.0 | | |
| Claude Opus 4.7, their published row (222 scenarios, their judge) | 83.4 | 80.4 | 88.4 | | |

The published row is on a different sample and judge: an indication, not a comparison. The judge is from the same
family as one candidate. One run per model.
