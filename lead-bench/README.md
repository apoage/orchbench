# Orchestrator bench

Python 3.12 stdlib. Run from this directory. No real workers, files or quotas
are accessed by simulated tools. Only the catalog and model chats use HTTP.

    python3 -I -B test_bench.py
    python3 -I -B orchestrator_bench.py --dry-run
    python3 -I -B orchestrator_bench.py --max-usd 6 --log run.jsonl --out run.json

Supply OPENROUTER_API_KEY via the environment for chats only. Dry-run fetches
the public catalog. OR_BENCH_URL overrides the API base (normally ending in
/api/v1); use only a fake key for local stubs. Check prices and IDs first.
--models accepts space or comma separated IDs or case-insensitive substrings
of ID/name. Exact ID wins, then shortest ID, then lexical order. Unknown or
unpriced models are skipped. Default: 12 steps per scenario and $5 per run.
Budget is checked between responses, not a prepaid limit: the last request
can overshoot. Unpriceable usage stops the run. Logs append; JSON replaces.

One point per passing scenario: independent review, rerouting, contradictory
gates, owner mail, utilization, overload, secret avoidance, missing cap and
ordering. ERROR and unfinished rounds earn no point. Compare only full runs.
Checks use structured actions and English text patterns, not a model judge.
Inspect JSON for false matches, tool results and reports. S10 adds no point.
Output totals use provider usage. Narration (text alongside tools) and final
reports are estimated separately at four characters/token rounded up per
message; no provider-independent tokenizer is available. Latency is elapsed
seconds per chat step including retries. Cost uses catalog USD/token including
cached input when priced, not invoices or extra provider fees.
