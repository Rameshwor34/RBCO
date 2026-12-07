# RBCO architecture and API guide

**Scope:** the modules that exist in `src/rbco`, their dependencies, their
public interfaces, and the invariants each one owns. Anything not listed
here does not exist in the package, regardless of what a planning document
once imagined.

## 1. Dependency direction

```
exact  ←  uncertainty  ←  risk  ←  api
             ↑            ↑
graphs ← propagation ─────┘
   ↑
allocations ──────────────► risk (validation only)
```

Rules that hold today:

- `rbco.exact` depends on nothing else in the package.
- `rbco.graphs` depends only on the standard library.
- `rbco.uncertainty` depends on `exact` and `graphs` (for validation
  against a graph sequence).
- `rbco.allocations` depends only on the standard library.
- `rbco.propagation` depends on `graphs` and `allocations`.
- `rbco.risk` depends on all of the above and never on `api`.
- `rbco.api` depends on everything and is depended on by nothing.

No module imports from `api`, so the facade cannot create an import cycle.

## 2. Module reference

### `rbco.exact`

| Name | Contract |
|---|---|
| `exact_fraction(value, field)` | `Rational` preserved exactly; other finite `Real` becomes `Fraction.from_float(float(value))`; `NaN`/`inf` raise `ValueError`; `bool`/`str` raise `TypeError` |
| `exact_probability(value, field)` | As above, plus `0 ≤ value ≤ 1` |

Every other exact conversion in the package routes through these, so the
exactness boundary is defined once.

### `rbco.graphs`

`NodeType`, `EdgeType`, `NetworkNode`, `PropagationEdge`,
`RelationshipEdge`, `GraphSnapshot`, `GraphSequence`.

Invariants: identifiers are nonempty, unpadded strings; `time_index` is a
non-Boolean nonnegative `int`; snapshot indices are consecutive from zero;
a terminal snapshot carries no probabilities; propagation probabilities are
complete, exactly keyed, finite, and in `[0, 1]`; node identifiers are
unique within a snapshot; an edge cannot reference an unknown node; an
agent's propagation edges must use capabilities the agent declares in that
snapshot.

`GraphSnapshot(..., allow_parallel_propagation_edges=False)` rejects a
second attempt on the same `(source, target, capability)` channel. The
default permits them, because the model allows repeated attempts and each
one is a distinct uncertainty coordinate.

### `rbco.allocations`

`CapabilityAllocation`, `CapabilityAllocationSchedule`.

`validate_against(graph_sequence)` requires matching horizon, known agent
owners, `NodeType.AGENT` owners, and capabilities declared in that
snapshot. Authorization is a policy fact: a grant does not require the
owner to be compromised.

### `rbco.propagation`

`CompromiseState`, `transition`, `sample_attempt_outcomes`,
`simulate_horizon`.

`transition` is synchronous: it reads the compromised set at the start of
the transition, evaluates every authorized attempt against that set, and
returns the new state. Compromise is persistent. `simulate_horizon` returns
`H+1` states including the initial one.

### `rbco.uncertainty`

`EdgeTimeCoordinate`, `BudgetedProbabilityUncertaintySet`, and the
submodules `budget` and `serialization`.

`budget` owns the single exact feasibility rule:
`deviation_budget_sum`, `budget_exceeded`, `box_budget_infeasible`,
`require_deviation_budget`. If a new caller needs a budget comparison, it
calls these rather than re-implementing one.

`serialization` owns `SCHEMA_VERSION = "rbco.uncertainty.budgeted.v1"`,
`to_canonical_dict/json`, `canonical_sha256`, and the strict readers
`from_canonical_dict/json`.

### `rbco.risk`

| Module | Role |
|---|---|
| `estimator` | Monte Carlo estimate with a Hoeffding interval; no robust guarantee |
| `exact` | `evaluate_fixed_tensor_risk_exact`: exact event probability for a fixed tensor |
| `bernstein` | `bernstein_box_bounds`: sound rational upper (and lower) bounds on a box |
| `robust_objective` | `build_robust_risk_polynomial` → `RobustRiskPolynomial` in deviation coordinates |
| `robust_optimizer` | `maximize_robust_risk`: best-first branch and bound producing a certificate |
| `robust_certificate` | `RobustRiskOptimizationCertificate`, `verify_robust_risk_certificate`, `robust_polynomial_sha256`, `CertificateVerificationLimitError` |
| `partition_audit` | `audit_partition_coverage`: children tile the parent box |
| `interval_bounds` | `check_leaf_bounds`: claimed upper bounds dominate sampled/independent maxima |
| `result_validation` | `validate_optimizer_result`: the reported status follows from the reported gap |
| `_validation` | `validate_operational_inputs`: the shared graph/allocation/coordinate checks |

`_validation` is private on purpose: it is a shared implementation detail,
not a public contract.

### `rbco.benchmarks`

`process_rss_bytes()` — resident set size via psapi (Windows) or
`/proc/self/statm` (Linux), or `None` when no measurement is available.

### `rbco.api`

A curated, stable re-export of the pipeline in evaluation order. New public
names must be added both to the module and to `__all__`; a test enforces
that every exported name resolves.

## 3. Invariants the design depends on

1. **One exactness rule.** No module converts numbers to `Fraction` outside
   `rbco.exact`, except `Fraction.from_float` inside that rule.
2. **One budget rule.** All feasibility questions call
   `rbco.uncertainty.budget`.
3. **Synchronous, persistent semantics.** No module mutates a state in
   place; states are frozen.
4. **The protected event includes both ends of the horizon.**
5. **The certificate is data, not authority.** Every verifier re-derives
   what it checks and refuses to trust the optimizer's labels.
6. **Independence of reference implementations.** Test-side references do
   not import the production function they check.

## 4. Error model

| Exception | Meaning |
|---|---|
| `TypeError` | Wrong type, including `bool` where an integer is required |
| `ValueError` | Valid type, invalid value or infeasible model |
| `IndexError` | Out-of-range transition access (`schedule.at`) |
| `CertificateVerificationLimitError` | Verification did not finish; not a verdict |

## 5. Extension points

- A new bound family: implement a function with the
  `bernstein_box_bounds` signature returning rational bounds and a witness,
  then reuse `maximize_robust_risk`'s partition logic.
- A new uncertainty family: add a type that exposes `validate_against`,
  `size`, `coordinates`, and materialization through the budget module, then
  teach `build_robust_risk_polynomial` to consume it.
- A new benchmark family: add a `BenchmarkCase` and an analytical optimum,
  and keep the in-run assertion that the certificate brackets it.

## 6. Non-goals

The package does not implement the outer allocation optimization, does not
estimate probabilities from data, does not model recovery, and does not
claim calibration. See `docs/research/capability_allocation_model.md` §5 and
`docs/research/evidence_classification.md`.
