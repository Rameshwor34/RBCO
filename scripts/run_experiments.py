"""Run a resumable experiment grid over the RBCO baselines.

The grid is described on the command line. Each cell is one scenario
request; each cell writes one CSV row per method. A manifest records the
configuration, the commit, and the output paths before any cell runs.

Results are written outside git. Use a new output directory for a new
configuration: reusing one with a different grid is an error, not a silent
merge.
"""

from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY / "src"))

from rbco.experiments import (  # noqa: E402
    GridConfig,
    cell_requests,
    execute,
)
from rbco.scenarios import SCENARIO_FAMILIES  # noqa: E402


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--out",
        default="experiments/results/main",
        help="output directory for manifest.json and results.csv",
    )
    parser.add_argument(
        "--families",
        default=",".join(SCENARIO_FAMILIES),
        help="comma-separated scenario families",
    )
    parser.add_argument(
        "--seeds",
        default="0",
        help="comma-separated integer seeds",
    )
    parser.add_argument(
        "--tolerance",
        default="1/64",
        help="certified gap tolerance as a fraction, e.g. 1/64",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the cell requests without running them",
    )

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    arguments = parse_arguments(argv)

    families = tuple(
        name.strip() for name in arguments.families.split(",") if name.strip()
    )
    seeds = tuple(
        int(value) for value in arguments.seeds.split(",") if value.strip()
    )
    tolerance = Fraction(arguments.tolerance)

    config = GridConfig(
        families=families,
        seeds=seeds,
        absolute_tolerance=tolerance,
    )

    if arguments.dry_run:
        for request in cell_requests(config):
            print(json.dumps(request, sort_keys=True))
        return 0

    summary = execute(config, arguments.out)

    print(
        f"INFO cells total={summary.cells_total} "
        f"run={summary.cells_run} skipped={summary.cells_skipped} "
        f"rows={summary.rows_written}"
    )
    print(f"INFO manifest {summary.manifest_path}")
    print(f"INFO results  {summary.results_path}")
    print(f"INFO commit   {summary.manifest['commit']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
