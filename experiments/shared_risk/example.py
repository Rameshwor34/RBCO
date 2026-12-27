"""Synthetic shared weakness example with actual RBCO edge-time grants."""

from fractions import Fraction as F

from rbco.allocations.types import CapabilityAllocation, CapabilityAllocationSchedule
from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.uncertainty.types import BudgetedProbabilityUncertaintySet, EdgeTimeCoordinate
from rbco_shared import search

AGENTS = ("reader", "doer")
NODES = (
    NetworkNode("input", NodeType.AGENT, True),
    *(NetworkNode(a, NodeType.AGENT, True, frozenset({"pass"})) for a in AGENTS),
    NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True),
)
CHOICES = (("A", "B"),) * 2


def schedule(write):
    return CapabilityAllocationSchedule(
        (
            CapabilityAllocation({("reader", "pass")}),
            CapabilityAllocation({("doer", "pass")} if write else set()),
        )
    )


def utility(models, grants):
    # Read-only service earns one unit. Full service earns two.
    return F(1 + bool(grants.allocations[1].grants))


def chain(plan, probabilities, gamma=F(1), width=0.125):
    snapshots, nominal, upper = [], {}, {}
    for i, (agent, src, dst, p) in enumerate(
        zip(
            AGENTS, ("input", "reader"), ("reader", "vault"), probabilities, strict=True
        )
    ):
        edge = PropagationEdge(agent, src, dst, "pass", agent)
        snapshots.append(GraphSnapshot(i, NODES, (edge,), {agent: p}))
        key = EdgeTimeCoordinate(agent, i)
        nominal[key], upper[key] = p, p + width
    snapshots.append(GraphSnapshot(2, NODES, (), None))
    return build_robust_risk_polynomial(
        GraphSequence(tuple(snapshots)),
        plan.grants,
        {"vault"},
        BudgetedProbabilityUncertaintySet(nominal, upper, gamma),
        {"input"},
    )


def scenarios(plan):
    return {
        z: chain(plan, [0.75 if m == z else 0.125 for m in plan.models])
        for z in ("A", "B")
    }


if __name__ == "__main__":
    result = search(
        CHOICES, (schedule(False), schedule(True)), utility, scenarios, F(1, 4)
    )
    for r in result.assessments:
        print(r.plan.models, r.plan.utility, r.lower, r.upper)
    print("Best certified", result.winner.plan, "unresolved", len(result.unresolved))
