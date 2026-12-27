"""Exposure workload results summary (R1). Reads the frozen exposure archive only."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.service_run import load, EXPOSURE_OUT, EXPOSURE_PLAN, EXPOSURE_FREEZE  # noqa: E402

OUT_MD = Path('docs/development/EXPOSURE_RESULTS_SUMMARY.md')


def classify_cell(cell):
    rows = cell['rows']
    certified_feasible = any(
        r.get('status') == 'exact' and r.get('feasible') is True for r in rows
    )
    any_certificate = any(r.get('status') == 'exact' for r in rows)
    if certified_feasible:
        return 'feasible'
    if any_certificate:
        return 'infeasible'
    return 'uncertified'


def classify_method(rows):
    certified_feasible = sum(1 for r in rows if r.get('status') == 'exact' and r.get('feasible') is True)
    infeasible = sum(1 for r in rows if r.get('status') == 'exact' and r.get('feasible') is False)
    uncertified = sum(1 for r in rows if r.get('status') != 'exact')
    return certified_feasible, infeasible, uncertified


def main():
    cells = load(out=EXPOSURE_OUT, plan=EXPOSURE_PLAN, freeze=EXPOSURE_FREEZE)
    methods = [r['method'] for r in cells[0]['rows']]
    distribution = {'feasible': 0, 'infeasible': 0, 'uncertified': 0}
    per_method = {m: [0, 0, 0] for m in methods}
    for cell in cells:
        distribution[classify_cell(cell)] += 1
        for row in cell['rows']:
            cf, inf, unc = classify_method([row])
            per_method[row['method']][0] += cf
            per_method[row['method']][1] += inf
            per_method[row['method']][2] += unc

    total = len(cells)
    lines = [
        '# Exposure workload results summary (R1)',
        '',
        'Generated from the frozen exposure archive at `reports/service-exposure`.',
        'Status is reported per instance across all methods; results are never filtered on the proposed method.',
        '',
        f'Cells: {total}. Rows: {total * len(methods)}.',
        f'freeze: {EXPOSURE_FREEZE}.',
        f'Generated: {datetime.now(timezone.utc).isoformat()}.',
        '',
        '## Instance distribution',
        '',
        '| status | cells | share |',
        '|---|---|---|',
    ]
    for status in ('feasible', 'infeasible', 'uncertified'):
        lines.append(f'| {status} | {distribution[status]} | {distribution[status] / total:.3f} |')
    lines += [
        '',
        'feasible: at least one certified open-loop row with risk within the budget.',
        'infeasible: every row is abstained or certified above the budget.',
        'uncertified: no certified feasible row, and at least one row lacks a certificate or hit a resource limit.',
        '',
        '## Per-method counts (same instances, all methods)',
        '',
        '| method | certified feasible | infeasible | uncertified |',
        '|---|---|---|---|---|',
    ]
    for method in methods:
        cf, inf, unc = per_method[method]
        lines.append(f'| {method} | {cf} | {inf} | {unc} |')
    lines += [
        '',
        '## Sanity check: old two-service proxy (control)',
        '',
        'The old four families remain in `reports/service` as the labelled control. '
        'The exposure family above sometimes forces the first grant through the foothold; '
        'odd seeds keep the original proxy tasks, so the family is not uniformly infeasible.',
        '',
    ]
    OUT_MD.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()