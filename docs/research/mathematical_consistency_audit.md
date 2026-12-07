# Mathematical consistency audit

**Scope:** a line-by-line reconciliation between the model documentation and
the implementation for every equation, symbol, and decision rule on the
certified path. Where the documentation and the code disagreed, the code
was treated as the fact to be documented, not the reverse, and any change
of semantics is listed explicitly.

## 1. Notation and implementation map

| Document symbol | Code | Notes |
|---|---|---|
| `G_t` | `GraphSnapshot` | Nodes, propagation edges, relationship edges, per-transition probabilities |
| `G_H` | terminal `GraphSnapshot` (probabilities `None`) | Contributes no transition |
| `E_t^prop` | `snapshot.propagation_edges` | Ordered by insertion, canonical order is `(time_index, edge_id)` |
| `i = (e, t)` | `EdgeTimeCoordinate(edge_id, time_index)` | Equality and hashing on the pair |
| `N` | `uncertainty_set.size` | Must equal the number of edge-time coordinates |
| `p̂_i`, `p̄_i` | `nominal_probabilities`, `upper_probabilities` | Stored as floats |
| `p_i(d)` | `materialize_probabilities` | `p̂ + (p̄ − p̂)·d` computed in float |
| `Γ_U` | `gamma_u` (float), `exact_gamma_u` (Fraction) | All comparisons use the exact value |
| `d_i` | deviation mapping keyed by coordinate | Exact rationals in `[0, 1]` |
| `R(d)` | `RobustRiskPolynomial.evaluate_deviations` | Multilinear in `d` |
| `Γ` (risk tolerance) | **not implemented** | Distinct from `Γ_U`; nothing in the code equates them |
| `ε` | `absolute_tolerance` | Must be strictly positive; rational accepted exactly |
| `L`, `U` | `certificate.lower_bound`, `certificate.upper_bound` | Fractions |
| `U − L` | `certificate.optimality_gap` | Re-derived, not stored independently |

## 2. Semantics verified against the code

1. **Synchronous transition.** `transition` evaluates every authorized
   attempt against the compromised set captured *before* the transition;
   `tests/test_propagation/test_synchronous_semantics.py` pins order
   independence and the absence of intra-transition chaining.
2. **Persistent compromise.** States are frozen and the new compromised set
   is a superset of the old one. There is no recovery mechanism, so the
   documented assumption and the code agree by construction.
3. **Authorization is policy.** A grant requires the capability to be
   declared by the agent at that snapshot and to be authorized by the
   schedule; it never requires the owner to be compromised.
4. **Protected event covers `0..H`.** The initial state is included, the
   terminal state is included, and the interval evaluation is over all
   `H+1` states. The initial-compromise case returns exactly 1.
5. **One budget, globally coupled.** `Σ_i d_i ≤ Γ_U` over all edge-time
   coordinates; no per-edge, per-owner, or per-time budget exists in any
   signature. Feasibility is decided by `rbco.uncertainty.budget`.
6. **Multilinearity, not convexity.** Coefficients are indexed by subset
   masks; `evaluate_deviations` is multilinear. The permanent counterexample
   `max_{d1+d2≤1} d1d2 = 1/4` at `(1/2,1/2)` (every vertex gives 0) is a
   regression fixture and a benchmark case, so neither the documentation nor
   the code can drift into vertex enumeration.
7. **Termination statuses.** `exact_optimum` requires `U = L`;
   `epsilon_optimal` requires `U − L ≤ ε`; `resource_limit` is used when a
   limit is reached first and may carry a gap larger than ε.
   `resolve_termination_status` is the single decision point, and
   `validate_optimizer_result` re-derives the condition from the reported
   bounds instead of trusting the label.
8. **Certificate payload.** Coordinate identity, coefficient count `2^N`,
   rational bounds, split dimension/point, leaf bounds, and the polynomial
   digest are all re-validated by the verifier at its trust boundary.

## 3. Exactness boundary (the one place documentation could mislead)

The model documents `p_i` as a real number. The implementation stores
probabilities as IEEE-754 doubles and then treats those doubles exactly.
Every exactness statement in this repository is therefore of the form
"exact relative to the normalized binary float", never "exact for the
caller's decimal input". `Γ_U` is the exception: `exact_gamma_u` preserves
the caller's rational exactly, so a rational budget is compared exactly.

Two consequences worth stating explicitly:

- `Fraction(1, 3)` as a nominal probability becomes the nearest double,
  slightly below one third; the budget comparison then uses that double.
- Two mathematically different decimals that round to the same double are
  indistinguishable to every downstream exact computation.

## 4. Discrepancies found and how they were resolved

| Item | Finding | Resolution |
|---|---|---|
| Budget comparison | `math.fsum` rounded `0.5 + 2^-55` to `0.5` and accepted an out-of-budget vector | Exact binary-rational comparison (milestone P1-01) |
| Feasibility paths | Optimizer, verifier, materialization and polynomial construction each had their own comparison | One rule in `rbco.uncertainty.budget` (P1-02) |
| Rational deviation | Rational deviations were round-tripped through `float` before the budget check, rejecting the feasible `d = 1/3` against `Γ_U = 1/3` | Exact path kept (P1-02) |
| Parallel channels | Documentation did not say whether repeated attempts on one channel are legal | Opt-in `allow_parallel_propagation_edges` switch, default unchanged (P4-01) |
| Binding of the certificate | The digest binds the polynomial representation, not its provenance | Documented as a trust boundary in the design record (P9-03) |
| `rbco/api` | Directory existed but was empty, so the facade was not importable | Curated facade added (P8-03) |

## 5. Symbols that appear in the title or documentation but have no code

- **The allocation objective.** No function minimizes a risk bound over
  schedules; `Γ_U` is a budget on deviations, not a risk target, and the
  protected-risk tolerance `Γ` has no implementation.
- **Calibration.** Nothing maps data to `p̂`, `p̄`, or `Γ_U`.

## 6. Residual risks

- The soundness of the Bernstein box bound is argued in prose and checked on
  instances, not proved by a machine-checked development.
- The multilinear evaluation and the Möbius transform agree on tested
  instances; a shared conceptual error would survive both.
- All exactness claims inherit the correctness of CPython's `Fraction` and
  integer arithmetic, which were not audited here.
