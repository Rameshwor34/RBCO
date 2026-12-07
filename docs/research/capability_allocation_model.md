# Capability allocation model

**Project:** Risk-Bounded Capability Reallocation for Stateful LLM-Agent
Networks under Uncertain Compromise Propagation

**Scope:** what `rbco.allocations` supports, how it interacts with
propagation and risk, and what it deliberately does not do.

---

## 1. Objects

```
CapabilityAllocation(grants: frozenset[(agent_id, capability_id)])
CapabilityAllocationSchedule(allocations: tuple[CapabilityAllocation, ...])
```

- A grant authorizes one agent to use one capability at one transition.
- A schedule holds exactly `H` allocations, one per transition
  `G_0 -> G_1, ..., G_(H-1) -> G_H`.
- `schedule.at(t)` is the allocation used at transition `t`.

## 2. Validation

`CapabilityAllocation` rejects, at construction:

- non-iterable grant inputs and raw strings;
- pairs that are not two-item tuples or lists;
- empty, whitespace-padded, or non-string identifiers;
- duplicate grants.

`CapabilityAllocationSchedule` rejects an empty schedule and non-allocation
entries.

`schedule.validate_against(graph_sequence)` checks:

1. `schedule.horizon == graph_sequence.horizon`;
2. every granted agent exists in that transition's snapshot `G_t`;
3. every granted agent is a `NodeType.AGENT`;
4. every granted capability appears in that agent's declared capability
   domain at that snapshot.

Feasibility is therefore per-transition, not global: an agent whose
capability domain is narrower in a later snapshot cannot receive that
capability there. A test in
`tests/test_allocations/test_feasibility_reference.py` compares the
production validator with an independent membership test on hand-built and
randomized schedules.

## 3. Interaction with propagation

The allocation is the only thing that authorizes an attempt. In
`transition`:

```
attempt fires  <=>  source compromised at the beginning of the transition
                AND  (owner, capability) granted at this transition
                AND  the sampled Bernoulli outcome is true
```

Two consequences are easy to get wrong and are pinned by tests:

- **The capability owner need not be compromised.** Authorization is a
  policy fact, not a state fact. A compromised owner does not bypass a
  missing grant either.
- **Each schedule entry applies only at its own transition.** Revoking a
  capability mid-horizon stops further spread; granting it later cannot
  recover reachability that was already lost, because compromise cannot
  move backwards in time.

## 4. Interaction with risk

`evaluate_fixed_tensor_risk_exact` and `build_robust_risk_polynomial` both
route through `rbco.risk._validation.validate_operational_inputs`, which
checks the graph/allocation agreement, validates the protected identifiers,
computes the canonical edge-time coordinate order, and enforces the
coordinate limit. The two entry points therefore see the same model.

## 5. What is not supported

This module models a **fixed, given** allocation schedule. It does not:

- choose or optimize allocations;
- price capabilities, budgets, or costs;
- enforce global constraints across transitions (for example "capability
  X is granted in at most k transitions");
- support partial, probabilistic, or revocable-with-memory authorization;
- model capability delegation, delegation chains, or capability expiry
  semantics beyond the explicit per-transition grant;
- express "reallocation cost" between consecutive allocations.

The research question named in the project title — *risk-bounded capability
reallocation* — requires an outer optimization over schedules. That outer
problem is **not implemented**. What exists is the inner evaluation: given
a schedule, propagate, build the exact risk polynomial, and certifiably
optimize the worst case over the budgeted uncertainty set.

## 6. Test coverage

| Concern | Tests |
|---|---|
| Type and schema rules | `tests/test_allocations/test_schema_audit.py` |
| Boundary behaviour | `tests/test_allocations/test_boundary_conditions.py` |
| Independent feasibility | `tests/test_allocations/test_feasibility_reference.py` |
| Propagation integration | `tests/test_allocations/test_allocation_propagation.py` |
| Risk interface compatibility | `tests/test_risk/test_model_compatibility.py` |
