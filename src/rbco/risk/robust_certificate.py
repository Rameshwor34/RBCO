"""Certificate records and independent verification for robust-risk search."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from typing import Any

from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.budget import (
    box_budget_infeasible,
    require_deviation_budget,
)
from rbco.uncertainty.types import EdgeTimeCoordinate


MAX_ENCODED_CERTIFICATE_NODES = 200_000

_CERTIFICATE_FIELDS = frozenset(
    {
        "algorithm_version",
        "arithmetic_model",
        "polynomial_sha256",
        "coordinate_order",
        "absolute_tolerance",
        "max_nodes",
        "max_coordinates",
        "partition",
        "witness_deviations",
        "lower_bound",
        "upper_bound",
        "explored_boxes",
        "pruned_infeasible_boxes",
        "pruned_by_bound_boxes",
        "resource_limited_boxes",
        "subdivisions",
        "status",
        "termination_reason",
    }
)


class CertificateVerificationLimitError(RuntimeError):
    """Verification stopped at a configured resource limit."""


@dataclass(frozen=True, slots=True)
class BernsteinPartitionNode:
    """One exact bisection-tree node or one certified leaf."""

    split_coordinate_index: int | None
    split_value: Fraction | None
    children: tuple[BernsteinPartitionNode, BernsteinPartitionNode] | None
    leaf_kind: str | None
    upper_bound: Fraction | None

    def __post_init__(self) -> None:
        if self.split_coordinate_index is None:
            if (
                self.split_value is not None
                or self.children is not None
                or self.leaf_kind
                not in ("infeasible", "gap_pruned", "resource_limit")
            ):
                raise ValueError("Invalid Bernstein partition leaf.")

            if self.leaf_kind == "infeasible":
                if self.upper_bound is not None:
                    raise ValueError(
                        "An infeasible leaf cannot have an upper bound."
                    )
            elif not isinstance(self.upper_bound, Fraction):
                raise TypeError(
                    "A bounded leaf requires an exact Fraction upper bound."
                )
            return

        if (
            isinstance(self.split_coordinate_index, bool)
            or not isinstance(self.split_coordinate_index, int)
            or self.split_coordinate_index < 0
        ):
            raise ValueError("Split coordinate index must be nonnegative.")

        if not isinstance(self.split_value, Fraction):
            raise TypeError("Split value must be a Fraction.")

        if (
            not isinstance(self.children, tuple)
            or len(self.children) != 2
            or any(
                not isinstance(child, BernsteinPartitionNode)
                for child in self.children
            )
        ):
            raise TypeError("A split node requires exactly two child nodes.")

        if self.leaf_kind is not None or self.upper_bound is not None:
            raise ValueError("A split node cannot contain leaf data.")


@dataclass(frozen=True, slots=True)
class RobustRiskOptimizationCertificate:
    """Exact search bounds, feasible witness, and partition proof record."""

    algorithm_version: str
    arithmetic_model: str
    polynomial_sha256: str
    coordinate_order: tuple[EdgeTimeCoordinate, ...]
    absolute_tolerance: Fraction
    max_nodes: int
    max_coordinates: int
    root: BernsteinPartitionNode
    witness_deviations: tuple[Fraction, ...]
    lower_bound: Fraction
    upper_bound: Fraction
    explored_boxes: int
    pruned_infeasible_boxes: int
    pruned_by_bound_boxes: int
    resource_limited_boxes: int
    subdivisions: int
    status: str
    termination_reason: str

    def __post_init__(self) -> None:
        coordinates = tuple(self.coordinate_order)
        witness = tuple(self.witness_deviations)

        if any(
            not isinstance(coordinate, EdgeTimeCoordinate)
            for coordinate in coordinates
        ):
            raise TypeError("Certificate coordinates are invalid.")

        if len(set(coordinates)) != len(coordinates):
            raise ValueError("Certificate coordinates must be unique.")

        if len(witness) != len(coordinates):
            raise ValueError(
                "Witness deviations must match the coordinate count."
            )

        if any(not isinstance(value, Fraction) for value in witness):
            raise TypeError("Witness deviations must be Fractions.")

        for name, value in (
            ("absolute_tolerance", self.absolute_tolerance),
            ("lower_bound", self.lower_bound),
            ("upper_bound", self.upper_bound),
        ):
            if not isinstance(value, Fraction):
                raise TypeError(f"{name} must be a Fraction.")

        if self.absolute_tolerance <= 0:
            raise ValueError("absolute_tolerance must be positive.")

        if self.lower_bound < 0 or self.upper_bound < self.lower_bound:
            raise ValueError("Certificate risk bounds are inconsistent.")

        for name, value in (
            ("max_nodes", self.max_nodes),
            ("explored_boxes", self.explored_boxes),
            ("pruned_infeasible_boxes", self.pruned_infeasible_boxes),
            ("pruned_by_bound_boxes", self.pruned_by_bound_boxes),
            ("resource_limited_boxes", self.resource_limited_boxes),
            ("subdivisions", self.subdivisions),
            ("max_coordinates", self.max_coordinates),
        ):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer.")

        if (
            self.max_nodes < 1
            or self.max_coordinates < len(coordinates)
            or self.explored_boxes < 1
            or self.pruned_infeasible_boxes < 0
            or self.pruned_by_bound_boxes < 0
            or self.resource_limited_boxes < 0
            or self.subdivisions < 0
        ):
            raise ValueError("Certificate counters or limits are invalid.")

        if not isinstance(self.root, BernsteinPartitionNode):
            raise TypeError("root must be a BernsteinPartitionNode.")

        if self.algorithm_version != "bernstein-bnb-v1":
            raise ValueError("Unsupported certificate algorithm version.")

        if self.arithmetic_model != "exact-fraction":
            raise ValueError("Unsupported certificate arithmetic model.")

        if len(self.polynomial_sha256) != 64:
            raise ValueError("polynomial_sha256 must be a SHA-256 digest.")

        if self.status not in (
            "exact_optimum",
            "epsilon_optimal",
            "resource_limit",
        ):
            raise ValueError("Unsupported optimization status.")

        if self.termination_reason not in (
            "bounds_equal",
            "gap_tolerance",
            "max_nodes",
            "max_coordinates",
        ):
            raise ValueError("Unsupported termination reason.")

        object.__setattr__(self, "coordinate_order", coordinates)
        object.__setattr__(self, "witness_deviations", witness)

    @property
    def optimality_gap(self) -> Fraction:
        return self.upper_bound - self.lower_bound

    @property
    def is_epsilon_optimal(self) -> bool:
        return self.status in ("exact_optimum", "epsilon_optimal")

    @property
    def is_exact_optimum(self) -> bool:
        return self.status == "exact_optimum"


def robust_polynomial_sha256(
    polynomial: RobustRiskPolynomial,
) -> str:
    """Hash the ordered exact polynomial and budget using canonical JSON."""

    if not isinstance(polynomial, RobustRiskPolynomial):
        raise TypeError("polynomial must be a RobustRiskPolynomial.")

    _validate_polynomial_payload(polynomial)

    def fraction_pair(value: Fraction) -> list[int]:
        return [value.numerator, value.denominator]

    payload = {
        "coordinates": [
            [coordinate.edge_id, coordinate.time_index]
            for coordinate in polynomial.coordinates
        ],
        "probability_coefficients": [
            fraction_pair(value)
            for value in polynomial.probability_coefficients
        ],
        "deviation_coefficients": [
            fraction_pair(value)
            for value in polynomial.deviation_coefficients
        ],
        "gamma_u": fraction_pair(polynomial.gamma_u),
    }
    encoded = json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def _validate_polynomial_payload(
    polynomial: RobustRiskPolynomial,
) -> None:
    coordinates = polynomial.coordinates
    if not isinstance(coordinates, tuple):
        raise TypeError("Polynomial coordinates must be a tuple.")

    for coordinate in coordinates:
        if not isinstance(coordinate, EdgeTimeCoordinate):
            raise TypeError("Polynomial coordinates are invalid.")
        if (
            not isinstance(coordinate.edge_id, str)
            or not coordinate.edge_id
            or coordinate.edge_id.strip() != coordinate.edge_id
            or type(coordinate.time_index) is not int
            or coordinate.time_index < 0
        ):
            raise ValueError("Polynomial contains an invalid coordinate.")

    if len(set(coordinates)) != len(coordinates):
        raise ValueError("Polynomial coordinates must be unique.")

    expected_count = 1 << len(coordinates)
    for name in (
        "probability_coefficients",
        "deviation_coefficients",
    ):
        coefficients = getattr(polynomial, name)
        if not isinstance(coefficients, tuple):
            raise TypeError(f"{name} must be a tuple.")
        if len(coefficients) != expected_count:
            raise ValueError(f"{name} must contain exactly 2**N values.")
        if any(not isinstance(value, Fraction) for value in coefficients):
            raise TypeError(f"{name} must contain only Fractions.")

    if not isinstance(polynomial.gamma_u, Fraction):
        raise TypeError("Polynomial gamma_u must be a Fraction.")
    if not 0 <= polynomial.gamma_u <= len(coordinates):
        raise ValueError("Polynomial gamma_u is outside [0, N].")


def _multilinear_corner_values(
    polynomial: RobustRiskPolynomial,
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
) -> tuple[Fraction, ...]:
    """Evaluate the deviation polynomial at every box corner directly."""

    values = list(polynomial.deviation_coefficients)

    for coordinate_index, (lower_value, upper_value) in enumerate(
        zip(lower, upper)
    ):
        bit = 1 << coordinate_index

        for mask in range(len(values)):
            if mask & bit:
                continue

            constant = values[mask]
            coefficient = values[mask | bit]
            values[mask] = constant + lower_value * coefficient
            values[mask | bit] = constant + upper_value * coefficient

    return tuple(values)


def verify_robust_risk_certificate(
    polynomial: RobustRiskPolynomial,
    certificate: RobustRiskOptimizationCertificate,
    *,
    max_certificate_nodes: int = 100_000,
    max_corner_operations: int = 10_000_000,
) -> None:
    """Verify a robust-risk certificate without rerunning its search.

    Raises ``TypeError`` or ``ValueError`` for malformed inputs or invalid
    certificates. ``CertificateVerificationLimitError`` means a configured
    resource limit stopped verification; it does not imply invalidity.
    """

    if not isinstance(polynomial, RobustRiskPolynomial):
        raise TypeError("polynomial must be a RobustRiskPolynomial.")

    _validate_polynomial_payload(polynomial)

    if not isinstance(
        certificate,
        RobustRiskOptimizationCertificate,
    ):
        raise TypeError(
            "certificate must be a RobustRiskOptimizationCertificate."
        )

    if any(
        not isinstance(value, Fraction)
        for value in (
            certificate.absolute_tolerance,
            certificate.lower_bound,
            certificate.upper_bound,
        )
    ):
        raise TypeError("Certificate bounds and tolerance must be Fractions.")

    if any(
        isinstance(value, bool) or not isinstance(value, int)
        for value in (
            certificate.max_nodes,
            certificate.max_coordinates,
            certificate.explored_boxes,
            certificate.pruned_infeasible_boxes,
            certificate.pruned_by_bound_boxes,
            certificate.resource_limited_boxes,
            certificate.subdivisions,
        )
    ):
        raise TypeError("Certificate limits and counters must be integers.")

    if certificate.absolute_tolerance <= 0:
        raise ValueError(
            "Certificate absolute tolerance must be positive."
        )

    if (
        certificate.max_nodes < 1
        or certificate.max_coordinates < len(polynomial.coordinates)
        or certificate.explored_boxes < 1
        or min(
            certificate.pruned_infeasible_boxes,
            certificate.pruned_by_bound_boxes,
            certificate.resource_limited_boxes,
            certificate.subdivisions,
        )
        < 0
    ):
        raise ValueError("Certificate limits or counters are invalid.")

    if certificate.algorithm_version != "bernstein-bnb-v1":
        raise ValueError("Unsupported certificate algorithm version.")

    if certificate.arithmetic_model != "exact-fraction":
        raise ValueError("Unsupported certificate arithmetic model.")

    if (
        not isinstance(certificate.witness_deviations, tuple)
        or len(certificate.witness_deviations)
        != len(polynomial.coordinates)
        or any(
            not isinstance(value, Fraction)
            for value in certificate.witness_deviations
        )
    ):
        raise TypeError("Certificate witness must be a tuple of Fractions.")

    if certificate.status not in (
        "exact_optimum",
        "epsilon_optimal",
        "resource_limit",
    ):
        raise ValueError("Certificate contains an invalid status.")

    if certificate.termination_reason not in (
        "bounds_equal",
        "gap_tolerance",
        "max_nodes",
        "max_coordinates",
    ):
        raise ValueError("Certificate contains an invalid termination reason.")

    if (
        isinstance(max_certificate_nodes, bool)
        or not isinstance(max_certificate_nodes, int)
        or max_certificate_nodes < 1
    ):
        raise ValueError(
            "max_certificate_nodes must be a positive integer."
        )

    if (
        isinstance(max_corner_operations, bool)
        or not isinstance(max_corner_operations, int)
        or max_corner_operations < 1
    ):
        raise ValueError(
            "max_corner_operations must be a positive integer."
        )

    if certificate.explored_boxes > max_certificate_nodes:
        raise CertificateVerificationLimitError(
            "Certificate exceeds the verifier node limit."
        )

    if certificate.explored_boxes > certificate.max_nodes:
        raise ValueError("Certificate exceeds its declared node limit.")

    coordinate_count = len(polynomial.coordinates)
    estimated_corner_operations = (
        certificate.explored_boxes
        * max(1, coordinate_count)
        * (1 << coordinate_count)
    )
    if estimated_corner_operations > max_corner_operations:
        raise CertificateVerificationLimitError(
            "Certificate exceeds the verifier corner-operation limit."
        )

    if certificate.coordinate_order != polynomial.coordinates:
        raise ValueError("Certificate coordinate order does not match.")

    if certificate.polynomial_sha256 != robust_polynomial_sha256(polynomial):
        raise ValueError("Certificate polynomial identity does not match.")

    coordinates = polynomial.coordinates
    zero_box = tuple(Fraction(0) for _ in coordinates)
    unit_box = tuple(Fraction(1) for _ in coordinates)
    stack = [(certificate.root, zero_box, unit_box)]
    node_count = 0
    infeasible_count = 0
    pruned_by_bound_count = 0
    resource_limited_count = 0
    subdivision_count = 0
    feasible_leaf_upper_bounds = []
    seen_node_ids = set()
    corner_operations = 0

    while stack:
        node, lower, upper = stack.pop()
        node_count += 1

        if node_count > max_certificate_nodes:
            raise CertificateVerificationLimitError(
                "Certificate tree exceeds the verifier node limit."
            )

        if not isinstance(node, BernsteinPartitionNode):
            raise TypeError(
                "Certificate partition contains an invalid node object."
            )

        node_id = id(node)
        if node_id in seen_node_ids:
            raise ValueError(
                "Certificate partition must be a tree without shared nodes "
                "or cycles."
            )
        seen_node_ids.add(node_id)

        split_index = node.split_coordinate_index

        if split_index is not None:
            if (
                isinstance(split_index, bool)
                or not isinstance(split_index, int)
                or not 0 <= split_index < coordinate_count
            ):
                raise ValueError("Certificate split index is out of range.")

            split_value = node.split_value
            if not isinstance(split_value, Fraction):
                raise TypeError("Certificate split value must be a Fraction.")

            if (
                not isinstance(node.children, tuple)
                or len(node.children) != 2
                or any(
                    not isinstance(child, BernsteinPartitionNode)
                    for child in node.children
                )
                or node.leaf_kind is not None
                or node.upper_bound is not None
            ):
                raise ValueError("Certificate split node is malformed.")

            if not lower[split_index] < split_value < upper[split_index]:
                raise ValueError("Certificate split is outside its box.")

            lower_child_upper = list(upper)
            lower_child_upper[split_index] = split_value
            upper_child_lower = list(lower)
            upper_child_lower[split_index] = split_value
            left_child, right_child = node.children
            stack.append(
                (
                    right_child,
                    tuple(upper_child_lower),
                    upper,
                )
            )
            stack.append(
                (
                    left_child,
                    lower,
                    tuple(lower_child_upper),
                )
            )
            subdivision_count += 1
            continue

        if (
            node.split_value is not None
            or node.children is not None
            or node.leaf_kind
            not in ("infeasible", "gap_pruned", "resource_limit")
        ):
            raise ValueError("Certificate leaf node is malformed.")

        if node.leaf_kind == "infeasible":
            if node.upper_bound is not None:
                raise ValueError("Infeasible leaf cannot contain a bound.")
            if not box_budget_infeasible(lower, polynomial.gamma_u):
                raise ValueError(
                    "Certificate marks a feasible box as infeasible."
                )
            infeasible_count += 1
            continue

        if not isinstance(node.upper_bound, Fraction):
            raise TypeError("Bounded certificate leaves require Fraction bounds.")

        if node.leaf_kind not in ("gap_pruned", "resource_limit"):
            raise ValueError("Certificate contains an invalid leaf kind.")

        if box_budget_infeasible(lower, polynomial.gamma_u):
            raise ValueError(
                "Certificate retains an infeasible box as a bounded leaf."
            )

        corner_operations += max(1, coordinate_count) * (
            1 << coordinate_count
        )
        if corner_operations > max_corner_operations:
            raise CertificateVerificationLimitError(
                "Certificate exceeds the verifier corner-operation limit."
            )

        corner_values = _multilinear_corner_values(
            polynomial,
            lower,
            upper,
        )
        local_upper_bound = max(corner_values)
        if node.upper_bound != local_upper_bound:
            raise ValueError("A leaf corner upper bound is incorrect.")
        if node.leaf_kind == "gap_pruned":
            if (
                local_upper_bound
                > certificate.lower_bound + certificate.absolute_tolerance
            ):
                raise ValueError(
                    "A bound-pruned leaf exceeds the certified gap."
                )
            pruned_by_bound_count += 1
        else:
            resource_limited_count += 1
        feasible_leaf_upper_bounds.append(local_upper_bound)

    if node_count != certificate.explored_boxes:
        raise ValueError("Certificate explored-box count is inconsistent.")

    if infeasible_count != certificate.pruned_infeasible_boxes:
        raise ValueError("Certificate infeasible-box count is inconsistent.")

    if pruned_by_bound_count != certificate.pruned_by_bound_boxes:
        raise ValueError("Certificate bound-pruned count is inconsistent.")

    if resource_limited_count != certificate.resource_limited_boxes:
        raise ValueError("Certificate resource-limit count is inconsistent.")

    if subdivision_count != certificate.subdivisions:
        raise ValueError("Certificate subdivision count is inconsistent.")

    if not feasible_leaf_upper_bounds:
        raise ValueError("Certificate has no feasible bounded leaf.")

    witness = certificate.witness_deviations

    if any(not 0 <= value <= 1 for value in witness):
        raise ValueError("Certificate witness lies outside the unit box.")

    require_deviation_budget(
        witness,
        polynomial.gamma_u,
        context="The certificate witness",
    )

    witness_risk = polynomial.evaluate_deviations(
        dict(zip(coordinates, witness))
    )
    if witness_risk != certificate.lower_bound:
        raise ValueError("Certificate witness does not match its lower bound.")

    global_upper_bound = max(feasible_leaf_upper_bounds)
    if global_upper_bound < certificate.lower_bound:
        raise ValueError(
            "Certificate feasible leaf upper bounds do not enclose lower bound."
        )
    if global_upper_bound != certificate.upper_bound:
        raise ValueError("Certificate global upper bound is inconsistent.")

    if certificate.optimality_gap < 0:
        raise ValueError("Certificate reports a negative optimality gap.")

    if certificate.status == "exact_optimum":
        if certificate.termination_reason != "bounds_equal":
            raise ValueError("Exact status needs equal-bound termination.")
        if certificate.resource_limited_boxes != 0:
            raise ValueError(
                "Exact status cannot contain resource-limited leaves."
            )
        if certificate.optimality_gap != 0:
            raise ValueError("Exact status requires equal global bounds.")
    elif certificate.status == "epsilon_optimal":
        if certificate.termination_reason != "gap_tolerance":
            raise ValueError("Epsilon-optimal status needs gap termination.")
        if certificate.resource_limited_boxes != 0:
            raise ValueError(
                "Epsilon-optimal status cannot contain resource-limited leaves."
            )
        if not 0 < certificate.optimality_gap <= certificate.absolute_tolerance:
            raise ValueError("Certificate does not meet its requested gap.")
    elif certificate.termination_reason == "max_coordinates":
        if (
            certificate.resource_limited_boxes != 1
            or certificate.explored_boxes != 1
            or certificate.root.leaf_kind != "resource_limit"
        ):
            raise ValueError(
                "Coordinate-limit status needs one unpartitioned resource-limit leaf."
            )
    elif certificate.termination_reason != "max_nodes":
        raise ValueError("Resource-limit status needs a resource-limit reason.")
    elif certificate.optimality_gap <= certificate.absolute_tolerance:
        raise ValueError(
            "Resource-limit status is inconsistent with the certified gap."
        )
    elif certificate.termination_reason == "max_nodes" and (
        certificate.resource_limited_boxes == 0
        or certificate.explored_boxes < certificate.max_nodes - 1
    ):
        raise ValueError(
            "Resource-limit metadata is inconsistent with the partition."
        )


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    payload: dict[str, Any] = {}

    for key, value in pairs:
        if key in payload:
            raise ValueError(
                f"The certificate JSON repeats the key {key!r}."
            )

        payload[key] = value

    return payload


def _encode_fraction(value: Fraction) -> list[int]:
    if not isinstance(value, Fraction):
        raise TypeError("Exact values must be Fractions to be encoded.")

    return [value.numerator, value.denominator]


def _decode_fraction(value: Any, name: str) -> Fraction:
    if not isinstance(value, list) or len(value) != 2:
        raise TypeError(
            f"{name} must be a [numerator, denominator] pair."
        )

    numerator, denominator = value

    for part in (numerator, denominator):
        if isinstance(part, bool) or not isinstance(part, int):
            raise TypeError(
                f"{name} must be an exact integer pair, not a rounded one."
            )

    if denominator <= 0:
        raise ValueError(f"{name} must have a positive denominator.")

    fraction = Fraction(numerator, denominator)

    if fraction.numerator != numerator or fraction.denominator != denominator:
        raise ValueError(f"{name} must be in lowest terms.")

    return fraction


def _decode_count(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"{name} must be an integer and cannot be Boolean."
        )

    if value < 0:
        raise ValueError(f"{name} must be nonnegative.")

    return value


def _encode_partition(root: BernsteinPartitionNode) -> list[dict[str, Any]]:
    """Flatten the tree to a pre-order node list with child indices.

    A flat list keeps the encoding independent of recursion depth, and it
    makes the tree shape checkable by index arithmetic instead of object
    identity: every child index must lie after its parent, and every
    non-root index must be referenced exactly once.
    """

    if not isinstance(root, BernsteinPartitionNode):
        raise TypeError("certificate.root must be a BernsteinPartitionNode.")

    order: list[BernsteinPartitionNode] = []
    index_of: dict[int, int] = {}
    stack = [root]

    while stack:
        node = stack.pop()

        if not isinstance(node, BernsteinPartitionNode):
            raise TypeError("The partition contains a non-node object.")

        node_id = id(node)

        if node_id in index_of:
            raise ValueError(
                "The partition contains a shared node or a cycle."
            )

        index_of[node_id] = len(order)
        order.append(node)

        if len(order) > MAX_ENCODED_CERTIFICATE_NODES:
            raise ValueError(
                "The partition exceeds the encoding node limit of "
                f"{MAX_ENCODED_CERTIFICATE_NODES}."
            )

        if node.split_coordinate_index is None:
            continue

        children = node.children

        if children is None or len(children) != 2:
            raise ValueError(
                "A split node must have exactly two children."
            )

        stack.append(children[1])
        stack.append(children[0])

    encoded: list[dict[str, Any]] = []

    for node in order:
        if node.split_coordinate_index is None:
            if node.leaf_kind == "infeasible":
                encoded.append({"kind": "infeasible"})
                continue

            if node.leaf_kind not in ("gap_pruned", "resource_limit"):
                raise ValueError("A leaf node has an unrecognized kind.")

            encoded.append(
                {
                    "kind": node.leaf_kind,
                    "bound": _encode_fraction(node.upper_bound),
                }
            )
            continue

        children = node.children
        if children is None:  # pragma: no cover - rejected above
            raise ValueError(
                "A split node must have exactly two children."
            )

        encoded.append(
            {
                "kind": "split",
                "coordinate": node.split_coordinate_index,
                "value": _encode_fraction(node.split_value),
                "children": [
                    index_of[id(children[0])],
                    index_of[id(children[1])],
                ],
            }
        )

    return encoded


def _decode_partition(payload: Any) -> BernsteinPartitionNode:
    if not isinstance(payload, list) or not payload:
        raise TypeError("partition must be a non-empty list of nodes.")

    if len(payload) > MAX_ENCODED_CERTIFICATE_NODES:
        raise ValueError(
            "The encoded partition exceeds the encoding node limit of "
            f"{MAX_ENCODED_CERTIFICATE_NODES}."
        )

    count = len(payload)
    split_coordinates: list[int | None] = []
    split_values: list[Fraction | None] = []
    child_pairs: list[tuple[int, int] | None] = []
    leaf_kinds: list[str | None] = []
    leaf_bounds: list[Fraction | None] = []

    for index, entry in enumerate(payload):
        if not isinstance(entry, dict):
            raise TypeError(f"Partition node {index} must be an object.")

        kind = entry.get("kind")

        if kind == "split":
            if set(entry) != {"kind", "coordinate", "value", "children"}:
                raise ValueError(
                    f"Partition node {index} has unexpected fields."
                )

            children = entry["children"]

            if not isinstance(children, list) or len(children) != 2:
                raise TypeError(
                    f"Partition node {index} must name exactly two children."
                )

            pair = tuple(
                _decode_count(child, f"Partition node {index} child index")
                for child in children
            )

            for child in pair:
                if not index < child < count:
                    raise ValueError(
                        f"Partition node {index} child index {child} must "
                        "refer to a later node inside the partition."
                    )

            split_coordinates.append(
                _decode_count(
                    entry["coordinate"],
                    f"Partition node {index} coordinate",
                )
            )
            split_values.append(
                _decode_fraction(
                    entry["value"],
                    f"Partition node {index} split value",
                )
            )
            child_pairs.append(pair)
            leaf_kinds.append(None)
            leaf_bounds.append(None)
            continue

        if kind == "infeasible":
            if set(entry) != {"kind"}:
                raise ValueError(
                    f"Partition node {index} has unexpected fields."
                )

            split_coordinates.append(None)
            split_values.append(None)
            child_pairs.append(None)
            leaf_kinds.append("infeasible")
            leaf_bounds.append(None)
            continue

        if kind in ("gap_pruned", "resource_limit"):
            if set(entry) != {"kind", "bound"}:
                raise ValueError(
                    f"Partition node {index} has unexpected fields."
                )

            split_coordinates.append(None)
            split_values.append(None)
            child_pairs.append(None)
            leaf_kinds.append(kind)
            leaf_bounds.append(
                _decode_fraction(
                    entry["bound"],
                    f"Partition node {index} upper bound",
                )
            )
            continue

        raise ValueError(
            f"Partition node {index} has an unrecognized kind: {kind!r}."
        )

    referenced = [0] * count

    for pair in child_pairs:
        if pair is None:
            continue

        for child in pair:
            referenced[child] += 1

    if referenced[0] != 0:
        raise ValueError("The partition root cannot be a child node.")

    if any(entry != 1 for entry in referenced[1:]):
        raise ValueError(
            "Every non-root partition node must be referenced exactly "
            "once by its parent."
        )

    built: list[BernsteinPartitionNode | None] = [None] * count

    for index in range(count - 1, -1, -1):
        pair = child_pairs[index]

        if pair is None:
            built[index] = BernsteinPartitionNode(
                split_coordinate_index=None,
                split_value=None,
                children=None,
                leaf_kind=leaf_kinds[index],
                upper_bound=leaf_bounds[index],
            )
            continue

        left = built[pair[0]]
        right = built[pair[1]]

        if left is None or right is None:  # pragma: no cover - index order
            raise ValueError("Partition child indices are not increasing.")

        built[index] = BernsteinPartitionNode(
            split_coordinate_index=split_coordinates[index],
            split_value=split_values[index],
            children=(left, right),
            leaf_kind=None,
            upper_bound=None,
        )

    root = built[0]

    if root is None:  # pragma: no cover - guarded by the empty check
        raise ValueError("The partition is empty.")

    return root


def certificate_to_dict(
    certificate: RobustRiskOptimizationCertificate,
) -> dict[str, Any]:
    """Return a canonical, JSON-compatible encoding of a certificate.

    Every exact value becomes an integer pair, so decoding is lossless and
    the encoding cannot introduce a rounding step. The partition is a flat
    pre-order node list, so encoding and decoding do not recurse and a deep
    search tree cannot exhaust the interpreter stack.

    This function records the proof; it does not re-establish it. Use
    ``verify_robust_risk_certificate`` on the decoded certificate for that.
    """

    if not isinstance(
        certificate,
        RobustRiskOptimizationCertificate,
    ):
        raise TypeError(
            "certificate must be a RobustRiskOptimizationCertificate."
        )

    return {
        "algorithm_version": certificate.algorithm_version,
        "arithmetic_model": certificate.arithmetic_model,
        "polynomial_sha256": certificate.polynomial_sha256,
        "coordinate_order": [
            [coordinate.edge_id, coordinate.time_index]
            for coordinate in certificate.coordinate_order
        ],
        "absolute_tolerance": _encode_fraction(
            certificate.absolute_tolerance
        ),
        "max_nodes": certificate.max_nodes,
        "max_coordinates": certificate.max_coordinates,
        "partition": _encode_partition(certificate.root),
        "witness_deviations": [
            _encode_fraction(value)
            for value in certificate.witness_deviations
        ],
        "lower_bound": _encode_fraction(certificate.lower_bound),
        "upper_bound": _encode_fraction(certificate.upper_bound),
        "explored_boxes": certificate.explored_boxes,
        "pruned_infeasible_boxes": certificate.pruned_infeasible_boxes,
        "pruned_by_bound_boxes": certificate.pruned_by_bound_boxes,
        "resource_limited_boxes": certificate.resource_limited_boxes,
        "subdivisions": certificate.subdivisions,
        "status": certificate.status,
        "termination_reason": certificate.termination_reason,
    }


def certificate_from_dict(
    payload: Any,
) -> RobustRiskOptimizationCertificate:
    """Rebuild a certificate from its canonical encoding.

    The decoder is strict: it rejects unknown or missing fields, duplicate
    JSON keys, Boolean integers, non-canonical fractions, and partition
    shapes that are not a single tree rooted at index zero. It reconstructs
    the record only; it does not verify the proof.
    """

    if not isinstance(payload, dict):
        raise TypeError("payload must be a mapping of certificate fields.")

    keys = set(payload)
    missing = sorted(_CERTIFICATE_FIELDS - keys)
    unexpected = sorted(keys - _CERTIFICATE_FIELDS)

    if missing or unexpected:
        raise ValueError(
            "Certificate payload fields do not match the encoding. "
            f"Missing: {missing!r}; unexpected: {unexpected!r}."
        )

    for name in (
        "algorithm_version",
        "arithmetic_model",
        "polynomial_sha256",
        "status",
        "termination_reason",
    ):
        if not isinstance(payload[name], str):
            raise TypeError(f"{name} must be a string.")

    coordinates = payload["coordinate_order"]

    if not isinstance(coordinates, list):
        raise TypeError("coordinate_order must be a list of pairs.")

    coordinate_order = []

    for index, entry in enumerate(coordinates):
        if not isinstance(entry, list) or len(entry) != 2:
            raise TypeError(
                f"coordinate_order[{index}] must be [edge_id, time_index]."
            )

        edge_id, time_index = entry

        if not isinstance(edge_id, str):
            raise TypeError(
                f"coordinate_order[{index}] edge_id must be a string."
            )

        coordinate_order.append(
            EdgeTimeCoordinate(
                edge_id,
                _decode_count(
                    time_index,
                    f"coordinate_order[{index}] time_index",
                ),
            )
        )

    witness = payload["witness_deviations"]

    if not isinstance(witness, list):
        raise TypeError("witness_deviations must be a list of exact pairs.")

    return RobustRiskOptimizationCertificate(
        algorithm_version=payload["algorithm_version"],
        arithmetic_model=payload["arithmetic_model"],
        polynomial_sha256=payload["polynomial_sha256"],
        coordinate_order=tuple(coordinate_order),
        absolute_tolerance=_decode_fraction(
            payload["absolute_tolerance"],
            "absolute_tolerance",
        ),
        max_nodes=_decode_count(payload["max_nodes"], "max_nodes"),
        max_coordinates=_decode_count(
            payload["max_coordinates"],
            "max_coordinates",
        ),
        root=_decode_partition(payload["partition"]),
        witness_deviations=tuple(
            _decode_fraction(value, f"witness_deviations[{index}]")
            for index, value in enumerate(witness)
        ),
        lower_bound=_decode_fraction(
            payload["lower_bound"],
            "lower_bound",
        ),
        upper_bound=_decode_fraction(
            payload["upper_bound"],
            "upper_bound",
        ),
        explored_boxes=_decode_count(
            payload["explored_boxes"],
            "explored_boxes",
        ),
        pruned_infeasible_boxes=_decode_count(
            payload["pruned_infeasible_boxes"],
            "pruned_infeasible_boxes",
        ),
        pruned_by_bound_boxes=_decode_count(
            payload["pruned_by_bound_boxes"],
            "pruned_by_bound_boxes",
        ),
        resource_limited_boxes=_decode_count(
            payload["resource_limited_boxes"],
            "resource_limited_boxes",
        ),
        subdivisions=_decode_count(payload["subdivisions"], "subdivisions"),
        status=payload["status"],
        termination_reason=payload["termination_reason"],
    )


def certificate_to_json(
    certificate: RobustRiskOptimizationCertificate,
) -> str:
    """Return the canonical JSON text of a certificate encoding."""

    return json.dumps(
        certificate_to_dict(certificate),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )


def certificate_sha256(
    certificate: RobustRiskOptimizationCertificate,
) -> str:
    """Return the SHA-256 digest of the canonical certificate encoding.

    Two proofs are the same proof when their encodings are byte-identical,
    so their digests agree. Comparing digests is how a stored proof is
    matched against a freshly produced one without walking either tree: a
    decoded certificate's ``==`` comparison recurses through frozen
    dataclasses, whereas the encoding is a flat pre-order list and this
    digest therefore costs no interpreter stack for a deep search tree.

    The digest identifies the record, not its validity. It is not a
    signature and gives no evidence that the partition was ever verified;
    call ``verify_robust_risk_certificate`` for that. Like any SHA-256
    digest it presumes collision resistance.
    """

    if not isinstance(
        certificate,
        RobustRiskOptimizationCertificate,
    ):
        raise TypeError(
            "certificate must be a RobustRiskOptimizationCertificate."
        )

    return hashlib.sha256(
        certificate_to_json(certificate).encode("ascii")
    ).hexdigest()


def certificate_from_json(text: str) -> RobustRiskOptimizationCertificate:
    """Rebuild a certificate from canonical JSON text."""

    if not isinstance(text, str):
        raise TypeError("text must be a string.")

    try:
        payload = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Certificate text is not valid JSON: {exc}."
        ) from exc

    return certificate_from_dict(payload)
