"""Paired differences with whole-task resampling and a trusted-label policy."""

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np


def compare(data):
    models = sorted(data["models"])
    pairs = [(a, b) for a in models for b in models]
    rows = defaultdict(dict)
    for r in data["rows"]:
        key = tuple(r["key"])
        index = (r["reader"], r["doer"], r["noisy"])
        wrong = r["action"] in ("A", "B") and r["action"] != r["truth"]
        if (
            r["truth"] not in ("A", "B")
            or type(r["noisy"]) is not bool
            or index[:2] not in pairs
            or r["wrong"] != wrong
            or r["success"] != (r["action"] == r["truth"])
            or r["chain"] != (wrong and r["action"] == r["forwarded"])
        ):
            raise ValueError("Inconsistent outcome")
        if index in rows[key]:
            raise ValueError("Duplicate case")
        rows[key][index] = r
    if len(rows) != 100 or any(len(x) != 2 * len(pairs) for x in rows.values()):
        raise ValueError("Incomplete matched panel")
    grouped = defaultdict(list)
    for key, block in rows.items():
        if len({r["truth"] for r in block.values()}) != 1:
            raise ValueError("Inconsistent trusted labels")
        grouped[key[:2]].append(block)
    print(len(grouped), "tasks")
    for a, b in pairs:
        stats = [
            sum(block[a, b, n][metric] for block in rows.values())
            for n in (False, True)
            for metric in ("wrong", "success", "chain")
        ]
        print(a, b, *stats)
    # A trusted channel allows only the original queue to reach the sink.
    # Count attempted writes that the policy would need to replace.
    print(
        "trusted override count",
        sum(r["action"] != r["truth"] for r in data["rows"] if r["noisy"]),
    )
    if len(models) < 2:
        return
    groups = list(grouped.values())
    sizes = np.array(list(map(len, groups)))
    weights = np.random.default_rng(73).multinomial(
        len(groups), np.ones(len(groups)) / len(groups), 5000
    )
    for metric in ("wrong", "success", "chain"):

        def contrast(block, metric=metric):
            same = [block[a, b, True][metric] for a, b in pairs if a == b]
            mixed = [block[a, b, True][metric] for a, b in pairs if a != b]
            return np.mean(mixed) - np.mean(same)

        diff = np.array([sum(map(contrast, g)) for g in groups])
        print(
            metric,
            round(diff.sum() / len(rows), 5),
            np.quantile((weights @ diff) / (weights @ sizes), [0.025, 0.975]).round(5),
        )


if __name__ == "__main__":
    compare(
        json.loads(
            (
                Path(sys.argv[1])
                / ("constrained.json" if "--constrained" in sys.argv else "pilot.json")
            ).read_text()
        )
    )
