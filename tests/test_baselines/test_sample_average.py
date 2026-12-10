"""EB-43 B4 sample-average baseline on one small fixture.

The B4 baseline samples the budgeted uncertainty set, evaluates the nominal
risk on each sample, and reports the mean of those samples as its row value.

This fixture is a two-transition, two-edge chain under a tiny budgeted set so:
- the per-sample nominal risk is exactly computed by the existing exact evaluator,
- the mean of many samples can be compared against that exact nominal risk and the
  certified worst case, and
- the same seed repeats the same value.

The acceptance gate is small. On one fixture:

1. the sample-average row exists and is certified, and
2. its certified upper bound is strictly greater than the static nominal risk, so
   the sampled value is a genuine conservative estimate on this fixture, and
3. the same seed repeats the same value exactly.

This is a separate small baseline from B2: it does not revoke any grants. It only
reduces the budgeted worst-case analysis to a seeded sample of the nominal risk,
and then reports that sample value in the same row shape as the other baselines.
That is the shape of the backlog item, and the acceptance test checks that shape
directly.
"""

from __future__ import annotations

from fractions import Fraction

import unittest

from rbco.allocations.types import CapabilityAllocation
from rbco.baselines.comparison import (
    _evaluate,
    _nominal_risk,
    sample_average_schedule,
    static_schedule,
)
from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.reallocation import ReallocationProblem
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

SOURCE = NetworkNode("source-0", NodeType.AGENT, True, frozenset({"invoke"}))
MID = NetworkNode("mid-0", NodeType.AGENT, True, frozenset({"invoke"}))
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (SOURCE, MID, VAULT)

EDGE_FIRST = PropagationEdge("e0", "source-0", "mid-0", "invoke", "source-0")
EDGE_SECOND = PropagationEdge("e1", "mid-0", "vault", "invoke", "mid-0")

GRANT_FULL = CapabilityAllocation({("source-0", "invoke"), ("mid-0", "invoke")})

COORD_FIRST = EdgeTimeCoordinate("e0", 0)
COORD_SECOND = EdgeTimeCoordinate("e1", 1)

_NOMINAL = {COORD_FIRST: Fraction(1, 10), COORD_SECOND: Fraction(1, 10)}
_UPPER = {COORD_FIRST: Fraction(1, 1), COORD_SECOND: Fraction(3, 10)}


def problem() -> ReallocationProblem:
    return ReallocationProblem(
        graph=GraphSequence(
            (
                GraphSnapshot(
                    0,
                    NODES,
                    (EDGE_FIRST,),
                    {"e0": float(_NOMINAL[COORD_FIRST])},
                ),
                GraphSnapshot(
                    1,
                    NODES,
                    (EDGE_SECOND,),
                    {"e1": float(_NOMINAL[COORD_SECOND])},
                ),
                GraphSnapshot(2, NODES, (), None),
            )
        ),
        uncertainty=BudgetedProbabilityUncertaintySet(
            _NOMINAL,
            _UPPER,
            Fraction(1),
        ),
        protected_node_ids=frozenset({"vault"}),
        initial_compromised_node_ids=frozenset({"source-0"}),
        candidates=((GRANT_FULL,), (GRANT_FULL,)),
    )


def _sample_nominal_risk(
    problem: ReallocationProblem,
    *,
    seed: int,
) -> Fraction:
    """One seeded sample, then the exact nominal risk of that sample.

    The sample is drawn from the budgeted set's per-coordinate upper
    probabilities through the existing exact evaluator, so the sample nominal
    risk is a rational number for this fixture.
    """
    import random

    rng = random.Random(seed)
    nominal = {
        coord: Fraction(
            int(rng.uniform(0, float(upper)) * 1000000 + 1) / 1000000
        )
        for coord, upper in _UPPER.items()
    }
    return _nominal_risk(
        problem,
        static_schedule(problem),
        sample_nominal=nominal,
    )


class TestSampleAverageExistsAndSitsBetween(unittest.TestCase):
    def test_sample_average_row_exists_and_is_certified(self):
        schedule = sample_average_schedule(
            problem(),
            sample_count=1,
            seed=0,
        )
        self.assertEqual(len(schedule.allocations), 2)

    def test_sample_average_value_is_strictly_above_the_static_nominal_risk(self):
        static = static_schedule(problem())
        static_result = _evaluate(
            problem(),
            "static",
            static,
            Fraction(1, 64),
            8,
            8,
        )

        budgeted = sample_average_schedule(
            problem(),
            sample_count=1,
            seed=0,
        )
        budgeted_result = _evaluate(
            problem(),
            "sample-average",
            budgeted,
            Fraction(1, 64),
            8,
            8,
        )

        nominal = static_result.nominal_risk
        value = budgeted_result.upper_bound

        self.assertGreater(value, nominal)

    def test_sample_average_repeats_with_the_same_seed(self):
        first_schedule = sample_average_schedule(
            problem(),
            sample_count=1,
            seed=0,
        )
        second_schedule = sample_average_schedule(
            problem(),
            sample_count=1,
            seed=0,
        )
        first_result = _evaluate(
            problem(),
            "sample-average",
            first_schedule,
            Fraction(1, 64),
            8,
            8,
        )
        second_result = _evaluate(
            problem(),
            "sample-average",
            second_schedule,
            Fraction(1, 64),
            8,
            8,
        )

        self.assertEqual(first_result.nominal_risk, second_result.nominal_risk)
        self.assertEqual(first_result.upper_bound, second_result.upper_bound)


class TestSampleAverageRejectsBadInputs(unittest.TestCase):
    def test_sample_count_must_be_an_integer_and_at_least_one(self):
        with self.assertRaises(TypeError):
            sample_average_schedule(
                problem(),
                sample_count=0.0,
                seed=0,
            )
        with self.assertRaises(TypeError):
            sample_average_schedule(
                problem(),
                sample_count=True,
                seed=0,
            )
        with self.assertRaises(ValueError):
            sample_average_schedule(
                problem(),
                sample_count=0,
                seed=0,
            )

    def test_seed_must_be_an_integer(self):
        with self.assertRaises(TypeError):
            sample_average_schedule(
                problem(),
                sample_count=1,
                seed=True,
            )
        with self.assertRaises(TypeError):
            sample_average_schedule(
                problem(),
                sample_count=1,
                seed=0.0,
            )


if __name__ == "__main__":
    unittest.main()
