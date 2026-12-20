"""English OrchestrationBench runner. Listing, reporting and dry runs need only Python."""
import argparse
import asyncio
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import re
from statistics import median
from typing import NamedTuple

from openrouter_provider import SETTINGS, catalog

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data/EN/scenario_data'
CARDS = DATA.parent / 'multiagent_cards'
BASE = ROOT / 'config/base_config'
DEFAULT = ('opus-5-5,sonnet-5-5,gpt-6.3-astra,gemini-4-neon,gemini-helium,glm-5.4,'
           'kimi-k3.1,deepseek-v4.1-flash,minimax-m4,mistral-large,qwen4-max,grok-4.7')


class Scenario(NamedTuple):
    id: str
    domain: str
    kind: str
    chars: int
    plans: int


def describe(path, fixed, known):
    # Index the pinned export's top-level step fields, not arbitrary YAML.
    text = path.read_text()
    domains = [d for d in re.findall(r'^  agent: (\w+)_agent$', text, re.M) if d in known]
    users = re.findall(r'^  agent: user\n.*?\n  data:\n(.*?)(?=^- workflow_id:|\Z)', text, re.M | re.S)
    plans = len(re.findall(r'''^    content: ["']?workflow_''', text, re.M))
    if not domains or not plans or not users:
        raise ValueError(f'Unexpected EN format: {path}')
    if 'TOOL_CONSTRAINT_VIOLATION' in text:
        kind = 'constraint violation'
    elif 'AWAITING_USER_INPUT' in text:
        kind = 'clarification'
    elif len(users) > 1:
        kind = 'dynamic revision'
    else:
        kind = 'multi-domain' if len(set(domains)) > 1 else 'single-domain'
    return Scenario(path.stem, domains[0], kind, fixed + sum(map(len, users)), plans)


def sample(limit, seed):
    general = (BASE/'multiagent_config.yaml').read_text().split('  general:\n')[1].split('\n  summarize:')[0]
    cards = [json.loads(p.read_text())['agent_card'] for p in CARDS.glob('*.json')]
    known = {c['agent_id'].removesuffix('_agent') for c in cards}
    fixed = len(general) + sum(len(json.dumps(c, ensure_ascii=False)) for c in cards)
    rows = [describe(p, fixed, known) for p in sorted(DATA.glob('*.yaml'))]
    if limit is None or limit >= len(rows):
        return rows
    if limit < 1:
        raise ValueError('limit must be positive')
    random.Random(seed).shuffle(rows)
    # Cover both marginals, then fill proportional deficits; seeded order breaks ties.
    totals = Counter(x for r in rows for x in (r.kind, r.domain))
    used = Counter()
    chosen = []
    n = len(rows)
    for i in range(limit):
        def priority(r):
            keys = (r.kind, r.domain)
            return (not used[r.kind], not used[r.domain],
                    sum((i+1)*totals[k]/n - used[k] for k in keys))
        row = max(rows, key=priority)
        rows.remove(row)
        used.update((row.kind, row.domain))
        chosen.append(row)
    return chosen


def resolve(names, models):
    selected = []
    for query in names.split(','):
        q = query.strip().casefold()
        if not q:
            continue
        matches = [m for m in models if q in m['id'].casefold() or q in m.get('name','').casefold()]
        if '/' in q:
            matches = [m for m in matches if m['id'].casefold() == q] or matches
        if len(matches) != 1:
            print('ambiguous' if matches else 'unknown', query, 'skipped:', ', '.join(m['id'] for m in matches))
            continue
        m = matches[0]
        print(m['id'], 'USD/token', m['pricing'])
        if m['id'] not in selected:
            selected.append(m['id'])
    return selected


def config(slug, folder, role):
    effort = SETTINGS['efforts'].get(slug.split('/')[-1].lower(), SETTINGS['reasoning_effort'])
    return dict(provider=SETTINGS['provider'], model=slug, temperature=SETTINGS['temperature'],
                reasoning_effort=effort, folder=str(folder), role=role)


async def evaluate(folder, slug, judge, rows):
    import yaml
    from src.stepwise_scenario_processor import ScenarioProcessor
    from src.evaluation import evaluate_directory, ModelFactory

    folder.mkdir()
    cfg = yaml.safe_load((BASE/'multiagent_config.yaml').read_text())
    cfg['llms'] = {'openrouter': config(slug, folder, 'main')}
    snapshot = folder/'openrouter-run.json'
    snapshot.write_text(json.dumps(cfg))
    processor = ScenarioProcessor(snapshot, CARDS, folder/'raw', 'openrouter', batch_size=1, max_retries=0)
    await processor.initialize()
    try:
        for row in rows:
            scenario, = processor.load_scenarios(str(DATA/f'{row.id}.yaml'))
            processor.history_generator.orchestration_engine.token_tracker.reset()
            histories, usage = await processor.process_scenario(scenario)
            processor.save_history(row.id, histories, usage)
    finally:
        await processor.close()
    ec = yaml.safe_load((BASE/'eval_config.yaml').read_text())
    ec.update(skip_llm_eval=False, batch_size=1, max_concurrent=1)
    ec['judge']['model'] = config(judge, folder, 'judge')
    model = await ModelFactory.create_model(ec['judge']['model'])
    tools = {t['name']: t['parameters'] for p in CARDS.glob('*.json') for t in json.loads(p.read_text())['tools']}
    try:
        await evaluate_directory(str(processor.output_dir), ec, tools, pattern='*_out.json', sequential=True,
                                 output_path=str(folder/'evaluation.json'), judge_model=model)
    finally:
        await model.close()


def metrics(stats):
    key = stats['key_metrics']
    detail = stats['score_details']
    wf, cr, fc = (detail[x+'_scores'] for x in ('workflow','call_rejection','function_call'))
    values = [key['Plan'], wf['average_structural_GED'], wf['average_component_GED'],
              key['Call Rejection Classification Accuracy'], cr['reject_decision_performance']['f1'],
              cr['fc_decision_performance']['f1'], key['FC'], fc['arguments_key_score'],
              fc['arguments_value_score_not_count_rejection'], fc['function_name_accuracy']]
    invalid = stats['failed_evaluations'] + cr.get('total_failed_generation', 0)
    return [f'{100*x:.2f}' for x in values] + [f"{stats['total_failed_workflow_generation']} / {invalid}"]


def report(run):
    meta = json.loads((run/'run.json').read_text())
    header = ('model | n scenarios | plan (1-GED) | structural | component | call/reject acc | rejection F1 | '
              'FC decision F1 | FC overall | key F1 | value F1 | name F1 | errors (parse / invalid) | '
              'tokens in / out | est. cost | median latency')
    output = [f"Judge: {meta['judge']} · EN · scores in percent · all roles included", '',
              '| '+header+' |', '|'+'---|'*16]
    notes = []
    for i, slug in enumerate(meta['models']):
        folder = run/str(i)
        file = folder/'evaluation.json'
        if not file.exists():
            continue
        stats = json.loads(file.read_text())['overall_statistics']
        calls = [json.loads(s) for s in (folder/'calls.jsonl').read_text().splitlines()]
        inc, out, usd = (sum(r[k] for r in calls) for k in ('incoming','outgoing','cost'))
        latency = median(r['seconds'] for r in calls)
        output.append('| '+' | '.join([slug, str(stats['successful_evaluations']), *metrics(stats),
                      f'{inc} / {out}', f'${usd:.6f}', f'{latency:.2f}s'])+' |')
        failed = sum(not r['ok'] for r in calls)
        missing = sum(r['ok'] and not r['metered'] for r in calls)
        if failed or missing:
            notes.append(f'{slug}: {failed} failed calls, {missing} unmetered; check raw results.')
    output.extend(['', *notes, '', 'README reference (published runs, not this sample): EN plan / call-reject / FC; bilingual average.', ''])
    for line in (ROOT/'README.md').read_text().splitlines():
        cells = [x.strip().replace('**','') for x in line.strip('|').split('|')]
        if len(cells) == 11 and cells[2].replace('.','').isdigit():
            output.append(f'- {cells[1]}: {cells[6]} / {cells[8]} / {cells[10]}; {cells[2]}')
    text = '\n'.join(output)+'\n'
    (run/'report.md').write_text(text)
    return text


def main(argv=None, root=ROOT/'data/results'):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models', default=DEFAULT)
    parser.add_argument('--judge', default=SETTINGS['judge'])
    parser.add_argument('--limit', type=int)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--list-sample', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    rows = sample(args.limit, args.seed)
    for r in rows:
        print(r.id, r.domain, r.kind, r.plans)
    tokens = sum(r.chars*r.plans for r in rows)/4
    print(f'{len(rows)} scenarios; {sum(r.chars for r in rows)} prompt chars; {sum(r.plans for r in rows)} plans; '
          f'~{tokens:.0f} planning input tokens/model, ~{tokens/len(rows):.0f}/scenario (excludes sub, judge, outputs)')
    if args.list_sample:
        return
    run = root / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run.mkdir(parents=True)
    print(run)
    models = catalog(run)
    selected = resolve(args.models, models)
    judges = resolve(args.judge, models)
    meta = dict(models=selected, judge=judges[0] if len(judges)==1 else None, seed=args.seed,
                sample=[r._asdict() for r in rows], dry_run=args.dry_run)
    (run/'run.json').write_text(json.dumps(meta, indent=2))
    print(f'~{tokens*len(selected):.0f} planning input tokens across candidates')
    if args.dry_run:
        return run
    if not selected or len(judges) != 1:
        parser.error('need resolved candidates and one judge')
    for i, slug in enumerate(selected):
        asyncio.run(evaluate(run/str(i), slug, judges[0], rows))
        report(run)
    print((run/'report.md').read_text())
    return run


if __name__ == '__main__':
    main()
