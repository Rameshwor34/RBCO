"""Attacker strategies for the initial foothold set.

The scenario fixes a graph, an allocation and an uncertainty set. The
attacker decides *where to start*: which eligible nodes are compromised
before the first transition. The brief names four strategies, and this
module implements three that are honest about their claim:

- ``random``: a seeded uniform draw without replacement;
- ``centrality``: the nodes with the highest betweenness, then degree, then
  PageRank, with identifier order as the final tie-break;
- ``worst-case``: every subset of the requested size is certified, and the
  subset with the highest certified upper bound is returned. The count of
  subsets is capped, and the cap is reported instead of being exceeded
  silently.

The fourth brief strategy, greedy-adaptive, needs a reward signal from a
running episode; it belongs to the receding-horizon layer, not here.

A choice carries the certified risk of its own foothold set, so two
strategies can be compared on the same number. The certified bound is a
property of the model plus the set, not a claim about a real attacker.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import combinations

from rbco.graphs.centrality import centrality_rows
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.scenarios.generators import Scenario

STRATEGIES = ("random", "centrality", "worst-case")
DEFAULT_ATTACKER = "none"
ATTACKER_MODES = (DEFAULT_ATTACKER,) + STRATEGIES
DEFAULT_SUBSET_LIMIT = 64


def eligible_footholds(scenario: Scenario) -> tuple[str, ...]:
    """Return the compromise-eligible, unprotected nodes in identifier order."""

    if not isinstance(scenario, Scenario):
        raise TypeError("scenario must be a Scenario.")

    protected = frozenset(scenario.protected_node_ids)
    nodes = sorted(
        node.node_id
        for node in scenario.graph.initial_snapshot.nodes
        if node.compromise_eligible and node.node_id not in protected
    )

    if not nodes:
        raise ValueError("The scenario has no eligible unprotected node.")

    return tuple(nodes)


def _require_size(size: object, available: int) -> int:
    if isinstance(size, bool) or not isinstance(size, int):
        raise TypeError("size must be an integer and cannot be Boolean.")

    if not 1 <= size <= available:
        raise ValueError(
            f"size must lie between 1 and {available}; got {size}."
        )

    return size


def _certified_risk(
    scenario: Scenario,
    node_ids: tuple[str, ...],
    tolerance: Fraction,
) -> Fraction:
    polynomial = build_robust_risk_polynomial(
        scenario.graph,
        scenario.schedule,
        scenario.protected_node_ids,
        scenario.uncertainty,
        frozenset(node_ids),
    )
    return maximize_robust_risk(polynomial, tolerance).upper_bound


@dataclass(frozen=True, slots=True)
class FootholdChoice:
    """One chosen foothold set and the bound that belongs to it."""

    strategy: str
    node_ids: tuple[str, ...]
    risk: Fraction
    candidates_checked: int

    def as_dict(self) -> dict[str, object]:
        return {
            "strategy": self.strategy,
            "node_ids": list(self.node_ids),
            "risk": [self.risk.numerator, self.risk.denominator],
            "candidates_checked": self.candidates_checked,
        }


def random_footholds(
    scenario: Scenario,
    size: int = 1,
    *,
    seed: int = 0,
    tolerance: Fraction = Fraction(1, 64),
) -> FootholdChoice:
    """Draw one foothold set from the eligible nodes, without replacement."""

    available = eligible_footholds(scenario)
    count = _require_size(size, len(available))

    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer and cannot be Boolean.")

    chosen = tuple(
        sorted(random.Random(seed).sample(list(available), count))
    )

    return FootholdChoice(
        "random",
        chosen,
        _certified_risk(scenario, chosen, tolerance),
        1,
    )


def centrality_footholds(
    scenario: Scenario,
    size: int = 1,
    *,
    tolerance: Fraction = Fraction(1, 64),
) -> FootholdChoice:
    """Pick the highest-betweenness nodes, then degree, then PageRank."""

    available = eligible_footholds(scenario)
    count = _require_size(size, len(available))
    allowed = set(available)
    rows = [
        row
        for row in centrality_rows(scenario.graph.initial_snapshot)
        if row.node_id in allowed
    ]
    rows.sort(
        key=lambda row: (
            -row.betweenness,
            -row.degree,
            -row.pagerank,
            row.node_id,
        )
    )
    chosen = tuple(row.node_id for row in rows[:count])

    return FootholdChoice(
        "centrality",
        chosen,
        _certified_risk(scenario, chosen, tolerance),
        len(rows),
    )


def worst_case_footholds(
    scenario: Scenario,
    size: int = 1,
    *,
    tolerance: Fraction = Fraction(1, 64),
    subset_limit: int = DEFAULT_SUBSET_LIMIT,
) -> FootholdChoice:
    """Certify every subset of the requested size and keep the worst.

    This is exhaustive over the eligible nodes, so its claim is exactly
    "no subset of this size, among the ones counted, certifies higher".
    When the number of subsets exceeds ``subset_limit`` the call raises
    instead of searching a smaller, unstated collection.
    """

    available = eligible_footholds(scenario)
    count = _require_size(size, len(available))

    if isinstance(subset_limit, bool) or not isinstance(subset_limit, int):
        raise TypeError("subset_limit must be an integer.")

    if subset_limit < 1:
        raise ValueError("subset_limit must be positive.")

    subsets = list(combinations(available, count))

    if len(subsets) > subset_limit:
        raise ValueError(
            f"{len(subsets)} subsets of size {count} exceed the limit of "
            f"{subset_limit}; ask for a smaller size or raise the limit."
        )

    best: tuple[str, ...] | None = None
    best_risk: Fraction | None = None

    for subset in subsets:
        risk = _certified_risk(scenario, subset, tolerance)

        if (
            best_risk is None
            or risk > best_risk
            or (risk == best_risk and subset < best)
        ):
            best = subset
            best_risk = risk

    assert best is not None and best_risk is not None

    return FootholdChoice(
        "worst-case",
        best,
        best_risk,
        len(subsets),
    )


def choose_footholds(
    scenario: Scenario,
    strategy: str = "random",
    size: int = 1,
    *,
    seed: int = 0,
    tolerance: Fraction = Fraction(1, 64),
    subset_limit: int = DEFAULT_SUBSET_LIMIT,
) -> FootholdChoice:
    """Return the foothold set chosen by one named strategy."""

    if strategy not in STRATEGIES:
        raise ValueError(
            f"Unknown attacker strategy: {strategy!r}. "
            f"Known strategies: {list(STRATEGIES)!r}."
        )

    if strategy == "random":
        return random_footholds(
            scenario,
            size,
            seed=seed,
            tolerance=tolerance,
        )

    if strategy == "centrality":
        return centrality_footholds(scenario, size, tolerance=tolerance)

    return worst_case_footholds(
        scenario,
        size,
        tolerance=tolerance,
        subset_limit=subset_limit,
    )


def apply_attacker(
    scenario: Scenario,
    strategy: str = DEFAULT_ATTACKER,
    size: int = 1,
    *,
    seed: int = 0,
    tolerance: Fraction = Fraction(1, 64),
    subset_limit: int = DEFAULT_SUBSET_LIMIT,
) -> tuple[Scenario, FootholdChoice | None]:
    """Return the scenario with the chosen foothold set as its initial state.

    ``none`` keeps the initial set the generator declared, so a stored run
    made before the attacker layer existed still replays unchanged. Any
    other mode replaces that set with the one the strategy picks. The
    choice, or ``None``, is returned so the caller can record it; the
    scenario that comes back is what the risk evaluation must use.
    """

    if strategy not in ATTACKER_MODES:
        raise ValueError(
            f"Unknown attacker strategy: {strategy!r}. "
            f"Known strategies: {list(ATTACKER_MODES)!r}."
        )

    if strategy == DEFAULT_ATTACKER:
        return scenario, None

    choice = choose_footholds(
        scenario,
        strategy,
        size,
        seed=seed,
        tolerance=tolerance,
        subset_limit=subset_limit,
    )

    return (
        replace(
            scenario,
            initial_compromised_node_ids=frozenset(choice.node_ids),
        ),
        choice,
    )
