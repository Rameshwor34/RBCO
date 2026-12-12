"""B2 centrality-hardening baseline.

This baseline revokes the grants that touch the top-k most central nodes
in the initial snapshot, so the candidate set for every transition has a
capability floor that excludes those owners and capabilities. It then
picks the first such allocation at every transition, the same policy the
static baseline uses once its candidate set is chosen.

The point of the baseline is to say: an operator who protects the most
central nodes by revoking their access still gets a certified worst case.
That number is reported like every other row, and it is certified by the
same branch-and-bound that certifies the proposed method. The baseline
makes no claim about real attackers; the only claim is that it removes
certain grants before selection.

The central nodes are chosen from :func:`rbco.graphs.centrality.rows` on
the initial snapshot, sorted by betweenness, degree and PageRank, with
identifier order as the final tie-break. The revoked grants are the
(owner, capability) pairs carried by edges whose source or target is
among the top-k central nodes, excluding protected-resource endpoints
because revoking a capability that only touches the vault is not a
defensible hardening move against an attacker who starts elsewhere.

The brief names need B1 through B6 plus the proposed method. This module
implements B2; the registry in the next milestone will assign the labels.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Iterable

from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.baselines.comparison import (
    BASELINE_NAMES,
    PROPOSED_METHOD,
    BaselineComparison,
    BaselineResult,
    compare_baselines,
    static_schedule,
)
from rbco.graphs.centrality import centrality_rows
from rbco.reallocation.search import (
    DEFAULT_MAX_SCHEDULES,
    ReallocationProblem,
    allocation_supersets,
)
from rbco.risk.exact import (
    DEFAULT_MAX_EXACT_COORDINATES,
    evaluate_fixed_tensor_risk_exact,
)
from rbco.risk.robust_certificate import RobustRiskOptimizationCertificate
from rbco.risk.robust_objective import (
    RobustRiskPolynomial,
    build_robust_risk_polynomial,
)
from rbco.risk.robust_optimizer import (
    DEFAULT_MAX_BNB_COORDINATES,
    DEFAULT_MAX_BNB_NODES,
    maximize_robust_risk,
)

# The brief-label registry is colocated with B2 for compatibility. Baseline
# implementations live in comparison.py, sample_average.py and
# static_robust.py; this map is the canonical label-to-row-name mapping.
BRIEF_LABELS = ("B1", "B2", "B3", "B4", "B5", "B6")
BRIEF_TO_NAME = {
    "B1": "static",
    "B2": "centrality-hardening",
    "B3": "greedy",
    "B4": "sample-average-cvar",
    "B5": "static-robust",
    "B6": "risk-agnostic",
    PROPOSED_METHOD: PROPOSED_METHOD,
}

BASELINE_NAME = "centrality-hardening"


def _top_k_central_node_ids(
    problem: ReallocationProblem,
    *,
    k: int,
) -> tuple[str, ...]:
    """Return the top-k central unprotected nodes from the first snapshot."""
    snapshot = problem.graph.initial_snapshot
    rows = centrality_rows(snapshot)
    allowed = set(node.node_id for node in snapshot.nodes) - set(
        problem.protected_node_ids
    )
    rows = [row for row in rows if row.node_id in allowed]
    rows.sort(
        key=lambda row: (
            -row.betweenness,
            -row.degree,
            -row.pagerank,
            row.node_id,
        )
    )
    chosen = tuple(row.node_id for row in rows[:k])
    if not chosen and k > 0:
        raise ValueError(
            f"k={k} selects no central unprotected node on this snapshot."
        )
    return chosen


def _grants_touching_nodes(
    problem: ReallocationProblem,
    node_ids: Iterable[str],
) -> frozenset[tuple[str, str]]:
    """Return the (owner, capability) grants carried by edges touching any of those nodes."""
    node_set = frozenset(node_ids)
    grants = set()

    for snapshot in problem.graph.transition_snapshots:
        for edge in snapshot.propagation_edges:
            if edge.source_id in node_set or edge.target_id in node_set:
                grants.add((edge.capability_owner_id, edge.capability_id))
    return frozenset(grants)


def centrality_hardening_candidates(
    problem: ReallocationProblem,
    *,
    k: int = 1,
) -> tuple[tuple[CapabilityAllocation, ...], ...]:
    """Return the candidate sets with the top-k central grants revoked.

    Each transition's available grants are those present in the snapshot,
    minus every grant that touches one of the top-k central nodes. If that
    leaves an empty set on any transition, there is no defensible schedule
    under this baseline and the call raises.
    """
    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    if isinstance(k, bool) or not isinstance(k, int):
        raise TypeError("k must be an integer and cannot be Boolean.")
    if k < 1:
        raise ValueError("k must be at least one.")

    central = set(_top_k_central_node_ids(problem, k=k))
    if not central:
        raise ValueError(
            "The top-k central set is empty for this problem; "
            "cannot revoke anything."
        )

    revoked = _grants_touching_nodes(problem, central)
    if not revoked:
        raise ValueError(
            "No grants touch the top-k central nodes on this problem; "
            "revoking nothing would leave the candidate set unchanged."
        )

    candidates = []

    for snapshot in problem.graph.transition_snapshots:
        available = frozenset(
            (edge.capability_owner_id, edge.capability_id)
            for edge in snapshot.propagation_edges
        )
        allowed = available - revoked
        if not allowed:
            raise ValueError(
                f"Transition {snapshot.time_index} has no grants left "
                f"after revoking the central grants; the baseline cannot "
                f"build a schedule for this problem with k={k}."
            )
        candidates.append(allocation_supersets(tuple(sorted(allowed))))

    return tuple(candidates)

    return tuple(candidates)


def centrality_hardening_schedule(
    problem: ReallocationProblem,
    *,
    k: int = 1,
) -> CapabilityAllocationSchedule:
    """Return the static-style schedule chosen from the centrality-hardened candidates."""
    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    candidates = centrality_hardening_candidates(problem, k=k)
    return CapabilityAllocationSchedule(
        tuple(group[0] for group in candidates)
    )


def _nominal_risk(
    problem: ReallocationProblem,
    schedule: CapabilityAllocationSchedule,
) -> Fraction:
    return evaluate_fixed_tensor_risk_exact(
        problem.graph,
        schedule,
        problem.protected_node_ids,
        dict(problem.uncertainty.nominal_probabilities),
        problem.initial_compromised_node_ids,
        max_coordinates=max(
            DEFAULT_MAX_EXACT_COORDINATES,
            len(problem.uncertainty.coordinates),
        ),
    )


def _evaluate_hardening(
    problem: ReallocationProblem,
    schedule: CapabilityAllocationSchedule,
    absolute_tolerance: Fraction,
    max_nodes: int,
    max_coordinates: int,
) -> BaselineResult:
    polynomial = build_robust_risk_polynomial(
        problem.graph,
        schedule,
        problem.protected_node_ids,
        problem.uncertainty,
        problem.initial_compromised_node_ids,
        max_coordinates=max_coordinates,
    )
    certificate = maximize_robust_risk(
        polynomial,
        absolute_tolerance,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
    )
    return BaselineResult(
        name=BASELINE_NAME,
        schedule=schedule,
        polynomial=polynomial,
        certificate=certificate,
        nominal_risk=_nominal_risk(problem, schedule),
    )


def compare_with_hardening(
    problem: ReallocationProblem,
    absolute_tolerance: Fraction = Fraction(1, 64),
    *,
    k: int = 1,
    seed: int = 0,
    max_nodes: int = DEFAULT_MAX_BNB_NODES,
    max_coordinates: int = DEFAULT_MAX_BNB_COORDINATES,
    max_schedules: int = DEFAULT_MAX_SCHEDULES,
) -> BaselineComparison:
    """Evaluate the four baselines, the centrality-hardening baseline and the proposed method.

    This is the same shape as :func:`compare_baselines` but with one extra
    row for B2. The order is the brief order with the proposed method last.
    """
    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    tolerance = absolute_tolerance

    if tolerance <= 0:
        raise ValueError("absolute_tolerance must be positive.")

    base = compare_baselines(
        problem,
        tolerance,
        seed=seed,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
        max_schedules=max_schedules,
    )

    hardening = _evaluate_hardening(
        problem,
        centrality_hardening_schedule(problem, k=k),
        tolerance,
        max_nodes,
        max_coordinates,
    )

    results = base.results[:-1] + (hardening,) + base.results[-1:]
    return BaselineComparison(problem=problem, results=results)
