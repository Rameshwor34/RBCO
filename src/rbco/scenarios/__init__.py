"""Seeded evaluation scenarios for the RBCO pipeline.

The package answers "what do we evaluate?" separately from "how is it
evaluated?". A scenario is a complete, validated input: graph sequence,
allocation schedule, budgeted uncertainty set, protected set, and initial
compromise state. Generators are deterministic functions of their
arguments.
"""

from rbco.scenarios.generators import (
    CAPABILITY_ID,
    SCENARIO_FAMILIES,
    Scenario,
    barabasi_albert_scenario,
    build_scenario,
    chain_scenario,
    default_scenarios,
    erdos_renyi_scenario,
    fanout_scenario,
    layered_scenario,
    mesh_scenario,
    stochastic_block_scenario,
    watts_strogatz_scenario,
)

__all__ = [
    "CAPABILITY_ID",
    "SCENARIO_FAMILIES",
    "Scenario",
    "barabasi_albert_scenario",
    "build_scenario",
    "chain_scenario",
    "default_scenarios",
    "erdos_renyi_scenario",
    "fanout_scenario",
    "layered_scenario",
    "mesh_scenario",
    "stochastic_block_scenario",
    "watts_strogatz_scenario",
]
