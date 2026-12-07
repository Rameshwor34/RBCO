# RBCO limitations and reproducibility report

**Scope:** what this repository does not establish, what it would take to
establish it, and how to reproduce everything it does claim.

## 1. Limitations

### 1.1 The outer optimization is absent

The project title promises *risk-bounded capability reallocation*. What is
implemented is the inner evaluation: given a schedule, propagate, build the
exact risk polynomial, and certifiably maximize it over the uncertainty set.
Choosing the schedule is not implemented, not approximated, and not
heuristic. Any statement that the repository "optimizes capability
allocation" is false.

### 1.2 Exactness stops at the stored floats

Probabilities are stored as Python floats. Exactness is relative to those
binary values (`Fraction.from_float`), not to a decimal literal or rational
the caller originally typed. `Fraction(1, 3)` becomes the nearest double.
The budget is the exception: the caller's exact `gamma_u` is retained in
`exact_gamma_u` and used for every comparison.

### 1.3 Scale

Branch and bound is exact but exponential in the coordinate count. Defaults
cap eight coordinates and 4096 partition nodes. The 10 canonical benchmark
cases reach the node limit for the chain family at `N = 3, 4, 5`, reporting
`resource_limit` with gaps up to `262063/262144`. Certificates remain sound
in those cases; they are simply not epsilon-optimal.

### 1.4 Model assumptions that are not verified

- The node set is fixed across the horizon; nodes may not appear or vanish
  with changing identity.
- Compromise never resolves: there is no recovery, patching, or session
  reset. A model with recovery would need state beyond a compromised set.
- Propagation probabilities are inputs. Nothing here estimates them from
  data or checks that they are calibrated; the local `MachineLearningCVE`
  dataset is not used by the certified path.
- The uncertainty set is the budgeted box family. Robustness against a
  different family (ellipsoidal, moment-based, distributionally robust)
  is not implemented.

### 1.5 Evidence, not proof

Verification establishes soundness of the partition argument on a finite
certificate and agreement with independent references on finite cases. It
is not a machine-checked proof, and no proof assistant was used. See
`docs/research/evidence_classification.md`.

### 1.6 Measurement limits

All performance numbers are single-run wall clock on one Windows desktop
with no CPU isolation. `tracemalloc` peaks measure Python allocations only;
process RSS is reported separately and is dominated by interpreter
overhead. No variance across runs is reported.

## 2. What remains before this is publication-ready

| Goal | Remaining work |
|---|---|
| Mature research implementation | Outer reallocation optimization; recovery/state-transition generality; a second uncertainty family; larger-instance bounding (sparsity or structural decomposition) |
| Reproducible experimental artifact | Repeated-trial timing with variance; a fixed container or lockfile; dataset pipeline behind a documented interface |
| Portfolio-grade repository | Broader end-to-end examples; a worked tutorial from network description to verified bound |
| Basis for a paper | A proof of the box-bound soundness written out; a comparison against an alternative bounding scheme; a scalable relaxation with an error bound |

## 3. Reproducing the claims

### 3.1 Environment

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e .     # Windows; no runtime dependencies
```

Python 3.11+; reference environment is CPython 3.12.10 on Windows 11.

### 3.2 Tests

```bash
.venv/Scripts/python -m unittest discover -s tests
PYTHONPATH=src .venv/Scripts/python -m unittest discover -s tests
```

Both invocations must pass. The second is the fallback for a checkout where
the package is not installed.

### 3.3 Repository checks

```bash
.venv/Scripts/python scripts/check_repository.py
```

Fails on tracked caches, tracked dataset files, oversized tracked files,
uncompilable sources, credential patterns, or an incomplete `.gitignore`.

### 3.4 Benchmarks

```bash
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --quick
.venv/Scripts/python scripts/benchmark_robust_optimizer.py
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --audit-sweep
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --measure-memory
```

Each case asserts its certificate brackets the closed-form optimum before
printing. A run that violates that assertion aborts instead of reporting.

### 3.5 Exactness checks by hand

```python
import math
from fractions import Fraction

deviations = (0.5, 2.0 ** -55)
print(math.fsum(deviations) == 0.5)                       # True: rounds
print(sum(Fraction.from_float(d) for d in deviations) > Fraction(1, 2))  # True
```

The second line is the comparison the budget check performs; the first is
the defect it replaced. The regression is
`tests/test_uncertainty/test_budget.py`.

## 4. Known-good state

The milestone ledger (`docs/development/RBCO_60_MILESTONE_PROGRESS.md`)
records, per milestone, the commit, the tests run, and what remained open.
It is the authority for what has actually been done; this report describes
what the done work does and does not support.
