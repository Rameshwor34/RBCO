"""Separate exploratory replay models for the two secondary questions."""

import gzip
import json
import sys
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from panel import panel


def alarms():
    # Two independent rounds. A hidden high-risk state has prior 1/2.
    # A symmetric sensor flips with probability e. Conditional on high,
    # each archived action has its recorded risk, otherwise risk is zero.
    with gzip.open("reports/service/cells.jsonl.gz", "rt") as f:
        cells = list(map(json.loads, f))
    if len(cells) != 800:
        raise ValueError("Unexpected archive")
    budget = F(1, 10)
    for percent in (5, 10, 15, 20, 25, 30):
        e = F(percent, 100)
        totals = [F(0)] * 4
        for cell in cells:
            actions = {(F(0), F(0))}
            for r in cell["rows"]:
                if (
                    r["method"] in ("static", "greedy", "robust", "nominal")
                    and r.get("risk") is not None
                ):
                    actions.add((F(r["risk"]), F(str(r["utility"]))))
            # Round upward to avoid spending fractional risk credits twice.
            options = [
                [(F(-(-(risk * p * 100) // 1), 100), u) for risk, u in actions]
                for p in (e, 1 - e)
            ]

            @lru_cache(None)
            def value(rounds, remaining, reset, options=options):
                if rounds == 0:
                    return F(0), F(0)
                outcomes = []
                for observed in options:
                    candidates = []
                    for cost, u in observed:
                        if cost <= remaining:
                            future, spent = value(
                                rounds - 1, budget if reset else remaining - cost, reset
                            )
                            candidates.append((u + future, -cost - spent))
                    best, negative = max(candidates)
                    outcomes.append((best, -negative))
                return tuple(sum(x) / 2 for x in zip(*outcomes))

            for j, reset in enumerate((False, True)):
                score, cost = value(2, budget, reset)
                totals[2 * j] += score
                totals[2 * j + 1] += cost
        print(percent, [round(float(x / 800), 5) for x in totals], flush=True)


def memory(root):
    names, keys, models = panel(root)
    # Carry a single contamination bit and a cache of previous task IDs.
    # A repeat task is a potential cache hit. Count only prior contamination.
    import random

    random.Random(73).shuffle(keys)
    for period in (1, 5, 10, 20):
        dirty = hits = total = 0
        for model in names:
            for i, k in enumerate(keys):
                if i % period == 0:
                    infected = False
                    cache = set()
                hit, error, _ = models[model][k]
                dirty += infected
                hits += k[:2] in cache
                total += 1
                cache.add(k[:2])
                infected |= hit and not error
        print(period, dirty, hits, total)


if __name__ == "__main__":
    memory(Path(sys.argv[1]))
    alarms()
