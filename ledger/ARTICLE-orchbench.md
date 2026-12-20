# Hand-back ARTICLE-orchbench

STATUS: DONE

Artifact: /home/lukas/orchbench/docs/ARTICLE.md (untracked; nothing committed or pushed, nothing else written).
Word count: about 2400 words excluding table pipes and separators (`wc -w` gives 2696 because it counts every `|`;
2001 words outside tables and code). All ten sections from the brief are there.
Checks run: grep for home paths, user name, internal task names, plan/credit words, key patterns: none found
(the only `sk-` hit is "task-order"). Thread post lengths: 197,100,174,137,158,154,81,106,133,148 chars (all < 280).

## TL;DR bullets as written
- Gemini Helium passed 8 of 9 lead situations on the raw API, in two runs; 9 of 9 without the kit-specific phrase.
- The harness is part of the result: GPT-6.2 Sol 5 (raw API) vs 8 (Hermes on Codex); Claude Haiku 5.5 7 (API) vs 5 (CLI).
- The same decisions cost very different context: Helium 46k on the API, Opus 5.5 269k through its CLI, agy 13.0k on the first call.
- Published OrchestrationBench (16 scenarios, GLM-5.4 judge): Helium 91.62 plan / 95.33 call-or-reject; published Opus 4.7 (222) 83.42 / 80.38.
- Jev 1.14: 72 of 72 on triage, failure class, cost class; 114 items $0.0023, 0.26 s each; watcher gate 19 of 24 failing toward sleep, Helium 22.

## Thread (10 posts, full text in the article's "Thread" section)
1 the job, not code / 2 Helium 8 of 9 twice / 3 harness: Sol 5 vs 8, Haiku 7 vs 5 / 4 46k vs 269k /
5 published bench 91.62 / 95.33 vs Opus 4.7 83.42 / 80.38 / 6 thinking: xhigh lost one, 14.7k vs 3.8k output /
7 Kimi 7 then 5 / 8 Jev 72 of 72, $0.0023 / 9 gate 19 of 24 toward sleep, Helium 22 / 10 limits + reproducible.

## Could not reconcile (article uses the FINDINGS table value in each case)
1. Kimi "7, 5 and 4" (brief): FINDINGS has only 7 (section 1 table) and 5 (1e re-run). No 4 anywhere. Article says 7, then 5.
2. README headline "Opus 5.5 8 through their CLI" vs FINDINGS 1c table: Opus 7 (8 only after the 1b hand re-read).
3. README "GPT-6.3 Astra 7 on the API" vs FINDINGS section 1 / run6 tables: 6 (7 is the without-compaction count).
4. README "Hydrogen 8 and 7": FINDINGS has Hydrogen 8 (1e) and "not measurable" on agy (1g); no 7.
5. README "Helium 8 in four runs": FINDINGS has 8 in run 1, re-run, low, medium, high (five), 7 at xhigh, 6 of 8 on agy.
6. FINDINGS 1d text "Sol 6.2 went from 6 to 9" vs run6 table Sol 5 raw (6 is the without-compaction value; 9 Hermes
   without-compaction). And "harness moves OpenAI and Claude by one or two": Sol moves by 3 raw. Article states the raw numbers.
7. FINDINGS 1d "Gemini and Claude moved little between harnesses" vs 1e "Claude ... same harness swing as the OpenAI family".
   Article follows the data (Claude moved by 0 to 2).
8. FINDINGS section 3 reading "LLM baseline lost ten items to the answer format" vs the table annotations 5+4+1+4+1 = 15.
   Article uses 15 of 21 misses "by the table's annotations".
9. FINDINGS "at a fifth of a cent each" vs "$0.0023 for the set": article says $0.0023 for all 114 items.
10. FINDINGS has two sections numbered 3.

## NOT covered
- No numbers taken from results/ files (brief: README and FINDINGS only); the decision-bench reproduce command was read
  from decision_bench.py's usage docstring, since the README has none.
- Repository URL unknown; the article names the repository but gives no link.
- Per-run API dollar costs kept only for the decision-bench set ($0.0023); the account credit, top-up and plan names are left out.
- Not proofread by a second model.
