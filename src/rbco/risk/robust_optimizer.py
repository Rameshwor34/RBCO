"""Certified small-instance branch-and-bound for robust risk polynomials."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from numbers import Real

from rbco.exact import exact_fraction as _as_fraction
from rbco.risk.bernstein import bernstein_box_bounds
from rbco.risk.exact import DEFAULT_MAX_EXACT_COORDINATES
from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    RobustRiskOptimizationCertificate,
    robust_polynomial_sha256,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.budget import box_budget_infeasible


DEFAULT_MAX_BNB_COORDINATES = 8
DEFAULT_MAX_BNB_NODES = 4096


@dataclass(slots=True)
class _MutablePartitionNode:
    split_coordinate_index: int | None = None
    split_value: Fraction | None = None
    children: tuple[_MutablePartitionNode, _MutablePartitionNode] | None = None
    leaf_kind: str | None = None
    upper_bound: Fraction | None = None


def _validate_limit(value: int, name: str, minimum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer and cannot be Boolean.")

    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}.")


def _freeze_partition(
    node: _MutablePartitionNode,
) -> BernsteinPartitionNode:
    frozen_nodes: dict[int, BernsteinPartitionNode] = {}
    stack = [(node, False)]

    while stack:
        current, children_processed = stack.pop()
        children = current.children

        if children is not None and not children_processed:
            stack.append((current, True))
            stack.append((children[1], False))
            stack.append((children[0], False))
            continue

        frozen_children = None
        if children is not None:
            frozen_children = (
                frozen_nodes.pop(id(children[0])),
                frozen_nodes.pop(id(children[1])),
            )

        frozen_nodes[id(current)] = BernsteinPartitionNode(
            split_coordinate_index=current.split_coordinate_index,
            split_value=current.split_value,
            children=frozen_children,
            leaf_kind=current.leaf_kind,
            upper_bound=current.upper_bound,
        )

    return frozen_nodes[id(node)]


def resolve_termination_status(
    lower_bound: Fraction,
    upper_bound: Fraction,
    absolute_tolerance: Fraction,
) -> tuple[str, str]:
    """Return the status and termination reason the bounds imply.

    This is the single definition of the optimizer's termination
    semantics: equal bounds certify an exact optimum, a gap within the
    requested tolerance certifies epsilon-optimality, and anything else is
    a resource-limited result. A search that stops early therefore cannot
    claim epsilon-optimality unless its certified gap actually satisfies
    the tolerance.
    """

    for name, value in (
        ("lower_bound", lower_bound),
        ("upper_bound", upper_bound),
        ("absolute_tolerance", absolute_tolerance),
    ):
        if not isinstance(value, Fraction):
            raise TypeError(f"{name} must be a Fraction.")

    if absolute_tolerance <= 0:
        raise ValueError("absolute_tolerance must be positive.")

    gap = upper_bound - lower_bound

    if gap < 0:
        raise ValueError("lower_bound must not exceed upper_bound.")

    if gap == 0:
        return "exact_optimum", "bounds_equal"

    if gap <= absolute_tolerance:
        return "epsilon_optimal", "gap_tolerance"

    return "resource_limit", "max_nodes"


def _feasible_corner_candidates(
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
    gamma_u: Fraction,
) -> tuple[tuple[Fraction, ...], ...]:
    candidates = [lower]
    saturated = list(lower)
    remaining = gamma_u - sum(lower, Fraction(0))

    for index, (lower_value, upper_value) in enumerate(zip(lower, upper)):
        increase = min(upper_value - lower_value, remaining)
        saturated[index] += increase
        remaining -= increase

    candidates.append(tuple(saturated))
    return tuple(candidates)


def maximize_robust_risk(
    polynomial: RobustRiskPolynomial,
    absolute_tolerance: Real,
    *,
    max_nodes: int = DEFAULT_MAX_BNB_NODES,
    max_coordinates: int = DEFAULT_MAX_BNB_COORDINATES,
) -> RobustRiskOptimizationCertificate:
    """Search the global budgeted domain with exact Bernstein bounds.

    Returns a certificate containing a feasible rational lower-bound
    witness and a global rational upper bound. ``epsilon_optimal`` is
    reported only when their gap is at most ``absolute_tolerance``.
    Otherwise the valid certificate has ``resource_limit`` status.

    The search is deterministic. Its worst-case work is exponential in
    coordinate count and may require many subdivisions; the defaults cap
    the search at eight coordinates and 4096 partition nodes. Rational
    tolerances are preserved, and other real tolerances are interpreted as
    exact binary Python-float values.
    """

    if not isinstance(polynomial, RobustRiskPolynomial):
        raise TypeError("polynomial must be a RobustRiskPolynomial.")

    tolerance = _as_fraction(absolute_tolerance, "absolute_tolerance")
    if tolerance <= 0:
        raise ValueError("absolute_tolerance must be positive.")

    _validate_limit(max_nodes, "max_nodes", 1)
    _validate_limit(max_coordinates, "max_coordinates", 0)

    coordinates = polynomial.coordinates
    coordinate_count = len(coordinates)

    if coordinate_count > max_coordinates:
        if coordinate_count > DEFAULT_MAX_EXACT_COORDINATES:
            raise ValueError(
                "Exact robust-risk optimization cannot certify a root bound "
                f"above {DEFAULT_MAX_EXACT_COORDINATES} coordinates."
            )
        zero_box = tuple(Fraction(0) for _ in coordinates)
        unit_box = tuple(Fraction(1) for _ in coordinates)
        lower_bound = polynomial.evaluate_deviations(
            dict(zip(coordinates, zero_box))
        )
        root_bound = bernstein_box_bounds(
            polynomial,
            dict(zip(coordinates, zero_box)),
            dict(zip(coordinates, unit_box)),
            max_coordinates=coordinate_count,
        ).upper_bound
        if root_bound - lower_bound <= tolerance:
            root = BernsteinPartitionNode(
                None,
                None,
                None,
                "gap_pruned",
                root_bound,
            )
            resource_limited_boxes = 0
            status, termination_reason = resolve_termination_status(
                lower_bound,
                root_bound,
                tolerance,
            )
        else:
            root = BernsteinPartitionNode(
                None,
                None,
                None,
                "resource_limit",
                root_bound,
            )
            resource_limited_boxes = 1
            status = "resource_limit"
            termination_reason = "max_coordinates"
        return RobustRiskOptimizationCertificate(
            algorithm_version="bernstein-bnb-v1",
            arithmetic_model="exact-fraction",
            polynomial_sha256=robust_polynomial_sha256(polynomial),
            coordinate_order=coordinates,
            absolute_tolerance=tolerance,
            max_nodes=max_nodes,
            max_coordinates=coordinate_count,
            root=root,
            witness_deviations=zero_box,
            lower_bound=lower_bound,
            upper_bound=root_bound,
            explored_boxes=1,
            pruned_infeasible_boxes=0,
            pruned_by_bound_boxes=(
                1 if resource_limited_boxes == 0 else 0
            ),
            resource_limited_boxes=resource_limited_boxes,
            subdivisions=0,
            status=status,
            termination_reason=termination_reason,
        )

    if coordinate_count > DEFAULT_MAX_EXACT_COORDINATES:
        raise ValueError(
            "Exact robust-risk optimization cannot exceed the fixed-tensor "
            f"limit of {DEFAULT_MAX_EXACT_COORDINATES} coordinates."
        )

    zero_box = tuple(Fraction(0) for _ in coordinates)
    unit_box = tuple(Fraction(1) for _ in coordinates)
    initial_witness = zero_box
    initial_lower_bound = polynomial.evaluate_deviations(
        dict(zip(coordinates, initial_witness))
    )
    incumbent = [initial_lower_bound, initial_witness]
    root = _MutablePartitionNode()
    stack: list[
        tuple[
            _MutablePartitionNode,
            tuple[Fraction, ...],
            tuple[Fraction, ...],
            int,
        ]
    ] = [(root, zero_box, unit_box, 0)]
    explored_boxes = 0
    pruned_infeasible_boxes = 0
    pruned_by_bound_boxes = 0
    resource_limited_boxes = 0
    subdivisions = 0

    while stack:
        node, lower, upper, reserved_nodes = stack.pop()
        explored_boxes += 1

        if box_budget_infeasible(lower, polynomial.gamma_u):
            node.leaf_kind = "infeasible"
            pruned_infeasible_boxes += 1
            continue

        bernstein = bernstein_box_bounds(
            polynomial,
            dict(zip(coordinates, lower)),
            dict(zip(coordinates, upper)),
            max_coordinates=max_coordinates,
        )

        for candidate in _feasible_corner_candidates(
            lower,
            upper,
            polynomial.gamma_u,
        ):
            candidate_risk = polynomial.evaluate_deviations(
                dict(zip(coordinates, candidate))
            )
            if candidate_risk > incumbent[0]:
                incumbent[0] = candidate_risk
                incumbent[1] = candidate

        if bernstein.upper_bound - incumbent[0] <= tolerance:
            node.leaf_kind = "gap_pruned"
            node.upper_bound = bernstein.upper_bound
            pruned_by_bound_boxes += 1
            continue

        splittable = [
            index
            for index, (lower_value, upper_value) in enumerate(
                zip(lower, upper)
            )
            if lower_value < upper_value
        ]

        if not splittable:
            node.leaf_kind = "gap_pruned"
            node.upper_bound = bernstein.upper_bound
            pruned_by_bound_boxes += 1
            continue

        if explored_boxes + reserved_nodes + 2 > max_nodes:
            node.leaf_kind = "resource_limit"
            node.upper_bound = bernstein.upper_bound
            resource_limited_boxes += 1
            continue

        split_index = max(
            splittable,
            key=lambda index: (
                upper[index] - lower[index],
                -index,
            ),
        )
        split_value = (lower[split_index] + upper[split_index]) / 2
        left_node = _MutablePartitionNode()
        right_node = _MutablePartitionNode()
        node.split_coordinate_index = split_index
        node.split_value = split_value
        node.children = (left_node, right_node)
        subdivisions += 1

        left_upper = list(upper)
        left_upper[split_index] = split_value
        right_lower = list(lower)
        right_lower[split_index] = split_value

        stack.append(
            (
                right_node,
                tuple(right_lower),
                upper,
                reserved_nodes,
            )
        )
        stack.append(
            (
                left_node,
                lower,
                tuple(left_upper),
                reserved_nodes + 1,
            )
        )

    leaf_upper_bounds = []
    verification_stack = [(root, zero_box, unit_box)]

    while verification_stack:
        node, lower, upper = verification_stack.pop()

        if node.children is None:
            if node.leaf_kind in ("gap_pruned", "resource_limit"):
                if node.upper_bound is None:
                    raise RuntimeError(
                        "Internal bounded leaf is missing its upper bound."
                    )
                leaf_upper_bounds.append(node.upper_bound)
            continue

        split_index = node.split_coordinate_index
        split_value = node.split_value
        if split_index is None or split_value is None:
            raise RuntimeError("Internal partition node is malformed.")
        left_upper = list(upper)
        left_upper[split_index] = split_value
        right_lower = list(lower)
        right_lower[split_index] = split_value
        left_node, right_node = node.children
        verification_stack.append(
            (right_node, tuple(right_lower), upper)
        )
        verification_stack.append(
            (left_node, lower, tuple(left_upper))
        )

    if not leaf_upper_bounds:
        raise RuntimeError("Branch-and-bound produced no feasible leaf.")

    lower_bound = incumbent[0]
    upper_bound = max([lower_bound] + leaf_upper_bounds)
    status, termination_reason = resolve_termination_status(
        lower_bound,
        upper_bound,
        tolerance,
    )

    return RobustRiskOptimizationCertificate(
        algorithm_version="bernstein-bnb-v1",
        arithmetic_model="exact-fraction",
        polynomial_sha256=robust_polynomial_sha256(polynomial),
        coordinate_order=coordinates,
        absolute_tolerance=tolerance,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
        root=_freeze_partition(root),
        witness_deviations=tuple(incumbent[1]),
        lower_bound=lower_bound,
        upper_bound=upper_bound,
        explored_boxes=explored_boxes,
        pruned_infeasible_boxes=pruned_infeasible_boxes,
        pruned_by_bound_boxes=pruned_by_bound_boxes,
        resource_limited_boxes=resource_limited_boxes,
        subdivisions=subdivisions,
        status=status,
        termination_reason=termination_reason,
    )
