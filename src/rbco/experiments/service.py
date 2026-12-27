"""Two mandatory services with independently assigned optional rewards.

Special case only: one owner per step, H=2, one fixed initial foothold,
simple directed first layer and final vault edges. Not the v3 runner.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
import random

from rbco.scenarios.generators import build_scenario
from rbco.uncertainty.types import EdgeTimeCoordinate


@dataclass(frozen=True)
class Service:
    # -1 denotes ineligible. Otherwise a mandatory unit plus optional points.
    points: tuple[tuple[int, ...], tuple[int, ...]]
    start: int

    def eligible(self, t):
        return tuple(i for i, value in enumerate(self.points[t]) if value > 0)

    def schedules(self):
        return tuple(product(self.eligible(0), self.eligible(1)))

    def score(self, pair):
        if len(pair) != 2 or any(type(i) is not int or i not in self.eligible(t)
                                 for t, i in enumerate(pair)):
            raise ValueError('Exactly one eligible grant required for each service')
        a, b = pair
        return F(self.points[0][a] + self.points[1][b], 10), 2 * ((a != self.start) + (a != b))


def tasks(n, seed):
    # Independent of graph edges, probabilities, and initial compromise.
    rng = random.Random(f'service-v2:{seed}:{n}')
    rows = []
    for _ in range(2):
        values = [rng.randint(1, 5) for _ in range(n)]
        values[rng.randrange(n)] = -1
        rows.append(tuple(values))
    return Service(tuple(rows), rng.randrange(n))


def exposure_tasks(n, seed, foothold):
    """Force the only feasible high-utility pair to go through the foothold.

    One required grant reaches the compromised foothold; the second must then
    reach the designated next agent before any other move is allowed. This
    makes exposure to the foothold edge mandatory for that seed, while older
    seeds keep the original proxy workload as a labelled control.
    """
    nxt = (foothold + 1) % n
    values = [[-1] * n for _ in range(2)]
    values[0][foothold] = 5
    values[1][nxt] = 5
    return Service(tuple(map(tuple, values)), foothold)


def instance(family, n, seed, attacker):
    if family not in ('erdos-renyi', 'barabasi-albert', 'watts-strogatz', 'stochastic-block', 'exposure'):
        raise ValueError('Not a two-service graph')
    scenario = build_scenario(family, seed, nodes=n)
    u = scenario.uncertainty
    edges = {}
    degree = [0] * n
    for snap in scenario.graph.transition_snapshots:
        for edge in snap.propagation_edges:
            key = EdgeTimeCoordinate(edge.edge_id, snap.time_index)
            i = int(edge.source_id.removeprefix('agent-'))
            j = n if edge.target_id == 'vault' else int(edge.target_id.removeprefix('agent-'))
            if (edge.source_id != edge.capability_owner_id or edge.capability_id != 'invoke'
                    or (i, j) in edges or (j == n) != (snap.time_index == 1)):
                raise ValueError('Unsupported edge for service certificate')
            degree[i] += int(j != n)
            p = F(u.nominal_probabilities[key])
            edges[i, j] = p, F(u.upper_probabilities[key]) - p
    if attacker == 'degree':
        foothold = degree.index(max(degree))
    elif attacker == 'random':
        foothold = random.Random(f'foothold:{seed}:{n}').randrange(n)
    else:
        raise ValueError('Unknown foothold rule')
    if family == 'exposure' and seed % 2 == 0:
        service = exposure_tasks(n, seed, foothold)
    else:
        service = tasks(n, seed)
    return service, edges, tuple(degree), foothold


def path(edges, n, foothold, pair):
    a, b = pair
    if b == foothold:
        return ((b, n),)
    if a == foothold and (a, b) in edges:
        return ((a, b), (b, n))
    return ()


def certificate(edges, route, gamma):
    """Return the attained maximum and rational witness in route order."""
    g = F(gamma)
    if not 0 <= g <= 2 or len(route) > 2:
        raise ValueError('Expected budget in [0,2] and at most two attempts')
    if not route:
        return F(0), ()
    p, d = edges[route[0]]
    if len(route) == 1:
        return p + d * min(1, g), (min(1, g),)
    q, e = edges[route[1]]
    lo, hi = max(0, g - 1), min(1, g)
    if d * e:
        x = min(hi, max(lo, (d * (q + e * g) - e * p) / (2 * d * e)))
    else:
        x = hi if d else lo
    return (p + d * x) * (q + e * (g - x)), (x, g - x)
