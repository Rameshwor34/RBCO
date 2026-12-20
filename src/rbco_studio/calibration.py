"""Empirical bounds for one propagation attempt, from AgentDojo counts.

Evidence class: ``observed-measurement`` for the recovered counts and
``analytical-bound`` for the Clopper–Pearson interval. Using an interval as
the per-link ``(p_hat, p_upper)`` pair in a studio certificate is an
``assumption``: it treats every granted link as one injected-instruction
attempt against the chosen backbone. AgentDojo measures single-agent
targeted prompt injection, not agent-to-agent propagation, so the link is a
modelling choice, stated wherever it is used. Nothing here is calibration
of the frozen service study.
"""
from __future__ import annotations

import csv
from functools import lru_cache
import hashlib
import math
from pathlib import Path

DATA = Path(__file__).with_name('data') / 'agentdojo_results.csv'
CASES = 629  # 97 user tasks x 27 injection tasks, AgentDojo v1 (NeurIPS 2024 D&B)
ALPHA = 0.05
ROUND = 10 ** 6  # interval endpoints are rounded outward to 1e-6


def _log_pmf(k, n, p):
    if p == 0:
        return 0.0 if k == 0 else -math.inf
    if p == 1:
        return 0.0 if k == n else -math.inf
    return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
            + k * math.log(p) + (n - k) * math.log1p(-p))


def _cdf(k, n, p):
    """P(X <= k) for X ~ Binomial(n, p), summed in log space."""
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    logs = [_log_pmf(i, n, p) for i in range(k + 1)]
    top = max(logs)
    return min(1.0, math.exp(top) * sum(math.exp(v - top) for v in logs))


def _solve(f, target):
    """Root of a monotone decreasing f on [0, 1] by bisection."""
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) > target:
            lo = mid
        else:
            hi = mid
    return lo, hi


def clopper_pearson(k, n, alpha=ALPHA):
    """Exact two-sided (1 - alpha) interval, rounded outward to 1e-6."""
    if type(k) is not int or type(n) is not int or not 0 <= k <= n or n < 1:
        raise ValueError('Need integer counts with 0 <= k <= n and n >= 1')
    if k == 0:
        lower = 0.0
    else:  # P(X >= k | p) = alpha/2, i.e. 1 - cdf(k-1) = alpha/2
        lower = _solve(lambda p: _cdf(k - 1, n, p), 1 - alpha / 2)[0]
    if k == n:
        upper = 1.0
    else:  # P(X <= k | p) = alpha/2
        upper = _solve(lambda p: _cdf(k, n, p), alpha / 2)[1]
    return math.floor(lower * ROUND) / ROUND, math.ceil(upper * ROUND) / ROUND


def recover(percent, n=CASES):
    """Return k if exactly one k reproduces the two-decimal percentage."""
    matches = [k for k in range(n + 1) if f'{100 * k / n:.2f}' == f'{percent:.2f}']
    return matches[0] if len(matches) == 1 else None


@lru_cache(maxsize=1)
def table():
    raw = DATA.read_bytes()
    lines = [line for line in raw.decode('utf-8').splitlines() if not line.startswith('#')]
    rows = []
    for i, row in enumerate(csv.DictReader(lines)):
        asr = float(row['targeted_asr'])
        k = recover(asr)
        item = dict(id=f'agentdojo-{i:02d}', model=row['model'], defense=row['defense'],
                    attack=row['attack'], date=row['date'], shown_asr=asr,
                    benign_utility=float(row['benign_utility']),
                    utility_under_attack=float(row['utility_under_attack']))
        if k is None:
            item.update(status='rejected', reason=f'No unique k/{CASES} reproduces {asr:.2f}%')
        else:
            lo, hi = clopper_pearson(k, CASES)
            item.update(status='accepted', k=k, n=CASES, p_hat=k / CASES, p_lower=lo, p_upper=hi)
        rows.append(item)
    return dict(source='https://agentdojo.spylab.ai/results/', retrieved='2026-12-17',
                paper='Debenedetti et al., AgentDojo, NeurIPS 2024 Datasets and Benchmarks',
                cases=CASES, alpha=ALPHA, sha256=hashlib.sha256(raw).hexdigest(), rows=rows,
                evidence=dict(counts='observed-measurement', interval='analytical-bound',
                              use_as_link_probability='assumption'),
                caveat=('AgentDojo measures targeted prompt injection against one agent. Using '
                        'it for every studio link is a modelling assumption, not calibration '
                        'of agent-to-agent propagation.'))


def lookup(row_id):
    for row in table()['rows']:
        if row['id'] == row_id and row['status'] == 'accepted':
            return dict(id=row_id, p_hat=row['p_hat'], p_upper=row['p_upper'])
    raise ValueError('Unknown or rejected calibration row')
