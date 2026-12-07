# RBCO 60-milestone progress ledger

Maintained by the engineering programme. Only milestones whose commit
exists and whose verification passed are marked complete.

## 1. Repository state

| Item | Value |
|---|---|
| Repository | `C:\Users\LENOVO\Desktop\RBCO` |
| Branch | `main` |
| Remote | `origin` = `https://github.com/Rameshwor34/RBCO.git` |
| Author | `Rameshwor Poudel <p.rameshwarpoudel20342074@gmail.com>` |
| Python | `.\.venv\Scripts\python.exe` (CPython 3.12.10) |
| Supported test invocation | `$env:PYTHONPATH = 'src'; .\.venv\Scripts\python.exe -m unittest discover -s tests` |

Preserved and never staged: the `.bak` regression fixture under
`tests/test_risk/`, the local `MachineLearningCVE` CSVs, and the two
`refs/backup/pre-publication-*` references. The author-email rewrite of
2026-12-07 added `refs/backup/pre-email-rewrite-20261207-222421`, which
keeps the pre-rewrite commits reachable.

## 2. Baseline measured at the start of this programme

- HEAD at the audit: `7f4a35f` (P1-01 already committed).
- `PYTHONPATH=src` full suite: **301 tests, OK**.
- Plain `unittest discover -s tests`: **266 tests, 1 error**
  (`ModuleNotFoundError: No module named 'rbco'`); no package metadata.

## 3. Milestone ledger

| # | Part | Milestone | Commit | Subject | Tests |
|---:|---|---|---|---|---|
| 1 | 1 | Exact global uncertainty-budget materialization | `7f4a35f` | `fix: compare uncertainty budgets with exact binary rationals` | `tests.test_uncertainty.test_types` |
| 2 | 1 | Exact feasibility at every validation boundary | `c537d29` | `fix: enforce exact uncertainty feasibility across validation paths` | `tests.test_uncertainty.test_budget`, `test_types`, `test_robust_objective`, `test_robust_optimizer` (111 OK) |
| 3 | 1 | Cycle-safe certificate traversal | `079563b` | `fix: reject cyclic robust certificate structures safely` | `tests.test_risk.test_certificate_traversal` (5 OK) |
| 4 | 1 | Certificate structural validation | `6a1d9b4` | `fix: strengthen robust certificate structural validation` | full suite 325 OK |
| 5 | 1 | Independent multilinear box-bound oracle | `0c7c3d2` | `test: add independent exact multilinear box-bound oracle` | `tests.test_risk.test_multilinear_box_oracle` |
| 6 | 1 | Exact bilinear optimization reference | `a438505` | `test: add exact bilinear robust optimization reference oracle` | `tests.test_risk.test_bilinear_reference` |
| 7 | 2 | Independent optimizer result validation | `9f7bbd4` | `feat: add independent robust optimizer result validation` | `tests.test_risk.test_result_validation` |
| 8 | 2 | Certificate coverage and partition audit | `4c5f07b` | `fix: verify complete certificate partition coverage` | `tests.test_risk.test_partition_audit` |
| 9 | 2 | Exact pruning verification | `91b0086` | `fix: verify exact uncertainty-region infeasibility pruning` | `tests.test_risk.test_pruning_verification` |
| 10 | 2 | Independent upper-bound verification | `fc2a150` | `test: independently verify robust certificate leaf bounds` | `tests.test_risk.test_interval_bounds` |
| 11 | 2 | Termination-status consistency | `5896c49` | `fix: enforce robust optimizer termination invariants` | `tests.test_risk.test_termination_invariants` |
| 12 | 2 | Adversarial certificate corpus | `a45778c` | `test: add adversarial robust certificate regression corpus` | `tests.test_risk.test_certificate_corpus` |
| 13 | 3 | Exact probability normalization audit | `f90f67b` | `fix: harden exact probability normalization semantics` | `tests.test_exact_conversion` |
| 14 | 3 | Independent fixed-tensor risk reference | `e77db79` | `test: add independent temporal propagation reference fixtures` | `tests.test_risk.test_propagation_risk_reference` |
| 15 | 3 | Möbius transform verification | `46ac0e7` | `test: verify exact risk polynomial Mobius transforms` | `tests.test_risk.test_mobius_transform` |
| 16 | 3 | Polynomial evaluation invariants | `b9cdcab` | `test: strengthen exact risk polynomial evaluation invariants` | `tests.test_risk.test_polynomial_evaluation` |
| 17 | 3 | Monotonicity and continuity suite | `1c824f1` | `test: add robust risk monotonicity regression suite` | `tests.test_risk.test_risk_monotonicity` |
| 18 | 3 | Analytical benchmark fixtures | `b0cb6d6` | `test: add analytical robust risk benchmark fixtures` | `tests.test_risk.test_analytical_fixtures` |
| 19 | 4 | Graph schema validation audit | `413e5ad` | `fix: strengthen temporal propagation graph validation` | `tests.test_propagation.test_graph_schema_audit` |
| 20 | 4 | Synchronous transition suite | `f76cf57` | `test: expand synchronous compromise transition coverage` | `tests.test_propagation.test_synchronous_semantics` |
| 21 | 4 | Capability ownership semantics | `5d78633` | `fix: enforce capability owner propagation semantics` | `tests.test_propagation.test_capability_ownership` |
| 22 | 4 | Persistent compromise invariants | `fc40c61` | `test: enforce persistent compromise state invariants` | `tests.test_propagation.test_persistent_compromise` |
| 23 | 4 | Terminal-horizon correctness | `3d890c0` | `fix: enforce terminal horizon transition semantics` | `tests.test_propagation.test_terminal_horizon` |
| 24 | 4 | Independent propagation reference | `09e77aa` | `test: add independent propagation state reference` | `tests.test_propagation.test_transition_reference` |
| 25 | 5 | Canonical uncertainty serialization | `5f121dc` | `feat: add canonical exact uncertainty-set serialization` | `tests.test_uncertainty.test_serialization` |
| 26 | 5 | Strict deserialization | `24f3647` | `fix: validate canonical uncertainty deserialization` | `tests.test_uncertainty.test_deserialization` |
| 27 | 5 | Stable coordinate identity | `4760733` | `fix: enforce stable edge-time uncertainty identity` | `tests.test_uncertainty.test_coordinate_identity` |
| 28 | 5 | Degenerate uncertainty cases | `88b0627` | `test: expand degenerate uncertainty-set coverage` | `tests.test_uncertainty.test_degenerate_sets` |
| 29 | 5 | Validation diagnostics | `0e92986` | `refactor: clarify uncertainty validation diagnostics` | `tests.test_uncertainty.test_diagnostics` |
| 30 | 5 | Uncertainty semantics documentation | `06e9081` | `docs: document exact uncertainty-set semantics` | documentation |
| 31 | 6 | Allocation schema audit | `4c26cff` | `fix: strengthen capability allocation schema validation` | `tests.test_allocations.test_schema_audit` |
| 32 | 6 | Allocation feasibility reference | `b4a0193` | `test: add independent allocation feasibility fixtures` | `tests.test_allocations.test_feasibility_reference` |
| 33 | 6 | Propagation-allocation integration | `7aa740f` | `test: strengthen allocation propagation integration coverage` | `tests.test_allocations.test_allocation_propagation` |
| 34 | 6 | Allocation boundary conditions | `b10f573` | `fix: harden capability allocation boundary validation` | `tests.test_allocations.test_boundary_conditions` |
| 35 | 6 | Risk and allocation interface | `6dabe9b` | `fix: validate allocation and risk model compatibility` | `tests.test_risk.test_model_compatibility` |
| 36 | 6 | Allocation model documentation | `3a35a03` | `docs: specify capability allocation model invariants` | documentation |
| 37 | 7 | Benchmark family expansion | `547681b` | `feat: expand reproducible robust optimizer benchmarks` | `tests.test_benchmarks.test_output_schema` |
| 38 | 7 | Deterministic benchmark configuration | `9354829` | `feat: add deterministic benchmark configuration` | `tests.test_benchmarks.test_output_schema` |
| 39 | 7 | Search statistics instrumentation | `969471d` | `feat: instrument robust optimizer search statistics` | `tests.test_benchmarks.test_output_schema` |
| 40 | 7 | Memory measurement transparency | `ca2edd5` | `feat: add transparent optimizer memory instrumentation` | `tests.test_benchmarks.test_output_schema` |
| 41 | 7 | Scalability analysis | `fb56ace` | `docs: add reproducible optimizer scalability analysis` | `scripts/benchmark_robust_optimizer.py` run |
| 42 | 7 | Benchmark output regression | `7aa11f7` | `test: add robust benchmark output regression coverage` | `tests.test_benchmarks.test_output_schema` |
| 43 | 8 | Src-layout packaging | `5c40497` | `build: add reproducible src-layout package configuration` | `tests.test_packaging` |
| 44 | 8 | Standard test discovery | `f7b690b` | `fix: make standard unittest discovery importable` | `tests.test_packaging` |
| 45 | 8 | Public API audit | `63f25e5` | `refactor: standardize public rbco package interfaces` | `tests.test_public_api` |
| 46 | 8 | Input validation audit | `04bcf0d` | `test: audit and pin public model input validation` | `tests.test_public_validation` |
| 47 | 8 | Development environment | `f53a9c5` | `build: document reproducible development environment` | documentation |
| 48 | 8 | Repository quality checks | `—` | `build: add focused repository quality checks` | `tests.test_repository_checks` |
| 49 | 9 | Project README | `42f95af` | `docs: add comprehensive RBCO research README` | documentation |
| 50 | 9 | Propagation specification reconciled | `931f63a` | `docs: reconcile propagation specification with implementation` | documentation |
| 51 | 9 | Robust optimization design reconciled | `e21f9bf` | `docs: reconcile robust optimization design and implementation` | documentation |
| 52 | 9 | Evidence classification | `637aeb8` | `docs: distinguish mathematical guarantees from empirical evidence` | documentation |
| 53 | 9 | Architecture and API guide | `b75e292` | `docs: add RBCO architecture and API guide` | documentation |
| 54 | 9 | Limitations and reproducibility | `—` | `docs: publish RBCO limitations and reproducibility report` | documentation |
| 55 | 10 | End-to-end integration suite | `5c5ee01` | `test: add end-to-end RBCO integration regression suite` | `tests.test_integration_end_to_end` |
| 56 | 10 | Clean installation validation | `2fdebb8` | `test: verify clean RBCO installation workflow` | `scripts/verify_install.py` |
| 57 | 10 | Mathematical consistency audit | `8aa6084` | `docs: record full mathematical consistency audit` | documentation |
| 58 | 10 | Final benchmark report | `b1b154a` | `docs: publish final reproducible optimizer benchmark results` | documentation |
| 59 | 10 | Repository quality audit | `430b819` | `chore: complete RBCO repository quality audit` | `tests.test_repository_checks` |
| 60 | 10 | Sixty-milestone checkpoint | `—` | `docs: record sixty-milestone RBCO engineering programme` | documentation |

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

### P2-01 — independent optimizer result validation

`rbco.risk.result_validation.validate_optimizer_result` returns a
structured report rather than raising: it rebinds the polynomial digest
and coordinate order, rechecks witness box and budget feasibility,
recomputes the witness risk with a separate multilinear evaluator,
re-derives the gap from the reported bounds, and requires the claimed
status and termination reason to follow from that gap. It also rejects an
upper bound below any feasible sample and an upper bound above the
trivial coefficient bound. These are necessary conditions; global
soundness still rests on the partition.

### P2-02 — partition coverage audit

`rbco.risk.partition_audit.audit_partition_coverage` rebuilds every leaf
box, requires splits to be strictly interior, rejects cycles and shared
subtrees, and accumulates exact rational leaf volumes that must sum to
exactly one. It re-derives node, subdivision, infeasible-leaf and
bounded-leaf counts from the tree and compares them with the certificate.

### P2-03 — exact pruning verification

The verifier now routes infeasibility decisions through the shared exact
budget helper. Hand-built certificates pin the boundary: a box whose
lower bounds sum exactly to `gamma_u` is feasible, while a box exceeding
the budget by `2**-55` is genuinely infeasible. An infeasible leaf
carrying a bound is rejected.

### P2-04 — independent leaf-bound verification

`rbco.risk.interval_bounds` computes a sound enclosure by per-monomial
interval arithmetic, a different algorithm from the verifier's corner
sweep. Every bounded leaf must lie below that ceiling. The check is
one-sided: interval arithmetic dilates on negative cross terms, so it can
never certify a tight optimum on its own.

### P2-05 — termination invariants

`resolve_termination_status` is now the single definition of the
optimizer's termination semantics, and tests sweep coordinate counts,
budgets, node limits and tolerances to confirm that the optimizer, the
verifier, and the independent result validator agree. A search that stops
at its node budget cannot claim epsilon-optimality unless its certified
gap meets the tolerance.

### P2-06 — adversarial certificate corpus

`tests/test_risk/test_certificate_corpus.py` is a table of single-field
corruptions of a valid certificate and of the polynomial it binds, each
with the expected exception type and message. Deep clones keep each case
independent. The corpus also checks that verification limits raise
`CertificateVerificationLimitError` rather than an invalidity error.

## Part 3 summary

### P3-01 — one exact conversion rule

Four modules carried near-identical private float-to-rational
converters. `rbco.exact` now defines the rule once: rational input is
preserved exactly, other finite reals are interpreted as their exact
binary value, non-finite values raise `ValueError`, and booleans are not
numbers. Tests assert that every module shares the same function object
and pin the boundary: uncertainty-set probabilities are stored as binary
floats while `exact_gamma_u` keeps the caller's rational budget.

### P3-02 — independent propagation risk reference

`tests/test_risk/test_propagation_risk_reference.py` pushes a
probability distribution over compromised node sets through the horizon,
enumerating only one transition's edge outcomes at a time. It shares no
code with the production evaluator, which enumerates whole-horizon
assignments. Hand-computable fixtures pin synchronous chaining, persistent
compromise, blocked capabilities, and certain initial compromise; 24
deterministic random instances agree exactly.

### P3-03 — Möbius transform

The truth table is recomputed from graph semantics, the Möbius transform
must reproduce the polynomial coefficients, and the zeta transform must
reconstruct the truth table. Vertex evaluation in both the probability and
deviation coordinates must reproduce the truth table. A regression records
that Möbius is the inverse of zeta, not of itself.

### P3-04 — evaluation invariants

Mask/coordinate convention, exact independent evaluation, permutation
invariance, the affine deviation substitution, the exact budget boundary,
and domain validation are pinned.

### P3-05 — monotonicity and continuity

Finite deterministic regression tests for coordinate-wise monotonicity,
the exact marginal effect, and the sup-norm Lipschitz bound. The module
states explicitly that these are not proofs and say nothing about the
robust maximum beyond the certificate.

### P3-06 — analytical fixtures

AM-GM product optima `(gamma/n)**n`, linear-sum optima `min(n, gamma)`, the
interior `1/4` for `d1*d2`, a union event, a constant, and a linear
single-coordinate case, each checked against the certificate's bounds.

## Part 4 summary

`GraphSnapshot` gained an explicit `allow_parallel_propagation_edges`
switch: parallel attempts on one channel remain legal by default, but a
model that intends one attempt per channel can reject an accidental
duplicate that would otherwise be double-counted as two uncertainty
coordinates. New suites pin synchronous semantics (order independence, no
intra-transition chaining), owner authorization without owner compromise,
persistent compromise, terminal-horizon inertness, and a state-level
reference simulator that shares no code with the production transition.

## Part 5 summary

Canonical, versioned, exact serialization (`rbco.uncertainty.budgeted.v1`)
with a strict reader; a single definition of canonical coordinate order
that rejects duplicate edge-time pairs; degenerate-set coverage; value
aware diagnostics; and a semantics document. Round trips preserve
coordinates, binary-float probabilities, the exact budget, and a stable
digest.

## Part 6 summary

Allocation schema, boundary behaviour, independent feasibility, and
propagation integration are covered by four new suites. The exact
probability evaluator and the polynomial builder now share
`validate_operational_inputs`, so graph/allocation agreement, protected
resource checks, canonical coordinate order, and coordinate limits are
enforced identically at both entry points. The allocation model document
states explicitly that the outer risk-bounded reallocation optimization is
not implemented: only the inner evaluation exists.

## Part 7 summary

The benchmark script now has three analytical families with closed-form
optima that every run checks against its certificate, a declarative case
table with identifiers derived from the parameters, `--list-cases` and
`--quick` selection, per-row search statistics, a machine-readable
summary block, a platform-portable resident-set measurement reported
separately from `tracemalloc` peaks, and a published scalability analysis
whose claims are limited to what ten single runs can support. Output
schema, identifier determinism, exact rational formatting, and selection
errors are pinned by `tests/test_benchmarks/test_output_schema.py`.

## Part 8 summary

The repository now has package metadata for the existing src layout with no
runtime dependencies. The editable install makes
`python -m unittest discover -s tests` work without `PYTHONPATH`, and a
packaging suite pins that workflow and imports every module by dotted name.
The empty `rbco/api` directory became a curated facade over the pipeline.
The public input-validation contract is consolidated in one suite; the
audit found the existing rejections sound, so that milestone pins
behaviour rather than changing it. The development environment, both test
invocations, and the benchmark commands are documented, and
`scripts/check_repository.py` fails on tracked caches, local dataset files,
oversized tracked files, uncompilable sources, credential patterns, or an
incomplete `.gitignore`.

## Part 9 summary

The README states the question the code answers and the one it does not.
The propagation specification and the robust-optimization design record now
agree with the implementation: implemented scope, unverified assumptions,
and audit limits are separated, the design record carries the Phase 4
red-team audit with its actual bounds and gaps, and its historical
`PYTHONPATH` commands are labelled as historical. The evidence document
classifies every substantive claim as written argument, exact finite
computation, independent reference agreement, adversarial test, seeded
randomised test, or single-run observation, and lists what is not claimed.
The architecture guide records dependency direction, module contracts,
invariants, and extension points, and corrects the README's structure list.
The limitations report states the absent outer optimization, the float
exactness boundary, the scale ceiling, the unverified assumptions, and the
remaining path to a publication-grade artifact.

## Part 10 summary

An end-to-end suite carries one model from description to verified
certificate and checks every hand-off against the previous stage. A
clean-install script builds the package into a throwaway directory and
proves it imports and evaluates from there. The mathematical consistency
audit reconciles the specification's symbols with the code and lists every
discrepancy the programme resolved. The benchmark report publishes the
final measurements with their limits. The repository audit adds a Markdown
path check, commits a test file that discovery had been importing while it
was untracked, and records why the preserved backup stays untracked.

## 5. Remaining work

The sixty milestones are complete. The remaining research work is external
to this programme and is documented in
`docs/research/RBCO_LIMITATIONS_AND_REPRODUCIBILITY.md` §2: the outer
reallocation optimization, a second uncertainty family, recovery semantics,
scalable bounding, repeated-trial timing with variance, and a written
soundness proof.
