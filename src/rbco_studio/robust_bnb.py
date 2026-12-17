"""Budget-aware branch and bound for the robust risk, with relative accuracy.

Why this exists
---------------
The frozen optimizer (``rbco.risk.maximize_robust_risk``) bounds each box
with Bernstein coefficients. For a multilinear polynomial those are the
values at the box's vertices, and they ignore the global budget
``sum(d) <= Gamma``. Near the budget hyperplane the bound stays loose until
boxes are tiny. On the studio presets the frozen search stops at its
4096-node cap with relative gaps of 37-80 %, even where its absolute gap
meets the 1/1000 tolerance.

The bound used here
-------------------
For a box with centre ``c`` and half-widths ``r`` write ``d = c + h`` with
``|h_i| <= r_i``. Because ``f`` is multilinear,

    f(c + h) = a_0(c) + sum_j a_j(c) h_j + sum_{|S| >= 2} a_S(c) h^S,

where ``a_S(c)`` are the exact coefficients of ``f`` re-centred at ``c``.
On the feasible part of the box ``{d in box : sum(d) <= Gamma}``,

    f(d) <= a_0(c) + K + sum_{|S| >= 2} |a_S(c)| r^S,

where ``K`` is the maximum of ``sum_j a_j(c) h_j`` over ``|h_j| <= r_j``
and ``sum(c + h) <= Gamma``. This is a fractional knapsack with unit
weights, and it is solved exactly. The remainder term shrinks with the
square of the box width, so the bound converges where the vertex bound
does not.

A second valid bound is ``f(hi)``. ``f`` is nondecreasing in every
coordinate on the unit box: raising an attempt probability never lowers
the probability of a monotone protected event. This property is not
assumed. ``monotone_on_unit_box`` checks it exactly from the vertex truth
table, and the corner bound is used only when that check passes.

Arithmetic
----------
The search order is chosen with float64 numpy arithmetic, which is only a
heuristic. Every number that enters the certificate is exact:

* each leaf bound is recomputed in pure integer arithmetic, scaled by
  ``D * 2**(K*n)``, where ``D`` is the coefficients' common denominator and
  ``2**-K`` is the box grid; and
* the witness is a rational point whose value is evaluated exactly.

``rbco_studio.robust_audit`` re-derives every leaf bound with a separate
``Fraction`` implementation, checks that the leaves tile the unit box, and
checks the witness against the frozen engine's own budgeted evaluator.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import lcm
import hashlib
import heapq
import json
import time

import numpy as np

ALGORITHM = 'rbco-studio/centred-knapsack-bnb-v1'
MAX_DEPTH = 40  # halvings per coordinate; the box grid is 2**-MAX_DEPTH


# ----------------------------------------------------------- float search

def _shift_float(a, n, centre):
    """Coefficients of ``h -> f(centre + h)``; dense float array, in place."""
    for i in range(n):
        if centre[i]:
            view = a.reshape(-1, 2, 1 << i)
            view[:, 0, :] += view[:, 1, :] * centre[i]
    return a


def _powers(n, radius):
    """Dense array of ``prod_{i in S} r_i`` for every mask ``S``."""
    out = np.ones(1 << n)
    for i in range(n):
        out.reshape(-1, 2, 1 << i)[:, 1, :] *= radius[i]
    return out


def _knapsack(gradient, centre, radius, gamma):
    """Exact for rationals and approximate for floats; ``None`` if infeasible."""
    n = len(centre)
    room = gamma - sum(centre[i] - radius[i] for i in range(n))
    if room < 0:
        return None
    h = [-radius[i] for i in range(n)]
    for i in sorted(range(n), key=lambda j: (-gradient[j], j)):
        if gradient[i] <= 0 or room <= 0:
            break
        step = min(2 * radius[i], room)
        h[i] += step
        room -= step
    return sum(gradient[i] * h[i] for i in range(n)), h


# ------------------------------------------------------ exact integer path

class Exact:
    """Integer form of ``f`` for exact leaf bounds on the dyadic box grid."""

    def __init__(self, dense, n):
        self.n = n
        self.dense = tuple(Fraction(v) for v in dense)
        self.D = lcm(*(v.denominator for v in self.dense)) if self.dense else 1
        self.A = [int(v * self.D) for v in self.dense]
        self.pop = [bin(m).count('1') for m in range(1 << n)]
        self.scale = MAX_DEPTH * n
        K = MAX_DEPTH
        self.base_k = np.array([a << (K * (n - self.pop[m])) if a else 0
                                for m, a in enumerate(self.A)], dtype=object)
        self.base_k1 = np.array([a << ((K + 1) * (n - self.pop[m])) if a else 0
                                 for m, a in enumerate(self.A)], dtype=object)
        self.high = np.array([p >= 2 for p in self.pop])
        self.base_float = np.array([float(v) for v in self.dense])

    def _shift(self, b, centre_int):
        """Integer re-centring; numpy object arrays keep Python's exact ints."""
        for i in range(self.n):
            ci = centre_int[i]
            if ci:
                view = b.reshape(-1, 2, 1 << i)
                view[:, 0, :] += view[:, 1, :] * ci
        return b

    def grid(self, value):
        scaled = Fraction(value) * (1 << MAX_DEPTH)
        if scaled.denominator != 1:
            raise ValueError('box corner is not on the dyadic grid')
        return scaled.numerator

    def leaf_bound(self, lo, hi, gamma, use_corner):
        """Exact valid upper bound on ``f`` over the feasible part of the box."""
        n, K = self.n, MAX_DEPTH
        lo_i = [self.grid(v) for v in lo]
        hi_i = [self.grid(v) for v in hi]
        if sum(lo_i) > Fraction(gamma) * (1 << K):
            return None
        # Centre and radius on the half-grid: multiply by 2 to stay integral.
        c2 = [lo_i[i] + hi_i[i] for i in range(n)]
        r2 = [hi_i[i] - lo_i[i] for i in range(n)]
        # Work at grid 2**-(K+1): scale coefficients by an extra 2**(n-|S|).
        b = self.base_k1.copy()
        b = self._shift(b, c2)
        powers = np.ones(1 << n, dtype=object)
        for i in range(n):
            powers.reshape(-1, 2, 1 << i)[:, 1, :] *= r2[i]
        high = self.high
        rho = int(np.sum(np.abs(b[high]) * powers[high])) if high.any() else 0
        gradient = [int(b[1 << i]) for i in range(n)]
        cap = Fraction(gamma) * (1 << (K + 1))
        # Round the budget up: a larger feasible set keeps the bound valid.
        cap = -((-cap.numerator) // cap.denominator)
        solved = _knapsack(gradient, c2, r2, cap)
        if solved is None:
            return None
        linear, _ = solved
        bound = Fraction(int(b[0]) + linear + rho, self.D << ((K + 1) * n))
        if use_corner and float(self.float_value(hi_i)) < float(bound):
            bound = min(bound, self.value_at_grid(hi_i))
        return bound

    def value_at_grid(self, point_int):
        b = self._shift(self.base_k.copy(), point_int)
        return Fraction(int(b[0]), self.D << self.scale)

    def float_value(self, point_int):
        return _shift_float(self.base_float.copy(), self.n, [v / (1 << MAX_DEPTH) for v in point_int])[0]

    def value(self, point):
        return self.value_at_grid([self.grid(v) for v in point])


def monotone_on_unit_box(dense, n):
    """Exact check that every partial derivative is >= 0 on [0, 1]^n.

    For a multilinear ``f`` each partial derivative is multilinear in the
    other coordinates, so it is minimised at a vertex. The vertex values are
    the subset sums of the coefficients.
    """
    scale = lcm(*(Fraction(v).denominator for v in dense)) if dense else 1
    table = [int(Fraction(v) * scale) for v in dense]
    for i in range(n):
        bit = 1 << i
        for m in range(1 << n):
            if m & bit:
                table[m] += table[m ^ bit]
    return all(table[m | (1 << i)] >= table[m] for m in range(1 << n)
               for i in range(n) if not m & (1 << i))


# ------------------------------------------------------------ certificate

@dataclass(frozen=True)
class Leaf:
    lo: tuple
    hi: tuple
    upper: Fraction | None  # None: no feasible point in the box


@dataclass(frozen=True)
class Certificate:
    algorithm: str
    n: int
    gamma: Fraction
    relative_tolerance: Fraction
    absolute_floor: Fraction
    corner_bounds: bool
    leaves: tuple
    witness: tuple
    lower: Fraction
    upper: Fraction
    nodes: int
    status: str  # 'relative_optimal' or 'resource_limit'
    search_ms: float
    exact_ms: float

    def payload(self):
        s = str
        return dict(algorithm=self.algorithm, n=self.n, gamma=s(self.gamma),
                    relative_tolerance=s(self.relative_tolerance),
                    absolute_floor=s(self.absolute_floor), corner_bounds=self.corner_bounds,
                    witness=[s(v) for v in self.witness], lower=s(self.lower),
                    upper=s(self.upper), status=self.status,
                    leaves=[[[s(v) for v in leaf.lo], [s(v) for v in leaf.hi],
                             None if leaf.upper is None else s(leaf.upper)]
                            for leaf in self.leaves])

    def digest(self):
        return hashlib.sha256(json.dumps(self.payload(), separators=(',', ':')).encode()).hexdigest()


def target_met(lower, upper, relative_tolerance, absolute_floor):
    """Stopping rule: ``upper - lower <= max(relative_tolerance * upper, absolute_floor)``."""
    return upper - lower <= max(relative_tolerance * upper, absolute_floor)


def maximize(dense, n, gamma, *, relative_tolerance=Fraction(1, 1000),
             absolute_floor=Fraction(1, 10**12), max_nodes=8000, time_limit=15.0,
             incumbent=None):
    """Certify ``max f`` over the budgeted unit box to a relative tolerance.

    ``incumbent`` is an optional feasible rational point (for example the
    frozen optimizer's witness). The certificate's bounds are exact.
    """
    gamma = Fraction(gamma)
    relative_tolerance, absolute_floor = Fraction(relative_tolerance), Fraction(absolute_floor)
    exact = Exact(dense, n)
    corner_ok = monotone_on_unit_box(exact.dense, n)
    base = np.array([float(v) for v in exact.dense])
    g = float(gamma)
    started = time.perf_counter()

    best_value = exact.value((Fraction(0),) * n)
    best_point = (Fraction(0),) * n
    if incumbent is not None:
        value = exact.value(incumbent)
        if value > best_value and sum(incumbent) <= gamma:
            best_value, best_point = value, tuple(Fraction(v) for v in incumbent)
    best_float = float(best_value)

    def float_bound(lo, hi):
        c = [(lo[i] + hi[i]) / 2 for i in range(n)]
        r = [(hi[i] - lo[i]) / 2 for i in range(n)]
        a = _shift_float(base.copy(), n, c)
        rho = float(np.sum(np.abs(a) * _powers(n, r))) - abs(a[0]) - sum(abs(a[1 << i]) * r[i] for i in range(n))
        solved = _knapsack([a[1 << i] for i in range(n)], c, r, g)
        if solved is None:
            return None
        linear, h = solved
        bound = a[0] + linear + max(rho, 0.0)
        if corner_ok:
            bound = min(bound, float(_shift_float(base.copy(), n, list(hi))[0]))
        return bound, [c[i] + h[i] for i in range(n)], c, r

    def try_point(lo, hi, c, r):
        """Exact feasible point from the exact knapsack on this box."""
        nonlocal best_value, best_point, best_float
        cf = [Fraction(v) for v in c]
        rf = [Fraction(v) for v in r]
        a = _shift_float(base.copy(), n, c)
        solved = _knapsack([a[1 << i] for i in range(n)], cf, rf, gamma)
        if solved is None:
            return
        point = tuple(cf[i] + solved[1][i] for i in range(n))
        if sum(point) > gamma:
            return
        point = tuple(Fraction(round(v * (1 << MAX_DEPTH)), 1 << MAX_DEPTH) for v in point)
        while sum(point) > gamma:  # rounding may overshoot by one grid step
            j = max(range(n), key=lambda k: point[k])
            point = point[:j] + (point[j] - Fraction(1, 1 << MAX_DEPTH),) + point[j + 1:]
        value = exact.value(point)
        if value > best_value:
            best_value, best_point, best_float = value, point, float(value)

    heap, counter, nodes = [], 0, 1
    lo0, hi0 = (0.0,) * n, (1.0,) * n

    def make(lo, hi, depth):
        """Tree node: [lo, hi, float bound or None if infeasible, children]."""
        nonlocal counter
        node = [lo, hi, None, None]
        result = float_bound(lo, hi)
        if result is None:
            return node
        bound, point, c, r = result
        node[2] = bound
        if sum(point) <= g:
            value = float(_shift_float(base.copy(), n, point)[0])
            if value > best_float * (1 + 1e-12):
                try_point(lo, hi, c, r)
        counter += 1
        heapq.heappush(heap, (-bound, counter, node, depth))
        return node

    root = make(lo0, hi0, (0,) * n)
    margin = 1e-9  # float slack; the exact phase decides
    while heap and nodes + 2 <= max_nodes and time.perf_counter() - started < time_limit:
        bound = -heap[0][0]
        if bound - best_float <= float(max(relative_tolerance * Fraction(bound), absolute_floor)) * (1 - margin):
            break
        _, _, node, depth = heap[0]
        lo, hi = node[0], node[1]
        choices = [i for i in range(n) if depth[i] < MAX_DEPTH]
        if not choices:
            break
        heapq.heappop(heap)
        # Widest coordinate first, ties to the lowest index. Splitting by the
        # coordinate's share of the bound was tried and needed more nodes.
        split = max(choices, key=lambda i: (hi[i] - lo[i], -i))
        mid = (lo[split] + hi[split]) / 2
        deeper = depth[:split] + (depth[split] + 1,) + depth[split + 1:]
        nodes += 2
        node[3] = (make(lo, hi[:split] + (mid,) + hi[split + 1:], deeper),
                   make(lo[:split] + (mid,) + lo[split + 1:], hi, deeper))
    search_ms = (time.perf_counter() - started) * 1000

    # Exact phase. Collapse the search tree top-down: a node whose exact
    # bound is already within the cutoff certifies its whole subtree.
    started = time.perf_counter()
    open_bounds = [-entry[0] for entry in heap]
    if open_bounds and max(open_bounds) - best_float > float(
            max(relative_tolerance * Fraction(max(open_bounds)), absolute_floor)):
        cutoff = Fraction(max(open_bounds)) * (1 + Fraction(1, 10**9))
    else:
        cutoff = max(best_value / (1 - relative_tolerance), best_value + absolute_floor)
    leaves, stack = [], [root]
    while stack:
        lo, hi, bound, children = stack.pop()
        lo_f, hi_f = tuple(map(Fraction, lo)), tuple(map(Fraction, hi))
        if children is None:
            leaves.append(Leaf(lo_f, hi_f, exact.leaf_bound(lo_f, hi_f, gamma, corner_ok)))
            continue
        if bound is not None and bound <= float(cutoff):
            exact_bound = exact.leaf_bound(lo_f, hi_f, gamma, corner_ok)
            if exact_bound is None or exact_bound <= cutoff:
                leaves.append(Leaf(lo_f, hi_f, exact_bound))
                continue
        stack.extend(children)
    exact_ms = (time.perf_counter() - started) * 1000
    leaves.sort(key=lambda leaf: (leaf.lo, leaf.hi))
    upper = max([best_value] + [leaf.upper for leaf in leaves if leaf.upper is not None])
    status = ('relative_optimal' if target_met(best_value, upper, relative_tolerance, absolute_floor)
              else 'resource_limit')
    return Certificate(ALGORITHM, n, gamma, relative_tolerance, absolute_floor, corner_ok,
                       tuple(leaves), best_point, best_value, upper, nodes, status,
                       round(search_ms, 3), round(exact_ms, 3))
