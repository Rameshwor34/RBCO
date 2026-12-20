"""Seeded, validated evaluation scenarios.

A scenario is one complete input to the evaluation pipeline: a graph
sequence, an allocation schedule, a budgeted uncertainty set, a protected
set, and the initial compromise state. Scenarios are generated from a
documented family and a seed, so an experiment can name its inputs by
``(family, seed, parameters)`` and reproduce them exactly.

Every generator is deterministic: the same arguments produce an equal
``Scenario``, including the stored probabilities and the exact budget.
Randomness comes from one ``random.Random(seed)`` per scenario and is drawn
in a fixed order, so changing the number of draws changes the outcome but
never the reproducibility of a fixed request.

The families are deliberately small. The exact evaluator enumerates
``2**N`` assignments over the N edge-time coordinates, so a scenario that
exceeds the exact-evaluator limit is rejected here rather than failing deep
inside the risk code.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from fractions import Fraction
from types import MappingProxyType
from typing import Any, Iterable, Mapping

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
from rbco.model_validation import ValidationResult, validate_model_domain
from rbco.risk.exact import DEFAULT_MAX_EXACT_COORDINATES
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

CAPABILITY_ID = "invoke"

@dataclass(frozen=True, slots=True)
class Scenario:
    """One complete, validated evaluation input.

    ``parameters`` records what the generator was asked for, so a stored
    result can be traced back to its inputs without reading the graph.
    """

    family: str
    seed: int
    parameters: Mapping[str, int]
    graph: GraphSequence
    schedule: CapabilityAllocationSchedule
    uncertainty: BudgetedProbabilityUncertaintySet
    protected_node_ids: frozenset[str]
    initial_compromised_node_ids: frozenset[str]

    def __post_init__(self) -> None:
        # A scenario may come from a generator or from another adapter such
        # as an edge-list loader, so the family is a free label. The
        # generator registry is checked where a generator is chosen.
        if not isinstance(self.family, str) or not self.family:
            raise ValueError("family must be a nonempty string.")

        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise TypeError("seed must be an integer and cannot be Boolean.")

        if not isinstance(self.graph, GraphSequence):
            raise TypeError("graph must be a GraphSequence.")

        if not isinstance(
            self.schedule,
            CapabilityAllocationSchedule,
        ):
            raise TypeError(
                "schedule must be a CapabilityAllocationSchedule."
            )

        if self.schedule.horizon != self.graph.horizon:
            raise ValueError(
                "schedule horizon must equal the graph sequence horizon."
            )

        if not isinstance(
            self.uncertainty,
            BudgetedProbabilityUncertaintySet,
        ):
            raise TypeError(
                "uncertainty must be a BudgetedProbabilityUncertaintySet."
            )

        object.__setattr__(
            self,
            "parameters",
            MappingProxyType(dict(self.parameters)),
        )
        object.__setattr__(
            self,
            "protected_node_ids",
            frozenset(self.protected_node_ids),
        )
        object.__setattr__(
            self,
            "initial_compromised_node_ids",
            frozenset(self.initial_compromised_node_ids),
        )

    @property
    def coordinate_count(self) -> int:
        return len(self.uncertainty.coordinates)

    @property
    def horizon(self) -> int:
        return self.graph.horizon

    def validate(self) -> ValidationResult:
        """Return the model-domain report for this scenario."""

        return validate_model_domain(
            self.graph,
            self.schedule,
            self.uncertainty,
            self.protected_node_ids,
            max_coordinates=DEFAULT_MAX_EXACT_COORDINATES,
        )

    def provenance(self) -> dict[str, Any]:
        """Return a JSON-ready description of the inputs and their counts.

        The probabilities themselves are omitted deliberately: they are
        stored in the graph and in the uncertainty set, and duplicating
        them here would create a second copy that can drift.
        """

        return {
            "family": self.family,
            "seed": self.seed,
            "parameters": dict(sorted(self.parameters.items())),
            "horizon": self.horizon,
            "coordinate_count": self.coordinate_count,
            "gamma_u": [
                self.uncertainty.exact_gamma_u.numerator,
                self.uncertainty.exact_gamma_u.denominator,
            ],
            "protected_node_ids": sorted(self.protected_node_ids),
            "initial_compromised_node_ids": sorted(
                self.initial_compromised_node_ids
            ),
        }


def _validate_positive(name: str, value: object, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer and cannot be Boolean.")

    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}.")

    return value


def _agent(node_id: str) -> NetworkNode:
    return NetworkNode(
        node_id,
        NodeType.AGENT,
        True,
        frozenset({CAPABILITY_ID}),
    )


def _tool(node_id: str) -> NetworkNode:
    return NetworkNode(node_id, NodeType.TOOL, True)


def _vault() -> NetworkNode:
    return NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)


@dataclass(frozen=True, slots=True)
class _Shape:
    """The nodes and the per-transition edges of one generated family."""

    nodes: tuple[NetworkNode, ...]
    transition_edges: tuple[tuple[PropagationEdge, ...], ...] = field(
        default=()
    )


def _chain_shape(length: int) -> _Shape:
    agents = tuple(_agent(f"agent-{index}") for index in range(length))
    nodes = agents + (_vault(),)
    transitions = []

    for time_index in range(length):
        target = (
            f"agent-{time_index + 1}"
            if time_index + 1 < length
            else "vault"
        )
        transitions.append(
            (
                PropagationEdge(
                    f"e{time_index}",
                    f"agent-{time_index}",
                    target,
                    CAPABILITY_ID,
                    f"agent-{time_index}",
                ),
            )
        )

    return _Shape(nodes, tuple(transitions))


def _fanout_shape(width: int) -> _Shape:
    owner = _agent("agent-0")
    tools = tuple(_tool(f"tool-{index}") for index in range(width))
    nodes = (owner,) + tools + (_vault(),)

    first = tuple(
        PropagationEdge(
            f"e0-{index}",
            "agent-0",
            f"tool-{index}",
            CAPABILITY_ID,
            "agent-0",
        )
        for index in range(width)
    )
    second = tuple(
        PropagationEdge(
            f"e1-{index}",
            f"tool-{index}",
            "vault",
            CAPABILITY_ID,
            "agent-0",
        )
        for index in range(width)
    )

    return _Shape(nodes, (first, second))


def _layered_shape(width: int, layers: int) -> _Shape:
    owner = _agent("agent-0")
    tool_layers = tuple(
        tuple(_tool(f"tool-{layer}-{index}") for index in range(width))
        for layer in range(1, layers + 1)
    )
    nodes = (owner,) + tuple(
        node for layer in tool_layers for node in layer
    ) + (_vault(),)

    transitions = []

    first = tuple(
        PropagationEdge(
            f"e0-{index}",
            "agent-0",
            f"tool-1-{index}",
            CAPABILITY_ID,
            "agent-0",
        )
        for index in range(width)
    )
    transitions.append(first)

    for layer in range(1, layers):
        transitions.append(
            tuple(
                PropagationEdge(
                    f"e{layer}-{source_index}-{target_index}",
                    f"tool-{layer}-{source_index}",
                    f"tool-{layer + 1}-{target_index}",
                    CAPABILITY_ID,
                    "agent-0",
                )
                for source_index in range(width)
                for target_index in range(width)
            )
        )

    transitions.append(
        tuple(
            PropagationEdge(
                f"e{layers}-{index}",
                f"tool-{layers}-{index}",
                "vault",
                CAPABILITY_ID,
                "agent-0",
            )
            for index in range(width)
        )
    )

    return _Shape(nodes, tuple(transitions))


def _mesh_shape(agents: int, horizon: int) -> _Shape:
    nodes = tuple(_agent(f"agent-{index}") for index in range(agents)) + (
        _vault(),
    )
    transitions = []

    for time_index in range(horizon - 1):
        transitions.append(
            tuple(
                PropagationEdge(
                    f"e{time_index}-{source}-{target}",
                    f"agent-{source}",
                    f"agent-{target}",
                    CAPABILITY_ID,
                    f"agent-{source}",
                )
                for source in range(agents)
                for target in range(agents)
                if source != target
            )
        )

    transitions.append(
        tuple(
            PropagationEdge(
                f"e{horizon - 1}-{index}",
                f"agent-{index}",
                "vault",
                CAPABILITY_ID,
                f"agent-{index}",
            )
            for index in range(agents)
        )
    )

    return _Shape(nodes, tuple(transitions))


def _validate_percent(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer and cannot be Boolean.")

    if not 0 <= value <= 100:
        raise ValueError(f"{name} must lie between 0 and 100.")

    return value


def _erdos_renyi_pairs(
    agents: int,
    probability_percent: int,
    rng: random.Random,
) -> list[tuple[int, int]]:
    """Draw each unordered agent pair once, both directions or neither."""

    return [
        (source, target)
        for source in range(agents)
        for target in range(source + 1, agents)
        if rng.randrange(100) < probability_percent
    ]


def _barabasi_albert_pairs(
    agents: int,
    rng: random.Random,
) -> list[tuple[int, int]]:
    """Attach each new agent to one earlier agent, weighted by degree."""

    pairs = [(0, 1)]
    degree = [1, 1] + [0] * (agents - 2)

    for node in range(2, agents):
        total = sum(degree[:node])
        draw = rng.randrange(total)
        cumulative = 0
        chosen = 0

        for candidate in range(node):
            cumulative += degree[candidate]

            if draw < cumulative:
                chosen = candidate
                break

        pairs.append((chosen, node))
        degree[chosen] += 1
        degree[node] = 1

    return pairs


def _watts_strogatz_pairs(
    agents: int,
    neighbours: int,
    rewire_percent: int,
    rng: random.Random,
) -> list[tuple[int, int]]:
    """A ring lattice with one rewire draw per original edge.

    Rewiring keeps the edge count and the source endpoint, and never adds a
    duplicate or a self-loop. If no replacement is available the edge stays
    where it was, so the lattice remains connected in the worst case.
    """

    half = neighbours // 2
    base = {
        frozenset((node, (node + step) % agents))
        for node in range(agents)
        for step in range(1, half + 1)
    }
    base = {pair for pair in base if len(pair) == 2}
    rewired: set[frozenset[int]] = set()

    for pair in sorted(base, key=lambda item: sorted(item)):
        source, target = sorted(pair)

        if rng.randrange(100) < rewire_percent:
            choices = [
                candidate
                for candidate in range(agents)
                if candidate != source
                and frozenset((source, candidate)) not in rewired
                and frozenset((source, candidate)) not in base
            ]

            if choices:
                rewired.add(
                    frozenset((source, choices[rng.randrange(len(choices))]))
                )
                continue

        rewired.add(pair)

    return [tuple(sorted(pair)) for pair in sorted(rewired, key=sorted)]


def _stochastic_block_pairs(
    agents: int,
    groups: int,
    within_percent: int,
    across_percent: int,
    rng: random.Random,
) -> list[tuple[int, int]]:
    """One pair draw, with a different probability inside a block."""

    assignment = [node % groups for node in range(agents)]
    pairs = []

    for source in range(agents):
        for target in range(source + 1, agents):
            probability = (
                within_percent
                if assignment[source] == assignment[target]
                else across_percent
            )

            if rng.randrange(100) < probability:
                pairs.append((source, target))

    return pairs


def _undirected_topology_shape(
    agents: int,
    pairs: Iterable[tuple[int, int]],
) -> _Shape:
    """One topology step over undirected pairs, then one vault step.

    Each undirected pair becomes two directed propagation edges, so the
    base graph is symmetric and every edge has a real owner. The vault is
    reachable from every agent at the last transition, which keeps the
    protected event well defined for a sparse graph.
    """

    nodes = tuple(_agent(f"agent-{index}") for index in range(agents)) + (
        _vault(),
    )
    topology = []

    for source, target in pairs:
        topology.append(
            PropagationEdge(
                f"e0-{source}-{target}",
                f"agent-{source}",
                f"agent-{target}",
                CAPABILITY_ID,
                f"agent-{source}",
            )
        )
        topology.append(
            PropagationEdge(
                f"e0-{target}-{source}",
                f"agent-{target}",
                f"agent-{source}",
                CAPABILITY_ID,
                f"agent-{target}",
            )
        )

    vault = tuple(
        PropagationEdge(
            f"e1-{index}",
            f"agent-{index}",
            "vault",
            CAPABILITY_ID,
            f"agent-{index}",
        )
        for index in range(agents)
    )

    return _Shape(nodes, (tuple(topology), vault))


def erdos_renyi_scenario(
    *,
    nodes: int = 3,
    probability_percent: int = 40,
    seed: int = 0,
) -> Scenario:
    """Agents joined by an independent pair draw, then one vault step."""

    agents = _validate_positive("nodes", nodes, 2)
    probability = _validate_percent(
        "probability_percent",
        probability_percent,
    )
    seed = _validate_positive("seed", seed, 0)
    pairs = _erdos_renyi_pairs(
        agents,
        probability,
        random.Random(seed),
    )

    return _build(
        "erdos-renyi",
        seed,
        {"nodes": agents, "probability_percent": probability},
        _undirected_topology_shape(agents, pairs),
    )


def barabasi_albert_scenario(
    *,
    nodes: int = 4,
    seed: int = 0,
) -> Scenario:
    """A growing network with one preferential-attachment edge per agent."""

    agents = _validate_positive("nodes", nodes, 3)
    seed = _validate_positive("seed", seed, 0)
    pairs = _barabasi_albert_pairs(agents, random.Random(seed))

    return _build(
        "barabasi-albert",
        seed,
        {"nodes": agents},
        _undirected_topology_shape(agents, pairs),
    )


def watts_strogatz_scenario(
    *,
    nodes: int = 4,
    neighbours: int = 2,
    rewire_percent: int = 10,
    seed: int = 0,
) -> Scenario:
    """A ring lattice of agents with a seeded rewiring draw."""

    agents = _validate_positive("nodes", nodes, 4)
    neighbours = _validate_positive("neighbours", neighbours, 2)

    if neighbours % 2:
        raise ValueError("neighbours must be even on a ring lattice.")

    if neighbours >= agents:
        raise ValueError("neighbours must be smaller than nodes.")

    rewire = _validate_percent("rewire_percent", rewire_percent)
    seed = _validate_positive("seed", seed, 0)
    pairs = _watts_strogatz_pairs(
        agents,
        neighbours,
        rewire,
        random.Random(seed),
    )

    return _build(
        "watts-strogatz",
        seed,
        {
            "nodes": agents,
            "neighbours": neighbours,
            "rewire_percent": rewire,
        },
        _undirected_topology_shape(agents, pairs),
    )


def stochastic_block_scenario(
    *,
    nodes: int = 4,
    groups: int = 2,
    within_percent: int = 60,
    across_percent: int = 20,
    seed: int = 0,
) -> Scenario:
    """Agents in round-robin blocks, denser inside a block than across."""

    agents = _validate_positive("nodes", nodes, 2)
    groups = _validate_positive("groups", groups, 1)

    if groups > agents:
        raise ValueError("groups cannot exceed nodes.")

    within = _validate_percent("within_percent", within_percent)
    across = _validate_percent("across_percent", across_percent)
    seed = _validate_positive("seed", seed, 0)
    pairs = _stochastic_block_pairs(
        agents,
        groups,
        within,
        across,
        random.Random(seed),
    )

    return _build(
        "stochastic-block",
        seed,
        {
            "nodes": agents,
            "groups": groups,
            "within_percent": within,
            "across_percent": across,
        },
        _undirected_topology_shape(agents, pairs),
    )


def _build(
    family: str,
    seed: int,
    parameters: Mapping[str, int],
    shape: _Shape,
) -> Scenario:
    """Attach seeded probabilities, a schedule and a budget to one shape."""

    coordinate_count = sum(
        len(edges) for edges in shape.transition_edges
    )

    if coordinate_count > DEFAULT_MAX_EXACT_COORDINATES:
        raise ValueError(
            f"Scenario has {coordinate_count} coordinates, which exceeds "
            f"the exact-evaluator limit of {DEFAULT_MAX_EXACT_COORDINATES}."
        )

    rng = random.Random(seed)

    snapshots = []
    nominal: dict[EdgeTimeCoordinate, float] = {}
    upper: dict[EdgeTimeCoordinate, float] = {}
    allocations = []

    for time_index, edges in enumerate(shape.transition_edges):
        probabilities = {}
        grants = set()

        for edge in edges:
            probability = rng.randrange(1, 40) / 100
            headroom = rng.randrange(10, 50) / 100
            probabilities[edge.edge_id] = probability
            coordinate = EdgeTimeCoordinate(edge.edge_id, time_index)
            nominal[coordinate] = probability
            upper[coordinate] = min(1.0, probability + headroom)
            grants.add((edge.capability_owner_id, edge.capability_id))

        snapshots.append(
            GraphSnapshot(
                time_index,
                shape.nodes,
                edges,
                probabilities,
            )
        )
        allocations.append(CapabilityAllocation(frozenset(grants)))

    snapshots.append(
        GraphSnapshot(len(shape.transition_edges), shape.nodes, (), None)
    )

    gamma_u = Fraction(max(1, coordinate_count // 4), 1)

    return Scenario(
        family=family,
        seed=seed,
        parameters=parameters,
        graph=GraphSequence(tuple(snapshots)),
        schedule=CapabilityAllocationSchedule(tuple(allocations)),
        uncertainty=BudgetedProbabilityUncertaintySet(
            nominal,
            upper,
            gamma_u,
        ),
        protected_node_ids=frozenset({"vault"}),
        initial_compromised_node_ids=frozenset({"agent-0"}),
    )


def chain_scenario(*, length: int = 4, seed: int = 0) -> Scenario:
    """One agent capability per transition along a chain to the vault."""

    length = _validate_positive("length", length, 2)
    return _build(
        "chain",
        _validate_positive("seed", seed, 0),
        {"length": length},
        _chain_shape(length),
    )


def fanout_scenario(*, width: int = 3, seed: int = 0) -> Scenario:
    """One agent reaching every tool, and every tool reaching the vault."""

    width = _validate_positive("width", width, 1)
    return _build(
        "fanout",
        _validate_positive("seed", seed, 0),
        {"width": width},
        _fanout_shape(width),
    )


def layered_scenario(
    *,
    width: int = 2,
    layers: int = 2,
    seed: int = 0,
) -> Scenario:
    """Full bipartite tool layers under one owning agent."""

    width = _validate_positive("width", width, 1)
    layers = _validate_positive("layers", layers, 1)
    return _build(
        "layered",
        _validate_positive("seed", seed, 0),
        {"width": width, "layers": layers},
        _layered_shape(width, layers),
    )


def mesh_scenario(
    *,
    agents: int = 3,
    horizon: int = 2,
    seed: int = 0,
) -> Scenario:
    """Fully connected agents, with the vault reachable at the last step."""

    agents = _validate_positive("agents", agents, 2)
    horizon = _validate_positive("horizon", horizon, 2)
    return _build(
        "mesh",
        _validate_positive("seed", seed, 0),
        {"agents": agents, "horizon": horizon},
        _mesh_shape(agents, horizon),
    )


def exposure_scenario(
    *,
    nodes: int = 4,
    seed: int = 0,
) -> Scenario:
    """A star/mesh around one centre with a compulsory risky second grant.

    Every agent can reach every other agent in the first transition and the
    vault in the second, so any grant path is a candidate exposure path.
    ``service.exposure_tasks`` can make one mandatory grant start at the
    foothold for some seeds.
    """

    agents = _validate_positive("nodes", nodes, 2)
    seed = _validate_positive("seed", seed, 0)
    return _build(
        "exposure",
        seed,
        {"nodes": agents},
        _mesh_shape(agents, 2),
    )


SCENARIO_BUILDERS = {
    "chain": chain_scenario,
    "fanout": fanout_scenario,
    "layered": layered_scenario,
    "mesh": mesh_scenario,
    "exposure": exposure_scenario,
    "erdos-renyi": erdos_renyi_scenario,
    "barabasi-albert": barabasi_albert_scenario,
    "watts-strogatz": watts_strogatz_scenario,
    "stochastic-block": stochastic_block_scenario,
}
SCENARIO_FAMILIES = tuple(SCENARIO_BUILDERS)


def build_scenario(family: str, seed: int = 0, **parameters: int) -> Scenario:
    """Build a scenario by family name, forwarding the family parameters."""

    if not isinstance(family, str):
        raise TypeError("family must be a string.")

    try:
        builder = SCENARIO_BUILDERS[family]
    except KeyError as exc:
        raise ValueError(
            f"Unknown scenario family: {family!r}. "
            f"Known families: {sorted(SCENARIO_BUILDERS)!r}."
        ) from exc

    return builder(seed=seed, **parameters)


def default_scenarios() -> tuple[Scenario, ...]:
    """Return one small scenario per family at seed zero.

    This is the fixed evaluation grid named by the paper's experiment plan
    for the smallest instances; larger grids are built by
    `build_scenario` with explicit parameters.
    """

    return (
        chain_scenario(),
        fanout_scenario(),
        layered_scenario(),
        mesh_scenario(),
        exposure_scenario(),
        erdos_renyi_scenario(),
        barabasi_albert_scenario(),
        watts_strogatz_scenario(),
        stochastic_block_scenario(),
    )
