"""Exact deviation-budget arithmetic shared by every RBCO feasibility path.

The global budgeted uncertainty set constrains deviations by

    sum_i d_i <= gamma_u,

where ``gamma_u`` is a single horizon-wide budget. Several modules must
decide whether a particular deviation vector, box, or witness is
admissible. They must all agree on the arithmetic and on the comparison
rule, otherwise a search can accept a witness that the evaluator rejects,
or a verifier can accept a certificate that its own search could not
produce.

Representation contract
-----------------------

The conversion rule is defined once in :mod:`rbco.exact`; this module
re-exports it. Rational inputs are preserved exactly, other real inputs
are interpreted as their exact binary value, non-finite values are
rejected, and booleans are rejected because ``True`` is not a deviation.
"""

from __future__ import annotations

from collections.abc import Iterable
from fractions import Fraction
from typing import Any

from rbco.exact import exact_fraction

__all__ = [
    "box_budget_infeasible",
    "budget_exceeded",
    "deviation_budget_sum",
    "exact_fraction",
    "require_deviation_budget",
]


def deviation_budget_sum(
    deviations: Iterable[Any],
    name: str = "deviations",
) -> Fraction:
    """Return the exact sum of a deviation sequence."""

    total = Fraction(0)

    for index, deviation in enumerate(deviations):
        total += exact_fraction(deviation, f"{name}[{index}]")

    return total


def budget_exceeded(total: Fraction, gamma_u: Any) -> bool:
    """Return whether ``total`` strictly exceeds the global budget.

    Equality is feasible: the uncertainty set permits ``sum(d_i) ==
    gamma_u`` exactly.
    """

    return total > exact_fraction(gamma_u, "gamma_u")


def box_budget_infeasible(
    lower: Iterable[Any],
    gamma_u: Any,
) -> bool:
    """Return whether a deviation box is certainly budget-infeasible.

    A box with coordinate lower bounds ``l_i`` contains a feasible point
    only if ``sum_i l_i <= gamma_u``. Because every deviation is
    nonnegative, ``sum_i l_i > gamma_u`` proves the whole box infeasible.
    """

    return budget_exceeded(
        deviation_budget_sum(lower, "box_lower"),
        gamma_u,
    )


def require_deviation_budget(
    deviations: Iterable[Any],
    gamma_u: Any,
    context: str = "The sum of deviations",
) -> Fraction:
    """Raise ``ValueError`` unless the deviations satisfy the budget.

    Returns the exact total so callers can reuse it without recomputing.
    """

    total = deviation_budget_sum(deviations)
    budget = exact_fraction(gamma_u, "gamma_u")

    if total > budget:
        raise ValueError(
            f"{context} exceeds gamma_u: {total!r} > {budget!r}."
        )

    return total
