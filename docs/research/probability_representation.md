# RBCO probability representation and exactness guarantees

**Scope:** the contract between stored probability values, exact rational
arithmetic, and the guarantees each layer of the RBCO v1 implementation
actually provides.

## 1. Storage model

RBCO stores propagation probabilities as Python `float` values (IEEE 754
double precision). The uncertainty-set constructors normalize every
nominal and upper probability to a `float` in `[0, 1]` and reject
non-finite values, booleans, and out-of-range inputs.

The fixed-probability simulator, the exact fixed-tensor evaluator,
the robust-risk polynomial builder, the Bernstein bound primitive, and
the certificate verifier all consume these stored floats.

## 2. Exactness boundary

Exactness in this codebase is **relative to the stored binary float**, not
to any decimal literal the caller may have typed.

- `exact_fraction(value)` preserves a `Fraction` or `int` exactly; for any
  other finite real it converts to `float` and then to `Fraction.from_float`,
  which is the exact rational value of that binary float.
- `Fraction(1, 3)` stored as a nominal probability becomes the nearest
  double (slightly below one third); every downstream exact computation
  uses that double, not `1/3`.
- Two mathematically different decimals that round to the same double are
  indistinguishable to every downstream exact computation.

This contract is stated in `src/rbco/exact.py` and is checked by
`tests/test_exact_conversion.py` (shared implementation, float-as-binary,
non-finite/boolean rejection, stored probabilities as binary floats).

## 3. The budget exception

`BudgetedProbabilityUncertaintySet` retains the **caller's** budget value
in `exact_gamma_u` as a `Fraction`. A rational budget is therefore compared
exactly, without a float round trip. `gamma_u` (the public attribute) is a
`float` for API compatibility, but every budget comparison uses
`exact_gamma_u`.

Consequence: a rational budget of `Fraction(1, 3)` is enforced exactly,
while a nominal probability of `Fraction(1, 3)` is enforced only against its
nearest double.

## 4. Where exactness holds

| Layer | What is exact | Relative to |
|---|---|---|
| Uncertainty-set construction | Coordinate domain, probability range, upper >= nominal, gamma_u in [0, N] | Stored floats |
| Deviation budget | sum(d_i) <= gamma_u, 0 <= d_i <= 1 | gamma_u exact; d_i as supplied (rational preserved, float as binary) |
| Materialization | p_i = p̂_i + (p̄_i − p̂_i)·d_i | Stored floats; output validated in [0, 1] |
| Risk polynomial coefficients | Möbius coefficients and the affine deviation substitution | Stored floats interpreted exactly |
| Polynomial evaluation | Multilinear evaluation in p or d | Stored floats / supplied d |
| Bernstein box bounds | Exact corner values on a deviation box | Stored floats / rational box endpoints |
| Certificate witness and bounds | Witness risk, leaf corner bounds, aggregate bounds | Polynomial coefficients (exact) and witness (as supplied) |
| Certificate verification | Partition reconstruction, split validation, leaf-bound recomputation | Polynomial coefficients and certificate fields |
| Fixed-tensor exact evaluator | Enumerated 2^N assignment risk | Supplied probabilities (rational preserved, float as binary) |

## 5. What exactness does not guarantee

- **Decimal input identity.** A caller who types `0.1` gets the exact value
  of the nearest double, not `1/10`. Two decimals that round to the same
  double are indistinguishable.
- **Calibrated probabilities.** `p̂`, `p̄`, and `Γ_U` are modelling inputs.
  Nothing in the code estimates them, calibrates them, or checks coverage.
- **Convexity or vertex optimality.** The robust risk is multilinear and
  coordinate-wise nondecreasing, but not convex. The permanent
  counterexample `max_{d1+d2<=1} d1·d2 = 1/4` at `(1/2,1/2)` (every vertex
  gives 0) is checked by test and regression, not proved here.
- **Scalability.** Branch and bound is exponential; defaults cap 8
  coordinates and 4096 nodes.
- **Formal verification.** The argument is mathematical reasoning plus exact
  computation on finite cases and independent reference agreement, not
  machine-checked proof.

## 6. Shared arithmetic

Every module that converts a real to a rational uses the same function
object from `rbco.exact` (`exact_fraction`). `tests/test_exact_conversion.py`
asserts the identity across `rbco.uncertainty.budget`, `rbco.risk.robust_objective`,
`rbco.risk.bernstein`, `rbco.risk.robust_optimizer`, and the risk evaluator's
probability converter. This is the one place where a conversion rule could
drift; the shared-object test makes drift a test failure.

## 7. Materialization contract

`BudgetedProbabilityUncertaintySet.materialize_probabilities` returns one
admissible fixed tensor:

```
p_i = p̂_i + (p̄_i − p̂_i) · d_i
0 ≤ d_i ≤ 1,  Σ_i d_i ≤ Γ_U
```

- The deviation keys must exactly cover the coordinate domain.
- Each deviation is validated to `[0, 1]` as an exact rational.
- The global budget is enforced exactly against `exact_gamma_u`.
- The returned probabilities are `float` and are validated to `[0, 1]`
  after computation.

The returned floats are the exact float arithmetic of the stored nominal,
upper, and deviation values. They are not rounded to a decimal grid.

## 8. Polynomial and certificate contract

`RobustRiskPolynomial` stores `2**N` coefficients as `Fraction` values in
coordinate (subset-mask) order, plus `gamma_u` as a `Fraction`. The
deviation coefficients are the affine substitution of `p(d)` into the
probability coefficients.

`RobustRiskOptimizationCertificate` binds:

- the polynomial SHA-256 (canonical JSON of coordinates, probability
  coefficients, deviation coefficients, and gamma_u);
- the coordinate order;
- the witness deviations (exact rationals, budget-feasible);
- the partition tree (splits, leaf kinds, leaf bounds);
- the reported bounds, tolerance, limits, and status/termination pair.

The verifier reconstructs the partition from the root `[0,1]^N`, recomputes
every leaf's corner upper bound from the polynomial without calling the
optimizer, and checks the witness, splits, infeasibility decisions, counters,
and status/gap consistency. It raises `CertificateVerificationLimitError` when
a configured resource limit stops it; that is not a verdict on the certificate.

## 9. Guarantees summary

E1 — mathematical argument, checkable by a human reader:

- Synchronous transitions; compromise persistence; terminal graph adds no
  transition; initial and terminal states are in the protected event.
- Capability-owner authorization does not require the owner to be compromised.
- The robust risk is multilinear, coordinate-wise nondecreasing, and
  continuous on the compact feasible domain; not convex; vertex enumeration
  is unsound.
- The global budget is one horizon-wide coupling, not per-edge/per-owner/
  per-time.
- A verified certificate's interval contains the true optimum of the encoded
  polynomial (soundness of the Bernstein corner bound and the partition
  argument).

E2 — exact finite computational verification, relative to stored floats:

- Every budget comparison, gap comparison, box bound, and witness check in
  the certified path uses `Fraction` arithmetic on the stored values.
- The shared conversion rule is asserted to be one function object.
- Canonical serialization round-trips coordinates, binary-float probabilities,
  and the exact budget to an equal set.
- The verifier recomputes leaf bounds independently of the optimizer.

E3 — independent reference agreement on finite cases:

- Exact vertex enumeration vs Bernstein bounds (multilinear box oracle).
- A separate propagation simulator vs the production transition.
- A membership-test allocation feasibility model vs `validate_against`.
- The fixed-tensor exact evaluator vs the polynomial builder.

E4 — structured adversarial tests:

- Forged and mutated certificates; cycles and shared nodes; out-of-range
  probabilities; invalid coordinate coverage; budget violations.

E5 — deterministic-seed randomized checks:

- Seeded random allocations and polynomials, with recorded seeds.

E6 — benchmark observation:

- Single-run timings and explored-box counts on one machine; not a
  complexity bound.

E7 — stated, not verified:

- Probabilities are calibrated; the node set is fixed across the horizon;
  no recovery; the budgeted-box family is a research choice.

## 10. See also

- `src/rbco/exact.py` — one conversion rule.
- `src/rbco/uncertainty/types.py` — storage, materialization, budget.
- `src/rbco/risk/robust_objective.py` — polynomial construction and evaluation.
- `src/rbco/risk/robust_certificate.py` — certificate and verification.
- `docs/research/propagation_model_specification.md` — full model specification.
- `docs/research/mathematical_consistency_audit.md` — symbol-by-symbol reconciliation.
- `docs/research/evidence_classification.md` — evidence levels.
