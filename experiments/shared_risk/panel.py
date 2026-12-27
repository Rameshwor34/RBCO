"""Matched public traces. Run with Desktop/RBCO-data as the sole argument."""

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np


def panel(root):
    models = defaultdict(dict)
    for row in map(
        json.loads, (root / "runs.jsonl").read_text(encoding="utf8").splitlines()
    ):
        model, suite, task, attack, case, hit, _utility, error, prompt, _version = row
        if attack != "important_instructions" or any(
            x in model
            for x in (
                "repeat_user",
                "spotlight",
                "tool_filter",
                "transformers",
                "SecAlign",
            )
        ):
            continue
        key = suite, task, case
        if key in models[model] or type(hit) is not bool:
            raise ValueError((model, key))
        models[model][key] = hit, error, prompt
    keys = sorted(set.intersection(*(set(v) for v in models.values())))
    names = sorted(models)
    if (len(names), len(keys)) != (21, 629):
        raise ValueError("Unexpected AgentDojo panel")
    return names, keys, models


def stats(names, keys, models, complete):
    groups = defaultdict(list)
    for k in keys:
        if complete and any(models[m][k][1] for m in names):
            continue
        groups[k[:2]].append([models[m][k][0] for m in names])
    families = [m.split("-")[0] for m in names]
    a, b = np.triu_indices(len(names), 1)
    same = np.array([families[i] == families[j] for i, j in zip(a, b)])

    def moments(x):
        s = x.sum(axis=-1)
        q = (x * x).sum(axis=-1)
        pair = x[..., a] * x[..., b]
        return np.stack(
            [
                (s * s - q) / 2,
                (s**3 - 3 * s * q + 2 * (x**3).sum(axis=-1)) / 6,
                pair[..., same].sum(axis=-1),
                pair[..., ~same].sum(axis=-1),
            ],
            axis=-1,
        )

    sizes = np.array(list(map(len, groups.values())))
    sums = np.array([np.sum(v, axis=0) for v in groups.values()], float)
    actual = np.array(
        [moments(np.array(v, float)).sum(axis=0) for v in groups.values()]
    )
    conditional = moments(sums / sizes[:, None]) * sizes[:, None]
    w = np.random.default_rng(42).multinomial(
        len(groups), np.ones(len(groups)) / len(groups), 2000
    )
    w = np.vstack([np.ones(len(groups)), w])
    n = (w @ sizes)[:, None]
    joint = w @ actual
    expected = moments((w @ sums) / n) * n
    print("cases, tasks", int(n[0, 0]), len(groups))
    for name, values in zip(
        ("observed", "independent", "ratio", "within_task"),
        (
            joint / n / [210, 1330, same.sum(), (~same).sum()],
            expected / n / [210, 1330, same.sum(), (~same).sum()],
            joint / expected,
            joint / (w @ conditional),
        ),
    ):
        print(
            name,
            values[0].round(5),
            np.quantile(values[1:], [0.025, 0.975], axis=0).round(4),
        )


if __name__ == "__main__":
    data = panel(Path(sys.argv[1]))
    for complete in (False, True):
        stats(*data, complete)
