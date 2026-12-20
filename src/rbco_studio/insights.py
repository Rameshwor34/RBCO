"""Read-only views: engine limits from code constants and the frozen study.

No value here is typed by hand. Limits import the constants the engine
enforces; the study view parses the checked-in, checksummed artifacts and
refuses to serve them if ``reports/service/SHA256SUMS`` disagrees.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path

from rbco.reallocation.search import DEFAULT_MAX_SCHEDULES
from rbco.risk import DEFAULT_MAX_BNB_COORDINATES, DEFAULT_MAX_BNB_NODES, DEFAULT_MAX_EXACT_COORDINATES
from rbco.risk.interval_bounds import MAX_LEAF_BOUND_LEAVES
from rbco.risk.partition_audit import MAX_AUDIT_LEAVES

from . import certify, engine

ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / 'reports' / 'service'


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
            dict(status='exact_optimum', meaning='Upper and lower bounds are equal.'),
            dict(status='epsilon_optimal', meaning='Certified gap is within the tolerance.'),
            dict(status='resource_limit', meaning='A cap stopped the search; the interval is valid but wide.'),
            dict(status='refused', meaning='Above the exact cap; nothing is computed or substituted.'),
            dict(status='infeasible', meaning='The model has no admissible schedule.'),
            dict(status='unknown', meaning='Verification hit its own limit; not a verdict.'),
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
        families=sorted({r['family'] for r in strata}),
        evidence=dict(risk='exact-certificate', MC='simulation-estimate', ms='observed-measurement'),
        note=('Frozen synthetic service-v2 study. Read-only; nothing is recomputed in the browser. '
              'Risk is the mean attained worst case; ties dominate because a zero-risk pair often '
              'exists (see the readiness review).'))
