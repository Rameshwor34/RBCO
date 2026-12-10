"""`rbco baselines` entry point.

This module is the command handler for :mod:`rbco.baselines.command`.
"""

from __future__ import annotations

import sys

from rbco.baselines.command import baselines_main


def main(argv: list[str] | None = None) -> int:
    return baselines_main()


if __name__ == "__main__":
    raise SystemExit(main())
