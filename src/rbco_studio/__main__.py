"""Console integration without modifying the frozen rbco research sources."""
import os
import re
import sys
from rbco import experiments
from rbco.experiments import runner


def main():
    revision = os.environ.get('RBCO_REVISION','')
    if re.fullmatch(r'[a-f0-9]{40}', revision) and runner.git_commit() == 'unavailable':
        # The installed image has no Git checkout. Use the explicit build label
        # for CLI commands, never invent a SHA for an unlabelled image.
        experiments.git_commit = runner.git_commit = lambda: revision
    if sys.argv[1:2] == ['serve']:
        from .server import main as serve
        return serve(sys.argv[2:])
    from rbco.cli import main as classic
    return classic()


if __name__=='__main__':
    raise SystemExit(main())
