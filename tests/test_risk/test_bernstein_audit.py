"""Independent mathematical audit tests for exact Bernstein box bounds."""

from __future__ import annotations

from fractions import Fraction
import random
import unittest

from rbco.risk.bernstein import bernstein_box_bounds
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate


def _independent_eval_multilinear(
    coefficients: tuple[Fraction, ...],
    point: tuple[Fraction, ...],
) -> Fraction:
    """Evaluate a multilinear polynomial directly from subset masks."""
    total = Fraction(0)
    for mask, coeff in enumerate(coefficients):
        if coeff == 0:
            continue
        term = coeff
        for idx, val in enumerate(point):
            if mask & (1 << idx):
                term *= val
        total += term
    return total


def _independent_corner_values(
    coefficients: tuple[Fraction, ...],
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
) -> tuple[Fraction, ...]:
    """Enumerate all 2**N box corners using independent monomial evaluation."""
    n = len(lower)
    values = []
    for mask in range(1 << n):
        corner = tuple(
            upper[i] if (mask & (1 << i)) else lower[i] for i in range(n)
        )
        values.append(_independent_eval_multilinear(coefficients, corner))
    return tuple(values)


class TestBernsteinMathematicalAudit(unittest.TestCase):
    def test_zero_dimensional_and_constant_polynomials(self):
        poly_0d = RobustRiskPolynomial(
            coordinates=(),
            probability_coefficients=(Fraction(3, 7),),
            deviation_coefficients=(Fraction(3, 7),),
            gamma_u=Fraction(0),
        )
        bounds_0d = bernstein_box_bounds(poly_0d, {}, {})
        self.assertEqual(bounds_0d.coefficients, (Fraction(3, 7),))
        self.assertEqual(bounds_0d.lower_bound, Fraction(3, 7))
        self.assertEqual(bounds_0d.upper_bound, Fraction(3, 7))

        c0 = EdgeTimeCoordinate("e0", 0)
        c1 = EdgeTimeCoordinate("e1", 0)
        poly_const = RobustRiskPolynomial(
            coordinates=(c0, c1),
            probability_coefficients=(
                Fraction(5, 11),
                Fraction(0),
                Fraction(0),
                Fraction(0),
            ),
            deviation_coefficients=(
                Fraction(5, 11),
                Fraction(0),
                Fraction(0),
                Fraction(0),
            ),
            gamma_u=Fraction(2),
        )
        bounds_const = bernstein_box_bounds(
            poly_const,
            {c0: Fraction(1, 5), c1: Fraction(2, 7)},
            {c0: Fraction(4, 5), c1: Fraction(6, 7)},
        )
        self.assertEqual(bounds_const.coefficients, (Fraction(5, 11),) * 4)
        self.assertEqual(bounds_const.lower_bound, Fraction(5, 11))
        self.assertEqual(bounds_const.upper_bound, Fraction(5, 11))

    def test_deterministic_random_rational_polynomials_against_independent_oracle(
        self,
    ):
        rng = random.Random(20261203)
        for n in range(1, 5):
            coords = tuple(EdgeTimeCoordinate(f"e{i}", i % 2) for i in range(n))
            for _ in range(5):
                coeffs = tuple(
                    Fraction(rng.randint(-17, 17), rng.randint(1, 13))
                    for _ in range(1 << n)
                )
                poly = RobustRiskPolynomial(
                    coordinates=coords,
                    probability_coefficients=coeffs,
                    deviation_coefficients=coeffs,
                    gamma_u=Fraction(n),
                )
                lower_t = tuple(
                    Fraction(rng.randint(0, 4), 9) for _ in range(n)
                )
                upper_t = tuple(
                    lower_t[i] + Fraction(rng.randint(0, 4), 9)
                    for i in range(n)
                )
                lower_map = dict(zip(coords, lower_t))
                upper_map = dict(zip(coords, upper_t))

                result = bernstein_box_bounds(poly, lower_map, upper_map)
                expected_corners = _independent_corner_values(
                    coeffs, lower_t, upper_t
                )
                self.assertEqual(result.coefficients, expected_corners)
                self.assertEqual(result.lower_bound, min(expected_corners))
                self.assertEqual(result.upper_bound, max(expected_corners))

                # Interior rational point must lie within [lower_bound, upper_bound].
                midpoint = tuple((l + u) / 2 for l, u in zip(lower_t, upper_t))
                mid_val = _independent_eval_multilinear(coeffs, midpoint)
                self.assertLessEqual(result.lower_bound, mid_val)
                self.assertLessEqual(mid_val, result.upper_bound)

    def test_degenerate_and_zero_width_boxes(self):
        c0 = EdgeTimeCoordinate("e0", 0)
        c1 = EdgeTimeCoordinate("e1", 0)
        coeffs = (Fraction(1, 3), Fraction(-2, 5), Fraction(4, 7), Fraction(3, 4))
        poly = RobustRiskPolynomial(
            coordinates=(c0, c1),
            probability_coefficients=coeffs,
            deviation_coefficients=coeffs,
            gamma_u=Fraction(2),
        )
        # Zero-width on c0, non-degenerate on c1
        lower = {c0: Fraction(1, 4), c1: Fraction(1, 5)}
        upper = {c0: Fraction(1, 4), c1: Fraction(4, 5)}
        result = bernstein_box_bounds(poly, lower, upper)
        expected = _independent_corner_values(
            coeffs, (Fraction(1, 4), Fraction(1, 5)), (Fraction(1, 4), Fraction(4, 5))
        )
        self.assertEqual(result.coefficients, expected)

        # Point box (zero-width on all coordinates)
        pt = {c0: Fraction(1, 3), c1: Fraction(2, 3)}
        pt_result = bernstein_box_bounds(poly, pt, pt)
        pt_val = _independent_eval_multilinear(
            coeffs, (Fraction(1, 3), Fraction(2, 3))
        )
        self.assertEqual(pt_result.lower_bound, pt_val)
        self.assertEqual(pt_result.upper_bound, pt_val)

    def test_coordinate_permutation_invariance(self):
        c0 = EdgeTimeCoordinate("a", 0)
        c1 = EdgeTimeCoordinate("b", 0)
        c2 = EdgeTimeCoordinate("c", 1)
        coeffs = (
            Fraction(1, 2),
            Fraction(-1, 3),
            Fraction(2, 5),
            Fraction(1, 7),
            Fraction(-3, 4),
            Fraction(5, 6),
            Fraction(1, 9),
            Fraction(-2, 11),
        )
        poly = RobustRiskPolynomial((c0, c1, c2), coeffs, coeffs, Fraction(3))

        # Permute order to (c2, c0, c1): old_bit0 -> new_bit1, old_bit1 -> new_bit2, old_bit2 -> new_bit0
        perm_coords = (c2, c0, c1)
        perm_coeffs = []
        for new_mask in range(8):
            old_mask = (
                ((new_mask >> 1) & 1)
                | (((new_mask >> 2) & 1) << 1)
                | ((new_mask & 1) << 2)
            )
            perm_coeffs.append(coeffs[old_mask])
        perm_poly = RobustRiskPolynomial(
            perm_coords, tuple(perm_coeffs), tuple(perm_coeffs), Fraction(3)
        )

        lower = {c0: Fraction(1, 8), c1: Fraction(1, 4), c2: Fraction(1, 3)}
        upper = {c0: Fraction(5, 8), c1: Fraction(3, 4), c2: Fraction(2, 3)}

        b1 = bernstein_box_bounds(poly, lower, upper)
        b2 = bernstein_box_bounds(perm_poly, lower, upper)
        self.assertEqual(b1.lower_bound, b2.lower_bound)
        self.assertEqual(b1.upper_bound, b2.upper_bound)

    def test_subdivision_preserves_box_extrema(self):
        c0 = EdgeTimeCoordinate("e0", 0)
        c1 = EdgeTimeCoordinate("e1", 0)
        coeffs = (Fraction(0), Fraction(1), Fraction(1), Fraction(-2))
        poly = RobustRiskPolynomial((c0, c1), coeffs, coeffs, Fraction(2))
        lower = {c0: Fraction(1, 6), c1: Fraction(1, 5)}
        upper = {c0: Fraction(5, 6), c1: Fraction(4, 5)}
        mid = Fraction(1, 2)

        parent = bernstein_box_bounds(poly, lower, upper)
        left = bernstein_box_bounds(poly, lower, {c0: mid, c1: upper[c1]})
        right = bernstein_box_bounds(poly, {c0: mid, c1: lower[c1]}, upper)

        self.assertEqual(
            min(left.lower_bound, right.lower_bound), parent.lower_bound
        )
        self.assertEqual(
            max(left.upper_bound, right.upper_bound), parent.upper_bound
        )

    def test_invalid_box_inputs_are_rejected(self):
        c0 = EdgeTimeCoordinate("e0", 0)
        poly = RobustRiskPolynomial(
            (c0,), (Fraction(0), Fraction(1)), (Fraction(0), Fraction(1)), Fraction(1)
        )
        # Inverted interval
        with self.assertRaises(ValueError):
            bernstein_box_bounds(poly, {c0: Fraction(3, 4)}, {c0: Fraction(1, 4)})
        # Out of [0, 1]
        with self.assertRaises(ValueError):
            bernstein_box_bounds(poly, {c0: Fraction(-1, 4)}, {c0: Fraction(1, 4)})
        with self.assertRaises(ValueError):
            bernstein_box_bounds(poly, {c0: Fraction(0)}, {c0: Fraction(5, 4)})
        # Non-finite float
        with self.assertRaises(ValueError):
            bernstein_box_bounds(poly, {c0: 0.0}, {c0: float("nan")})
        # Boolean
        with self.assertRaises(TypeError):
            bernstein_box_bounds(poly, {c0: False}, {c0: Fraction(1)})


if __name__ == "__main__":
    unittest.main()
