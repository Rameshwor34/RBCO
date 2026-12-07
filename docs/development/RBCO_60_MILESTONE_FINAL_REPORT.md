# Sixty-milestone RBCO engineering programme

**Repository:** https://github.com/Rameshwor34/RBCO (branch `main`, remote
`origin`). **Author:** Rameshwor Poudel
<p.rameshwarpoudel20342074@gmail.com>. **Completion:** 60 commits across 10
parts, each with an independent engineering purpose.

> **Hash note (2026-12-07).** The author/committer email on all commits was
> corrected to the address verified on the GitHub account, and every commit
> hash in this ledger was refreshed in the same documentation commit. The
> pre-rewrite history is preserved at
> `refs/backup/pre-email-rewrite-20261207-222421`.

## 1. Milestone ledger

| # | Part | Milestone | Commit | Subject | Verification |
|---|---|---|---|---|---|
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

_Commit hashes are the actual history; the final row is the commit that
contains this report._

## 2. What the programme changed

| Part | Theme | Substantive outcome |
|---|---|---|
| 1 | Foundational mathematics | Reproduced and fixed a real rounding defect in the global budget check; one exact feasibility rule for every path; cycle-safe and structurally validated certificates; independent exact box-bound and bilinear oracles |
| 2 | Optimizer correctness | Independent result validation, partition coverage audit, exact infeasibility pruning, leaf-bound cross-check, termination invariants, adversarial certificate corpus |
| 3 | Exact risk engine | Single numeric conversion rule; independent fixed-tensor reference; Möbius and evaluation invariants; monotonicity regressions; analytical fixtures |
| 4 | Propagation and graph semantics | Temporal graph validation including the parallel-channel question; synchronous, ownership, persistence, and terminal-horizon suites; independent propagation reference |
| 5 | Uncertainty types | Canonical exact serialization with a strict reader; stable coordinate identity; degenerate cases; value-aware diagnostics; semantics document |
| 6 | Capability allocation | Schema and boundary coverage; independent feasibility model; propagation allocation integration; shared risk-interface validation; non-goals document |
| 7 | Performance and accounting | Analytical benchmark families with in-run optimum assertions; declarative cases; search statistics and summary; resident-set reporting beside tracemalloc; scalability analysis; output-schema regressions |
| 8 | Package quality | src-layout packaging; standard discovery without `PYTHONPATH`; curated `rbco.api`; consolidated input-validation contract; environment guide; repository checks |
| 9 | Research documentation | README; reconciled specification and design record; evidence classification; architecture guide; limitations and reproducibility report |
| 10 | Release readiness | End-to-end integration suite; clean-install verification; symbol-by-symbol consistency audit; final benchmark report; repository audit; this checkpoint |

## 3. Test evidence

| Stage | Tests | Command |
|---|---|---|
| Pre-programme baseline | 301 | `PYTHONPATH=src python -m unittest discover -s tests` |
| After Part 3 | 417 | same |
| After Part 5 | 516 | same |
| After Part 7 | 562 | same |
| Final | 593 | `python -m unittest discover -s tests` (no `PYTHONPATH`) |

Every intermediate count is recorded in
`docs/development/RBCO_60_MILESTONE_PROGRESS.md`. The suite includes
exact-arithmetic unit tests, adversarial certificate mutations, four
independent reference implementations, seeded randomised checks, packaging
and repository checks, and an end-to-end pipeline suite.

## 4. Benchmark evidence

`docs/development/RBCO_BENCHMARK_REPORT.md` contains the final measurements:
ten default cases over chain and parallel families with exact rational
bounds and gaps, five audit-sweep cases including the bilinear fixture whose
optimum is not at a vertex, and memory runs separating `tracemalloc` peaks
from process RSS. Three chain cases reach the 4096-node ceiling and report
`resource_limit` with their honest gaps rather than an optimality claim.

## 5. Publication state

Each part was pushed to `origin/main` after its six milestones, with a fetch
and a local/remote HEAD comparison after every push. Throughout the
programme no force-push, history rewrite, artificial author, or artificial
date was used, and the preserved backup refs and the local dataset were
never staged.

After the programme, on 2026-12-07, the author/committer email was corrected
on all 72 commits and `main` was force-pushed once with
`--force-with-lease`, because the original address was a typo that GitHub
could not attribute to the account. Trees, parents, messages and dates are
unchanged; the ledger hashes above reflect the rewritten commits, and the
pre-rewrite history is kept at
`refs/backup/pre-email-rewrite-20261207-222421`.

## 6. Remaining limitations

Unchanged and documented: the outer capability-reallocation optimization is
not implemented; exactness stops at the stored binary floats; search is
exponential with a node ceiling; probabilities and the budget are modelling
inputs with no calibration claim; box-bound soundness is argued and checked
on instances, not machine-proved; timings are single-run on one machine.
The full list is in
`docs/research/RBCO_LIMITATIONS_AND_REPRODUCIBILITY.md`.

## 7. How to resume

1. Read `docs/development/RBCO_60_MILESTONE_PROGRESS.md`.
2. Run `.venv/Scripts/python -m unittest discover -s tests`.
3. Run `.venv/Scripts/python scripts/check_repository.py`.
4. Start from the first item in the limitations report's remaining-work
   table that you intend to address.
