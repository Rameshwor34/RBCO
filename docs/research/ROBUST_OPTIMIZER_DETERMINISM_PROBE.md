# Robust optimizer determinism probe

Added with RBCO-085. This note records how to check the claim that
`maximize_robust_risk` makes the same decision on the same input, and it
states what that claim does and does not cover.

## 1. What is claimed

The search has no random component. Every choice it makes is a function of
the polynomial and the two limits:

- the next box is the one on the top of an explicit stack (`stack.pop()`),
  not a priority queue with tie-breaking;
- the split coordinate is `max` over a key of
  `(upper - lower, -index)`, so the widest coordinate wins and ties go to
  the lowest index;
- the split value is the exact midpoint `(lower + upper) / 2`;
- the incumbent updates only on a strict improvement
  (`candidate_risk > incumbent[0]`);
- every bound and every gap comparison uses `fractions.Fraction`.

No step reads a clock, an environment variable, a hash seed, or a set
iteration order that depends on process state. Coordinate order comes from
`polynomial.coordinates`, and the partition is frozen by an explicit stack,
so it does not depend on the recursion limit.

The claim is therefore a claim about the implementation, not a statistical
observation: the same inputs must produce the same certificate, byte for
byte, in the same process and in a fresh process.

## 2. What is already pinned

- `tests/test_risk/test_certificate_digest.py`
  `test_repeated_search_produces_one_digest` runs the search twice on the
  same bilinear polynomial and asserts that `certificate_sha256` is equal.
  The digest covers the canonical encoding of the whole certificate: the
  partition, the witness, both bounds, the counters, the status and the
  termination reason.
- `tests/test_risk/test_robust_optimizer_audit.py`
  `test_deterministic_resource_limit_certificates_always_verify` runs
  seeded random monotone polynomials and checks that every certificate,
  including `resource_limit` results, still verifies.
- `tests/test_risk/test_termination_invariants.py` sweeps node limits
  against the certified gap, which fixes the status the bounds imply for
  each run.

## 3. How to probe by hand

Run the same input twice in one process, then in two fresh processes, and
compare digests.

```python
from fractions import Fraction
from rbco.risk import certificate_sha256, maximize_robust_risk
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate

coordinates = tuple(EdgeTimeCoordinate(f"e{i}", i) for i in range(3))
coefficients = tuple(Fraction(mask, 7) for mask in range(8))
polynomial = RobustRiskPolynomial(
    coordinates, coefficients, coefficients, Fraction(1)
)

first = maximize_robust_risk(polynomial, Fraction(1, 100))
second = maximize_robust_risk(polynomial, Fraction(1, 100))
print(certificate_sha256(first))
print(certificate_sha256(second))
```

The two lines must match. A mismatch is a real defect in the optimizer, not
a tolerance question: the digest includes the unordered-in-time counters
and the exact partition tree, so any different split, order of exploration,
or counter value changes it.

To check a fresh process, run the same script twice in two interpreters. A
digest that changes between processes would point at a source of
order-dependence outside the polynomial, for example a set iteration or a
dict key order that depends on string hashing.

## 4. What the probe does not cover

- Determinism of the input construction. If `build_robust_risk_polynomial`
  reads coordinates in a different order, the digest changes because the
  polynomial really is a different object. `test_robust_polynomial_sha256`
  and the coordinate-order fixtures cover that separately.
- Determinism of the certificate encoding. `certificate_sha256` is defined
  over the canonical JSON text, and round-trip stability is pinned by
  `test_digest_survives_a_round_trip`.
- Determinism of the sampled estimator. `estimate_risk` is deliberately a
  sampling procedure; only the deterministic-configuration path is exact,
  and that path is pinned by `tests/test_risk/test_estimator_reference.py`.
- Reproducibility across Python versions. The arithmetic is exact
  `Fraction` arithmetic, so the numbers cannot change, but the canonical
  encoding and any iteration over built-in containers are only checked on
  the supported interpreter recorded in `docs/development/environment.md`.

## 5. Evidence class

The two-in-one-process digest equality is an exact observation of one
input. The seeded sweeps in section 2 extend it to a family of inputs. This
is regression evidence for an implementation property, not a proof for
arbitrary inputs, and it says nothing about whether the search terminates
within the node limit: that is the purpose of the `resource_limit` status
and its counters.
