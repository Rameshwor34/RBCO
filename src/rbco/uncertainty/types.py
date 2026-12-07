"""Immutable edge-time probability uncertainty domain types."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from fractions import Fraction
from math import isfinite
from numbers import Real
from types import MappingProxyType
from typing import Any, Iterable

from rbco.graphs.types import GraphSequence
from rbco.uncertainty.budget import (
    exact_fraction,
    require_deviation_budget,
)


@dataclass(frozen=True, slots=True, order=True)
class EdgeTimeCoordinate:
    """Identify one propagation edge at one transition index."""

    edge_id: str
    time_index: int

    def __post_init__(self) -> None:
        if not isinstance(self.edge_id, str):
            raise TypeError("edge_id must be a string.")

        if not self.edge_id or self.edge_id.strip() != self.edge_id:
            raise ValueError(
                "edge_id must be nonempty and have no outer whitespace."
            )

        if type(self.time_index) is not int or self.time_index < 0:
            raise ValueError(
                "time_index must be a nonnegative integer."
            )


def coordinate_sort_key(
    coordinate: EdgeTimeCoordinate,
) -> tuple[int, str]:
    """Return the canonical ordering key for one coordinate.

    Ordering is transition-first: every coordinate from G_0 precedes every
    coordinate from G_1, and coordinates within one transition are ordered
    by edge identifier. This is the order used by serialization, the risk
    polynomial, and the exact evaluator.
    """

    if not isinstance(coordinate, EdgeTimeCoordinate):
        raise TypeError(
            "coordinate must be an EdgeTimeCoordinate."
        )

    return (coordinate.time_index, coordinate.edge_id)


def sorted_coordinates(
    coordinates: Iterable[EdgeTimeCoordinate],
) -> tuple[EdgeTimeCoordinate, ...]:
    """Return coordinates in canonical order, rejecting duplicates.

    A duplicate edge-time pair cannot be represented distinctly, so it is
    an error rather than a silently collapsed key.
    """

    if isinstance(coordinates, (str, bytes)):
        raise TypeError("coordinates must be an iterable of coordinates.")

    items = tuple(coordinates)

    for item in items:
        if not isinstance(item, EdgeTimeCoordinate):
            raise TypeError(
                "Every coordinate must be an EdgeTimeCoordinate."
            )

    if len(set(items)) != len(items):
        raise ValueError("Coordinates must be unique.")

    return tuple(sorted(items, key=coordinate_sort_key))


def _validated_probability(value: Any, name: str) -> float:
    """Validate and normalize one finite probability in [0, 1]."""

    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real numeric value.")

    numeric_value = float(value)

    if not isfinite(numeric_value):
        raise ValueError(f"{name} must be finite.")

    if not 0.0 <= numeric_value <= 1.0:
        raise ValueError(f"{name} must lie in [0, 1].")

    return numeric_value


@dataclass(frozen=True, slots=True)
class BudgetedProbabilityUncertaintySet:
    """Global upward-only budgeted uncertainty over edge-time probabilities.

    For every coordinate i:

        p_i = nominal_i + (upper_i - nominal_i) * d_i

    subject to:

        0 <= d_i <= 1
        sum(d_i) <= gamma_u

    The coordinate domain is defined by propagation edges in the
    transition snapshots G_0 through G_(H-1). The terminal snapshot
    G_H is deliberately excluded.

    This class defines and validates the uncertainty set. It does not
    compute worst-case risk or optimize over the uncertainty set.
    """

    nominal_probabilities: Mapping[EdgeTimeCoordinate, float]
    upper_probabilities: Mapping[EdgeTimeCoordinate, float]
    gamma_u: float
    # The exact rational budget is retained separately. ``gamma_u`` keeps
    # its historical float type for API compatibility, but every budget
    # comparison uses the value supplied by the caller, so a rational
    # budget of 1/3 is not silently weakened to the nearest binary float.
    _exact_gamma_u: Fraction | None = field(
        default=None,
        repr=False,
        compare=False,
    )

    def __post_init__(self) -> None:
        if not isinstance(self.nominal_probabilities, Mapping):
            raise TypeError(
                "nominal_probabilities must be a mapping."
            )

        if not isinstance(self.upper_probabilities, Mapping):
            raise TypeError(
                "upper_probabilities must be a mapping."
            )

        nominal = dict(self.nominal_probabilities)
        upper = dict(self.upper_probabilities)

        for coordinate in nominal:
            if not isinstance(coordinate, EdgeTimeCoordinate):
                raise TypeError(
                    "Every nominal probability key must be "
                    "an EdgeTimeCoordinate."
                )

        for coordinate in upper:
            if not isinstance(coordinate, EdgeTimeCoordinate):
                raise TypeError(
                    "Every upper probability key must be "
                    "an EdgeTimeCoordinate."
                )

        nominal_coordinates = set(nominal)
        upper_coordinates = set(upper)

        if nominal_coordinates != upper_coordinates:
            missing = sorted(
                nominal_coordinates - upper_coordinates,
                key=lambda item: (item.time_index, item.edge_id),
            )
            unexpected = sorted(
                upper_coordinates - nominal_coordinates,
                key=lambda item: (item.time_index, item.edge_id),
            )

            raise ValueError(
                "Nominal and upper probability mappings must have "
                "identical coordinate domains. "
                f"Missing upper coordinates: {missing!r}; "
                f"unexpected upper coordinates: {unexpected!r}."
            )

        normalized_nominal = {}
        normalized_upper = {}

        for coordinate in sorted(
            nominal_coordinates,
            key=coordinate_sort_key,
        ):
            nominal_value = _validated_probability(
                nominal[coordinate],
                f"Nominal probability for {coordinate!r}",
            )
            upper_value = _validated_probability(
                upper[coordinate],
                f"Upper probability for {coordinate!r}",
            )

            if upper_value < nominal_value:
                raise ValueError(
                    f"Upper probability for {coordinate!r} must be "
                    "greater than or equal to its nominal probability: "
                    f"upper={upper_value!r}, nominal={nominal_value!r}."
                )

            normalized_nominal[coordinate] = nominal_value
            normalized_upper[coordinate] = upper_value

        budget = self.gamma_u

        if isinstance(budget, bool) or not isinstance(budget, Real):
            raise TypeError("gamma_u must be a real numeric value.")

        exact_budget = exact_fraction(budget, "gamma_u")

        coordinate_count = len(nominal_coordinates)

        if not 0 <= exact_budget <= coordinate_count:
            raise ValueError(
                "gamma_u must satisfy 0 <= gamma_u <= N: "
                f"gamma_u={exact_budget!r}, N={coordinate_count} "
                "(the number of edge-time coordinates)."
            )

        numeric_budget = float(exact_budget)

        if not isfinite(numeric_budget):  # pragma: no cover - defensive
            raise ValueError("gamma_u must be finite.")

        object.__setattr__(self, "_exact_gamma_u", exact_budget)

        object.__setattr__(
            self,
            "nominal_probabilities",
            MappingProxyType(normalized_nominal),
        )
        object.__setattr__(
            self,
            "upper_probabilities",
            MappingProxyType(normalized_upper),
        )
        object.__setattr__(self, "gamma_u", numeric_budget)

    @property
    def exact_gamma_u(self) -> Fraction:
        """Return the exact global budget supplied to the constructor.

        Rational budgets are preserved exactly. Float budgets are
        interpreted as their exact binary value, which is the same value
        ``gamma_u`` holds.
        """

        if self._exact_gamma_u is not None:
            return self._exact_gamma_u

        return exact_fraction(self.gamma_u, "gamma_u")

    @property
    def coordinates(self) -> tuple[EdgeTimeCoordinate, ...]:
        """Return coordinates in deterministic transition-first order."""

        return sorted_coordinates(self.nominal_probabilities)

    @property
    def size(self) -> int:
        """Return the number N of edge-time coordinates."""

        return len(self.nominal_probabilities)

    def materialize_probabilities(
        self,
        deviations: Mapping[EdgeTimeCoordinate, float],
    ) -> Mapping[EdgeTimeCoordinate, float]:
        """Materialize one admissible fixed probability tensor.

        For each coordinate i:
            p_i = nominal_i + (upper_i - nominal_i) * d_i

        Deviations must cover the exact coordinate domain, lie in [0, 1],
        and satisfy the global budget sum(d_i) <= gamma_u.

        The returned mapping is immutable. No graph state is mutated,
        and this method performs neither simulation nor optimization.
        Deviations are compared against the global budget as exact
        rationals: rational inputs are preserved exactly, and other real
        inputs are interpreted as their exact Python-float binary value.
        The returned probabilities themselves remain Python floats.
        The materialized probabilities are validated to lie in [0, 1]
        after computation, as a defensive boundary check.
        """

        if not isinstance(deviations, Mapping):
            raise TypeError("deviations must be a mapping.")

        supplied = dict(deviations)

        for coordinate in supplied:
            if not isinstance(coordinate, EdgeTimeCoordinate):
                raise TypeError(
                    "Every deviation key must be an EdgeTimeCoordinate."
                )

        expected_coordinates = set(self.nominal_probabilities)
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
                "Deviation coordinates must exactly match the "
                "uncertainty-set domain. "
                f"Missing coordinates: {missing!r}; "
                f"unexpected coordinates: {unexpected!r}."
            )

        exact_deviations = {}

        for coordinate in self.coordinates:
            value = supplied[coordinate]

            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(
                    f"Deviation for {coordinate!r} must be real "
                    "and cannot be Boolean."
                )

            exact_value = exact_fraction(
                value,
                f"Deviation for {coordinate!r}",
            )

            if not 0 <= exact_value <= 1:
                raise ValueError(
                    f"Deviation for {coordinate!r} must lie in [0, 1]: "
                    f"got {exact_value!r}."
                )

            exact_deviations[coordinate] = exact_value

        require_deviation_budget(
            exact_deviations.values(),
            self.exact_gamma_u,
        )

        probabilities = {}

        for coordinate in self.coordinates:
            nominal = self.nominal_probabilities[coordinate]
            upper = self.upper_probabilities[coordinate]
            deviation = float(exact_deviations[coordinate])

            probabilities[coordinate] = (
                nominal + (upper - nominal) * deviation
            )

        _validate_materialized_probabilities(probabilities)

        return MappingProxyType(probabilities)

    def validate_against(self, graph_sequence: GraphSequence) -> None:
        """Validate exact coordinate coverage and nominal graph agreement.

        Every propagation edge in every transition snapshot must have
        exactly one uncertainty coordinate. Terminal-snapshot edges
        must not have coordinates.

        The nominal probability at each coordinate must equal the
        corresponding probability stored in that graph transition.
        """

        if not isinstance(graph_sequence, GraphSequence):
            raise TypeError(
                "graph_sequence must be a GraphSequence."
            )

        expected_nominal = {}

        for snapshot in graph_sequence.transition_snapshots:
            probabilities = snapshot.propagation_probabilities

            if probabilities is None:
                raise ValueError(
                    f"Transition snapshot G_{snapshot.time_index} "
                    "has no propagation probability mapping."
                )

            for edge in snapshot.propagation_edges:
                coordinate = EdgeTimeCoordinate(
                    edge_id=edge.edge_id,
                    time_index=snapshot.time_index,
                )
                expected_nominal[coordinate] = probabilities[edge.edge_id]

        expected_coordinates = set(expected_nominal)
        actual_coordinates = set(self.nominal_probabilities)

        if actual_coordinates != expected_coordinates:
            missing = sorted(
                expected_coordinates - actual_coordinates,
                key=lambda item: (item.time_index, item.edge_id),
            )
            unexpected = sorted(
                actual_coordinates - expected_coordinates,
                key=lambda item: (item.time_index, item.edge_id),
            )

            raise ValueError(
                "Uncertainty coordinates must exactly match "
                "the graph sequence's transition propagation edges. "
                f"Missing coordinates: {missing!r}; "
                f"unexpected coordinates: {unexpected!r}."
            )

        for coordinate, graph_probability in expected_nominal.items():
            if self.nominal_probabilities[coordinate] != graph_probability:
                raise ValueError(
                    f"Nominal probability mismatch for {coordinate!r}: "
                    f"uncertainty set has "
                    f"{self.nominal_probabilities[coordinate]!r}, "
                    f"graph sequence has {graph_probability!r}."
                )


def _validate_materialized_probabilities(
    probabilities: Mapping[EdgeTimeCoordinate, float],
) -> None:
    """Validate that materialized probabilities lie in [0, 1].

    This is a defensive boundary check on the materialization output.
    The construction guarantees the result is in [0, 1] when the inputs
    are valid, but the check makes the boundary explicit and catches any
    float-rounding surprise.
    """

    for coordinate, probability in probabilities.items():
        if isinstance(probability, bool) or not isinstance(
            probability,
            Real,
        ):
            raise TypeError(
                f"Materialized probability for {coordinate!r} must be "
                "a real numeric value."
            )

        numeric = float(probability)

        if not isfinite(numeric):
            raise ValueError(
                f"Materialized probability for {coordinate!r} must be "
                "finite."
            )

        if not 0.0 <= numeric <= 1.0:
            raise ValueError(
                f"Materialized probability for {coordinate!r} must lie "
                f"in [0, 1]: got {numeric!r}."
            )


