STATUS: DONE
Offline integration staged at /home/lukas/orch-kit-staging/BENCH2/ob only. Branch -; copied HEAD f3596dadffad5eebf5abb281e51e5a239cfbd131, no commit/install. LICENSE and NOTICE.md retained. No real network, model, key or login.
Upstream provided EN cards/scenarios, prompts, ScenarioProcessor, ModelFactory, token callbacks, semantic judge, DAG/FC metrics and evaluate_directory. Reused scoring unchanged. Existing opensource client debug-logs headers, so not used.
Added ob/config/openrouter.yaml (8 lines), ob/openrouter_provider.py (111: env-only auth, timeout/retry, cache billing, per-role JSONL), ob/orch_kit_run.py (219: sample, resolution, generation, evaluation, report), ob/ORCH-KIT.md (15), test_ob_run.py (107), check.py (25, audit).
Changed ob/src/utils/model_factory.py:25,55-57 for dispatch, config_loader.py:50-52 bypass dotenv for runner snapshot, evaluation/eval_utils.py:634-635 prevent duplicate judge retries. Upstream delta +9/-1 tracked lines.
Deviation/open: git lists 219 EN files, not README's 222. Default runs all 219; no duplication. Need a different upstream revision to reach 222? No explicit type labels: first card-backed acting domain; constraint > clarification > remaining multi-turn revisions > multi/single-domain. Inferred strata, not author labels.
N=40 seed 42: all 17 domains; 22 clarification, 9 multi, 4 revision, 3 single, 2 constraint. 2,363,745 template+card+user chars; 66 plans; sum(chars_i × plans_i)=3,907,799 / 4 ≈ 976,950 planning input tokens/model, ~24,424/scenario. Excludes sub, judge, growing history and outputs. A judge from the same family as a candidate can favour it.
Lead setup (not run): cd /home/lukas/orch-kit-staging/BENCH2/ob ; use Python 3.12 venv with python -m pip install . OR uv sync --frozen --no-dev then activate .venv. uv optional, no vLLM. Supply OPENROUTER_API_KEY via environment only; leave OR_BENCH_URL unset for production.
Dependencies: listing/dry-run stdlib; real run pyproject.toml:21-52 (aiohttp fastapi openai anthropic google-generativeai google-genai pydantic pydantic-settings pyyaml uvicorn[standard] loguru typer rich pandas matplotlib seaborn plotly jinja2 tenacity asyncio-throttle gspread networkx httpx boto3 botocore scipy ruamel.yaml huggingface-hub omegaconf).
Lead commands from ob (BENCH1 shortlist; check unknown/ambiguous skips and prices before paid run):
MODELS=opus-5-5,sonnet-5-5,gpt-6.3-astra,gemini-4-neon,gemini-helium,glm-5.4,kimi-k3.1,deepseek-v4.1-flash,minimax-m4,mistral-large,qwen4-max,grok-4.7
python orch_kit_run.py --dry-run --models "$MODELS" --limit 40 --seed 42 --judge z-ai/glm-5.4
python orch_kit_run.py --models "$MODELS" --limit 40 --seed 42 --judge z-ai/glm-5.4
Outputs: data/results/<UTC>/run.json, models.json, report.md, <index>/{calls.jsonl,raw/,openrouter-run.json,evaluation.json}. One iteration. Errors use upstream failed workflow / failed prediction + failed evaluation counts. Review failed/unmetered calls before comparison.
Gates from staging root; every command prefixed timeout -s KILL 150 timeout -s KILL 60 (g3 also GIT_OPTIONAL_LOCKS=0 before timeout).
g1 python3 -I -B BENCH2/test_ob_run.py → 1 before implementation (ModuleNotFoundError: No module named 'orch_kit_run'); final 0, 2 tests OK. Injected HTTP stub; dry-run 1 catalog GET, 0 chats. Header-only fake key, all files scanned, cached-cost and retry checks, fixture report, reproducible strata.
g2 python3 -I -B -m py_compile BENCH2/check.py BENCH2/test_ob_run.py BENCH2/ob/openrouter_provider.py BENCH2/ob/orch_kit_run.py BENCH2/ob/src/utils/config_loader.py BENCH2/ob/src/utils/model_factory.py BENCH2/ob/src/utils/evaluation/eval_utils.py → 0
g3 git -C BENCH1/upstream status --porcelain → 0 empty
g4 python3 -I -B BENCH2/check.py before → 0 (initial baseline version before integration edits); python3 -I -B BENCH2/check.py → 0; cmp BENCH2/before BENCH2/after → 0, all 48 live file md5s identical.
/usr/bin/python3 -I -B BENCH2/check.py --yaml → 0; PyYAML cross-checked all 317 planning steps and parsed both base configs.
python3 -B BENCH2/ob/orch_kit_run.py --list-sample --limit 40 --seed 42 → 0; git -C BENCH2/ob diff --check → 0.
git -C BENCH1/upstream ls-files -- 'data/EN/scenario_data/*' > BENCH2/en-files → 0; wc -l BENCH2/en-files → 0 (219).
NOT CHECKED: upstream evaluation fixture (python3 3.14 lacks yaml/loguru/networkx/scipy; /usr/bin/python3 lacks loguru/openai/networkx); paid end-to-end, live resolutions and prices intentionally untested. Unattended guard blocked heredoc and execute_code probes before execution; used named check.py, no -c/-e. No live install or rollback applicable.
MD5 (relative BENCH2; authored/modified files and audit outputs):
1f10e36c411a0ced5690401e8d9c8a3b  before, after
8112d0bbaaa053964f569c9304dd19c4  en-files
18b1eebd83e0926480478a467546f0a0  check.py
42c34e03c304f9fa594460807a1bdd91  test_ob_run.py
08944e85f419c88405097ffbfbde2b03  ob/ORCH-KIT.md
5af6dfbcdeb8460275850171d10e9333  ob/config/openrouter.yaml
ed8d1dac3629e62f0c7df4eb3272ca65  ob/openrouter_provider.py
2fce74c76d68e789bb8d1e942a370d43  ob/orch_kit_run.py
301d39545c65ca74376c18b84d4d338b  ob/src/utils/config_loader.py
36d92f204c893b43a222f25e91a8d2c4  ob/src/utils/model_factory.py
e742f27c4fe45e8be2206c141abc20d8  ob/src/utils/evaluation/eval_utils.py
