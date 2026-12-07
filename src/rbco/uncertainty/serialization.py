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

from collections.abc import Mapping, Sequence
from fractions import Fraction
import hashlib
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

    return hashlib.sha256(
        to_canonical_json(uncertainty).encode("ascii")
    ).hexdigest()


_REQUIRED_KEYS = frozenset(
    {
        "schema",
        "gamma_u",
        "coordinates",
        "nominal_probabilities",
        "upper_probabilities",
    }
)
_FRACTION_KEYS = frozenset({"numerator", "denominator"})
_COORDINATE_KEYS = frozenset({"edge_id", "time_index"})


def _require_mapping(value: Any, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping.")

    if not all(isinstance(key, str) for key in value):
        raise TypeError(f"{name} keys must be strings.")

    return value


def _require_exact_keys(
    value: Mapping[str, Any],
    required: frozenset[str],
    name: str,
) -> None:
    actual = frozenset(value)

    if actual == required:
        return

    missing = sorted(required - actual)
    unexpected = sorted(actual - required)
    raise ValueError(
        f"{name} has an invalid key set. Missing: {missing!r}; "
        f"unexpected: {unexpected!r}."
    )


def _require_sequence(value: Any, name: str) -> Sequence[Any]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise TypeError(f"{name} must be a sequence.")

    return value


def _parse_fraction(value: Any, name: str) -> Fraction:
    mapping = _require_mapping(value, name)
    _require_exact_keys(mapping, _FRACTION_KEYS, name)
    numerator = mapping["numerator"]
    denominator = mapping["denominator"]

    for field_name, field_value in (
        ("numerator", numerator),
        ("denominator", denominator),
    ):
        if isinstance(field_value, bool) or not isinstance(
            field_value,
            int,
        ):
            raise TypeError(
                f"{name}.{field_name} must be an integer."
            )

    if denominator <= 0:
        raise ValueError(f"{name}.denominator must be positive.")

    return Fraction(numerator, denominator)


def _parse_probabilities(
    value: Any,
    name: str,
    expected_count: int,
) -> list[Fraction]:
    entries = _require_sequence(value, name)

    if len(entries) != expected_count:
        raise ValueError(
            f"{name} must contain exactly one entry per coordinate: "
            f"{len(entries)} != {expected_count}."
        )

    probabilities = [
        _parse_fraction(entry, f"{name}[{index}]")
        for index, entry in enumerate(entries)
    ]

    for index, probability in enumerate(probabilities):
        if not 0 <= probability <= 1:
            raise ValueError(
                f"{name}[{index}] must lie in [0, 1]."
            )

    return probabilities


def from_canonical_dict(
    payload: Any,
) -> BudgetedProbabilityUncertaintySet:
    """Rebuild an uncertainty set from canonical data, strictly.

    Rejects unknown schema versions, missing or extra keys, duplicate
    coordinates, malformed rational pairs, probabilities outside [0, 1],
    and mismatched list lengths. The returned set is equal to the original
    for every exact purpose: same coordinates, same binary-float
    probabilities, same exact budget.
    """

    mapping = _require_mapping(payload, "payload")
    _require_exact_keys(mapping, _REQUIRED_KEYS, "payload")

    if mapping["schema"] != SCHEMA_VERSION:
        raise ValueError(
            "Unsupported uncertainty schema version: "
            f"{mapping['schema']!r}."
        )

    gamma_u = _parse_fraction(mapping["gamma_u"], "gamma_u")
    entries = _require_sequence(mapping["coordinates"], "coordinates")
    coordinates: list[EdgeTimeCoordinate] = []

    for index, entry in enumerate(entries):
        coordinate_mapping = _require_mapping(
            entry,
            f"coordinates[{index}]",
        )
        _require_exact_keys(
            coordinate_mapping,
            _COORDINATE_KEYS,
            f"coordinates[{index}]",
        )
        edge_id = coordinate_mapping["edge_id"]
        time_index = coordinate_mapping["time_index"]

        if not isinstance(edge_id, str):
            raise TypeError(
                f"coordinates[{index}].edge_id must be a string."
            )

        if isinstance(time_index, bool) or not isinstance(
            time_index,
            int,
        ):
            raise TypeError(
                f"coordinates[{index}].time_index must be an integer."
            )

        # EdgeTimeCoordinate performs the identifier and time validation.
        coordinates.append(
            EdgeTimeCoordinate(edge_id, time_index)
        )

    if len(set(coordinates)) != len(coordinates):
        raise ValueError("Serialized coordinates contain duplicates.")

    nominal = _parse_probabilities(
        mapping["nominal_probabilities"],
        "nominal_probabilities",
        len(coordinates),
    )
    upper = _parse_probabilities(
        mapping["upper_probabilities"],
        "upper_probabilities",
        len(coordinates),
    )

    return BudgetedProbabilityUncertaintySet(
        dict(zip(coordinates, nominal)),
        dict(zip(coordinates, upper)),
        gamma_u,
    )


def from_canonical_json(
    text: Any,
) -> BudgetedProbabilityUncertaintySet:
    """Rebuild an uncertainty set from canonical JSON text."""

    if not isinstance(text, str):
        raise TypeError("text must be a string.")

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid canonical JSON: {error}") from error

    return from_canonical_dict(payload)
