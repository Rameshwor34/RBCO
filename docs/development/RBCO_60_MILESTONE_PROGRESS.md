# RBCO 60-milestone progress ledger

Maintained by the engineering programme. Only milestones whose commit
exists and whose verification passed are marked complete.

## 1. Repository state

| Item | Value |
|---|---|
| Repository | `C:\Users\LENOVO\Desktop\RBCO` |
| Branch | `main` |
| Remote | `origin` = `https://github.com/Rameshwor34/RBCO.git` |
| Author | `Rameshwor Poudel <p.rameshworpoudel20342074@gmail.com>` |
| Python | `.\.venv\Scripts\python.exe` (CPython 3.12.10) |
| Supported test invocation | `$env:PYTHONPATH = 'src'; .\.venv\Scripts\python.exe -m unittest discover -s tests` |

Preserved and never staged: the `.bak` regression fixture under
`tests/test_risk/`, the local `MachineLearningCVE` CSVs, and the two
`refs/backup/pre-publication-*` references.

## 2. Baseline measured at the start of this programme

- HEAD at the audit: `f3418a3` (P1-01 already committed).
- `PYTHONPATH=src` full suite: **301 tests, OK**.
- Plain `unittest discover -s tests`: **266 tests, 1 error**
  (`ModuleNotFoundError: No module named 'rbco'`); no package metadata.

## 3. Milestone ledger

| # | Part | Milestone | Commit | Subject | Tests |
|---:|---|---|---|---|---|
| 1 | 1 | Exact global uncertainty-budget materialization | `f3418a3` | `fix: compare uncertainty budgets with exact binary rationals` | `tests.test_uncertainty.test_types` |
| 2 | 1 | Exact feasibility at every validation boundary | `9391a99` | `fix: enforce exact uncertainty feasibility across validation paths` | `tests.test_uncertainty.test_budget`, `test_types`, `test_robust_objective`, `test_robust_optimizer` (111 OK) |
| 3 | 1 | Cycle-safe certificate traversal | `ecaa8f8` | `fix: reject cyclic robust certificate structures safely` | `tests.test_risk.test_certificate_traversal` (5 OK) |
| 4 | 1 | Certificate structural validation | `01d2b5b` | `fix: strengthen robust certificate structural validation` | full suite 325 OK |
| 5 | 1 | Independent multilinear box-bound oracle | — | `test: add independent exact multilinear box-bound oracle` | `tests.test_risk.test_multilinear_box_oracle` |
| 6 | 1 | Exact bilinear optimization reference | — | `test: add exact bilinear robust optimization reference oracle` | `tests.test_risk.test_bilinear_reference` |

## 4. Part 1 summary

### P1-01 — exact global budget materialization

`BudgetedProbabilityUncertaintySet.materialize_probabilities` compared
`math.fsum` of deviations with the float budget. For normalized binary
floats `d1 = 1/2`, `d2 = 2^-55` the float sum rounds to `1/2`, accepting a
vector outside the budget. It now sums exact binary rationals; the
adversarial case is a regression test.

### P1-02 — one exact feasibility rule everywhere

New module `rbco.uncertainty.budget` defines `exact_fraction`,
`deviation_budget_sum`, `budget_exceeded`, `box_budget_infeasible`, and
`require_deviation_budget`. The uncertainty set, the robust polynomial,
and the branch-and-bound search now use them, so all paths accept exactly
the same deviation vectors. Two real defects were fixed in the process:

- rational deviations no longer round-trip through `float` before the
  budget check, which previously rejected the feasible vector
  `d = (1/3)` against the rational budget `1/3`;
- the global budget is retained exactly in `exact_gamma_u`, so the
  polynomial's `gamma_u` is the caller's rational, not the nearest binary
  float. `gamma_u` keeps its historical float type for compatibility.

Rationals with enormous numerators now raise `ValueError` rather than
`OverflowError` from the float conversion.

### P1-03 — cycle-safe certificate traversal

Verification walked the partition iteratively but had no visited set, so a
self-referential node looped forever and a shared child was verified
twice. Verification now tracks node identity, rejects cycles and shared
nodes, validates the split index type/range, and raises a distinct
`CertificateVerificationLimitError` when a resource limit stops the walk
(an incomplete check, not a negative result). A deep, valid, 600-level
partition verifies without recursion.

### P1-04 — certificate structural validation

The verifier re-validates its trust boundary instead of trusting frozen
dataclasses: polynomial coordinate identity, 2**N coefficient counts and
`Fraction` types, counter/limit types, algorithm and arithmetic tags,
status/reason pairing, split-value and leaf shape, `Fraction` leaf bounds,
and a configurable `max_corner_operations` budget.

### P1-05 — independent multilinear box-bound oracle

`tests/test_risk/test_multilinear_box_oracle.py` checks the bounding
property with two algorithms that are not the Bernstein transform: exact
per-monomial interval arithmetic (sound, looser) and exhaustive rational
lattice evaluation including interior points. It also asserts bound
attainment at corners and the zero-width collapse case.

### P1-06 — exact bilinear reference

`tests/test_risk/test_bilinear_reference.py` maximizes
`a + bx + cy + dxy` over `[0,1]^2 ∩ {x + y <= gamma_u}` by enumerating
polygon vertices, edge stationary points, and the interior stationary
point. It reproduces the permanent counterexample
`max_{x+y<=1} xy = 1/4` at `(1/2, 1/2)` where every vertex gives zero, and
it bounds production certificates without calling the search.

## 5. Remaining work

Parts 2–10 are not started. The next milestone is P2-01: an independent
validator for optimizer results that does not trust the optimizer's own
result object.
