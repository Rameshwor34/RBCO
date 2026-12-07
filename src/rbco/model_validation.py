"""Structured model-domain validation for the RBCO v1 model contract.

This module performs one-pass model-domain validation over the complete
evaluation inputs and reports every violation found, rather than raising
on the first one. It is the reviewable validation layer that complements
the assertion functions in :mod:`rbco.model`.

It does not perform risk evaluation, optimization, or propagation.

Classes
-------

ModelDomainError
    Collected model-domain violation. Carries a code, a human message, and
    the location (which input and coordinate, where applicable).

ValidationResult
    The outcome of one model-domain validation pass: valid or a list of
    errors.

Codes
-----

The error codes name the violated invariant:

- horizon_misalignment
- coordinate_count_mismatch
- coordinate_missing
- coordinate_unexpected
- nominal_probability_mismatch
- budget_out_of_domain
- protected_missing
- protected_wrong_type
- protected_ineligible
- protected_identity_changed
- allocation_horizon_mismatch
- coordinate_limit_exceeded
- unsupported_configuration

Unsupported configuration
------------------------

The v1 model rejects, as unsupported, configurations that would require
extending the model beyond its stated assumptions. These are reported with
code ``unsupported_configuration`` when they can be detected from the
inputs alone. The full list is in :mod:`rbco.model`.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from fractions import Fraction
from typing import Any

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence, NodeType
from rbco.model import (
    assert_budget_feasible,
    assert_model_domain,
    assert_multilinear_polynomial,
    assert_persistent_compromise,
    assert_synchronous_transition_domain,
    counterexample_interior_maximum,
    expected_coordinates,
)
from rbco.propagation.types import CompromiseState
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
    coordinate_sort_key,
)


def _is_graph_sequence(value: Any) -> bool:
    """Protocol check for a graph sequence."""
    if isinstance(value, GraphSequence):
        return True
    return (
        isinstance(value, object)
        and hasattr(value, "horizon")
        and hasattr(value, "transition_snapshots")
        and hasattr(value, "snapshots")
    )


def _is_allocation_schedule(value: Any) -> bool:
    """Protocol check for an allocation schedule."""
    if isinstance(value, CapabilityAllocationSchedule):
        return True
    return (
        isinstance(value, object)
        and hasattr(value, "horizon")
        and hasattr(value, "at")
        and hasattr(value, "allocations")
    )


def _is_uncertainty_set(value: Any) -> bool:
    """Protocol check for a budgeted probability uncertainty set."""
    if isinstance(value, BudgetedProbabilityUncertaintySet):
        return True
    return (
        isinstance(value, object)
        and hasattr(value, "coordinates")
        and hasattr(value, "nominal_probabilities")
        and hasattr(value, "upper_probabilities")
        and hasattr(value, "exact_gamma_u")
    )


class ModelDomainError:
    """One collected model-domain violation.

    Carries a code, a human message, and optional location details. This is
    a structured error for reporting, not a control-flow exception.
    """

    __slots__ = ("code", "message", "location")

    def __init__(
        self,
        code: str,
        message: str,
        location: str = "",
    ) -> None:
        self.code = code
        self.message = message
        self.location = location

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ModelDomainError):
            return NotImplemented
        return (
            self.code == other.code
            and self.message == other.message
            and self.location == other.location
        )

    def __hash__(self) -> int:
        return hash((self.code, self.message, self.location))

    def __repr__(self) -> str:
        return (
            f"ModelDomainError(code={self.code!r}, "
            f"message={self.message!r}, "
            f"location={self.location!r})"
        )


class ValidationResult:
    """The outcome of a model-domain validation pass.

    A domain is valid when ``errors`` is empty. Otherwise every collected
    ``ModelDomainError`` is available for reporting.
    """

    __slots__ = ("errors",)

    def __init__(self, errors: Sequence[ModelDomainError] = ()) -> None:
        self.errors = tuple(errors)

    @property
    def is_valid(self) -> bool:
        return not self.errors

    @property
    def error_count(self) -> int:
        return len(self.errors)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ValidationResult):
            return NotImplemented
        return self.errors == other.errors

    def __repr__(self) -> str:
        return (
            f"ValidationResult(valid={self.is_valid}, "
            f"error_count={self.error_count})"
        )


def validate_model_domain(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    uncertainty_set: BudgetedProbabilityUncertaintySet,
    protected_node_ids: Iterable[str],
    *,
    max_coordinates: int | None = None,
) -> ValidationResult:
    """Validate the complete model domain in one pass.

    Returns a :class:`ValidationResult` with every collected violation.
    This is the structured alternative to :func:`rbco.model.assert_model_domain`,
    which raises on the first violation. Both enforce the same contract.
    """

    errors: list[ModelDomainError] = []

    # Structural protocol checks. The validator accepts duck-typed inputs
    # so it can report structured model-domain errors for reconstructed,
    # deserialized, or otherwise non-concrete inputs. Concrete-type violations
    # are reported as model-domain errors, not raised as TypeError.
    if not _is_graph_sequence(graph_sequence):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="graph_sequence must be a GraphSequence.",
                location="graph_sequence",
            )
        )
        return ValidationResult(errors)

    if not _is_allocation_schedule(allocation_schedule):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="allocation_schedule must be a CapabilityAllocationSchedule.",
                location="allocation_schedule",
            )
        )
        return ValidationResult(errors)

    if not _is_uncertainty_set(uncertainty_set):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="uncertainty_set must be a BudgetedProbabilityUncertaintySet.",
                location="uncertainty_set",
            )
        )
        return ValidationResult(errors)

    # Horizon alignment.
    if allocation_schedule.horizon != graph_sequence.horizon:
        errors.append(
            ModelDomainError(
                code="horizon_misalignment",
                message=(
                    "Allocation schedule horizon does not match graph sequence "
                    f"horizon: {allocation_schedule.horizon} vs "
                    f"{graph_sequence.horizon}."
                ),
                location="allocation_schedule.horizon",
            )
        )

    # Coordinate completeness.
    expected = expected_coordinates(graph_sequence)
    actual = uncertainty_set.coordinates

    if len(actual) != len(expected):
        errors.append(
            ModelDomainError(
                code="coordinate_count_mismatch",
                message=(
                    "Uncertainty-set coordinate count does not match the "
                    f"graph sequence's propagation edge-time domain: "
                    f"{len(actual)} vs {len(expected)}."
                ),
                location="uncertainty_set.coordinates",
            )
        )

    if actual != expected:
        missing = sorted(
            set(expected) - set(actual),
            key=coordinate_sort_key,
        )
        unexpected = sorted(
            set(actual) - set(expected),
            key=coordinate_sort_key,
        )
        for coordinate in missing:
            errors.append(
                ModelDomainError(
                    code="coordinate_missing",
                    message=(
                        f"Coordinate {coordinate!r} is present in the graph "
                        "sequence but missing from the uncertainty set."
                    ),
                    location=(
                        f"uncertainty_set.coordinates "
                        f"({coordinate.edge_id}, {coordinate.time_index})"
                    ),
                )
            )
        for coordinate in unexpected:
            errors.append(
                ModelDomainError(
                    code="coordinate_unexpected",
                    message=(
                        f"Coordinate {coordinate!r} is present in the "
                        "uncertainty set but not in the graph sequence."
                    ),
                    location=(
                        f"uncertainty_set.coordinates "
                        f"({coordinate.edge_id}, {coordinate.time_index})"
                    ),
                )
            )

    # Probability agreement.
    for coordinate in expected:
        nominal = uncertainty_set.nominal_probabilities[coordinate]
        graph_probability = (
            graph_sequence.transition_snapshots[coordinate.time_index]
            .propagation_probabilities[coordinate.edge_id]
        )
        if nominal != graph_probability:
            errors.append(
                ModelDomainError(
                    code="nominal_probability_mismatch",
                    message=(
                        f"Nominal probability mismatch for {coordinate!r}: "
                        f"uncertainty set has {nominal!r}, "
                        f"graph sequence has {graph_probability!r}."
                    ),
                    location=(
                        f"uncertainty_set.nominal_probabilities "
                        f"({coordinate.edge_id}, {coordinate.time_index})"
                    ),
                )
            )

    # Budget domain.
    n = len(expected)
    gamma_u = uncertainty_set.exact_gamma_u

    if not isinstance(gamma_u, Fraction):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="exact_gamma_u must be a Fraction.",
                location="uncertainty_set.exact_gamma_u",
            )
        )
    elif not 0 <= gamma_u <= n:
        errors.append(
            ModelDomainError(
                code="budget_out_of_domain",
                message=(
                    f"gamma_u must satisfy 0 <= gamma_u <= N: "
                    f"gamma_u={gamma_u!r}, N={n}."
                ),
                location="uncertainty_set.gamma_u",
            )
        )

    # Protected-event coverage.
    _validate_protected_event_coverage(
        graph_sequence,
        protected_node_ids,
        errors,
    )

    # Coordinate limit.
    if max_coordinates is not None:
        if isinstance(max_coordinates, bool) or not isinstance(
            max_coordinates, int
        ):
            errors.append(
                ModelDomainError(
                    code="unsupported_configuration",
                    message="max_coordinates must be an integer.",
                    location="max_coordinates",
                )
            )
        elif max_coordinates < 0:
            errors.append(
                ModelDomainError(
                    code="unsupported_configuration",
                    message="max_coordinates must be nonnegative.",
                    location="max_coordinates",
                )
            )
        elif len(expected) > max_coordinates:
            errors.append(
                ModelDomainError(
                    code="coordinate_limit_exceeded",
                    message=(
                        f"The model domain has {len(expected)} coordinates, "
                        f"which exceeds the configured limit of "
                        f"{max_coordinates}."
                    ),
                    location="max_coordinates",
                )
            )

    return ValidationResult(errors)


def _validate_protected_event_coverage(
    graph_sequence: GraphSequence,
    protected_node_ids: Iterable[str],
    errors: list[ModelDomainError],
) -> None:
    """Collect protected-event coverage violations into ``errors``."""

    if isinstance(protected_node_ids, (str, bytes)):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="protected_node_ids must be an iterable of identifiers.",
                location="protected_node_ids",
            )
        )
        return

    try:
        ids = tuple(protected_node_ids)
    except TypeError as exc:
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="protected_node_ids must be iterable.",
                location="protected_node_ids",
            )
        )
        return

    for identifier in ids:
        if not isinstance(identifier, str):
            errors.append(
                ModelDomainError(
                    code="unsupported_configuration",
                    message="Every protected_node_id must be a string.",
                    location="protected_node_ids",
                )
            )
        elif not identifier or identifier.strip() != identifier:
            errors.append(
                ModelDomainError(
                    code="unsupported_configuration",
                    message="Protected node identifiers must be nonempty and free of outer whitespace.",
                    location="protected_node_ids",
                )
            )

    observed: dict[str, Any] = {}

    for snapshot in graph_sequence.snapshots:
        for node in snapshot.nodes:
            if node.node_id in ids:
                observed[node.node_id] = node

    missing = set(ids) - set(observed)

    for identifier in missing:
        errors.append(
            ModelDomainError(
                code="protected_missing",
                message=(
                    f"Protected identifier {identifier!r} does not occur "
                    "in the graph sequence."
                ),
                location=f"protected_node_ids ({identifier!r})",
            )
        )

    for identifier in sorted(ids):
        node = observed.get(identifier)
        if node is None:
            continue

        if node.node_type is not NodeType.PROTECTED_RESOURCE:
            errors.append(
                ModelDomainError(
                    code="protected_wrong_type",
                    message=(
                        f"Protected node {identifier!r} must have type "
                        "PROTECTED_RESOURCE."
                    ),
                    location=f"protected_node_ids ({identifier!r})",
                )
            )

        if not node.compromise_eligible:
            errors.append(
                ModelDomainError(
                    code="protected_ineligible",
                    message=(
                        f"Protected node {identifier!r} must be "
                        "compromise-eligible."
                    ),
                    location=f"protected_node_ids ({identifier!r})",
                )
            )


def validate_persistent_compromise(
    before: CompromiseState,
    after: CompromiseState,
) -> ValidationResult:
    """Validate that compromise persisted across one transition."""

    errors: list[ModelDomainError] = []

    if not isinstance(before, CompromiseState):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="before must be a CompromiseState.",
                location="before",
            )
        )
        return ValidationResult(errors)

    if not isinstance(after, CompromiseState):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="after must be a CompromiseState.",
                location="after",
            )
        )
        return ValidationResult(errors)

    if not before.compromised_node_ids.issubset(after.compromised_node_ids):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message=(
                    "Compromise did not persist: the after state does not "
                    "contain every compromised node from the before state."
                ),
                location="transition",
            )
        )

    return ValidationResult(errors)


def validate_synchronous_transition_domain(
    snapshot: Any,
    state_before: CompromiseState,
) -> ValidationResult:
    """Validate the inputs to one synchronous transition."""

    from rbco.graphs.types import GraphSnapshot

    errors: list[ModelDomainError] = []

    if not isinstance(snapshot, GraphSnapshot):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="snapshot must be a GraphSnapshot.",
                location="snapshot",
            )
        )
        return ValidationResult(errors)

    if not isinstance(state_before, CompromiseState):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="state_before must be a CompromiseState.",
                location="state_before",
            )
        )
        return ValidationResult(errors)

    if snapshot.propagation_probabilities is None:
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="A transition snapshot must carry propagation probabilities.",
                location="snapshot",
            )
        )
        return ValidationResult(errors)

    current_eligible = frozenset(
        node.node_id
        for node in snapshot.nodes
        if node.compromise_eligible
    )

    if not state_before.compromised_node_ids.issubset(current_eligible):
        unknown = (
            state_before.compromised_node_ids - current_eligible
        )
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message=(
                    "Beginning-of-transition compromised nodes must be "
                    "eligible in the current snapshot."
                ),
                location=(
                    "state_before.compromised_node_ids "
                    f"({sorted(unknown)!r})"
                ),
            )
        )

    return ValidationResult(errors)


def validate_budget_feasible(
    deviations: Any,
    gamma_u: Any,
) -> ValidationResult:
    """Validate that a deviation point satisfies the global budget."""

    errors: list[ModelDomainError] = []

    if not isinstance(deviations, dict):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="deviations must be a mapping.",
                location="deviations",
            )
        )
        return ValidationResult(errors)

    if not isinstance(gamma_u, Fraction):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="gamma_u must be a Fraction.",
                location="gamma_u",
            )
        )
        return ValidationResult(errors)

    try:
        assert_budget_feasible(deviations, gamma_u)
    except ValueError as exc:
        errors.append(
            ModelDomainError(
                code="budget_out_of_domain",
                message=str(exc),
                location="deviations",
            )
        )

    return ValidationResult(errors)


def validate_multilinear_polynomial(
    polynomial: Any,
) -> ValidationResult:
    """Validate a multilinear polynomial's representation."""

    errors: list[ModelDomainError] = []

    if not isinstance(polynomial, RobustRiskPolynomial):
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="polynomial must be a RobustRiskPolynomial.",
                location="polynomial",
            )
        )
        return ValidationResult(errors)

    n = len(polynomial.coordinates)
    expected = 1 << n

    if len(polynomial.probability_coefficients) != expected:
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="Probability coefficient count must equal 2**N.",
                location="polynomial.probability_coefficients",
            )
        )

    if len(polynomial.deviation_coefficients) != expected:
        errors.append(
            ModelDomainError(
                code="unsupported_configuration",
                message="Deviation coefficient count must equal 2**N.",
                location="polynomial.deviation_coefficients",
            )
        )

    for name in (
        "probability_coefficients",
        "deviation_coefficients",
    ):
        coefficients = getattr(polynomial, name)
        for index, value in enumerate(coefficients):
            if not isinstance(value, Fraction):
                errors.append(
                    ModelDomainError(
                        code="unsupported_configuration",
                        message=f"{name}[{index}] must be a Fraction.",
                        location=f"polynomial.{name}[{index}]",
                    )
                )

    return ValidationResult(errors)


def validate_counterexample() -> tuple[Fraction, Fraction, Fraction]:
    """Return the permanent counterexample.

    This is a deterministic fixture, not a test of the validator.
    """

    return counterexample_interior_maximum()
