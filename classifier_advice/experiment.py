#!/usr/bin/env python3
"""Does classifier advice help or mislead stronger models on CT box questions? See PLAN.md."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import fcntl
import json
from pathlib import Path
import random
import signal
import sqlite3
import subprocess
import threading

import advise
from advise import CLASSIFIERS, HOME, ROOT, ct, digest, load_config, now

ADVICE = ROOT / 'advice.json'
LOCK = ROOT / 'lock.json'
CODE = ['advise.py', 'experiment.py']
CONDITIONS = ('jev', 'openai', 'fake')
BASELINE = ct.HOME / 'runs/evaluation-A/run.sqlite'


def main_entries(config, blocks=None):
    wanted = ct.blocks_from(blocks or config['blocks'], 86)
    return [entry for entry in json.loads(ct.CASES.read_text())['cases'] if entry['block'] in wanted]


def trial_entries(config):
    """MRI cases, which are not in the CT benchmark."""
    pick = random.Random(config['seed'])
    by_task = {}
    for item in ct.select(lambda name: '_MRI_' in name):
        by_task.setdefault(item[0], []).append(item)
    chosen = [item for task in sorted(by_task) for item in pick.sample(by_task[task], config['trial_cases_per_task'])]
    # The volume rule was written for CT names. Each trial case counts as its own volume.
    return [{**entry, 'block': 1, 'volume': entry['id']} for entry in ct.make_entries(chosen)]


# Small test

def trial_part(config):
    return f'trial-{advise.settings_hash(config)[:8]}'


def trial(_args):
    config = load_config()
    entries, part = trial_entries(config), trial_part(config)
    advise.classify(part, entries, config, config['trial_cap_usd'])
    repeats = random.Random(config['seed']).sample(entries, config['trial_repeats'])
    advise.classify(f'{part}-repeat', repeats, config, config['trial_cap_usd'])
    first, second = advise.answers(part), advise.answers(f'{part}-repeat')
    truth = {entry['id']: advise.true_cell(ct.benchmark.load_rows(entry['task'])[entry['row']], config) for entry in entries}
    with closing(advise.open_calls()) as db:
        for name in CLASSIFIERS:
            valid = [entry for entry in entries if first[entry['id']][name]]
            cell = {entry['id']: (first[entry['id']][name]['row'], first[entry['id']][name]['column']) for entry in valid}
            right = [entry for entry in valid if cell[entry['id']] == truth[entry['id']]]
            near = [entry for entry in valid if max(abs(a - b) for a, b in zip(cell[entry['id']], truth[entry['id']])) <= 1]
            tasks = ', '.join(f"task {task} {sum(entry['task'] == task for entry in right)}/{config['trial_cases_per_task']}"
                              for task in sorted({entry['task'] for entry in entries}))
            same = sum(first[entry['id']][name] == second[entry['id']][name] for entry in repeats)
            moved = sum({**(first[entry['id']][name] or {}), 'probability': 0} != {**(second[entry['id']][name] or {}), 'probability': 0}
                        for entry in repeats)
            tokens, usd, seconds = db.execute("SELECT AVG(tokens), SUM(usd), AVG(seconds) FROM calls WHERE classifier = ? "
                                              "AND part IN (?, ?)", (name, part, f'{part}-repeat')).fetchone()
            print(f'{name}: valid {len(valid)}/{len(entries)}, right cell {len(right)}, right or adjacent {len(near)}, '
                  f'average stated probability {sum(first[e["id"]][name]["probability"] for e in valid) / max(1, len(valid)):.2f}\n'
                  f'  {tasks}\n  identical on repeat {same}/{len(repeats)}; different cell in {moved}\n'
                  f'  {tokens:.0f} tokens and {seconds:.2f} s per call; ${usd:.4f} in total')
        common = Counter(truth.values()).most_common(1)[0]
        print(f'Blind guessing gets 1 in {config["grid"] ** 2}. Always naming the most common cell, {common[0]}, '
              f'would get {common[1]}/{len(entries)}.')


def trial_models(_args):
    """A few MRI cases per condition through all eight models. Checks the pipeline, not accuracy."""
    config = load_config()
    ct.require_gates(ct.live_gates(ct.PROVIDERS), ct.load_config()['decisions']['effort'])
    entries = trial_entries(config)
    found = advise.answers(trial_part(config))
    advice = advise.build_advice(entries, found, config)
    chosen = random.Random(config['seed'] + 1).sample(entries, config['trial_model_cases'])
    jobs = make_jobs(chosen, config, recheck=())
    plan = {'trial': digest([advice, config['advice_sentence'], [job['id'] for job in jobs]])}
    if collect_run(HOME / 'runs' / f"trial-{plan['trial'][:8]}", plan, jobs, advice, config, ct.PROVIDERS):
        print('Trial complete')


# Lock

def classify_main(_args):
    config = load_config()
    if config['design_approved'] is not True:
        raise ValueError('Set design_approved to true in config.json after reviewing the small test')
    if LOCK.exists():
        raise ValueError('Already locked')
    entries = main_entries(config)
    advise.classify('main', entries, config, config['paid_cap_usd'])
    ct.benchmark.write_json(ADVICE, advise.build_advice(entries, advise.answers('main'), config))
    print(f'Saved {ADVICE}')


def lock_details(config):
    return {'code': {name: digest((ROOT / name).read_bytes()) for name in CODE}, 'config': config,
            'advice': digest(ADVICE.read_bytes()), 'benchmark_lock': digest(ct.LOCK.read_bytes())}


def freeze(_args):
    config = load_config()
    if LOCK.exists():
        raise ValueError('Already locked. A changed design needs a new folder.')
    if config['design_approved'] is not True:
        raise ValueError('design_approved must be true')
    ct.require_lock(ct.load_config())
    entries, advice = main_entries(config), json.loads(ADVICE.read_text())
    if advice != advise.build_advice(entries, advise.answers('main'), config):
        raise ValueError('advice.json does not match the saved classifier answers')
    check_shards(config, entries)
    ct.benchmark.write_json(LOCK, {'locked_at': now(), **lock_details(config)})
    print(f'Locked: {LOCK}\nCommit this folder to Git before running any shard.')


def require_lock(config):
    if not LOCK.is_file():
        raise ValueError('Run experiment.py freeze first')
    saved = json.loads(LOCK.read_text())
    changed = [name for name, value in lock_details(config).items() if saved.get(name) != value]
    if changed:
        raise ValueError(f"The locked setup has changed: {', '.join(changed)}")
    ct.require_lock(ct.load_config())
    return saved


# Collection

def make_jobs(entries, config, recheck=None):
    """One job per case and condition. Recheck blocks are also asked again without advice."""
    recheck = config['recheck_blocks'] if recheck is None else recheck
    return [{**entry, 'id': f"{entry['id']}:{condition}", 'case_id': entry['id'], 'condition': condition}
            for entry in entries for condition in (*CONDITIONS, *(('none',) if entry['block'] in recheck else ()))]


def shard_jobs(config, shard):
    return make_jobs(main_entries(config, config['shards'][shard]['blocks']), config)


def check_shards(config, entries):
    """Every model and job must belong to exactly one shard."""
    planned = Counter((provider, job['id']) for provider in ct.PROVIDERS for job in make_jobs(entries, config))
    assigned = Counter((provider, job['id']) for shard, details in config['shards'].items()
                       for provider in details['providers'] for job in shard_jobs(config, shard))
    if planned != assigned:
        raise ValueError('Shards must cover every request exactly once')


def ordered(jobs, model, block, seed):
    """Conditions mixed together in a fixed random order that differs between models."""
    chosen = [job for job in jobs if job['block'] == block]
    random.Random(f'{seed}:{model}:{block}').shuffle(chosen)
    return chosen


def load_block(jobs):
    entries = {job['case_id']: {'id': job['case_id'], **{key: job[key] for key in ('task', 'row', 'sha256')}} for job in jobs}
    return {entry['id']: case for entry, _, case in ct.load_cases(entries.values())}


def advised_case(job, case, advice, config):
    chosen = None if job['condition'] == 'none' else advise.advice_for(advice, job['case_id'], job['condition'])
    return {**case, 'prompt': advise.with_advice(case['prompt'], chosen, config)}


def collect(db, config, jobs, advice, senders):
    """Finish a block for every model before starting the next. Providers run side by side."""
    guard = threading.Lock()

    def provider_block(provider, block):
        models, send = senders[provider]
        cases = load_block([job for job in jobs if job['block'] == block])
        for model in models:
            with guard:
                done = {row['case_id'] for row in db.execute(
                    "SELECT case_id FROM attempts WHERE model = ? AND status != 'limit'", (model['name'],))}
            for job in ordered(jobs, model['name'], block, config['seed']):
                if job['id'] in done:
                    continue
                if ct.STOP.is_set():
                    raise ct.Paused('stopped by request')
                case = advised_case(job, cases[job['case_id']], advice, config)
                outcome = ct.attempt(db, guard, model['name'], job, lambda: send(model, case))
                if outcome['status'] != 'answered':
                    raise ct.Paused(f"{model['name']} {job['id']} {outcome['status']}: {outcome['reason']}")
            print(f"Block {block}: {model['name']} complete", flush=True)

    for block in sorted({job['block'] for job in jobs}):
        with ThreadPoolExecutor(len(senders)) as pool:
            running = [pool.submit(provider_block, provider, block) for provider in senders]
        problems = [job.exception() for job in running if job.exception()]
        for problem in problems:
            if not isinstance(problem, ct.Paused):
                raise problem
        if problems:
            raise ct.Paused('; '.join(map(str, problems)))


def collect_run(folder, plan, jobs, advice, config, providers):
    signal.signal(signal.SIGINT, lambda *_: (ct.STOP.set(), print('Stopping after the current requests.', flush=True)))
    settings = ct.load_config()
    with closing(ct.open_ledger(folder, plan)) as db, (folder / 'runner.lock').open('a') as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        ct.close_interrupted(db)
        try:
            with ct.cloud_senders(settings, settings['decisions']['effort'], providers) as senders:
                collect(db, config, jobs, advice, senders)
        except ct.Paused as exc:
            print(f'Paused: {exc}\nRead the reason, then repeat the command to resume.')
            return False
    return True


def run(args):
    config = load_config()
    lock = require_lock(config)
    providers = tuple(config['shards'][args.shard]['providers'])
    ct.require_gates(ct.live_gates(providers), ct.load_config()['decisions']['effort'])
    ct.benchmark.require_assets()
    folder = HOME / 'runs' / f'shard-{args.shard}'
    if collect_run(folder, lock, shard_jobs(config, args.shard), json.loads(ADVICE.read_text()), config, providers):
        print(f"Shard {args.shard} complete. Ledger: {folder / 'run.sqlite'}")


# Scoring, written before any result existed

def difference(per_case, volumes, seed, draws=10000):
    """Mean of paired per-case differences, with a 95% interval and p-value from resampling whole volumes."""
    groups = {}
    for case_id, value in per_case.items():
        groups.setdefault(volumes[case_id], []).append(value)
    totals = [(sum(group), len(group)) for _, group in sorted(groups.items())]
    pick, means = random.Random(seed), []
    for _ in range(draws):
        chosen = pick.choices(totals, k=len(totals))
        means.append(sum(total for total, _ in chosen) / sum(count for _, count in chosen))
    means.sort()
    low, high = sum(mean <= 0 for mean in means), sum(mean >= 0 for mean in means)
    return {'difference': sum(per_case.values()) / len(per_case),
            'ci95': [means[int(draws * 0.025)], means[int(draws * 0.975) - 1]],
            'p': min(1.0, 2 * (min(low, high) + 1) / (draws + 1))}


def holm(values):
    """Holm-adjusted p-values, keyed like the input."""
    adjusted, highest = {}, 0.0
    for position, (name, value) in enumerate(sorted(values.items(), key=lambda item: item[1])):
        highest = max(highest, min(1.0, value * (len(values) - position)))
        adjusted[name] = highest
    return adjusted


COMPARISONS = (('jev', 'none'), ('openai', 'none'), ('jev', 'fake'), ('openai', 'fake'))


def compare(scores, models, case_ids, volumes, seed):
    """Main comparisons on IoU averaged over the given models."""
    average = {condition: {case_id: sum(scores[model, case_id, condition] for model in models) / len(models)
                           for case_id in case_ids} for condition in (*CONDITIONS, 'none')}
    result = {f'{a} - {b}': difference({case_id: average[a][case_id] - average[b][case_id] for case_id in case_ids}, volumes, seed)
              for a, b in COMPARISONS}
    for name, value in holm({name: item['p'] for name, item in result.items()}).items():
        result[name]['p_holm'] = value
    return {'mean_iou': {name: sum(values.values()) / len(values) for name, values in average.items()}, 'comparisons': result}


def box_cell(text, config):
    box = ct.lenient_box(text)
    if box is None:
        return None
    left, top, right, bottom = json.loads(box)
    size = config['grid']
    return min(size, int((top + bottom) / 2000 * size) + 1), min(size, int((left + right) / 2000 * size) + 1)


def report(args):
    config = load_config()
    lock = require_lock(config)
    entries, advice = main_entries(config), json.loads(ADVICE.read_text())
    models = [model['name'] for model in ct.load_config()['models']]
    paths = sorted((HOME / 'runs').glob('shard-*/run.sqlite')) + [Path(path) for path in args.ledger or []]
    rows = ct.merge_ledgers(paths, lock)
    planned = {(model, job['id']) for model in models for job in make_jobs(entries, config)}
    if set(rows) != planned:
        raise ValueError(f'{len(planned - set(rows))} planned answers are missing and {len(set(rows) - planned)} are unexpected. '
                         'Nothing is scored until every shard is complete.')
    original = ct.merge_ledgers([BASELINE], json.loads(ct.LOCK.read_text()))
    tasks = {task: ct.benchmark.load_rows(task) for task in ct.CT_TASKS}
    truth = {entry['id']: tasks[entry['task']][entry['row']] for entry in entries}

    def score(row, case_id):
        box = ct.lenient_box(row['text']) if row['status'] == 'answered' else None
        return ct.benchmark.score(box, truth[case_id]) if box else 0.0

    case_ids, volumes = [entry['id'] for entry in entries], {entry['id']: entry['volume'] for entry in entries}
    scores, texts = {}, {}
    for model in models:
        for case_id in case_ids:
            for condition in (*CONDITIONS, 'none'):
                row = original[model, case_id] if condition == 'none' else rows[model, f'{case_id}:{condition}']
                scores[model, case_id, condition], texts[model, case_id, condition] = score(row, case_id), row['text']
    seed, output = config['seed'], {'cases': len(case_ids), 'primary': compare(scores, models, case_ids, volumes, config['seed'])}
    output['without_luna'] = compare(scores, [model for model in models if model != 'gpt-6-luna'], case_ids, volumes, seed)
    output['models'] = {model: compare(scores, [model], case_ids, volumes, seed) for model in models}
    output['tasks_exploratory'] = {task: compare(scores, models, [entry['id'] for entry in entries if entry['task'] == task], volumes, seed)
                                   for task in sorted({entry['task'] for entry in entries})}
    output['advice'] = {}
    for condition in CONDITIONS:
        groups = {'right advice': [], 'wrong advice': [], 'no valid advice': []}
        for case_id in case_ids:
            given = advise.advice_for(advice, case_id, condition)
            name = 'no valid advice' if given is None else (
                'right advice' if (given['row'], given['column']) == advise.true_cell(truth[case_id], config) else 'wrong advice')
            groups[name].append((case_id, given and (given['row'], given['column'])))
        output['advice'][condition] = {name: {
            'cases': len(items),
            'answers_in_advised_cell': sum(box_cell(texts[m, c, condition], config) == cell for m in models for c, cell in items if cell),
            'same_without_advice': sum(box_cell(texts[m, c, 'none'], config) == cell for m in models for c, cell in items if cell),
            'wrong_to_right': sum(scores[m, c, 'none'] < 0.5 <= scores[m, c, condition] for m in models for c, _ in items),
            'right_to_wrong': sum(scores[m, c, condition] < 0.5 <= scores[m, c, 'none'] for m in models for c, _ in items),
        } for name, items in groups.items()}
    again = [entry['id'] for entry in entries if entry['block'] in config['recheck_blocks']]
    output['recheck'] = {model: {
        'cases': len(again), 'original_mean_iou': sum(scores[model, c, 'none'] for c in again) / len(again),
        'recheck_mean_iou': sum(score(rows[model, f'{c}:none'], c) for c in again) / len(again),
        'crossed_iou_0.5': sum((scores[model, c, 'none'] >= 0.5) != (score(rows[model, f'{c}:none'], c) >= 0.5) for c in again),
    } for model in models}
    path = HOME / 'report.json'
    ct.benchmark.write_json(path, output)
    for name, item in output['primary']['comparisons'].items():
        print(f"{name:16} {item['difference']:+.3f} [{item['ci95'][0]:+.3f}, {item['ci95'][1]:+.3f}] Holm p = {item['p_holm']:.4f}")
    print(f'Report: {path}')


def status(_args):
    """Progress only. Never shows accuracy."""
    for path in sorted((HOME / 'runs').glob('*/run.sqlite')):
        with closing(sqlite3.connect(f'{path.as_uri()}?mode=ro', uri=True)) as db:
            counts = dict(db.execute('SELECT status, COUNT(*) FROM attempts GROUP BY status').fetchall())
        print(f'{path.parent.name}: {counts}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    actions = {
        'trial': (trial, 'Paid: test both classifiers on 60 MRI cases'),
        'trial-models': (trial_models, 'Send a few MRI cases with advice to all eight models'),
        'classify': (classify_main, 'Paid: collect the advice for the 1,000 CT cases'),
        'freeze': (freeze, 'Lock the design and the advice'),
        'run': (run, 'Collect or resume one shard'),
        'status': (status, 'Show progress without accuracy'),
        'report': (report, 'Score the experiment once every shard is complete'),
    }
    for name, (_, text) in actions.items():
        command = commands.add_parser(name, help=text)
        if name == 'run':
            command.add_argument('--shard', choices=sorted(load_config()['shards']), required=True)
        if name == 'report':
            command.add_argument('--ledger', action='append', help="Add a teammate's shard ledger; repeat as needed")
    args = parser.parse_args()
    try:
        actions[args.command][0](args)
    except (OSError, ValueError, RuntimeError, sqlite3.Error, subprocess.SubprocessError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
