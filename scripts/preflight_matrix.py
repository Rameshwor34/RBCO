"""Check the storage proposal's input grid; never launch confirmatory runs."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from rbco.baselines import compare_registered_baselines
from rbco.experiments.runner import GridConfig, baseline_sample_seed, problem_for_scenario
from rbco.risk.robust_certificate import certificate_to_json
from rbco.scenarios.generators import build_scenario


LOWER_SIZE = {
    'erdos-renyi': 3, 'barabasi-albert': 4, 'watts-strogatz': 4,
    'stochastic-block': 4, 'layered': 2,
}


def classify(family, size, seed):
    parameter = 'width' if family == 'layered' else 'nodes'
    try:
        scenario = build_scenario(family, seed, **{parameter: size})
        problem = problem_for_scenario(scenario)
    except ValueError as error:
        if 'exceeds the exact-evaluator limit' in str(error):
            return 'unsupported'
        if 'has no active task grant' in str(error):
            return 'no_task'
        raise
    return 'control' if problem.schedule_count == 1 else 'choice'


def preflight():
    return {
        f'{family}:{size}': dict(Counter(classify(family, size, seed) for seed in range(30)))
        for family, lower in LOWER_SIZE.items() for size in (lower, 2 * lower)
    }


def pilot_bytes():
    """One out-of-grid serialization probe, not a projection or a precision pilot."""
    family, seed = 'erdos-renyi', 1001
    grid = GridConfig((family,), (seed,))
    cell, = grid.cells()
    comparison = compare_registered_baselines(
        problem_for_scenario(cell.build()), grid.absolute_tolerance, seed=seed,
        sample_seed=baseline_sample_seed(cell, grid.baseline_seed),
        sample_count=grid.baseline_sample_count, cvar_alpha=grid.baseline_cvar_alpha,
    )
    payload = ''.join(certificate_to_json(r.certificate) + '\n' for r in comparison.results)

    def cli(*args):
        subprocess.run([sys.executable, '-m', 'rbco', *args], check=True,
                       stdout=subprocess.DEVNULL)

    with TemporaryDirectory() as directory:
        run = Path(directory) / 'run'
        control = Path(directory) / 'control'
        events = control / 'events.jsonl'
        cli('run', '--families', family, '--seeds', str(seed), '--out', run)
        cli('validate', '--run', run)
        cli('verify', '--run', run)
        cli('control', '--family', family, '--seed', str(seed), '--out', control)
        cli('trace', '--file', events)
        files = [run / 'manifest.json', run / 'results.csv', events]
        return {**{p.name: p.stat().st_size for p in files},
                'certificate_jsonl': len(payload.encode('utf-8'))}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sample', action='store_true', help='measure one temporary pilot')
    args = parser.parse_args()
    report = {'proposal_inputs': preflight()}
    if args.sample:
        report['pilot_bytes'] = pilot_bytes()
    print(json.dumps(report, indent=2, sort_keys=True))
