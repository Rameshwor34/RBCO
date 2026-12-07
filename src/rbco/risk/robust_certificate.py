"""Certificate records and independent verification for robust-risk search."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json

from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.budget import (
    box_budget_infeasible,
    require_deviation_budget,
)
from rbco.uncertainty.types import EdgeTimeCoordinate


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
    elif certificate.termination_reason != "max_nodes":
        raise ValueError("Resource-limit status needs max_nodes termination.")
    elif certificate.optimality_gap <= certificate.absolute_tolerance:
        raise ValueError(
            "Resource-limit status is inconsistent with the certified gap."
        )
    elif (
        certificate.resource_limited_boxes == 0
        or certificate.explored_boxes < certificate.max_nodes - 1
    ):
        raise ValueError(
            "Resource-limit metadata is inconsistent with the partition."
        )
