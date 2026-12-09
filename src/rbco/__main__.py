"""Allow ``python -m rbco`` to run the command line.

The module runs only when Python executes it as a script. Importing it,
which the packaging test does, must not parse arguments.
"""

from rbco.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
