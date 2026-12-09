"""Turn a global deviation budget into one exact admissible plan.

The uncertainty set constrains a *global* budget ``sum_i d_i <= gamma_u``.
Nothing in the repository turned that budget into a concrete deviation
vector, so a caller who wanted a feasible worst-case candidate had to
invent a split. Inventing one is easy to get wrong: floats drift, the sum
overshoots, and the evaluator then rejects the vector that the caller
believed was admissible.

This module writes the plan down: coordinates in canonical order, each one
raised to 1 until the budget runs out, and the last raised coordinate
carrying the exact remainder. The sum equals the budget exactly, because
every value is a ``Fraction``.

The plan is a *feasible point*, not a worst case. It says nothing about the
risk; it only guarantees the evaluator will accept the vector.
"""

from __future__ import annotations

from fractions import Fraction
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from rbco.exact import exact_fraction
from rbco.uncertainty.types import (
    EdgeTimeCoordinate,
    sorted_coordinates,
)


def deviation_plan(
    coordinates: Iterable[EdgeTimeCoordinate],
    gamma_u: Any,
) -> Mapping[EdgeTimeCoordinate, Fraction]:
    """Return an admissible deviation vector that uses the whole budget.

    Deviation 1 means "raise this coordinate to its upper probability".
    The plan fills coordinates in canonical transition-first order, so the
    same inputs always give the same mapping.
    """

    ordered = sorted_coordinates(coordinates)
    budget = exact_fraction(gamma_u, "gamma_u")

    if budget < 0:
        raise ValueError(f"gamma_u must be nonnegative: got {budget!r}.")

    if budget > len(ordered):
        raise ValueError(
            "gamma_u cannot exceed the number of coordinates: "
            f"gamma_u={budget!r}, N={len(ordered)}."
        )

    remaining = budget
    plan: dict[EdgeTimeCoordinate, Fraction] = {}

    for coordinate in ordered:
        if remaining <= 0:
            plan[coordinate] = Fraction(0)
            continue

        share = min(Fraction(1), remaining)
        plan[coordinate] = share
        remaining -= share

    if remaining != 0:  # pragma: no cover - the loop cannot leave a remainder
        raise RuntimeError(
            f"The plan left {remaining!r} of the budget unassigned."
        )

    return MappingProxyType(plan)
