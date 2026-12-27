"""Frozen service-v2 policy suite. Selection and common assessment are separate."""
from fractions import Fraction as F
from math import prod
import random
import time
import tracemalloc

from rbco.experiments.service import certificate, instance, path

METHODS = ('static', 'degree-hardening', 'nominal', 'sample-cvar', 'fixed-robust',
           'greedy', 'robust', 'no-churn', 'high-churn', 'half-gamma', 'box',
           'tight', 'loose', 'no-fallback', 'replan', 'constant-reward')
RHO = F(1, 5)
LAMBDA = F(1, 40)
TRIALS = 512


def sampled_risks(edges, routes, seed):
    # Shared simplex scenarios with a slack coordinate; worst 4 of 40.
    rng = random.Random(f'cvar:{seed}')
    draws = []
    for _ in range(40):
        weights = {key: rng.expovariate(1) for key in sorted(edges)}
        total = sum(weights.values()) + rng.expovariate(1)
        draws.append({k: float(p) + float(d)*weights[k]/total for k, (p, d) in edges.items()})
    return {r: sum(sorted(prod(draw[k] for k in r) for draw in draws)[-4:])/4
            if r else 0.0 for r in set(routes)}


def select(data, method, seed):
    service, edges, degree, f = data
    n = len(degree)
    if method not in METHODS:
        raise ValueError('Unknown study method')
    pairs = service.schedules()
    fixed = [pair for pair in pairs if pair[0] == pair[1]]
    if method == 'static':
        return min(fixed or pairs, key=lambda pair: (service.score(pair)[1], pair)), False
    if method == 'degree-hardening':
        return min(pairs, key=lambda pair: (sum(degree[i] for i in pair),
                                           service.score(pair)[1], pair)), False
    if method == 'fixed-robust':
        pairs = fixed or pairs
    rho = {'tight': F(1, 10), 'loose': F(3, 10)}.get(method, RHO)
    penalty = {'no-churn': 0, 'high-churn': F(1, 10)}.get(method, LAMBDA)
    g = {'nominal': 0, 'half-gamma': F(1, 2), 'box': 2}.get(method, 1)
    routes = {pair: path(edges, n, f, pair) for pair in pairs}
    if method == 'sample-cvar':
        risk = sampled_risks(edges, routes.values(), seed)
        rho = float(rho)
    else:
        risk = {r: certificate(edges, r, g)[0] for r in set(routes.values())}

    def ranking(pair):
        u, c = service.score(pair)
        if method == 'constant-reward':
            u = 1
        r = risk[routes[pair]]
        return (max(0, r - rho), penalty*c - u, r, pair)

    if method == 'greedy':
        # One pass: start at best unconstrained reward, then single-owner repair.
        start = min(pairs, key=lambda pair: (ranking(pair)[1], pair))
        pairs = [p for p in pairs if p[0] == start[0] or p[1] == start[1]]
    pair = min(pairs, key=ranking)
    fallback = ranking(pair)[0] > 0
    if fallback and method == 'no-fallback':
        return None, False
    return pair, fallback


def replan_policy(data, first):
    """Enumerate observed infected sets after the first grant (conditional reset)."""
    service, edges, degree, f = data
    n = len(degree)
    targets = sorted(j for i, j in edges if i == first == f and j != n)
    policy = {}
    for mask in range(1 << len(targets)):
        infected = frozenset([f] + [j for k, j in enumerate(targets) if mask >> k & 1])

        def key(b):
            r = sum(edges[b, n]) if b in infected else 0
            u, c = service.score((first, b))
            return max(0, r - RHO), LAMBDA*c-u, r, b
        policy[infected] = min(service.eligible(1), key=key)
    return policy


def evaluate(data, method, seed, measure=False):
    service, edges, degree, f = data
    n = len(degree)
    if measure:
        tracemalloc.start()
    try:
        start = time.perf_counter_ns()
        pair, fallback = select(data, method, seed)
        policy = replan_policy(data, pair[0]) if method == 'replan' else None
        elapsed = time.perf_counter_ns() - start
        peak = tracemalloc.get_traced_memory()[1] if measure else 0
    finally:
        if measure:
            tracemalloc.stop()
    row = {'method': method, 'pair': pair, 'fallback': fallback}
    if measure:
        row.update(ns=elapsed, peak=peak)
    if pair is None:
        return dict(row, status='abstained', net=0)
    u, c = service.score(pair)
    route = path(edges, n, f, pair)
    risk, witness = certificate(edges, route, 1)
    nominal = certificate(edges, route, 0)[0]
    stress = prod(min(F(1), sum(edges[k]) + F(1, 10)) for k in route) if route else 0
    if policy is None:
        # Inverse-CDF simulation of the exact nominal event, coupled by seed.
        rng = random.Random(f'event:{seed}')
        hits = sum(rng.random() < float(nominal) for _ in range(TRIALS))
        return dict(row, status='exact', utility=float(u), churn=c,
                    risk=str(risk), witness=list(map(str, witness)), feasible=risk <= RHO,
                    nominal=float(nominal), stress=float(stress), hits=hits,
                    net=float(u - LAMBDA*c) if risk <= RHO else 0)
    # Replan under nominal M1. No open-loop certificate is attached to feedback.
    rng = random.Random(f'feedback:{seed}')
    hits = points = changes = 0
    for _ in range(TRIALS):
        infected = {f}
        for (i, j), (p, _) in sorted(edges.items()):
            if i == pair[0] == f and j != n and rng.random() < float(p):
                infected.add(j)
        b = policy[frozenset(infected)]
        value, cost = service.score((pair[0], b))
        hits += int(b in infected and rng.random() < float(edges[b, n][0]))
        points += value
        changes += cost
    return dict(row, status='simulation_only', hits=hits, utility=float(points/TRIALS),
                churn=changes/TRIALS, policy={','.join(map(str, sorted(k))): v
                                            for k, v in policy.items()})


def run_cell(family, n, attacker, seed, measure=False):
    data = instance(family, n, seed, attacker)
    service, edges, degree, f = data
    return {'key': [family, n, attacker, seed], 'points': service.points,
            'start': service.start, 'foothold': f, 'degree': degree,
            'edges': [[i, j, str(p), str(d)] for (i, j), (p, d) in sorted(edges.items())],
            'rows': [evaluate(data, m, seed, measure) for m in METHODS]}
