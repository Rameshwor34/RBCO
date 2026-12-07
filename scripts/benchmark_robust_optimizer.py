"""Run deterministic small-instance benchmarks for robust-risk search.

Run from the repository root with ``PYTHONPATH=src``. The benchmark builds
small graph sequences and exact robust-risk polynomials, then times the
optimizer separately. It does not run simulations or access datasets.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from fractions import Fraction
import platform
import sys
from time import perf_counter
import tracemalloc

from rbco.benchmarks import process_rss_bytes
from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.risk.bernstein import bernstein_box_bounds
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.risk.robust_objective import (
    RobustRiskPolynomial,
    build_robust_risk_polynomial,
)
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


COORDINATE_COUNTS = (2, 3, 4, 5, 6)
MEMORY_COORDINATE_COUNTS = (2, 3)
MAX_NODES = 4096
TOLERANCE = Fraction(1, 1000)


@dataclass(frozen=True)
class BenchmarkCase:
    """One fully specified, deterministic benchmark invocation."""

    family: str
    coordinates: int
    nominal_probability: Fraction
    upper_probability: Fraction
    gamma_u: Fraction
    tolerance: Fraction
    max_nodes: int

    @property
    def case_id(self) -> str:
        """Stable identifier derived only from the case parameters."""

        gamma = str(self.gamma_u).replace("/", "_")
        tolerance = str(self.tolerance).replace("/", "_")
        return (
            f"{self.family}-n{self.coordinates}-gamma{gamma}"
            f"-tol{tolerance}-nodes{self.max_nodes}"
        )


def default_cases(*, measure_memory: bool = False) -> tuple[BenchmarkCase, ...]:
    counts = MEMORY_COORDINATE_COUNTS if measure_memory else COORDINATE_COUNTS
    return tuple(
        BenchmarkCase(
            family,
            count,
            Fraction(0),
            Fraction(1),
            Fraction(1),
            TOLERANCE,
            MAX_NODES,
        )
        for count in counts
        for family in ("chain", "parallel")
    )


AUDIT_SWEEP_CASES = (
    BenchmarkCase(
        "chain", 2, Fraction(1, 4), Fraction(3, 4), Fraction(1), Fraction(1, 1000), 4096
    ),
    BenchmarkCase(
        "parallel", 2, Fraction(1, 8), Fraction(5, 8), Fraction(1, 2), Fraction(1, 1000), 4096
    ),
    BenchmarkCase(
        "mixed", 3, Fraction(0), Fraction(1), Fraction(1, 2), Fraction(1, 1000), 4096
    ),
    BenchmarkCase(
        "chain", 3, Fraction(0), Fraction(1), Fraction(1), Fraction(1, 1000), 64
    ),
    BenchmarkCase(
        "parallel", 4, Fraction(0), Fraction(1), Fraction(1), Fraction(1, 100), 1
    ),
)

QUICK_CASES = (
    BenchmarkCase(
        "parallel", 2, Fraction(1, 8), Fraction(5, 8), Fraction(1, 2), Fraction(1, 1000), 4096
    ),
    BenchmarkCase(
        "mixed", 3, Fraction(0), Fraction(1), Fraction(1, 2), Fraction(1, 1000), 4096
    ),
)


def _build_instance(
    family: str,
    coordinate_count: int,
    nominal_probability: Fraction,
    upper_probability: Fraction,
    gamma_u: Fraction,
) -> tuple[RobustRiskPolynomial, Fraction, int]:
    owner = NetworkNode(
        "owner",
        NodeType.AGENT,
        True,
        frozenset({"invoke"}),
    )
    source = NetworkNode("source", NodeType.AGENT, True)
    vault = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
    if family == "chain":
        intermediate_nodes = tuple(
            NetworkNode(f"chain-{index}", NodeType.TOOL, True)
            for index in range(1, coordinate_count)
        )
        path_nodes = (source,) + intermediate_nodes + (vault,)
        edges_by_transition = tuple(
            (
                PropagationEdge(
                    f"edge-{index}",
                    path_nodes[index].node_id,
                    path_nodes[index + 1].node_id,
                    "invoke",
                    "owner",
                ),
            )
            for index in range(coordinate_count)
        )
    elif family == "parallel":
        intermediate_nodes = ()
        edges_by_transition = (
            tuple(
                PropagationEdge(
                    f"edge-{index}",
                    "source",
                    "vault",
                    "invoke",
                    "owner",
                )
                for index in range(coordinate_count)
            ),
        )
    elif family == "mixed":
        if coordinate_count != 3:
            raise ValueError("The mixed family requires three coordinates.")
        intermediate_nodes = (NetworkNode("mixed-tool", NodeType.TOOL, True),)
        edges_by_transition = (
            (
                PropagationEdge(
                    "direct",
                    "source",
                    "vault",
                    "invoke",
                    "owner",
                ),
                PropagationEdge(
                    "first",
                    "source",
                    "mixed-tool",
                    "invoke",
                    "owner",
                ),
            ),
            (
                PropagationEdge(
                    "last",
                    "mixed-tool",
                    "vault",
                    "invoke",
                    "owner",
                ),
            ),
        )
    else:
        raise ValueError(f"Unknown benchmark family: {family}")

    nodes = (owner, source) + intermediate_nodes + (vault,)
    snapshots = tuple(
        GraphSnapshot(
            time_index,
            nodes,
            edges,
            {
                edge.edge_id: float(nominal_probability)
                for edge in edges
            },
        )
        for time_index, edges in enumerate(edges_by_transition)
    ) + (
        GraphSnapshot(
            len(edges_by_transition),
            nodes,
            (),
            None,
        ),
    )
    graph_sequence = GraphSequence(snapshots)
    allocation = CapabilityAllocation({("owner", "invoke")})
    schedule = CapabilityAllocationSchedule(
        tuple(allocation for _ in edges_by_transition)
    )
    nominal_probabilities = {}
    upper_probabilities = {}
    for snapshot in graph_sequence.transition_snapshots:
        for edge in snapshot.propagation_edges:
            coordinate = EdgeTimeCoordinate(edge.edge_id, snapshot.time_index)
            nominal_probabilities[coordinate] = float(nominal_probability)
            upper_probabilities[coordinate] = float(upper_probability)
    uncertainty_set = BudgetedProbabilityUncertaintySet(
        nominal_probabilities,
        upper_probabilities,
        float(gamma_u),
    )
    polynomial = build_robust_risk_polynomial(
        graph_sequence,
        schedule,
        {"vault"},
        uncertainty_set,
        {"source"},
    )
    nominal = Fraction.from_float(float(nominal_probability))
    upper = Fraction.from_float(float(upper_probability))
    budget = Fraction.from_float(float(gamma_u))
    if family == "chain":
        average_probability = (
            nominal + (upper - nominal) * budget / coordinate_count
        )
        optimum = average_probability**coordinate_count
    elif family == "parallel":
        if budget > 1:
            raise ValueError(
                "The analytical parallel-family formula requires gamma_u <= 1."
            )
        first_probability = nominal + (upper - nominal) * budget
        optimum = 1 - (1 - first_probability) * (1 - nominal) ** (
            coordinate_count - 1
        )
    else:
        if (
            nominal != 0
            or upper != 1
            or budget != Fraction(1, 2)
        ):
            raise ValueError(
                "The mixed-family analytical case requires "
                "nominal=0, upper=1, and gamma_u=1/2."
            )
        optimum = Fraction(1, 2)
    return polynomial, optimum, graph_sequence.horizon


def _run_case(
    case_id: str,
    family: str,
    coordinate_count: int,
    *,
    nominal_probability: Fraction,
    upper_probability: Fraction,
    gamma_u: Fraction,
    tolerance: Fraction,
    max_nodes: int,
    measure_memory: bool,
) -> dict[str, str]:
    total_start = perf_counter()
    setup_start = perf_counter()
    polynomial, known_optimum, transition_count = _build_instance(
        family,
        coordinate_count,
        nominal_probability,
        upper_probability,
        gamma_u,
    )
    setup_seconds = perf_counter() - setup_start
    coordinate_count = len(polynomial.coordinates)
    lower_box = {
        coordinate: Fraction(0)
        for coordinate in polynomial.coordinates
    }
    upper_box = {
        coordinate: Fraction(1)
        for coordinate in polynomial.coordinates
    }
    bound_start = perf_counter()
    root_upper_bound = bernstein_box_bounds(
        polynomial,
        lower_box,
        upper_box,
        max_coordinates=max(COORDINATE_COUNTS),
    ).upper_bound
    root_bound_seconds = perf_counter() - bound_start
    saturated = []
    remaining = polynomial.gamma_u
    for _ in polynomial.coordinates:
        increase = min(Fraction(1), remaining)
        saturated.append(increase)
        remaining -= increase
    initial_lower_bound = polynomial.evaluate_deviations(
        dict(zip(polynomial.coordinates, saturated))
    )
    nonzero_coefficients = sum(
        coefficient != 0
        for coefficient in polynomial.deviation_coefficients
    )
    maximum_degree = max(
        (
            bin(mask).count("1")
            for mask, coefficient in enumerate(
                polynomial.deviation_coefficients
            )
            if coefficient
        ),
        default=0,
    )

    if measure_memory:
        tracemalloc.start()
    start = perf_counter()
    certificate = maximize_robust_risk(
        polynomial,
        tolerance,
        max_nodes=max_nodes,
        max_coordinates=max(COORDINATE_COUNTS),
    )
    elapsed_seconds = perf_counter() - start
    if measure_memory:
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_memory = str(peak_bytes)
    else:
        peak_memory = "not_measured"

    rss_bytes = process_rss_bytes()
    rss_field = "unavailable" if rss_bytes is None else str(rss_bytes)

    if not certificate.lower_bound <= known_optimum <= certificate.upper_bound:
        raise AssertionError(
            f"{family} with {coordinate_count} coordinates did not "
            "enclose its analytical optimum."
        )

    verification_start = perf_counter()
    verify_robust_risk_certificate(polynomial, certificate)
    verification_seconds = perf_counter() - verification_start
    partition_stack = [(certificate.root, 0)]
    maximum_depth = 0
    while partition_stack:
        node, depth = partition_stack.pop()
        maximum_depth = max(maximum_depth, depth)
        if node.children is not None:
            partition_stack.extend(
                (child, depth + 1)
                for child in node.children
            )
    total_seconds = perf_counter() - total_start
    terminal_leaves = (
        certificate.pruned_infeasible_boxes
        + certificate.pruned_by_bound_boxes
        + certificate.resource_limited_boxes
    )
    print(
        f"{case_id},{family},{coordinate_count},{transition_count},"
        f"{nonzero_coefficients},{maximum_degree},{known_optimum},"
        f"{root_upper_bound},{initial_lower_bound},"
        f"{certificate.lower_bound},{certificate.upper_bound},"
        f"{certificate.optimality_gap},{tolerance},"
        f"{polynomial.gamma_u},{nominal_probability},{upper_probability},"
        f"{max_nodes},"
        f"{certificate.explored_boxes},"
        f"{certificate.pruned_infeasible_boxes},"
        f"{certificate.pruned_by_bound_boxes},"
        f"{certificate.resource_limited_boxes},"
        f"{certificate.subdivisions},{maximum_depth},"
        f"{terminal_leaves},"
        "True,"
        f"{certificate.status},{setup_seconds:.6f},"
        f"{root_bound_seconds:.6f},{elapsed_seconds:.6f},"
        f"{verification_seconds:.6f},{total_seconds:.6f},"
        f"{peak_memory},{rss_field}"
    )
    return {
        "case_id": case_id,
        "family": family,
        "coordinates": str(coordinate_count),
        "status": certificate.status,
        "explored_nodes": str(certificate.explored_boxes),
        "subdivisions": str(certificate.subdivisions),
        "max_depth": str(maximum_depth),
        "terminal_leaves": str(terminal_leaves),
        "gap": str(certificate.optimality_gap),
        "optimizer_seconds": f"{elapsed_seconds:.6f}",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--measure-memory",
        action="store_true",
        help=(
            "use tracemalloc to measure peak Python allocations; "
            "this slows the optimizer and changes the timings"
        ),
    )
    parser.add_argument(
        "--audit-sweep",
        action="store_true",
        help=(
            "run a deterministic mix of budgets, baselines, tolerances, "
            "and node limits"
        ),
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="run the two smallest deterministic cases",
    )
    parser.add_argument(
        "--list-cases",
        action="store_true",
        help="print the selected case identifiers and exit",
    )
    arguments = parser.parse_args()

    if arguments.quick and arguments.audit_sweep:
        parser.error("--quick and --audit-sweep are mutually exclusive.")

    if arguments.quick:
        cases = QUICK_CASES
    elif arguments.audit_sweep:
        cases = AUDIT_SWEEP_CASES
    else:
        cases = default_cases(measure_memory=arguments.measure_memory)

    if arguments.list_cases:
        for case in cases:
            print(case.case_id)
        return

    print(f"# Python {sys.version.split()[0]}")
    print(f"# Platform {platform.platform()}")
    print(
        "# algorithm=bernstein-bnb-v1; timing_runs=1; "
        "random_seed=not_applicable"
    )
    print(f"# tracemalloc={arguments.measure_memory}")
    print(
        "# memory_scope=tracemalloc_peak is Python allocations only; "
        "process_rss_bytes is whole-process resident memory"
    )
    print(f"# case_count={len(cases)}")

    if arguments.measure_memory and arguments.audit_sweep:
        print("# memory tracing covers the five deterministic audit-sweep cases")
    elif arguments.measure_memory:
        print(
            "# memory tracing is limited to coordinate counts "
            f"{MEMORY_COORDINATE_COUNTS}"
        )
    if arguments.audit_sweep:
        print("# audit_sweep=True")
    print(
        "case_id,family,coordinates,transitions,nonzero_coefficients,max_degree,"
        "analytical_optimum,root_upper,initial_lower,lower_bound,upper_bound,"
        "gap,epsilon,gamma_u,nominal_probability,upper_probability,"
        "node_limit,explored_nodes,pruned_infeasible,pruned_by_bound,"
        "resource_limited_nodes,subdivisions,max_depth,terminal_leaves,"
        "certificate_verified,status,setup_seconds,root_bound_seconds,"
        "optimizer_seconds,verification_seconds,total_seconds,"
        "peak_traced_bytes,process_rss_bytes"
    )
    rows = [
        _run_case(
            case.case_id,
            case.family,
            case.coordinates,
            nominal_probability=case.nominal_probability,
            upper_probability=case.upper_probability,
            gamma_u=case.gamma_u,
            tolerance=case.tolerance,
            max_nodes=case.max_nodes,
            measure_memory=arguments.measure_memory,
        )
        for case in cases
    ]
    _print_summary(rows)


def _print_summary(rows: list[dict[str, str]]) -> None:
    """Print machine-readable aggregates over the rows just emitted."""

    statuses: dict[str, int] = {}
    for row in rows:
        statuses[row["status"]] = statuses.get(row["status"], 0) + 1

    explored = sum(int(row["explored_nodes"]) for row in rows)
    subdivisions = sum(int(row["subdivisions"]) for row in rows)
    leaves = sum(int(row["terminal_leaves"]) for row in rows)
    deepest = max((int(row["max_depth"]) for row in rows), default=0)
    slowest = max(
        (float(row["optimizer_seconds"]) for row in rows),
        default=0.0,
    )

    print("# summary")
    print(f"# cases={len(rows)}")
    print(
        "# statuses="
        + ",".join(
            f"{status}:{count}" for status, count in sorted(statuses.items())
        )
    )
    print(f"# explored_nodes_total={explored}")
    print(f"# subdivisions_total={subdivisions}")
    print(f"# terminal_leaves_total={leaves}")
    print(f"# max_depth={deepest}")
    print(f"# slowest_optimizer_seconds={slowest:.6f}")


if __name__ == "__main__":
    main()
