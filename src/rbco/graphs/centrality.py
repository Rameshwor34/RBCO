"""Centrality of one graph snapshot, in exact arithmetic where possible.

The attacker layer needs a defensible way to say which nodes matter. This
module answers three questions about the propagation graph of one snapshot:

- ``degree``: how many distinct neighbours a node has in the undirected
  projection;
- ``betweenness``: how often a node lies on a shortest path between two
  other nodes, computed with Brandes' algorithm and kept as a ``Fraction``;
- ``pagerank``: the stationary importance of a node in the directed graph,
  computed by power iteration.

Propagation edges define the graph. Parallel edges count once, and an edge
is undirected only for degree and betweenness, because a shortest path is
the same in both directions. PageRank keeps the direction.

Every function is deterministic: nodes are processed in identifier order and
ties are broken by that order, so the same snapshot gives the same numbers.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Mapping

from rbco.graphs.types import GraphSnapshot


def _adjacency(
    snapshot: GraphSnapshot,
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Return the undirected and directed adjacency of one snapshot."""

    if not isinstance(snapshot, GraphSnapshot):
        raise TypeError("snapshot must be a GraphSnapshot.")

    nodes = sorted({node.node_id for node in snapshot.nodes})
    undirected = {node: set() for node in nodes}
    directed = {node: set() for node in nodes}

    for edge in snapshot.propagation_edges:
        undirected[edge.source_id].add(edge.target_id)
        undirected[edge.target_id].add(edge.source_id)
        directed[edge.source_id].add(edge.target_id)

    if not nodes:
        raise ValueError("The snapshot has no nodes.")

    return undirected, directed


def degree_centrality(snapshot: GraphSnapshot) -> Mapping[str, int]:
    """Return the number of distinct neighbours of each node."""

    undirected, _ = _adjacency(snapshot)
    return {node: len(neighbours) for node, neighbours in undirected.items()}


def normalized_degree(snapshot: GraphSnapshot) -> Mapping[str, Fraction]:
    """Return the degree divided by the largest possible degree."""

    undirected, _ = _adjacency(snapshot)
    denominator = len(undirected) - 1

    return {
        node: (
            Fraction(len(neighbours), denominator)
            if denominator > 0
            else Fraction(0)
        )
        for node, neighbours in undirected.items()
    }


def betweenness_centrality(
    snapshot: GraphSnapshot,
) -> Mapping[str, Fraction]:
    """Return the normalized undirected betweenness of each node.

    The raw count is halved because an undirected shortest path is found
    from both of its endpoints, then normalized by ``(n-1)(n-2)``, the
    number of unordered pairs that exclude the node. A graph with fewer
    than three nodes reports zero for every node.
    """

    undirected, _ = _adjacency(snapshot)
    n = len(undirected)
    scores = {node: Fraction(0) for node in undirected}

    for source in sorted(undirected):
        stack: list[str] = []
        predecessors = {node: [] for node in undirected}
        sigma = {node: Fraction(0) for node in undirected}
        distance = {node: -1 for node in undirected}
        sigma[source] = Fraction(1)
        distance[source] = 0
        queue = [source]

        while queue:
            node = queue.pop(0)
            stack.append(node)

            for neighbour in sorted(undirected[node]):
                if distance[neighbour] < 0:
                    queue.append(neighbour)
                    distance[neighbour] = distance[node] + 1

                if distance[neighbour] == distance[node] + 1:
                    sigma[neighbour] += sigma[node]
                    predecessors[neighbour].append(node)

        delta = {node: Fraction(0) for node in undirected}

        while stack:
            node = stack.pop()

            for predecessor in predecessors[node]:
                delta[predecessor] += (
                    sigma[predecessor] / sigma[node] * (1 + delta[node])
                )

            if node != source:
                scores[node] += delta[node]

    if n < 3:
        return scores

    denominator = Fraction((n - 1) * (n - 2), 1)
    return {node: score / denominator for node, score in scores.items()}


def pagerank(
    snapshot: GraphSnapshot,
    *,
    damping: float = 0.85,
    iterations: int = 100,
    tolerance: float = 1e-12,
) -> Mapping[str, float]:
    """Return the directed PageRank of each node.

    Dangling nodes redistribute their mass uniformly, so the ranks always
    sum to one. Iteration stops when no rank moves more than ``tolerance``
    or when ``iterations`` is reached, whichever comes first.
    """

    _, directed = _adjacency(snapshot)

    if not 0.0 < damping < 1.0:
        raise ValueError("damping must lie strictly between 0 and 1.")

    if isinstance(iterations, bool) or not isinstance(iterations, int):
        raise TypeError("iterations must be an integer.")

    if iterations < 1:
        raise ValueError("iterations must be positive.")

    nodes = sorted(directed)
    count = len(nodes)
    ranks = {node: 1.0 / count for node in nodes}

    for _ in range(iterations):
        dangling = sum(
            ranks[node] for node in nodes if not directed[node]
        )
        updated = {
            node: (1.0 - damping) / count + damping * dangling / count
            for node in nodes
        }

        for node in nodes:
            targets = directed[node]

            if not targets:
                continue

            share = damping * ranks[node] / len(targets)

            for target in targets:
                updated[target] += share

        change = max(
            abs(updated[node] - ranks[node]) for node in nodes
        )
        ranks = updated

        if change < tolerance:
            break

    return ranks


@dataclass(frozen=True, slots=True)
class CentralityRow:
    """One node's three centrality readings."""

    node_id: str
    degree: int
    degree_normalized: Fraction
    betweenness: Fraction
    pagerank: float

    def as_dict(self) -> dict[str, object]:
        return {
            "node_id": self.node_id,
            "degree": self.degree,
            "degree_normalized": [
                self.degree_normalized.numerator,
                self.degree_normalized.denominator,
            ],
            "betweenness": [
                self.betweenness.numerator,
                self.betweenness.denominator,
            ],
            "pagerank": self.pagerank,
        }


def centrality_rows(snapshot: GraphSnapshot) -> tuple[CentralityRow, ...]:
    """Return one row per node, ordered by node identifier."""

    undirected, _ = _adjacency(snapshot)
    degrees = degree_centrality(snapshot)
    normalized = normalized_degree(snapshot)
    betweenness = betweenness_centrality(snapshot)
    ranks = pagerank(snapshot)

    return tuple(
        CentralityRow(
            node_id=node,
            degree=degrees[node],
            degree_normalized=normalized[node],
            betweenness=betweenness[node],
            pagerank=ranks[node],
        )
        for node in sorted(undirected)
    )
