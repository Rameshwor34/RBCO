# Budgeted uncertainty-set semantics

**Project:** Risk-Bounded Capability Reallocation for Stateful LLM-Agent
Networks under Uncertain Compromise Propagation

**Scope:** the implementation contract of
`rbco.uncertainty`, as exercised by the test suite. This document
describes what the code does; it does not claim that the uncertainty model
is statistically calibrated.

---

## 1. Coordinates

A coordinate identifies one propagation edge at one transition:

```
EdgeTimeCoordinate(edge_id: str, time_index: int)
```

- `edge_id` must be a nonempty string with no outer whitespace.
- `time_index` must be a nonnegative `int` (not `bool`, not `float`).
- The domain is exactly the propagation edges of the transition snapshots
  `G_0 .. G_(H-1)`. Terminal-snapshot edges are **not** coordinates.
- Equality and hashing use both fields, so `(edge, 0)` and `(edge, 1)` are
  different coordinates.
- Canonical order is transition-first: `(time_index, edge_id)`.
  `sorted_coordinates` enforces this order and rejects duplicates rather
  than allowing a dictionary to collapse them.

## 2. The uncertainty set

For every coordinate `i` the realized probability is

```
p_i = p_hat_i + (p_bar_i - p_hat_i) * d_i
```

with `p_bar_i >= p_hat_i` and

```
0 <= d_i <= 1
sum_i d_i <= gamma_u
0 <= gamma_u <= N
```

`gamma_u` is a single horizon-wide budget. It is **not** a per-edge or
per-owner budget, and no API in this repository accepts a per-coordinate
budget.

The set contains `N` coordinates, where `N` is the number of transition
propagation edges. A zero-coordinate set is valid and must have
`gamma_u == 0`.

## 3. Where exactness begins and ends

All RBCO numeric conversion follows one rule, defined in `rbco.exact`:

| Input | Interpretation |
|---|---|
| `numbers.Rational` (including `Fraction`, `int`) | preserved exactly, no float round trip |
| other finite `numbers.Real` | converted to `float`, then `Fraction.from_float` (exact for that binary value) |
| `NaN`, `±inf` | `ValueError` |
| `bool`, `str`, other objects | `TypeError` |

Consequences that matter:

1. **Probabilities are stored as Python floats.** The uncertainty-set
   constructor normalizes `p_hat_i` and `p_bar_i` to `float`, because the
   fixed-tensor simulator consumes floats. Every later exact computation
   uses `Fraction.from_float` of that stored float. The exactness claim is
   therefore about the stored binary value, not about the decimal literal
   or rational the caller may have used to construct it. `Fraction(1, 3)`
   becomes the double nearest one third, whose exact value is slightly
   less than one third.
2. **The budget is not weakened.** `gamma_u` keeps its historical `float`
   type for API compatibility, but the constructor also stores the
   caller's exact value in `exact_gamma_u`, and **every** budget
   comparison uses `exact_gamma_u`. Passing `Fraction(1, 3)` as the budget
   and `Fraction(1, 3)` as the only deviation is feasible, as it should be.
3. **All feasibility decisions are exact rational comparisons.** The
   uncertainty set, the robust polynomial, the branch-and-bound search, and
   the certificate verifier share `rbco.uncertainty.budget`, so they accept
   and reject exactly the same deviation vectors. The reproduced defect
   where `math.fsum([0.5, 2**-55])` equals `0.5` and accepted an
   out-of-budget vector is fixed and covered by a regression test.

## 4. Materialization

`materialize_probabilities(deviations)` returns an immutable mapping.

Validation order:

1. every key is an `EdgeTimeCoordinate`;
2. the supplied domain equals the set's domain exactly (reporting missing
   and unexpected coordinates);
3. each deviation is an exact rational in `[0, 1]`;
4. the exact sum of deviations is at most `exact_gamma_u` (equality is
   feasible).

The returned probabilities are computed in `float`. This method performs
no simulation and no optimization.

## 5. Canonical serialization

`rbco.uncertainty.serialization` defines
`rbco.uncertainty.budgeted.v1`:

```json
{
  "schema": "rbco.uncertainty.budgeted.v1",
  "gamma_u": {"numerator": 2, "denominator": 3},
  "coordinates": [{"edge_id": "e0", "time_index": 0}],
  "nominal_probabilities": [{"numerator": 1, "denominator": 2}],
  "upper_probabilities": [{"numerator": 3, "denominator": 4}]
}
```

- Coordinates appear in canonical order.
- Probabilities are the exact binary rationals of the stored floats.
- The budget is the caller's exact rational.
- JSON is emitted with sorted keys and fixed separators, so equal sets
  produce byte-identical text and a stable SHA-256 digest.
- Decoding is strict: unknown schema versions, unknown or missing keys,
  duplicate coordinates, non-integer or Boolean fields, nonpositive
  denominators, mismatched list lengths, out-of-range probabilities, and
  upper probabilities below nominal are rejected.

Round trips are exact for coordinates, binary-float probabilities, and the
exact budget.

## 6. What this module does not do

- It does not estimate or calibrate `p_hat_i`, `p_bar_i`, or `gamma_u`.
- It does not maximize risk over the set; see
  `docs/research/ROBUST_OPTIMIZATION_DESIGN.md`.
- It does not support per-edge, per-time, or per-owner budgets.
- It does not model recovery, state reset, or time-varying node identity
  metadata.
- Probability exactness is relative to stored binary floats; it cannot
  recover an input decimal that was already rounded.

## 7. Test coverage

| Concern | Tests |
|---|---|
| Coordinate identity and ordering | `tests/test_uncertainty/test_coordinate_identity.py` |
| Exact budget arithmetic | `tests/test_uncertainty/test_budget.py` |
| Set validation and materialization | `tests/test_uncertainty/test_types.py` |
| Degenerate sets | `tests/test_uncertainty/test_degenerate_sets.py` |
| Diagnostics | `tests/test_uncertainty/test_diagnostics.py` |
| Canonical writer | `tests/test_uncertainty/test_serialization.py` |
| Strict reader | `tests/test_uncertainty/test_deserialization.py` |
