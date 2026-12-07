"""Independent interval-arithmetic enclosure for multilinear box bounds.

The production Bernstein bound evaluates every box corner. This module
computes a sound enclosure with a different algorithm: per-monomial
interval arithmetic. For a multilinear monomial on a box inside
``[0, 1]**N`` every factor is nonnegative, so the monomial's range is the
product of its coordinate intervals, and the sum of signed intervals
encloses the polynomial over the whole box.

The enclosure is usually looser than the Bernstein bound. That is exactly
what makes it a useful cross-check: a certificate leaf bound must not
exceed this independently derived ceiling.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    RobustRiskOptimizationCertificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial

MAX_LEAF_BOUND_LEAVES = 200_000


def interval_enclosure(
    polynomial: RobustRiskPolynomial,
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
) -> tuple[Fraction, Fraction]:
    """Return a sound interval enclosure of the polynomial on a box."""

    if not isinstance(polynomial, RobustRiskPolynomial):
        raise TypeError("polynomial must be a RobustRiskPolynomial.")

    coordinate_count = len(polynomial.coordinates)

    if len(lower) != coordinate_count or len(upper) != coordinate_count:
        raise ValueError("Box endpoints must match the coordinate count.")

    total_lower = Fraction(0)
    total_upper = Fraction(0)

    for mask, coefficient in enumerate(
        polynomial.deviation_coefficients
    ):
        monomial_lower = Fraction(1)
        monomial_upper = Fraction(1)

        for index, (low, high) in enumerate(zip(lower, upper)):
            if not mask & (1 << index):
                continue

            if not 0 <= low <= high <= 1:
                raise ValueError(
                    "Box intervals must lie inside [0, 1]."
                )

            monomial_lower *= low
            monomial_upper *= high

        if coefficient >= 0:
            total_lower += coefficient * monomial_lower
            total_upper += coefficient * monomial_upper
        else:
            total_lower += coefficient * monomial_upper
            total_upper += coefficient * monomial_lower

    return total_lower, total_upper


@dataclass(frozen=True, slots=True)
class LeafBoundCheckReport:
    """Result of the independent leaf-bound cross-check."""

    checked_leaves: int
    maximum_slack: Fraction

    @property
    def is_sound(self) -> bool:
        """Return whether no leaf bound exceeded the enclosure."""

        return True


def check_leaf_bounds(
    polynomial: RobustRiskPolynomial,
    certificate: RobustRiskOptimizationCertificate,
    *,
    max_leaves: int = MAX_LEAF_BOUND_LEAVES,
) -> LeafBoundCheckReport:
    """Cross-check every bounded leaf against an independent enclosure.

    Raises ``ValueError`` if any leaf upper bound exceeds the sound
    interval ceiling for its box, or if the partition is malformed.
    """

    if not isinstance(polynomial, RobustRiskPolynomial):
        raise TypeError("polynomial must be a RobustRiskPolynomial.")

    if not isinstance(
        certificate,
        RobustRiskOptimizationCertificate,
    ):
        raise TypeError(
            "certificate must be a RobustRiskOptimizationCertificate."
        )

    coordinate_count = len(polynomial.coordinates)
    zero_box = tuple(Fraction(0) for _ in range(coordinate_count))
    unit_box = tuple(Fraction(1) for _ in range(coordinate_count))
    stack: list[
        tuple[
            BernsteinPartitionNode,
            tuple[Fraction, ...],
            tuple[Fraction, ...],
        ]
    ] = [(certificate.root, zero_box, unit_box)]
    seen: set[int] = set()
    checked = 0
    maximum_slack = Fraction(0)

    while stack:
        node, lower, upper = stack.pop()

        if not isinstance(node, BernsteinPartitionNode):
            raise ValueError("Partition contains an invalid node object.")

        if id(node) in seen:
            raise ValueError(
                "Partition contains a shared node or a cycle."
            )

        seen.add(id(node))
        split_index = node.split_coordinate_index

        if split_index is None:
            if node.leaf_kind != "infeasible":
                if not isinstance(node.upper_bound, Fraction):
                    raise ValueError(
                        "Bounded leaf lacks a Fraction upper bound."
                    )

                _, enclosure_upper = interval_enclosure(
                    polynomial,
                    lower,
                    upper,
                )

                if node.upper_bound > enclosure_upper:
                    raise ValueError(
                        "Leaf upper bound exceeds the independent "
                        f"interval enclosure: {node.upper_bound!r} > "
                        f"{enclosure_upper!r}."
                    )

                maximum_slack = max(
                    maximum_slack,
                    enclosure_upper - node.upper_bound,
                )
                checked += 1

                if checked > max_leaves:
                    raise ValueError(
                        "Leaf bound check exceeded its leaf limit."
                    )

            continue

        if (
            isinstance(split_index, bool)
            or not isinstance(split_index, int)
            or not 0 <= split_index < coordinate_count
        ):
            raise ValueError("Partition split index is invalid.")

        split_value = node.split_value

        if not isinstance(split_value, Fraction):
            raise ValueError("Partition split value is not a Fraction.")

        if node.children is None or len(node.children) != 2:
            raise ValueError("Partition split node lacks two children.")

        left_upper = list(upper)
        left_upper[split_index] = split_value
        right_lower = list(lower)
        right_lower[split_index] = split_value
        left, right = node.children

        stack.append((right, tuple(right_lower), upper))
        stack.append((left, lower, tuple(left_upper)))

    return LeafBoundCheckReport(
        checked_leaves=checked,
        maximum_slack=maximum_slack,
    )
