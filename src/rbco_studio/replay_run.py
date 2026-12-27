"""Replay a stored studio run from its recorded config and revision."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .provenance import replay_record


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Replay a stored RBCO studio run')
    parser.add_argument('run_id')
    parser.add_argument('--results', type=Path, default=Path('experiments/results'))
    args = parser.parse_args(argv)
    result = replay_record(args.results, args.run_id)
    print(json.dumps(result, sort_keys=True))
    return 0 if result['matches'] else 1


if __name__ == '__main__':
    raise SystemExit(main())