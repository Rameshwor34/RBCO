# Reproducible development environment

**Project:** RBCO. **Scope:** how to obtain a working checkout and run the
verification commands the milestone ledger refers to.

## 1. Requirements

| Item | Requirement | Reference environment |
|---|---|---|
| Python | >= 3.11 (declared in `pyproject.toml`) | CPython 3.12.10 |
| Runtime dependencies | none (standard library only) | — |
| Build dependency | `setuptools >= 68` | setuptools 84.2.1 |
| Operating system | any (POSIX or Windows) | Windows 11 |

There are no compiled extensions, no dataset requirement for the tests, and
no third-party imports in `src/rbco`. The local `MachineLearningCVE` CSVs
are research inputs that the test suite does not read and that must not be
published.

## 2. Create the environment

From the repository root:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install --upgrade pip setuptools   # Windows
# .venv/bin/python -m pip install --upgrade pip setuptools     # POSIX
.venv/Scripts/python -m pip install -e .                       # editable install
```

The editable install is what makes `import rbco` work without setting
`PYTHONPATH`, because the package lives in the `src` layout.

## 3. Run the tests

Standard discovery, from the repository root, with no environment
variables:

```bash
.venv/Scripts/python -m unittest discover -s tests
```

Focused runs:

```bash
.venv/Scripts/python -m unittest tests.test_risk.test_robust_optimizer
.venv/Scripts/python -m unittest tests.test_uncertainty.test_serialization
```

`PYTHONPATH=src` still works and remains useful when the package is not
installed, for example in a bare checkout:

```bash
PYTHONPATH=src .venv/Scripts/python -m unittest discover -s tests
```

Both invocations must pass. A failure under only one of them usually means
an import that depends on the current working directory or on the installed
metadata.

## 4. Run the benchmarks

```bash
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --list-cases
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --quick
.venv/Scripts/python scripts/benchmark_robust_optimizer.py                 # all cases
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --audit-sweep
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --measure-memory
```

Output is CSV on stdout with `#` comment lines for provenance and a
`# summary` block at the end. Timings are single-run wall clock; see
`docs/development/optimizer_scalability_analysis.md` for what they do and
do not support.

## 5. Repository checks

```bash
.venv/Scripts/python scripts/check_repository.py
```

Reports tracked cache or environment artefacts, oversized tracked files,
published dataset files, compiled-source failures, and obvious credential
patterns. It reads only tracked files and never contacts the network.

## 6. Determinism conventions

- Randomised tests use explicit seeds recorded in the test source.
- Exact expectations use `fractions.Fraction`; floating-point tolerances
  appear only where the tested operation is itself floating point.
- Benchmark case identifiers are derived from their parameters, so a report
  row can be matched to its configuration without a lookup table.

## 7. Known environment notes

- On Windows, `git add` prints CRLF conversion warnings. They are expected
  and harmless.
- `python`/`python3` may be a Store placeholder on Windows; use
  `py -3` or the interpreter inside `.venv`.
- The test suite takes roughly 30 seconds on the reference machine.
