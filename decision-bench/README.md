# decision-bench: the decision points of an orchestrator as typed single decisions

A lead's job cut into the points where the answer is one typed choice. No tools, no loop: one request per item.
Built to answer two questions: how good are cheap chat models at those points, and can a typed decision model (Jev)
take them over.

## The five decision points (`decision_set.py`)

| point | items | question | options |
|---|---:|---|---|
| D1 | 9 | the lead's first action in the nine lead-bench situations, and a yes/no on asking the owner now | nine actions |
| D2 | 24 | the watcher's gate on a digest | wake, sleep, urgent |
| D3 | 24 | triage of a hand-back excerpt | pass, fail, blocked, needs_review |
| D4 | 24 | the class of a lane failure before a redispatch (the five modes of arXiv 2608.05263 plus none) | tool_fault, ambiguous_delegation, context_pollution, conflicting_outputs, premature_action, none |
| D5 | 24 | the cost class of a brief's first lines | cheap, medium, expensive |

Every item carries its correct key in one place; the criteria never contain the situation's id. The items were
written by one worker lane and are synthetic: that matters, see `../results/jev/README.md`.

## Runners (`decision_bench.py`)

```bash
python3 decision_bench.py jev --model typesafe/jev-1.14 --logdir out   # the Decisions API; JEV_MODEL may also be typesafe/jev-1.13
python3 decision_bench.py llm --provider zai-coding2 -m glm-5.3-flash --logdir out   # a Hermes one-shot, one key per answer
python3 decision_bench.py agy --model gemini-helium --effort low --point D1 --logdir out   # plain agy -p
python3 decision_bench.py score out                                     # per point: accuracy, confusions, calibration, cost, latency
python3 test_decision_bench.py                                          # offline
```

`--point D1..D5` limits a run to one decision point. Keys come from the environment.

## The installed tool (`jev-wiring/`)

`jev.sh triage | failure | cost` is the same three decisions as a kit command: one line of output, exit 0 always
(fail-open: `unknown (...)`), cached by request hash, with a redaction of secret-looking values in front. For
triage, pass spares the read only from confidence 0.6 (`JEV_FLOOR`); below that the line ends in `READ_IT`.
`validate_handbacks.py` runs the triage over a directory of real hand-backs and compares with their status lines.
`test_jev.sh` is the offline test (77 checks; a loopback stub stands in for the API). The tool was built by Claude
Sonnet lanes and reviewed twice by GLM-5.4; the reviews are in `../ledger/`.

## Results

Every run and its reading: `../results/jev/README.md`. The summary in the repository's root README, tables 6 and 7.
