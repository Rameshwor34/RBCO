"""`rbco baselines` command.

It prints the brief baseline labels and verifies that every label maps to a
stored method name. It is a thin read-only command over the existing registry
in :mod:`rbco.baselines.centrality_hardening`.
"""

from __future__ import annotations

import sys

from rbco.baselines.centrality_hardening import BRIEF_LABELS, BRIEF_TO_NAME

BRIEF_DESCRIPTION = {
    "B1": "static no-reallocation reference",
    "B2": "centrality-hardening revoked-grant floor",
    "B3": "greedy nominal coordinate descent",
    "B4": "sample-average budgeted nominal sample",
    "B5": "static-robust budgeted certified baseline",
    "B6": "risk-agnostic nominal optimum",
    "robust-certified": "proposed method",
}


def baselines_main() -> int:
    print("baselines")
    print(f"{'label':10} {'method':22} description")
    print("-" * 70)

    for label in BRIEF_LABELS:
        name = BRIEF_TO_NAME[label]
        print(f"{label:10} {name:22} {BRIEF_DESCRIPTION[label]}")

    proposed_name = BRIEF_TO_NAME["robust-certified"]
    print(f"{'robust-certified':10} {proposed_name:22} {BRIEF_DESCRIPTION['robust-certified']}")

    print("-" * 70)

    expected = {
        "B1": "static",
        "B2": "centrality-hardening",
        "B3": "greedy",
        "B4": "sample-average",
        "B5": "static-robust",
        "B6": "risk-agnostic",
        "robust-certified": "robust-certified",
    }

    missing = []
    for label in BRIEF_LABELS:
        name = BRIEF_TO_NAME[label]
        if name not in expected.values():
            missing.append(label)

    for label in sorted(expected):
        if label not in BRIEF_TO_NAME:
            missing.append(label)

    if missing:
        print("registry error: the following labels do not map cleanly", file=sys.stderr)
        for label in missing:
            print(f"  {label}", file=sys.stderr)
        return 2

    return 0
