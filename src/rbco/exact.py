"""Exact rational conversion at every RBCO numeric boundary.

Where exactness begins and ends
-------------------------------

RBCO keeps its risk arithmetic exact wherever it can: coefficients, box
endpoints, budgets, and witnesses are ``fractions.Fraction`` values, and
all comparisons between them are exact rational comparisons.

That exactness is relative to *stored* values, not to discarded input
text. This module defines the one conversion rule the whole package uses:

- a ``numbers.Rational`` input (including ``Fraction`` and ``int``) is
  converted with ``Fraction(value)`` and therefore preserved exactly, with
  no float round trip and no upper bound on numerator or denominator size;
- any other finite ``numbers.Real`` input is converted to Python ``float``
  and then to ``Fraction.from_float``, which is exact for that binary
  float. A caller who passes the decimal literal ``0.1`` gets the exact
  value of the nearest double, not ``1/10``;
- non-finite values are rejected with ``ValueError``;
- booleans, strings, and non-real objects are rejected with ``TypeError``.

The uncertainty-set constructors additionally normalize probabilities to
Python floats, because the fixed-probability simulation API consumes
floats. The exact binary rational of each stored float is what later
Fracts use. Budgets are the exception: the uncertainty set retains the
caller's value in ``exact_gamma_u`` so a rational budget is never weakened
to the nearest binary float.
"""

from __future__ import annotations

from fractions import Fraction
from math import isfinite
from numbers import Rational, Real
from typing import Any


def exact_fraction(value: Any, name: str = "value") -> Fraction:
    """Return the exact rational meaning of one real value."""

    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real numeric value.")

    if isinstance(value, Rational):
        return Fraction(value)

    numeric_value = float(value)

    if not isfinite(numeric_value):
        raise ValueError(f"{name} must be finite.")

    return Fraction.from_float(numeric_value)


def exact_probability(value: Any, name: str = "probability") -> Fraction:
    """Return the exact value of one probability in [0, 1]."""

    probability = exact_fraction(value, name)

    if not 0 <= probability <= 1:
        raise ValueError(f"{name} must lie in [0, 1].")

    return probability
