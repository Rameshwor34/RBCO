"""`rbco baselines` command.

It prints the brief B1-B6 baseline labels and the proposed method. Labels
that do not have an implementation are shown as ``NOT IMPLEMENTED``.
"""

from __future__ import annotations

from rbco.baselines.centrality_hardening import BRIEF_LABELS, BRIEF_TO_NAME

BRIEF_DESCRIPTION = {
    "B1": "static no-reallocation reference",
    "B2": "centrality-hardening revoked-grant floor",
    "B3": "greedy nominal coordinate descent",
    "B4": "seeded sample-average CVaR optimizer",
    "B5": "one-shot static robust allocation",
    "B6": "risk-agnostic nominal optimum",
    "robust-certified": "proposed method",
}

EXPECTED_METHOD_NAMES: dict[str, str | None] = {
    "B1": "static",
    "B2": "centrality-hardening",
    "B3": "greedy",
    "B4": "sample-average-cvar",
    "B5": "static-robust",
    "B6": "risk-agnostic",
    "robust-certified": "robust-certified",
}


def baselines_main() -> int:
    print("baselines")
    print(f"{'label':10} {'method':22} description")
    print("-" * 70)

    for label in BRIEF_LABELS:
        name = BRIEF_TO_NAME[label] or "NOT IMPLEMENTED"
        print(f"{label:10} {name:22} {BRIEF_DESCRIPTION[label]}")

    print(
        f"{'robust-certified':10} {BRIEF_TO_NAME['robust-certified']:22} "
        f"{BRIEF_DESCRIPTION['robust-certified']}"
    )
    print("-" * 70)

    problems = []
    for label in BRIEF_LABELS:
        name = BRIEF_TO_NAME[label]
        if name != EXPECTED_METHOD_NAMES[label]:
            problems.append(label)

    for label in EXPECTED_METHOD_NAMES:
        if label not in BRIEF_TO_NAME or BRIEF_TO_NAME[label] != EXPECTED_METHOD_NAMES[label]:
            problems.append(label)

    if problems:
        import sys

        print("registry error: the following labels do not map cleanly", file=sys.stderr)
        for label in sorted(problems):
            print(f"  {label}", file=sys.stderr)
        return 2

    return 0
