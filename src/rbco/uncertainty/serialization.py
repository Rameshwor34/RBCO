"""Deterministic exact serialization of budgeted uncertainty sets.

A serialized uncertainty set must round-trip to a set that is *identical*
for every purpose the risk model cares about: the same coordinates in the
same canonical order, the same exact binary-rational probabilities, and the
same exact budget.

Format
------

``rbco.uncertainty.budgeted.v1`` records

- ``schema``: a fixed version string, so a reader can refuse unknown data;
- ``gamma_u``: a ``{"numerator", "denominator"}`` pair holding the
  caller's exact budget, which may be a non-dyadic rational;
- ``coordinates``: the canonical transition-first order, each entry an
  ``edge_id`` and a ``time_index``;
- ``nominal_probabilities`` and ``upper_probabilities``: the exact binary
  rational of each stored float probability, in coordinate order.

Probabilities are stored as the exact rational value of the Python float
held by the uncertainty set, so decoding returns the same floats. No
decimal formatting is involved and no precision is lost.
"""

from __future__ import annotations

from fractions import Fraction
import json
from typing import Any

from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

SCHEMA_VERSION = "rbco.uncertainty.budgeted.v1"


def _fraction_pair(value: Fraction) -> dict[str, int]:
    return {
        "numerator": value.numerator,
        "denominator": value.denominator,
    }


def to_canonical_dict(
    uncertainty: Any,
) -> dict[str, Any]:
    """Return a canonical, JSON-compatible representation."""

    if not isinstance(
        uncertainty,
        BudgetedProbabilityUncertaintySet,
    ):
        raise TypeError(
            "uncertainty must be a BudgetedProbabilityUncertaintySet."
        )

    coordinates = uncertainty.coordinates

    return {
        "schema": SCHEMA_VERSION,
        "gamma_u": _fraction_pair(uncertainty.exact_gamma_u),
        "coordinates": [
            {
                "edge_id": coordinate.edge_id,
                "time_index": coordinate.time_index,
            }
            for coordinate in coordinates
        ],
        "nominal_probabilities": [
            _fraction_pair(
                Fraction.from_float(
                    uncertainty.nominal_probabilities[coordinate]
                )
            )
            for coordinate in coordinates
        ],
        "upper_probabilities": [
            _fraction_pair(
                Fraction.from_float(
                    uncertainty.upper_probabilities[coordinate]
                )
            )
            for coordinate in coordinates
        ],
    }


def to_canonical_json(uncertainty: Any) -> str:
    """Return deterministic canonical JSON for an uncertainty set."""

    return json.dumps(
        to_canonical_dict(uncertainty),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )


def canonical_sha256(uncertainty: Any) -> str:
    """Return the SHA-256 of the canonical JSON encoding."""

    import hashlib

    return hashlib.sha256(
        to_canonical_json(uncertainty).encode("ascii")
    ).hexdigest()
