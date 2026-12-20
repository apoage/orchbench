# Jev: every measurement we made

Jev is a typed decision model (TypeSafe, "System One"): given an application state and a typed question it returns
one choice out of the described options, with calibrated probabilities, instead of text. On OpenRouter it runs on
the Decisions API (`POST https://openrouter.ai/api/v1/decisions`), not on chat completions: input $0.042 per million
tokens, no output cost, 262k context; we measured 0.26 s median per item. It is not covered by any subscription.

The idea (the owner's): a lead does not only write prose; much of its job is a handful of typed decisions around the
LLM workers (gate, triage, failure class, cost class, first action). If a model that costs nothing makes those
decisions reliably, the LLM is left with the judgment that needs reading.

## The request we send

```json
{
  "model": "typesafe/jev-1.14",
  "state": "<the text the decision is about: the first 40 lines of a hand-back, a digest, a brief's first lines>",
  "questions": {
    "triage": {
      "type": "choice",
      "instructions": "<what to decide, in our words>",
      "criteria": {"pass": "<one line>", "fail": "<one line>", "blocked": "<one line>", "needs_review": "<one line>"}
    }
  }
}
```

The answer carries the chosen key, a probability per key, a confidence, and the cost of the call. The exact
instructions and criteria are in `decision-bench/decision_set.py` (the bench) and in
`decision-bench/jev-wiring/jev.py` (the installed tool: the triage wording there is the one that held on real
hand-backs).

## What was tested, in order

| # | test | items | result | file |
|---|---|---|---|---|
| 1 | Decision bench, synthetic, no examples: five decision points; Jev 1.14 and 1.13 against GLM-5.3 Flash (Hermes one-shot) and Gemini Helium low (agy) | 114 | Jev 1.14 106, Jev 1.13 103, GLM-5.3 Flash 93 (10 answers not a single key), Helium 39 of 42. Triage, failure class, cost class: 24 of 24 for both Jev versions. Gate: 19 and 15 of 24 (Helium 22). First action: 7 of 9 for all | `decision-bench-synthetic.jsonl` |
| 2 | The bench's triage wording on the kit's own real hand-backs | 31 | 23 of 28 DONE hand-backs flagged "needs review": real hand-backs always carry notes and expected red controls | `triage-kit-orch-first-wording.jsonl` |
| 3 | Three criteria variants on the same 31 hand-backs; the middle one twice | 31 | bench wording flags 16; "notes are not blockers" flags 5 then 3 and repeats 28 of 31 choices (the three flips sat at confidence 0.24 to 0.40); a yes/no "can the lead act on it" flags 10 | `criteria-variants-kit-orch.json` |
| 4 | The wording that held, on real hand-backs across repos (the newest 150 per repo), with the reviewed redaction in front | 635 | on the 328 with a status line: DONE/PASS -> pass 131 of 185, FAIL -> fail 109 of 123, BLOCKED -> blocked 18 of 18; never pass on a FAIL or a BLOCKED; 39 of the 131 passes below confidence 0.6; $0.047 in total | `triage-real-hand-backs.jsonl` |
| 5 | The installed tool, real calls | 4 | triage pass 0.87 and 0.68; failure class none 0.81; cost class cheap 0.56 | `installed-tool-smoke.txt` |

Hand-back file names in files 2 to 4 are replaced by a ten-character hash of the name; the verdicts, confidences
and costs are the original values.

## Reading

- **Triage, failure class and cost class: 24 of 24 each on synthetic items**, at about 0.0001 dollar per call. Failure
  class and cost class were not re-checked on real inputs: the tool annotates, it does not gate.
- **The synthetic score did not transfer unchanged.** The wording had to name the notes and the expected red controls
  of real hand-backs as non-blocking; and because low-confidence answers flip between calls, a pass spares the read
  only from confidence 0.6.
- **The failure direction is right for a triage:** on 328 real hand-backs every disagreement was "needs review"; it
  never called a FAIL or a BLOCKED hand-back a pass.
- **The watcher gate is not wired to Jev:** 19 of 24 on synthetic digests, and its misses say "sleep" where the
  answer was "wake": the wrong side for a gate. Gemini Helium at low effort scored 22 of 24 there.
- **The lead's first action stays with the lead model:** 7 of 9 for every runner.
- **A chat model asked for one key loses items to the answer format** (GLM-5.3 Flash: 10 of 114): a typed model has
  no such failure.

## Tools that produced these files

`decision-bench/decision_bench.py` (test 1), `tools/jev_triage_exp.py` (tests 2 and 3),
`tools/jev_triage_real.py` and `tools/vh_real_summary.py` (test 4), `decision-bench/jev-wiring/` (test 5 and the
installed tool). The key is read by name from the environment; none is stored.
