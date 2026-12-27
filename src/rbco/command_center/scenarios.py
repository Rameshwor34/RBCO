"""JSON data model of a scenario, for a viewer that draws it.

The experiment rows say what the numbers are; the scenario says what was
drawn. This module turns a `Scenario` into the nested plain data a browser
needs: nodes with their type and eligibility, one list of attempts per
transition with their probabilities and grants, and the protected and
initial compromised sets.

Values are JSON primitives only. Granted capabilities are string pairs and
probabilities are floats, exactly as the scenario stores them.
"""

from __future__ import annotations

from typing import Any, Mapping

from rbco.graphs.types import GraphSequence, PropagationEdge

from rbco.scenarios.generators import Scenario


def _grants(schedule_entry) -> list[list[str]]:
    return sorted(
        [owner, capability]
        for owner, capability in schedule_entry.grants
    )


def scenario_payload(scenario: Scenario) -> dict[str, Any]:
    """Return the nested, JSON-ready description of one scenario."""

    if not isinstance(scenario, Scenario):
        raise TypeError("scenario must be a Scenario.")

    graph: GraphSequence = scenario.graph
    initial = graph.initial_snapshot

    nodes = [
        {
            "node_id": node.node_id,
            "node_type": node.node_type.value,
            "compromise_eligible": node.compromise_eligible,
            "capabilities": sorted(node.capabilities),
        }
        for node in initial.nodes
    ]

    transitions = []

    for snapshot in graph.transition_snapshots:
        edges = []

        for edge in snapshot.propagation_edges:
            assert isinstance(edge, PropagationEdge)
            edges.append(
                {
                    "edge_id": edge.edge_id,
                    "source_id": edge.source_id,
                    "target_id": edge.target_id,
                    "capability_id": edge.capability_id,
                    "capability_owner_id": edge.capability_owner_id,
                    "probability": snapshot.propagation_probabilities[
                        edge.edge_id
                    ],
                }
            )

        transitions.append(
            {
                "time_index": snapshot.time_index,
                "edges": edges,
                "grants": _grants(
                    scenario.schedule.at(snapshot.time_index)
                ),
            }
        )

    return {
        "family": scenario.family,
        "seed": scenario.seed,
        "parameters": dict(sorted(scenario.parameters.items())),
        "horizon": scenario.horizon,
        "coordinate_count": scenario.coordinate_count,
        "gamma_u": [
            scenario.uncertainty.exact_gamma_u.numerator,
            scenario.uncertainty.exact_gamma_u.denominator,
        ],
        "protected_node_ids": sorted(scenario.protected_node_ids),
        "initial_compromised_node_ids": sorted(
            scenario.initial_compromised_node_ids
        ),
        "nodes": nodes,
        "transitions": transitions,
    }


def diagnostics_payload(scenario: Scenario) -> dict[str, Any]:
    """Return the temporal diagnostics of one scenario as JSON data."""

    if not isinstance(scenario, Scenario):
        raise TypeError("scenario must be a Scenario.")

    from rbco.graphs.diagnostics import summarize_temporal_graph

    diagnostics = summarize_temporal_graph(scenario.graph)

    return {
        "family": scenario.family,
        "seed": scenario.seed,
        "diagnostics": diagnostics.as_dict(),
    }


def available_families() -> list[dict[str, Any]]:
    """Return the generator families with their default parameters."""

    from rbco.scenarios import SCENARIO_FAMILIES

    defaults: Mapping[str, dict[str, int]] = {
        "chain": {"length": 4},
        "fanout": {"width": 3},
        "layered": {"width": 2, "layers": 2},
        "mesh": {"agents": 3, "horizon": 2},
        "exposure": {"nodes": 4},
        "erdos-renyi": {"nodes": 3, "probability_percent": 40},
        "barabasi-albert": {"nodes": 4},
        "watts-strogatz": {
            "nodes": 4,
            "neighbours": 2,
            "rewire_percent": 10,
        },
        "stochastic-block": {
            "nodes": 4,
            "groups": 2,
            "within_percent": 60,
            "across_percent": 20,
        },
    }

    return [
        {"family": name, "defaults": dict(defaults[name])}
        for name in SCENARIO_FAMILIES
        if name in defaults
    ]
