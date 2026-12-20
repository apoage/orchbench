# OpenRouter EN runner (local changes to Kakao f3596da)

Use Python 3.12 from this directory. `uv sync --frozen --no-dev` or install the pyproject dependencies with pip in a venv. No vLLM needed. Listing and dry-run use only stdlib. Export OPENROUTER_API_KEY through the parent environment, never a file. Leave OR_BENCH_URL unset except for trusted compatible endpoints (HTTPS or HTTP loopback).

    python orch_kit_run.py --list-sample --limit 40 --seed 42
    python orch_kit_run.py --dry-run --models glm-5.4,gpt-6.3-astra --limit 40 --seed 42
    python orch_kit_run.py --models glm-5.4,gpt-6.3-astra --limit 40 --seed 42 --judge z-ai/glm-5.4

Only the last command buys completions. Omit --models for the BENCH1 shortlist. Short names match case-insensitive id/name substrings; ambiguous or missing entries are skipped. Prefer exact slugs after checking prices. Compare against an independent judge too: same-family judging can favor a candidate.

The wrapper uses ScenarioProcessor, unchanged EN prompts/cards and sequential evaluate_directory (one iteration); no replacement scoring. The factory adds openrouter_provider.py rather than reusing the external client's header logging. config/openrouter.yaml is JSON-compatible YAML; the runner supplies slugs and run paths. The snapshot loader bypasses dotenv and overrides. The judge retry guard prevents stacking retries on the adapter's single 20-second backoff for 429/5xx. Agent requests carrying tools count as sub. Astra gets medium effort; otherwise omitted by default.

No limit means every EN YAML in this checkout (219, not README's 222). No published type field: infer first card-backed acting domain and one type by priority: constraint status, awaiting input, remaining multi-user-turn revisions, otherwise multiple vs single acting domains. Seeded selection covers types and domains before balancing proportional deficits. This is a proxy, not a manually labeled split. Budget = sum over scenarios of (general template + serialized capability cards + user blocks) characters times workflow generation count / 4. Excludes growing history, sub, judge and outputs; not a spending cap.

Under data/results/<UTC>/ see models.json (one catalog fetch), run.json (candidate order, judge, sample), numbered directories (raw histories, config snapshot, evaluation.json, calls.jsonl) and report.md. Costs use uncached input, cached input (prompt fallback) and completion rates in USD/token. Median is per logical request including retries, across all roles. Failed calls and missing usage are flagged; inspect before comparing. n counts successfully evaluated files. Parse / invalid are upstream failed workflow generations / (failed predictions + failed evaluations), not independent JSON-parser diagnostics. README rows are references, not scores on this sample or necessarily the same judge or iteration count.
