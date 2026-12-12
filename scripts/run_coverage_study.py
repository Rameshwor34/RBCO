"""Run the P3 statistical interval empirical coverage study."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rbco.experiments.coverage import run_coverage_study  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=1000)
    parser.add_argument("--resamples", type=int, default=500)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    results = run_coverage_study(
        trials=args.trials,
        resamples=args.resamples,
        seed=args.seed,
    )
    print("| Distribution | n | Method | Coverage | Left miss | Right miss | Mean width |")
    print("|---|---:|---|---:|---:|---:|---:|")
    for row in results:
        print(
            f"| {row.distribution} | {row.sample_size} | {row.method} | "
            f"{row.empirical_coverage:.3f} | {row.left_miss_rate:.3f} | "
            f"{row.right_miss_rate:.3f} | {row.mean_width:.3f} |"
        )
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps([row.as_dict() for row in results], indent=2) + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
