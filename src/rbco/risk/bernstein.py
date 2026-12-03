"""Exact Bernstein bounds for multilinear risk polynomials on boxes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite
from numbers import Rational, Real

from rbco.risk.exact import DEFAULT_MAX_EXACT_COORDINATES
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate


def _as_fraction(value: Real, name: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be real and cannot be Boolean.")

    if isinstance(value, Rational):
        return Fraction(value)

    numeric_value = float(value)

    if not isfinite(numeric_value):
        raise ValueError(f"{name} must be finite.")

    return Fraction.from_float(numeric_value)


def _box_values(
    values: Mapping[EdgeTimeCoordinate, Real],
    coordinates: tuple[EdgeTimeCoordinate, ...],
    field_name: str,
) -> tuple[Fraction, ...]:
    if not isinstance(values, Mapping):
        raise TypeError(f"{field_name} must be a mapping.")

    supplied = dict(values)

    for coordinate in supplied:
        if not isinstance(coordinate, EdgeTimeCoordinate):
            raise TypeError(
                f"Every {field_name} key must be an EdgeTimeCoordinate."
            )

    expected_coordinates = set(coordinates)
    supplied_coordinates = set(supplied)

    if supplied_coordinates != expected_coordinates:
        missing = sorted(
            expected_coordinates - supplied_coordinates,
            key=lambda item: (item.time_index, item.edge_id),
        )
        unexpected = sorted(
            supplied_coordinates - expected_coordinates,
            key=lambda item: (item.time_index, item.edge_id),
        )
        raise ValueError(
            f"{field_name} coordinates must exactly match the polynomial "
            f"domain. Missing: {missing!r}; unexpected: {unexpected!r}."
        )

    normalized = tuple(
        _as_fraction(
            supplied[coordinate],
            f"{field_name} value for {coordinate!r}",
        )
        for coordinate in coordinates
    )

    if any(not 0 <= value <= 1 for value in normalized):
        raise ValueError(f"Every {field_name} value must lie in [0, 1].")

    return normalized


@dataclass(frozen=True, slots=True)
class BernsteinBoxBounds:
    """Exact tensor-product degree-one Bernstein data for one box.

    ``coefficients[mask]`` is the value at the box corner whose upper
    endpoint is selected for each set bit. The minimum and maximum
    Bernstein coefficients bound the polynomial throughout the box.
    """

    coordinates: tuple[EdgeTimeCoordinate, ...]
    box_lower: tuple[Fraction, ...]
    box_upper: tuple[Fraction, ...]
    coefficients: tuple[Fraction, ...]

    def __post_init__(self) -> None:
        coordinates = tuple(self.coordinates)
        box_lower = tuple(self.box_lower)
        box_upper = tuple(self.box_upper)
        coefficients = tuple(self.coefficients)

        if any(
            not isinstance(coordinate, EdgeTimeCoordinate)
            for coordinate in coordinates
        ):
            raise TypeError(
                "Every Bernstein coordinate must be an "
                "EdgeTimeCoordinate."
            )

        if len(set(coordinates)) != len(coordinates):
            raise ValueError("Bernstein coordinates must be unique.")

        if len(box_lower) != len(coordinates) or len(box_upper) != len(
            coordinates
        ):
            raise ValueError("Box endpoints must match the coordinate count.")

        if any(
            not isinstance(value, Fraction)
            for value in box_lower + box_upper + coefficients
        ):
            raise TypeError("Box endpoints and coefficients must be Fractions.")

        if len(coefficients) != 1 << len(coordinates):
            raise ValueError("Coefficient count must equal 2**N.")

        for lower, upper in zip(box_lower, box_upper):
            if not 0 <= lower <= upper <= 1:
                raise ValueError("Every box interval must lie within [0, 1].")

        object.__setattr__(self, "coordinates", coordinates)
        object.__setattr__(self, "box_lower", box_lower)
        object.__setattr__(self, "box_upper", box_upper)
        object.__setattr__(self, "coefficients", coefficients)

    @property
    def lower_bound(self) -> Fraction:
        """Return the exact Bernstein lower bound on the box."""

        return min(self.coefficients)

    @property
    def upper_bound(self) -> Fraction:
        """Return the exact Bernstein upper bound on the box."""

        return max(self.coefficients)


def bernstein_box_bounds(
    polynomial: RobustRiskPolynomial,
    box_lower: Mapping[EdgeTimeCoordinate, Real],
    box_upper: Mapping[EdgeTimeCoordinate, Real],
    *,
    max_coordinates: int = DEFAULT_MAX_EXACT_COORDINATES,
) -> BernsteinBoxBounds:
    """Return exact Bernstein coefficients and bounds over one box.

    The box is an axis-aligned subset of ``[0, 1]**N``. It need not lie
    within the polynomial's global budget constraint: the resulting
    bounds apply to the entire box and therefore also to its intersection
    with the feasible uncertainty set.

    Rational endpoints are preserved. Other real endpoints are interpreted
    as their exact Python-float binary values. Construction takes
    O(N * 2**N) exact arithmetic operations and O(2**N) coefficient
    storage. No optimization or feasibility test is performed.
    """

    if not isinstance(polynomial, RobustRiskPolynomial):
        raise TypeError("polynomial must be a RobustRiskPolynomial.")

    if (
        isinstance(max_coordinates, bool)
        or not isinstance(max_coordinates, int)
        or max_coordinates < 0
    ):
        raise ValueError(
            "max_coordinates must be a nonnegative integer "
            "and cannot be Boolean."
        )

    coordinates = polynomial.coordinates
    coordinate_count = len(coordinates)

    if coordinate_count > max_coordinates:
        raise ValueError(
            "Exact Bernstein bounds support at most "
            f"{max_coordinates} coordinates; polynomial has "
            f"{coordinate_count}."
        )

    lower = _box_values(box_lower, coordinates, "box_lower")
    upper = _box_values(box_upper, coordinates, "box_upper")

    for coordinate, lower_value, upper_value in zip(
        coordinates,
        lower,
        upper,
    ):
        if lower_value > upper_value:
            raise ValueError(
                f"Box lower endpoint exceeds upper endpoint for "
                f"{coordinate!r}."
            )

    coefficient_count = 1 << coordinate_count
    power_coefficients = list(polynomial.deviation_coefficients)

    for coordinate_index, (lower_value, upper_value) in enumerate(
        zip(lower, upper)
    ):
        bit = 1 << coordinate_index
        width = upper_value - lower_value

        for mask in range(coefficient_count):
            if mask & bit:
                continue

            coefficient_without_variable = power_coefficients[mask]
            coefficient_with_variable = power_coefficients[mask | bit]
            power_coefficients[mask] = (
                coefficient_without_variable
                + lower_value * coefficient_with_variable
            )
            power_coefficients[mask | bit] = (
                width * coefficient_with_variable
            )

    for coordinate_index in range(coordinate_count):
        bit = 1 << coordinate_index

        for mask in range(coefficient_count):
            if mask & bit:
                power_coefficients[mask] += power_coefficients[mask ^ bit]

    return BernsteinBoxBounds(
        coordinates=coordinates,
        box_lower=lower,
        box_upper=upper,
        coefficients=tuple(power_coefficients),
    )
