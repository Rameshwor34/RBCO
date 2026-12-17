"""Independent audit of ``robust_bnb`` certificates.

This module shares no code with the solver. It re-derives everything that
the certificate claims from the frozen research polynomial:

1. **witness**: the witness lies in the unit box, satisfies the budget, and
   its value under the frozen engine's budget-checked evaluator
   (``RobustRiskPolynomial.evaluate_deviations``) equals the certified
   lower bound;
2. **partition**: the leaves tile ``[0, 1]^n`` exactly, as a tree of
   dyadic halvings;
3. **leaf bounds**: for every leaf, a valid upper bound is recomputed in
   exact arithmetic with a separately written re-centring, remainder and
   knapsack, at a grid chosen for that leaf. The leaf's claimed bound must
   be at least this value, or the leaf must be infeasible. Corner bounds
   are accepted only after an independent exact check that the polynomial
   is nondecreasing on the unit box;
4. **result**: the certified upper bound is the maximum of the leaf bounds
   and the lower bound, and the reported status follows from the stated
   stopping rule.
"""
from __future__ import annotations

from fractions import Fraction
from math import lcm

import numpy as np


def _int_table(dense):
    scale = lcm(*(Fraction(v).denominator for v in dense)) if dense else 1
    return [int(Fraction(v) * scale) for v in dense], scale


def nondecreasing(dense, n):
    """Exact: every vertex difference of ``f`` along each axis is >= 0."""
    values, _ = _int_table(dense)
    table = np.array(values, dtype=object)
    for i in range(n):  # zeta transform: vertex values are subset sums
        view = table.reshape(-1, 2, 1 << i)
        view[:, 1, :] += view[:, 0, :]
    for i in range(n):
        view = table.reshape(-1, 2, 1 << i)
        if (view[:, 1, :] - view[:, 0, :] < 0).any():
            return False
    return True


def _grid_exponent(values):
    exponent = 0
    for v in values:
        d = Fraction(v).denominator
        if d & (d - 1):
            raise ValueError('leaf corner is not dyadic')
        exponent = max(exponent, d.bit_length() - 1)
    return exponent


def budget_linear_max(gradient, centre, radius, cap):
    """max sum g_i h_i, |h_i| <= r_i, sum(c_i + h_i) <= cap (ints); None if empty.

    Greedy by decreasing gradient is optimal for this LP: unit weights, box
    bounds and one budget row (fractional knapsack).
    """
    base = sum(c - r for c, r in zip(centre, radius))
    if base > cap:
        return None
    value = -sum(g * r for g, r in zip(gradient, radius))
    room = cap - base
    for g, r in sorted(zip(gradient, radius), key=lambda pair: -pair[0]):
        if g <= 0 or room == 0:
            break
        take = min(2 * r, room)
        value += g * take
        room -= take
    return value


class Recentre:
    """Exact re-centring of ``f`` on a dyadic grid, with integer arithmetic."""

    def __init__(self, dense, n):
        self.n = n
        ints, self.scale = _int_table(dense)
        self.ints = np.array(ints, dtype=object)
        self.pop = np.array([bin(m).count('1') for m in range(1 << n)])
        self.high = self.pop >= 2

    def at(self, centre_num, shift):
        """Coefficients of ``h -> f(c + h)`` scaled by ``scale * 2**(shift*n)``.

        ``c_i = centre_num[i] / 2**shift`` and ``h`` is in units of ``2**-shift``.
        """
        n = self.n
        out = np.array([int(a) << (shift * (n - int(k))) for a, k in zip(self.ints, self.pop)],
                       dtype=object)
        for i in range(n):  # f(c + h): substitute d_i = c_i + h_i one axis at a time
            if centre_num[i]:
                pairs = out.reshape(-1, 2, 1 << i)
                pairs[:, 0, :] = pairs[:, 0, :] + pairs[:, 1, :] * centre_num[i]
        return out


def leaf_upper(model, lo, hi, gamma, claimed=None, monotone=False):
    """Exact valid upper bound on the feasible part of ``[lo, hi]``, or None.

    With ``claimed`` given, the corner bound is computed only when the
    centred bound alone would exceed the claim.
    """
    n = model.n
    if sum(lo, Fraction(0)) > gamma:
        return None
    # A grid fine enough for the corners and the budget, so nothing is rounded.
    shift = _grid_exponent(list(lo) + list(hi) + [gamma]) + 1
    unit = 1 << shift
    centre = [int((lo[i] + hi[i]) * unit / 2) for i in range(n)]
    radius = [int((hi[i] - lo[i]) * unit / 2) for i in range(n)]
    coeffs = model.at(centre, shift)
    powers = np.ones(1 << n, dtype=object)
    for i in range(n):
        pairs = powers.reshape(-1, 2, 1 << i)
        pairs[:, 1, :] = pairs[:, 1, :] * radius[i]
    remainder = int(np.sum(np.abs(coeffs[model.high]) * powers[model.high])) if model.high.any() else 0
    cap = int(Fraction(gamma) * unit)
    linear = budget_linear_max([int(coeffs[1 << i]) for i in range(n)], centre, radius, cap)
    if linear is None:
        return None
    bound = Fraction(int(coeffs[0]) + linear + remainder, model.scale << (shift * n))
    if monotone and (claimed is None or claimed < bound):
        corner_shift = _grid_exponent(hi)
        corner = model.at([int(v * (1 << corner_shift)) for v in hi], corner_shift)
        bound = min(bound, Fraction(int(corner[0]), model.scale << (corner_shift * n)))
    return bound


def tiles_unit_box(leaves, n):
    """Exact check that the leaf boxes are a dyadic halving of [0, 1]^n."""
    zero, one = Fraction(0), Fraction(1)

    def cover(lo, hi, boxes):
        if len(boxes) == 1:
            return boxes[0] == (lo, hi)
        if not boxes or (lo, hi) in boxes:
            return False
        for i in range(n):
            mid = (lo[i] + hi[i]) / 2
            left = [b for b in boxes if b[1][i] <= mid]
            right = [b for b in boxes if b[0][i] >= mid]
            if left and right and len(left) + len(right) == len(boxes):
                return (cover(lo, hi[:i] + (mid,) + hi[i + 1:], left)
                        and cover(lo[:i] + (mid,) + lo[i + 1:], hi, right))
        return False

    return cover((zero,) * n, (one,) * n, [(leaf.lo, leaf.hi) for leaf in leaves])


def audit(polynomial, certificate):
    """Return four ``(name, ok, detail)`` verdicts for a robust_bnb certificate."""
    n = len(polynomial.coordinates)
    gamma = Fraction(polynomial.gamma_u)
    dense = polynomial.deviation_coefficients
    results = []

    # 1. witness
    w = certificate.witness
    try:
        ok = (len(w) == n and all(0 <= v <= 1 for v in w) and sum(w, Fraction(0)) <= gamma
              and polynomial.evaluate_deviations(dict(zip(polynomial.coordinates, w)))
              == certificate.lower)
        detail = ('Witness is feasible and the frozen evaluator returns the certified lower bound'
                  if ok else 'Witness value or feasibility does not match the lower bound')
    except (ValueError, TypeError) as error:
        ok, detail = False, str(error)
    results.append(('witness', ok, detail))

    # 2. partition
    ok = certificate.n == n and tiles_unit_box(certificate.leaves, n)
    results.append(('partition', ok, f'{len(certificate.leaves)} leaves tile the unit box'
                    if ok else 'Leaves do not tile the unit box'))

    # 3. leaf bounds
    model = Recentre(dense, n)
    monotone = nondecreasing(dense, n)
    if certificate.corner_bounds and not monotone:
        results.append(('leaf bounds', False, 'Corner bounds used, but f is not monotone'))
    else:
        bad = 0
        for leaf in certificate.leaves:
            recomputed = leaf_upper(model, leaf.lo, leaf.hi, gamma, leaf.upper,
                                    monotone and certificate.corner_bounds)
            if recomputed is None:
                continue
            if leaf.upper is None or leaf.upper < recomputed:
                bad += 1
        ok = bad == 0
        results.append(('leaf bounds', ok,
                        f'{len(certificate.leaves)} leaf bounds re-derived independently'
                        + ('' if ok else f'; {bad} claimed bounds are too small')))

    # 4. result
    bounds = [leaf.upper for leaf in certificate.leaves if leaf.upper is not None]
    upper = max([certificate.lower] + bounds)
    gap = certificate.upper - certificate.lower
    met = gap <= max(certificate.relative_tolerance * certificate.upper, certificate.absolute_floor)
    expected = 'relative_optimal' if met else 'resource_limit'
    ok = upper == certificate.upper and certificate.status == expected and gap >= 0
    results.append(('result', ok, f'Status {certificate.status} follows from the gap'
                    if ok else f'Expected status {expected} and upper bound {upper}'))
    return results
