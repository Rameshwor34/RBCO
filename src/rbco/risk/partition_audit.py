"""Independent coverage audit for robust-risk certificate partitions.

``verify_robust_risk_certificate`` checks bounds and counters while it
walks the search tree. This module asks a purely geometric question: is
the recorded partition a genuine, gap-free dissection of the unit box?

Every split node is required to split strictly inside its own box, so an
honest tree always covers the unit box exactly once. The audit verifies
that property independently by accumulating exact leaf volumes, which must
sum to exactly one, and by rebuilding every leaf box from the root along
ancestor splits. A dropped, duplicated, or displaced region shows up as a
volume mismatch.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    RobustRiskOptimizationCertificate,
)

MAX_AUDIT_LEAVES = 200_000


@dataclass(frozen=True, slots=True)
class PartitionCoverageReport:
    """Exact coverage measurements for one certificate partition."""

    leaf_count: int
    split_count: int
    total_volume: Fraction
    infeasible_leaf_count: int
    bounded_leaf_count: int
    maximum_depth: int

    @property
    def is_complete_partition(self) -> bool:
        """Return whether the leaves exactly cover the unit box."""

        return self.total_volume == 1


def _box_volume(
    lower: tuple[Fraction, ...],
    upper: tuple[Fraction, ...],
) -> Fraction:
    volume = Fraction(1)

    for low, high in zip(lower, upper):
        volume *= high - low

    return volume


def audit_partition_coverage(
    certificate: Any,
    *,
    max_leaves: int = MAX_AUDIT_LEAVES,
) -> PartitionCoverageReport:
    """Rebuild the partition and verify exact unit-box coverage.

    Raises ``ValueError`` if the tree is cyclic, malformed, or does not
    cover the unit box exactly once.
    """

    if not isinstance(
        certificate,
        RobustRiskOptimizationCertificate,
    ):
        raise TypeError(
            "certificate must be a RobustRiskOptimizationCertificate."
        )

    if (
        isinstance(max_leaves, bool)
        or not isinstance(max_leaves, int)
        or max_leaves < 1
    ):
        raise ValueError("max_leaves must be a positive integer.")

    coordinate_count = len(certificate.coordinate_order)
    zero_box = tuple(Fraction(0) for _ in range(coordinate_count))
    unit_box = tuple(Fraction(1) for _ in range(coordinate_count))

    stack: list[
        tuple[BernsteinPartitionNode, tuple[Fraction, ...], tuple[Fraction, ...], int]
    ] = [(certificate.root, zero_box, unit_box, 0)]
    seen: set[int] = set()
    total_volume = Fraction(0)
    leaf_count = 0
    split_count = 0
    infeasible_count = 0
    bounded_count = 0
    maximum_depth = 0

    while stack:
        node, lower, upper, depth = stack.pop()
        maximum_depth = max(maximum_depth, depth)

        if not isinstance(node, BernsteinPartitionNode):
            raise ValueError(
                "Partition contains an object that is not a node."
            )

        if id(node) in seen:
            raise ValueError(
                "Partition contains a shared node or a cycle."
            )

        seen.add(id(node))

        for low, high in zip(lower, upper):
            if not 0 <= low <= high <= 1:
                raise ValueError(
                    "Leaf or node box leaves the unit box."
                )

        split_index = node.split_coordinate_index

        if split_index is None:
            leaf_count += 1

            if leaf_count > max_leaves:
                raise ValueError(
                    "Partition exceeds the audit leaf limit."
                )

            if node.leaf_kind == "infeasible":
                infeasible_count += 1
            elif node.leaf_kind in ("gap_pruned", "resource_limit"):
                bounded_count += 1
            else:
                raise ValueError(
                    "Partition contains an unrecognized leaf kind."
                )

            total_volume += _box_volume(lower, upper)
            continue

        if (
            isinstance(split_index, bool)
            or not isinstance(split_index, int)
            or not 0 <= split_index < coordinate_count
        ):
            raise ValueError("Partition split index is invalid.")

        split_value = node.split_value

        if not isinstance(split_value, Fraction):
            raise ValueError("Partition split value is not a Fraction.")

        if not lower[split_index] < split_value < upper[split_index]:
            raise ValueError(
                "Partition split does not strictly subdivide its box; "
                "coverage cannot be guaranteed."
            )

        if node.children is None or len(node.children) != 2:
            raise ValueError("Partition split node lacks two children.")

        split_count += 1
        left_upper = list(upper)
        left_upper[split_index] = split_value
        right_lower = list(lower)
        right_lower[split_index] = split_value
        left, right = node.children

        stack.append(
            (right, tuple(right_lower), upper, depth + 1)
        )
        stack.append(
            (left, lower, tuple(left_upper), depth + 1)
        )

    if total_volume != 1:
        raise ValueError(
            "Partition leaves do not cover the unit box exactly: "
            f"total volume {total_volume!r}."
        )

    if leaf_count + split_count != certificate.explored_boxes:
        raise ValueError(
            "Partition node count disagrees with the reported "
            f"explored-box count: {leaf_count + split_count} != "
            f"{certificate.explored_boxes}."
        )

    if split_count != certificate.subdivisions:
        raise ValueError(
            "Partition split count disagrees with the reported "
            f"subdivision count: {split_count} != "
            f"{certificate.subdivisions}."
        )

    if infeasible_count != certificate.pruned_infeasible_boxes:
        raise ValueError(
            "Infeasible leaf count disagrees with the certificate."
        )

    if bounded_count != (
        certificate.pruned_by_bound_boxes
        + certificate.resource_limited_boxes
    ):
        raise ValueError(
            "Bounded leaf count disagrees with the certificate."
        )

    return PartitionCoverageReport(
        leaf_count=leaf_count,
        split_count=split_count,
        total_volume=total_volume,
        infeasible_leaf_count=infeasible_count,
        bounded_leaf_count=bounded_count,
        maximum_depth=maximum_depth,
    )
