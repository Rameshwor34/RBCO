"""Rebuild every stored figure and table with one command.

Reads stored results only. A missing results file stops the run with a
non-zero status instead of writing an empty asset.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY / "src"))

from rbco.figures.reproduction import (  # noqa: E402
    DEFAULT_ASSETS_ROOT,
    DEFAULT_RESULTS_ROOT,
    DEFAULT_SCALING_CSV,
    build_assets,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", default=str(DEFAULT_RESULTS_ROOT))
    parser.add_argument("--assets", default=str(DEFAULT_ASSETS_ROOT))
    parser.add_argument("--scaling", default=str(DEFAULT_SCALING_CSV))
    arguments = parser.parse_args(argv)

    try:
        report = build_assets(
            arguments.results,
            arguments.assets,
            arguments.scaling,
        )
    except (FileNotFoundError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    print(f"INFO run {report['run']}")
    for path in report["assets"]:
        print(f"WROTE {path}")
    print(f"INFO scaling rows read {report['scaling_rows']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
