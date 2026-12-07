# Evidence classification

Every claim in this repository is one of six kinds. The purpose of this
document is to make it impossible to read a test result as a proof, or a
proof as a machine-checked fact.

| Level | Name | What it means | Examples here |
|---|---|---|---|
| E1 | **Mathematical argument** | A written argument from definitions, checkable by a human reader | The risk function is multilinear in `d`; every vertex of the budget polytope gives 0 in `max d1·d2`, so vertex enumeration is unsound |
| E2 | **Exact computational verification** | A finite statement decided by exact rational computation, with no rounding | A specific certificate's `lower_bound ≤ optimum ≤ upper_bound`; `Σ d_i > Γ_U` decided in `Fraction` |
| E3 | **Independent reference agreement** | A second implementation, sharing no code with the first, agrees on a case family | Exact vertex enumeration vs Bernstein bounds; a separate propagation simulator vs `transition`; membership-test feasibility vs `validate_against` |
| E4 | **Adversarial and property tests** | Structured tests including mutations of proof-critical data | `object.__setattr__` mutations of certificate nodes; forged certificates; cycle and shared-node rejection |
| E5 | **Randomised testing** | Deterministic-seed sampling over parameter ranges | 5,760 optimizer/certificate combinations in two and three coordinates; 30 random allocation schedules |
| E6 | **Benchmark observation** | A measurement on one machine, one run, stated environment | Explored boxes, gaps, wall-clock seconds in the scalability analysis |
| E7 | **Assumption** | Stated, not verified | Probabilities are calibrated; node set is fixed across the horizon; no recovery mechanism |

## 1. What each level does and does not establish

- **E1** establishes generality, but only as far as the written argument is
  correct; nothing checks the prose.
- **E2** establishes a fact about *one* instance, exactly. It never
  generalises, and it is only as trustworthy as the arithmetic library.
- **E3** catches implementation defects, including defects shared by design
  in one implementation but not the other. It does not prove either
  implementation correct; two implementations can share a modelling error.
- **E4** shows that known attack shapes are rejected. It says nothing about
  attack shapes nobody thought of.
- **E5** estimates failure rates over the sampled distribution only. A seed
  and case count are recorded with every randomised test.
- **E6** is an observation, not a property. It can never support an
  asymptotic claim from a handful of cases.

## 2. Claim-by-claim classification

| Claim | Level | Where |
|---|---|---|
| Synchronous transitions: a node compromised at `t` cannot propagate at `t` | E1 + E2 | `docs/research/propagation_model_specification.md`, `tests/test_propagation/test_synchronous_semantics.py` |
| Compromise persists; the terminal graph adds no transition | E1 + E2 | `tests/test_propagation/test_persistent_compromise.py`, `test_terminal_horizon.py` |
| Owner authorization does not require the owner to be compromised | E1 + E2 | `tests/test_propagation/test_capability_ownership.py` |
| The protected event includes the initial and terminal states | E1 + E2 | `tests/test_risk/test_exact.py` |
| The robust risk is multilinear in `d` and nondecreasing coordinate-wise | E1 | `docs/research/ROBUST_OPTIMIZATION_DESIGN.md`; regression tests only |
| The robust risk is not convex and the optimum need not be a vertex | E1 + E2 | Bilinear fixture `max d1d2 = 1/4` at `(1/2,1/2)` |
| The global budget is enforced exactly | E2 + E3 | `tests/test_uncertainty/test_budget.py`; shared `rbco.uncertainty.budget` used by every path |
| Canonical serialization round-trips exactly | E2 | `tests/test_uncertainty/test_serialization.py`, `test_deserialization.py` |
| The verifier rejects cycles, shared nodes, and forged bounds | E4 | `tests/test_risk/test_certificate_traversal.py`, `test_certificate_corpus.py` |
| A verified certificate's interval contains the true optimum | E1 (soundness of the box bound and the partition argument) + E2 on instances | `docs/research/ROBUST_OPTIMIZATION_DESIGN.md` |
| The optimizer's reported status is supported by its gap | E2 | `tests/test_risk/test_result_validation.py`, `test_termination_invariants.py` |
| Search effort grows steeply with coordinate count | E6 | `docs/development/optimizer_scalability_analysis.md` |
| Probabilities are calibrated | **E7, not claimed** | n/a |
| The outer capability-allocation optimization is solved | **Not implemented** | `docs/research/capability_allocation_model.md` §5 |

## 3. How to read a passing suite

A green suite means: the enumerated E2/E3/E4/E5 checks pass on this machine
with this interpreter. It does **not** mean the model is correct, the
calibration is meaningful, or the search terminates quickly on unseen
inputs. Failures are informative; passes are evidence, not proof.

## 4. Things deliberately not claimed

- No formal (machine-checked) verification of the mathematical argument.
- No complexity bound for the branch-and-bound beyond "exponential in the
  worst case".
- No statistical guarantee for the Monte Carlo estimator beyond the
  Hoeffding interval it reports, and no robust-risk guarantee derived from
  sampling.
- No claim that the local dataset, its preprocessing, or any downstream
  evaluation is part of the certified path.
