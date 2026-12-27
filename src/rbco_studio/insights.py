"""Read-only views: engine limits from code constants and the frozen study.

No value here is typed by hand. Limits import the constants the engine
enforces; the study view parses the checked-in, checksummed artifacts and
refuses to serve them if ``reports/service/SHA256SUMS`` disagrees.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
from fractions import Fraction
from pathlib import Path

from rbco.reallocation.search import DEFAULT_MAX_SCHEDULES
from rbco.risk import DEFAULT_MAX_BNB_COORDINATES, DEFAULT_MAX_BNB_NODES, DEFAULT_MAX_EXACT_COORDINATES
from rbco.risk.interval_bounds import MAX_LEAF_BOUND_LEAVES
from rbco.risk.partition_audit import MAX_AUDIT_LEAVES

from . import certify, engine

ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / 'reports' / 'service'
CELL_GZ = 'reports/service/cells.jsonl.gz'
RHO = Fraction(1, 5)
LAMBDA = Fraction(1, 40)


def _cells():
    raw = _checked(CELL_GZ)
    with gzip.open(io.BytesIO(raw), 'rt', encoding='utf-8') as handle:
        return tuple(json.loads(line) for line in handle)


def _cell_index(index):
    if isinstance(index, bool) or not isinstance(index, int):
        raise ValueError('Cell index must be an integer')
    cells = _cells()
    if not 0 <= index < len(cells):
        raise ValueError(f'Cell index out of range (0..{len(cells) - 1})')
    return cells, index


def _objective_parts(row):
    utility = Fraction(str(row['utility']))
    churn = int(row['churn'])
    certified = row.get('status') != 'simulation_only' and 'risk' in row
    if not certified:
        return None, utility, churn, None, None, False
    risk = Fraction(row['risk'])
    violation = max(Fraction(0), risk - RHO)
    penalty = LAMBDA * churn - utility
    return risk, utility, churn, violation, penalty, True


def _sort_key(part):
    if not part['certified']:
        return (1, Fraction(0), Fraction(0), Fraction(0), part['pair'], part['row']['method'])
    return (0, part['violation'], part['penalty'], part['risk'],
            part['pair'], part['row']['method'])


def _binding(candidate, chosen):
    if not candidate['certified']:
        return 'risk not certified'
    if not chosen['certified']:
        return 'risk not certified'
    if candidate['violation'] > chosen['violation']:
        return 'risk'
    if candidate['penalty'] > chosen['penalty']:
        if candidate['utility'] < chosen['utility']:
            return 'task utility'
        if candidate['churn'] > chosen['churn']:
            return 'reconfiguration cost'
        return 'selection score'
    if candidate['risk'] > chosen['risk']:
        return 'risk'
    return 'selection score'


def whatif(index):
    cells, index = _cell_index(index)
    rows = cells[index]['rows']
    parsed = []
    for i, row in enumerate(rows):
        risk, utility, churn, violation, penalty, certified = _objective_parts(row)
        parsed.append(dict(index=i, row=row, pair=tuple(row['pair']), risk=risk,
                           utility=utility, churn=churn, violation=violation,
                           penalty=penalty, certified=certified))
    certified_indexes = [i for i, part in enumerate(parsed) if part['certified']]
    pool = certified_indexes or list(range(len(parsed)))
    chosen = min(pool, key=lambda i: _sort_key(parsed[i]))
    order = sorted(range(len(parsed)), key=lambda i: _sort_key(parsed[i]))
    ranks = {i: rank + 1 for rank, i in enumerate(order)}
    candidates = []
    for i, part in enumerate(parsed):
        candidates.append(dict(
            index=i, method=part['row']['method'], pair=list(part['pair']),
            risk=str(part['risk']) if part['certified'] else None,
            risk_decimal=float(part['risk']) if part['certified'] else None,
            violation=str(part['violation']) if part['certified'] else None,
            penalty=str(part['penalty']) if part['certified'] else None,
            utility=float(part['utility']), churn=part['churn'],
            status=part['row']['status'],
            feasible=bool(part['row'].get('feasible', False)),
            certified=part['certified'],
            fallback=bool(part['row'].get('fallback', False)),
            nominal=part['row'].get('nominal'), stress=part['row'].get('stress'),
            net=part['row'].get('net'), rank=ranks[i],
            binding=None if i == chosen else _binding(part, parsed[chosen]),
            chosen=i == chosen,
            evidence_class='certificate' if part['certified'] else 'simulation_estimate',
            risk_evidence_class=('analytical_bound' if part['certified']
                                else 'not_computed'),
            utility_evidence_class=('analytical_bound' if part['certified']
                                   else 'simulation_estimate'),
            violation_evidence_class=('analytical_bound' if part['certified']
                                     else 'not_computed'),
            penalty_evidence_class=('analytical_bound' if part['certified']
                                   else 'not_computed'),
        ))
    return dict(
        index=index, key=cells[index]['key'], cells=len(cells),
        rows=sum(len(cell['rows']) for cell in cells),
        sha256=hashlib.sha256(_checked(CELL_GZ)).hexdigest(),
        certified_count=len(certified_indexes),
        simulation_only_count=len(parsed) - len(certified_indexes),
        chosen_index=chosen, chosen_method=parsed[chosen]['row']['method'],
        chosen_pair=list(parsed[chosen]['pair']),
        objective=dict(rho='1/5', churn_penalty='1/40',
                       note='Certified rows rank by risk violation over 1/5, then '
                            'lambda*churn - utility, then risk, then pair/method; '
                            'simulation-only rows rank after certified rows and are '
                            'never called certificates.'),
        candidates=sorted(candidates, key=lambda item: item['rank']),
    )


def study_cell(index):
    cells, index = _cell_index(index)
    return dict(index=index, key=cells[index]['key'], cells=len(cells),
                rows=sum(len(cell['rows']) for cell in cells),
                sha256=hashlib.sha256(_checked(CELL_GZ)).hexdigest(),
                cell=cells[index], whatif=whatif(index))


def assets():
    return sorted(path.name for path in (SERVICE / 'assets').iterdir() if path.is_file())


def whatif_csv(index):
    data = whatif(index)
    fields = ('rank,method,pair,risk,risk_decimal,violation,penalty,utility,churn,'
              'status,certified,feasible,fallback,binding,chosen,evidence_class,'
              'risk_evidence_class,utility_evidence_class,violation_evidence_class,'
              'penalty_evidence_class')
    lines = [fields]
    for candidate in sorted(data['candidates'], key=lambda item: item['rank']):
        lines.append(','.join([
            str(candidate['rank']), candidate['method'],
            '|'.join(map(str, candidate['pair'])), candidate['risk'] or '',
            f"{candidate['risk_decimal']:.12g}" if candidate['risk_decimal'] is not None else '',
            candidate['violation'] or '', candidate['penalty'] or '',
            f"{candidate['utility']:.12g}", str(candidate['churn']),
            candidate['status'], str(candidate['certified']).lower(),
            str(candidate['feasible']).lower(),
            str(candidate['fallback']).lower(), candidate['binding'] or '',
            'true' if candidate['chosen'] else 'false',
            candidate['evidence_class'],
            candidate['risk_evidence_class'],
            candidate['utility_evidence_class'],
            candidate['violation_evidence_class'],
            candidate['penalty_evidence_class'],
        ]))
    return '\n'.join(lines) + '\n'


def limits():
    rows = [
        ('Exact polynomial coordinates', DEFAULT_MAX_EXACT_COORDINATES, 'rbco.risk.DEFAULT_MAX_EXACT_COORDINATES',
         'Above this the studio refuses to certify and names the cap.'),
        ('Branch-and-bound coordinates', DEFAULT_MAX_BNB_COORDINATES, 'rbco.risk.DEFAULT_MAX_BNB_COORDINATES',
         'Between this and the exact cap only a root Bernstein bound is returned.'),
        ('Branch-and-bound partition nodes', DEFAULT_MAX_BNB_NODES, 'rbco.risk.DEFAULT_MAX_BNB_NODES',
         'Exhausting it yields resource_limit, never a claimed optimum.'),
        ('Candidate schedules', DEFAULT_MAX_SCHEDULES, 'rbco.reallocation.search.DEFAULT_MAX_SCHEDULES',
         'Outer search is finite enumeration; there is no MILP or cut loop.'),
        ('Partition audit leaves', MAX_AUDIT_LEAVES, 'rbco.risk.partition_audit.MAX_AUDIT_LEAVES', ''),
        ('Leaf-bound check leaves', MAX_LEAF_BOUND_LEAVES, 'rbco.risk.interval_bounds.MAX_LEAF_BOUND_LEAVES', ''),
        ('Certificate look-ahead', certify.MAX_HORIZON, 'rbco_studio.certify.MAX_HORIZON', ''),
        ('Certificate tolerance', str(certify.TOLERANCE), 'rbco_studio.certify.TOLERANCE',
         'Absolute: epsilon_optimal means upper − lower ≤ this. The relative gap is reported separately; '
         'tighter values exhaust the 4096-node cap on studio presets (measured) without narrowing the bound.'),
        ('Monte Carlo trials per run', engine.TRIALS, 'rbco_studio.engine.TRIALS',
         'Simulation estimate with a Hoeffding half-width; never a certificate.'),
    ]
    return dict(
        limits=[dict(name=n, value=v, source=s, note=note) for n, v, s, note in rows],
        statuses=[
            dict(status='exact_optimum', meaning='Upper and lower bounds are equal.',
                 evidence='certificate', used_in='certificate panel and exact study rows',
                 substitution='none'),
            dict(status='epsilon_optimal', meaning='Certified gap is within the tolerance.',
                 evidence='certificate', used_in='certificate panel and epsilon-optimal study rows',
                 substitution='none'),
            dict(status='resource_limit', meaning='A cap stopped the search; the interval is valid but wide.',
                 evidence='bound', used_in='resource-limited study rows and controller fallback',
                 substitution='none'),
            dict(status='refused', meaning='Above the exact cap; nothing is computed or substituted.',
                 evidence='bound', used_in='certificate panel above the exact cap',
                 substitution='none; no Monte Carlo estimate is substituted'),
            dict(status='infeasible', meaning='The model has no admissible schedule.',
                 evidence='bound', used_in='controller and optimizer infeasibility',
                 substitution='none'),
            dict(status='unknown', meaning='Verification hit its own limit; not a verdict.',
                 evidence='bound', used_in='verification and study limits',
                 substitution='none; the cell is not reported as a pass'),
        ],
        assumptions=[
            'Probabilities are stored as floats; exactness is relative to their binary values.',
            'p̂, p̄ and Γ are modelling inputs; no calibration claim unless a dataset row is chosen, '
            'and then only as a labelled assumption.',
            'No recursive-feasibility or policy-level guarantee for the controller.',
            'Single-machine timings, one run per case, no CPU isolation.',
            'Synthetic scenarios; no observed security incident is replayed.',
        ])


def _sums():
    expected = {}
    for line in (SERVICE / 'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        digest, name = line.split('  ', 1)
        expected[name] = digest
    return expected


def _checked(name):
    data = (ROOT / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != _sums().get(name):
        raise ValueError(f'{name} does not match SHA256SUMS')
    return data


def _rows(name):
    return list(csv.DictReader(io.StringIO(_checked(name).decode('utf-8'))))


def _num(value):
    try:
        return float(value)
    except ValueError:
        return None


def study():
    manifest = json.loads(_checked('reports/service/manifest.json'))
    strata = _rows('reports/service/strata.csv')
    paired = _rows('reports/service/paired.csv')
    methods = manifest['methods']
    totals = {}
    for row in strata:
        t = totals.setdefault(row['method'], dict(N=0, met=None, risk=0.0, Y=0.0, stress=None, n_risk=0, n_Y=0))
        n = int(row['N'])
        t['N'] += n
        if row['met'] not in ('', 'NA'):
            t['met'] = (t['met'] or 0) + int(row['met'])
        if _num(row['risk']) is not None:
            t['risk'] += _num(row['risk']) * n
            t['n_risk'] += n
        if _num(row['Y']) is not None:
            t['Y'] += _num(row['Y']) * n
            t['n_Y'] += n
        if row['stress failures'] not in ('', 'NA'):
            t['stress'] = (t['stress'] or 0) + int(row['stress failures'])
    summary = [dict(method=m, N=totals[m]['N'], met=totals[m]['met'],
                    risk=totals[m]['risk'] / totals[m]['n_risk'] if totals[m]['n_risk'] else None,
                    Y=totals[m]['Y'] / totals[m]['n_Y'] if totals[m]['n_Y'] else None,
                    stress=totals[m]['stress'])
               for m in methods if m in totals]
    contrasts = {}
    for row in paired:
        c = contrasts.setdefault(row['against'], dict(wins=0, ties=0, losses=0, rejected=0, tests=0))
        for k in ('wins', 'ties', 'losses'):
            c[k] += int(row[k])
        c['tests'] += 1
        c['rejected'] += float(row['holm']) <= 0.05
    return dict(
        manifest={k: manifest[k] for k in ('cells', 'rows', 'schema', 'scientific_sha256', 'inputs',
                                            'source', 'completed', 'platform', 'python')},
        methods=summary,
        contrasts=[dict(against=k, **v) for k, v in contrasts.items()],
        strata=len(strata), paired_tests=len(paired),
        cells=len(_cells()), rows=sum(len(cell['rows']) for cell in _cells()),
        cell_keys=[cell['key'] for cell in _cells()],
        assets=assets(), strata_rows=strata, paired_rows=paired,
        families=sorted({r['family'] for r in strata}),
        evidence=dict(risk='exact-certificate', MC='simulation-estimate', ms='observed-measurement'),
        note=('Frozen synthetic service-v2 study. Read-only; nothing is recomputed in the browser. '
              'Risk is the mean attained worst case; ties dominate because a zero-risk pair often '
              'exists (see the readiness review).'))
