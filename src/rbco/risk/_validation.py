"""Shared validation helpers for fixed-probability risk evaluation.

Protected-resource domain rules
-------------------------------

The rule "every protected identifier occurs in the graph sequence, has type
PROTECTED_RESOURCE, and is compromise-eligible" is part of the model
contract, and three entry points need it:

- ``rbco.model.assert_model_domain`` holds the contract with exceptions;
- ``rbco.model_validation.validate_model_domain`` reports every violation
  as a coded error instead of raising;
- the risk evaluators reject the same inputs before evaluating.

``inspect_protected_resources`` is the single implementation of those
rules. It returns the normalized protected set together with one issue per
violation, in a deterministic order, so the raising and reporting layers
are adapters over one traversal rather than independent restatements of
the rules that can drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence, NodeType
from rbco.uncertainty.types import EdgeTimeCoordinate, sorted_coordinates

PROTECTED_IDENTIFIER_TYPE = "identifier_type"
PROTECTED_IDENTIFIER_FORMAT = "identifier_format"
PROTECTED_MISSING = "missing"
PROTECTED_WRONG_TYPE = "wrong_type"
PROTECTED_INELIGIBLE = "ineligible"


@dataclass(frozen=True, slots=True)
class ProtectedDomainIssue:
    """One protected-resource domain violation.

    ``identifier`` is ``None`` only when the offending value is not a
    string, so there is no identifier to name.
    """

    code: str
    identifier: str | None
    message: str


def _identifier_problem(value: Any) -> str | None:
    """Return a rule code, or ``None`` when the value is a valid identifier."""

    if not isinstance(value, str):
        return PROTECTED_IDENTIFIER_TYPE

    if not value or value.strip() != value:
        return PROTECTED_IDENTIFIER_FORMAT

    return None


def normalize_identifiers(
    values: Iterable[str],
    field_name: str,
) -> frozenset[str]:
    """Return the deduplicated identifiers, raising on the first bad one."""

    if isinstance(values, (str, bytes)):
        raise TypeError(
            f"{field_name} must be an iterable of identifiers, "
            "not a string or bytes object."
        )

    try:
        items = tuple(values)
    except TypeError as exc:
        raise TypeError(
            f"{field_name} must be iterable."
        ) from exc

    normalized = set()

    for value in items:
        problem = _identifier_problem(value)

        if problem is PROTECTED_IDENTIFIER_TYPE:
            raise TypeError(
                f"{field_name} entries must be strings."
            )

        if problem is PROTECTED_IDENTIFIER_FORMAT:
            raise ValueError(
                f"{field_name} contains an invalid identifier."
            )

        normalized.add(value)

    return frozenset(normalized)


def inspect_protected_resources(
    graph_sequence: GraphSequence,
    protected_node_ids: Iterable[str],
) -> tuple[frozenset[str], tuple[ProtectedDomainIssue, ...]]:
    """Return the protected set and every domain violation found.

    Issues are ordered deterministically: identifier-form violations in
    input order first, then per-identifier violations in sorted identifier
    order. Raises ``TypeError`` only for an unusable container, never for a
    bad identifier, so callers that report rather than raise still receive
    every issue.
    """

    if not isinstance(graph_sequence, GraphSequence):
        raise TypeError("graph_sequence must be a GraphSequence.")

    if isinstance(protected_node_ids, (str, bytes)):
        raise TypeError(
            "protected_node_ids must be an iterable of identifiers, "
            "not a string or bytes object."
        )

    try:
        items = tuple(protected_node_ids)
    except TypeError as exc:
        raise TypeError(
            "protected_node_ids must be iterable."
        ) from exc

    issues: list[ProtectedDomainIssue] = []
    recognized: set[str] = set()

    for value in items:
        problem = _identifier_problem(value)

        if problem is PROTECTED_IDENTIFIER_TYPE:
            issues.append(
                ProtectedDomainIssue(
                    code=PROTECTED_IDENTIFIER_TYPE,
                    identifier=None,
                    message="Every protected_node_id must be a string.",
                )
            )
            continue

        if problem is PROTECTED_IDENTIFIER_FORMAT:
            issues.append(
                ProtectedDomainIssue(
                    code=PROTECTED_IDENTIFIER_FORMAT,
                    identifier=None,
                    message=(
                        "Protected node identifiers must be nonempty and "
                        "free of outer whitespace."
                    ),
                )
            )
            continue

        recognized.add(value)

    protected = frozenset(recognized)
    observed: dict[str, Any] = {}

    if protected:
        for snapshot in graph_sequence.snapshots:
            for node in snapshot.nodes:
                if node.node_id in protected:
                    observed[node.node_id] = node

    for identifier in sorted(protected):
        node = observed.get(identifier)

        if node is None:
            issues.append(
                ProtectedDomainIssue(
                    code=PROTECTED_MISSING,
                    identifier=identifier,
                    message=(
                        f"Protected identifier {identifier!r} does not "
                        "occur in the graph sequence."
                    ),
                )
            )
            continue

        if node.node_type is not NodeType.PROTECTED_RESOURCE:
            issues.append(
                ProtectedDomainIssue(
                    code=PROTECTED_WRONG_TYPE,
                    identifier=identifier,
                    message=(
                        f"Protected node {identifier!r} must have type "
                        "PROTECTED_RESOURCE."
                    ),
                )
            )

        if not node.compromise_eligible:
            issues.append(
                ProtectedDomainIssue(
                    code=PROTECTED_INELIGIBLE,
                    identifier=identifier,
                    message=(
                        f"Protected node {identifier!r} must be "
                        "compromise-eligible."
                    ),
                )
            )

    return protected, tuple(issues)


def require_protected_resources(
    graph_sequence: GraphSequence,
    protected_node_ids: Iterable[str],
) -> frozenset[str]:
    """Validate the protected set and return it, raising on a violation.

    The raising order is fixed: a non-string identifier is a ``TypeError``,
    then a malformed identifier, then the aggregated list of identifiers
    absent from the graph sequence, then the first mis-typed or ineligible
    node in sorted identifier order.
    """

    protected, issues = inspect_protected_resources(
        graph_sequence,
        protected_node_ids,
    )

    for issue in issues:
        if issue.code is PROTECTED_IDENTIFIER_TYPE:
            raise TypeError(issue.message)

    for issue in issues:
        if issue.code is PROTECTED_IDENTIFIER_FORMAT:
            raise ValueError(issue.message)

    missing = [
        issue.identifier
        for issue in issues
        if issue.code is PROTECTED_MISSING
    ]

    if missing:
        raise ValueError(
            "Protected identifiers do not occur in the graph sequence: "
            f"{sorted(missing)!r}"
        )

    for issue in issues:
        raise ValueError(issue.message)

    return protected


def validate_protected_resources(
    graph_sequence: GraphSequence,
    protected_node_ids: Iterable[str],
) -> None:
    """Validate the protected set, raising on the first violation."""

    require_protected_resources(graph_sequence, protected_node_ids)


def validate_operational_inputs(
    graph_sequence,
    allocation_schedule,
    protected_node_ids: Iterable[str],
    *,
    max_coordinates: int,
    limit_label: str,
    max_coordinates_name: str = "max_coordinates",
) -> tuple[tuple[EdgeTimeCoordinate, ...], frozenset[str]]:
    """Validate the inputs shared by every risk evaluation path.

    Both the exact fixed-tensor evaluator and the robust polynomial builder
    need the same allocation/graph agreement, protected-resource checks,
    canonical coordinate order, and coordinate-limit enforcement. Keeping
    them here means the two entry points cannot drift apart.

    The protected set is normalized and rule-checked in one traversal, so
    an input is never scanned twice for the same rules.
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

    if (
        isinstance(max_coordinates, bool)
        or not isinstance(max_coordinates, int)
        or max_coordinates < 0
    ):
        raise ValueError(
            f"{max_coordinates_name} must be a nonnegative integer "
            "and cannot be Boolean."
        )

    allocation_schedule.validate_against(graph_sequence)

    protected = require_protected_resources(
        graph_sequence,
        protected_node_ids,
    )

    coordinates = sorted_coordinates(
        EdgeTimeCoordinate(edge.edge_id, snapshot.time_index)
        for snapshot in graph_sequence.transition_snapshots
        for edge in snapshot.propagation_edges
    )

    if len(coordinates) > max_coordinates:
        raise ValueError(
            f"{limit_label} supports at most "
            f"{max_coordinates} edge-time coordinates; "
            f"graph sequence has {len(coordinates)}."
        )

    return coordinates, protected
