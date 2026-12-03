"""Exact rational polynomial construction for budgeted robust risk."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite
from numbers import Rational, Real
from typing import Iterable

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence
from rbco.propagation.types import CompromiseState
from rbco.risk._validation import (
    normalize_identifiers,
    validate_protected_resources,
)
from rbco.risk.exact import DEFAULT_MAX_EXACT_COORDINATES
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


def _as_fraction(value: Real, name: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be real and cannot be Boolean.")

    if isinstance(value, Rational):
        return Fraction(value)

    numeric_value = float(value)

    if not isfinite(numeric_value):
        raise ValueError(f"{name} must be finite.")

    return Fraction.from_float(numeric_value)


def _validated_probability(value: Real, name: str) -> Fraction:
    probability = _as_fraction(value, name)

    if not 0 <= probability <= 1:
        raise ValueError(f"{name} must lie in [0, 1].")

    return probability


def _evaluate_multilinear(
    coefficients: tuple[Fraction, ...],
    values: tuple[Fraction, ...],
) -> Fraction:
    monomials = [Fraction(1)] * len(coefficients)

    for mask in range(1, len(coefficients)):
        least_significant_bit = mask & -mask
        coordinate_index = least_significant_bit.bit_length() - 1
        monomials[mask] = (
            monomials[mask ^ least_significant_bit]
            * values[coordinate_index]
        )

    return sum(
        (
            coefficient * monomial
            for coefficient, monomial in zip(coefficients, monomials)
        ),
        Fraction(0),
    )


@dataclass(frozen=True, slots=True)
class RobustRiskPolynomial:
    """Immutable multilinear risk polynomial for probabilities and deviations.

    Coefficient arrays use subset bitmasks in ``coordinates`` order:
    element ``mask`` multiplies the product of variables whose bits are
    set in ``mask``. ``probability_coefficients`` represents R(p), while
    ``deviation_coefficients`` represents R(hat_p + delta_p * d).

    ``evaluate_deviations`` accepts only points in the uncertainty
    polytope, including its global budget constraint. Neither evaluation
    method performs optimization.
    """

    coordinates: tuple[EdgeTimeCoordinate, ...]
    probability_coefficients: tuple[Fraction, ...]
    deviation_coefficients: tuple[Fraction, ...]
    gamma_u: Fraction

    def __post_init__(self) -> None:
        coordinates = tuple(self.coordinates)
        probability_coefficients = tuple(self.probability_coefficients)
        deviation_coefficients = tuple(self.deviation_coefficients)

        if any(
            not isinstance(coordinate, EdgeTimeCoordinate)
            for coordinate in coordinates
        ):
            raise TypeError(
                "Every polynomial coordinate must be an EdgeTimeCoordinate."
            )

        if len(set(coordinates)) != len(coordinates):
            raise ValueError("Polynomial coordinates must be unique.")

        expected_coefficient_count = 1 << len(coordinates)

        if len(probability_coefficients) != expected_coefficient_count:
            raise ValueError(
                "Probability coefficient count must equal 2**N."
            )

        if len(deviation_coefficients) != expected_coefficient_count:
            raise ValueError(
                "Deviation coefficient count must equal 2**N."
            )

        if any(
            not isinstance(coefficient, Fraction)
            for coefficient in (
                probability_coefficients + deviation_coefficients
            )
        ):
            raise TypeError("Polynomial coefficients must be Fractions.")

        if not isinstance(self.gamma_u, Fraction):
            raise TypeError("gamma_u must be a Fraction.")

        if not 0 <= self.gamma_u <= len(coordinates):
            raise ValueError("gamma_u must satisfy 0 <= gamma_u <= N.")

        object.__setattr__(self, "coordinates", coordinates)
        object.__setattr__(
            self,
            "probability_coefficients",
            probability_coefficients,
        )
        object.__setattr__(
            self,
            "deviation_coefficients",
            deviation_coefficients,
        )

    def _values(
        self,
        values: Mapping[EdgeTimeCoordinate, Real],
        field_name: str,
    ) -> tuple[Fraction, ...]:
        if not isinstance(values, Mapping):
            raise TypeError(f"{field_name} must be a mapping.")

        supplied = dict(values)

        for coordinate in supplied:
            if not isinstance(coordinate, EdgeTimeCoordinate):
                raise TypeError(
                    f"Every {field_name} key must be an "
                    "EdgeTimeCoordinate."
                )

        expected = set(self.coordinates)
        actual = set(supplied)

        if actual != expected:
            missing = sorted(
                expected - actual,
                key=lambda coordinate: (
                    coordinate.time_index,
                    coordinate.edge_id,
                ),
            )
            unexpected = sorted(
                actual - expected,
                key=lambda coordinate: (
                    coordinate.time_index,
                    coordinate.edge_id,
                ),
            )
            raise ValueError(
                f"{field_name} coordinates must exactly match the "
                "polynomial domain. "
                f"Missing coordinates: {missing!r}; "
                f"unexpected coordinates: {unexpected!r}."
            )

        return tuple(
            _validated_probability(
                supplied[coordinate],
                f"{field_name} value for {coordinate!r}",
            )
            for coordinate in self.coordinates
        )

    def evaluate_probabilities(
        self,
        probabilities: Mapping[EdgeTimeCoordinate, Real],
    ) -> Fraction:
        """Evaluate R(p) exactly for a complete probability tensor."""

        values = self._values(probabilities, "probabilities")
        return _evaluate_multilinear(
            self.probability_coefficients,
            values,
        )

    def evaluate_deviations(
        self,
        deviations: Mapping[EdgeTimeCoordinate, Real],
    ) -> Fraction:
        """Evaluate R(hat_p + delta_p*d) exactly for a feasible d."""

        values = self._values(deviations, "deviations")

        if sum(values, Fraction(0)) > self.gamma_u:
            raise ValueError(
                "The sum of deviations exceeds gamma_u: "
                f"{sum(values, Fraction(0))!r} > {self.gamma_u!r}."
            )

        return _evaluate_multilinear(
            self.deviation_coefficients,
            values,
        )


def _protected_event_for_assignment(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    initial_compromised_node_ids: frozenset[str],
    protected_node_ids: frozenset[str],
    coordinate_positions: Mapping[EdgeTimeCoordinate, int],
    assignment: int,
) -> bool:
    compromised = set(initial_compromised_node_ids)

    if protected_node_ids.intersection(compromised):
        return True

    for time_index, snapshot in enumerate(
        graph_sequence.transition_snapshots
    ):
        beginning_state = compromised
        newly_compromised = set()
        granted = allocation_schedule.at(time_index).grants

        for edge in snapshot.propagation_edges:
            if edge.source_id not in beginning_state:
                continue

            if (edge.capability_owner_id, edge.capability_id) not in granted:
                continue

            coordinate = EdgeTimeCoordinate(edge.edge_id, time_index)
            coordinate_index = coordinate_positions[coordinate]

            if assignment & (1 << coordinate_index):
                newly_compromised.add(edge.target_id)

        compromised = beginning_state.union(newly_compromised)

        if protected_node_ids.intersection(compromised):
            return True

    return False


def build_robust_risk_polynomial(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    protected_node_ids: Iterable[str],
    uncertainty_set: BudgetedProbabilityUncertaintySet,
    initial_compromised_node_ids: Iterable[str] = (),
    *,
    max_coordinates: int = DEFAULT_MAX_EXACT_COORDINATES,
) -> RobustRiskPolynomial:
    """Build exact multilinear polynomials R(p) and R(hat_p + delta_p*d).

    The deterministic protected-event function is evaluated for all
    ``2**N`` edge-time attempt subsets. A subset Möbius transform converts
    this truth table to the multilinear coefficients in p; an exact
    affine substitution then produces the deviation coefficients.

    The uncertainty-set type normalizes its parameters to Python floats.
    The builder interprets those stored values as their exact binary
    rationals, matching ``evaluate_fixed_tensor_risk_exact``; a rational
    value converted to float by the uncertainty-set constructor is
    therefore exact only after that normalization. This function only
    constructs and evaluates the objective representation; it does not
    maximize over the global budgeted uncertainty set.

    Construction uses O(2**N * (H + N)) deterministic event work plus
    O(N * 2**N) exact coefficient operations, with O(2**N) coefficient
    storage. The default coordinate limit is inherited from the
    fixed-tensor exact evaluator.
    """

    if not isinstance(graph_sequence, GraphSequence):
        raise TypeError("graph_sequence must be a GraphSequence.")

    if not isinstance(
        allocation_schedule,
        CapabilityAllocationSchedule,
    ):
        raise TypeError(
            "allocation_schedule must be a CapabilityAllocationSchedule."
        )

    if not isinstance(
        uncertainty_set,
        BudgetedProbabilityUncertaintySet,
    ):
        raise TypeError(
            "uncertainty_set must be a BudgetedProbabilityUncertaintySet."
        )

    if (
        isinstance(max_coordinates, bool)
        or not isinstance(max_coordinates, int)
        or max_coordinates < 0
    ):
        raise ValueError(
            "max_coordinates must be a nonnegative integer "
            "and cannot be Boolean."
        )

    allocation_schedule.validate_against(graph_sequence)
    uncertainty_set.validate_against(graph_sequence)

    protected = normalize_identifiers(
        protected_node_ids,
        "protected_node_ids",
    )
    validate_protected_resources(graph_sequence, protected)
    initial_state = CompromiseState.initial(
        graph_sequence.initial_snapshot,
        initial_compromised_node_ids,
    )

    coordinates = tuple(
        sorted(
            (
                EdgeTimeCoordinate(edge.edge_id, snapshot.time_index)
                for snapshot in graph_sequence.transition_snapshots
                for edge in snapshot.propagation_edges
            ),
            key=lambda coordinate: (
                coordinate.time_index,
                coordinate.edge_id,
            ),
        )
    )
    coordinate_count = len(coordinates)

    if coordinate_count > max_coordinates:
        raise ValueError(
            "Exact robust-risk polynomial construction supports at most "
            f"{max_coordinates} edge-time coordinates; "
            f"graph sequence has {coordinate_count}."
        )

    if uncertainty_set.size != coordinate_count:
        raise ValueError(
            "Uncertainty-set coordinate count does not match the "
            "graph sequence."
        )

    gamma_u = _as_fraction(uncertainty_set.gamma_u, "gamma_u")

    if not 0 <= gamma_u <= coordinate_count:
        raise ValueError("gamma_u must satisfy 0 <= gamma_u <= N.")

    nominal_probabilities = []
    upper_probabilities = []

    for coordinate in coordinates:
        nominal = _validated_probability(
            uncertainty_set.nominal_probabilities[coordinate],
            f"Nominal probability for {coordinate!r}",
        )
        upper = _validated_probability(
            uncertainty_set.upper_probabilities[coordinate],
            f"Upper probability for {coordinate!r}",
        )

        if upper < nominal:
            raise ValueError(
                f"Upper probability for {coordinate!r} must be "
                "greater than or equal to nominal probability."
            )

        nominal_probabilities.append(nominal)
        upper_probabilities.append(upper)

    coordinate_positions = {
        coordinate: index
        for index, coordinate in enumerate(coordinates)
    }
    subset_count = 1 << coordinate_count

    event_values = [
        Fraction(
            int(
                _protected_event_for_assignment(
                    graph_sequence=graph_sequence,
                    allocation_schedule=allocation_schedule,
                    initial_compromised_node_ids=(
                        initial_state.compromised_node_ids
                    ),
                    protected_node_ids=protected,
                    coordinate_positions=coordinate_positions,
                    assignment=assignment,
                )
            )
        )
        for assignment in range(subset_count)
    ]

    for coordinate_index in range(coordinate_count):
        bit = 1 << coordinate_index

        for subset in range(subset_count):
            if subset & bit:
                event_values[subset] -= event_values[subset ^ bit]

    probability_coefficients = tuple(event_values)
    deviation_coefficients = list(probability_coefficients)

    for coordinate_index, (nominal, upper) in enumerate(
        zip(nominal_probabilities, upper_probabilities)
    ):
        bit = 1 << coordinate_index
        width = upper - nominal

        for subset in range(subset_count):
            if subset & bit:
                continue

            coefficient_without_probability = deviation_coefficients[subset]
            coefficient_with_probability = deviation_coefficients[subset | bit]

            deviation_coefficients[subset] = (
                coefficient_without_probability
                + nominal * coefficient_with_probability
            )
            deviation_coefficients[subset | bit] = (
                width * coefficient_with_probability
            )

    return RobustRiskPolynomial(
        coordinates=coordinates,
        probability_coefficients=probability_coefficients,
        deviation_coefficients=tuple(deviation_coefficients),
        gamma_u=gamma_u,
    )
