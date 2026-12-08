# Protected-event horizon semantics

This note states what "the protected event occurred" means for RBCO v1,
where that definition is implemented, and how it is checked. It documents
existing and newly consolidated behaviour; it does not extend the model.

## Definition

Fix a graph sequence `G_0 .. G_H` (H transitions), an allocation schedule
`x_0 .. x_(H-1)`, a protected set `K`, an initial compromised set `z_0`, and a
realised attempt vector over the transition edge-time coordinates.

The horizon states are

    z_0, z_1, ..., z_H

where `z_0` is the initial state before any transition and `z_t` is the state
after transition `t`. There are exactly `H + 1` states.

The protected event for that attempt vector is

    exists t in 0..H such that z_t ∩ K ≠ ∅

The event is therefore a horizon-wide union, not a terminal-state property:

- It is monotone in the attempt vector. Enabling an additional attempt can
  only add compromised identifiers, never remove them, so the event indicator
  is nondecreasing in each coordinate.
- It includes `t = 0`. If any protected identity is already compromised
  initially, the event holds for every attempt vector and the risk is exactly
  `1`. This is deliberate: a pre-existing foothold on a protected resource is
  a realised event, not a precursor to one.
- It is non-strict about disappearance. A compromised identity stays
  compromised even if it is absent from a later snapshot, so a protected
  identity that leaves the visible graph is still counted (see
  `docs/research/propagation_model_specification.md` for the corresponding
  state rule).

## Transition rule inside the horizon

States are produced by the synchronous transition of
`src/rbco/propagation/engine.py`:

- A node compromised at the beginning of transition `t` may propagate during
  `t -> t+1`.
- A node newly compromised during transition `t` may not propagate until
  `t+1 -> t+2`.
- An edge propagates only if its source is compromised at the beginning of
  the transition and its capability is granted by the schedule at that
  transition. The capability owner need not itself be compromised.
- The compromised set grows monotonically; there is no recovery.

## Terminal snapshot

The terminal snapshot `G_H` creates no transition. Its edges carry no
probability, contribute no uncertainty coordinate, and never fire. The event
horizon stops at `z_H`, the state produced by the last transition
`t = H-1`.

Consequences worth stating explicitly, because each is easy to get wrong:

| Situation | Outcome |
|---|---|
| Edge exists only in `G_H` and targets a protected node | Never fires; contributes nothing to risk |
| Protected node appears for the first time in `G_H` | Cannot be compromised by any attempt |
| Protected node compromised at `z_0` | Event holds for every attempt vector |
| Empty protected set | Event never holds; risk is `0` |
| Ungranted capability at every transition | Event never holds; risk is `0` |

## Where it is implemented

`src/rbco/risk/protected_event.py` holds the single deterministic evaluator
used by both exact risk paths:

- `iter_compromised_states` yields `z_0 .. z_H` for one attempt vector, with
  the initial state yielded before any transition is applied.
- `protected_event_occurs` scans those states in order and stops at the first
  intersection with `K`.

Before this consolidation the same walk appeared twice, in
`src/rbco/risk/exact.py` and `src/rbco/risk/robust_objective.py`. Two copies
of a semantic definition can drift; one definition cannot. The consolidation
is behaviour-preserving: the exact risk values and robust risk polynomials
are unchanged, and the pre-existing analytical regression fixtures pass
unmodified.

Two related paths deliberately do not share this evaluator, because they do
not enumerate attempt vectors:

- `src/rbco/risk/estimator.py` simulates trajectories and applies
  `protected_event_occurred` to the state sequence produced by the engine.
  Its convention is the same horizon rule, expressed over `CompromiseState`
  objects rather than identifier sets.
- `src/rbco/risk/_validation.py` and `src/rbco/model.py` validate that every
  protected identifier occurs in the graph sequence, has type
  `PROTECTED_RESOURCE`, and is compromise-eligible. This is a domain check on
  `K`, not an evaluation of the event. The two functions overlap today; the
  duplication is identifier-shape validation, not horizon semantics, and is
  recorded here so a later change merges them rather than adding a third copy.

## Evidence classification

- **Proof.** The event indicator is monotone in each attempt coordinate: a
  larger attempted set yields a superset of compromised identifiers, because
  the transition only unions newly compromised nodes into the previous state.
  This holds for every graph in the model domain, not just the fixtures.
- **Exact finite verification.** `tests/test_risk/test_protected_event_reference.py`
  enumerates all `2^4 = 16` attempt vectors on a four-coordinate, two-
  transition graph (with a terminal edge present) and checks, for each one,
  that the walked states equal the states the published simulator transition
  builds from the same explicit attempt outcomes, that the event indicator
  matches a horizon scan of those states, that the exact evaluator returns the
  same indicator under a degenerate `{0,1}` tensor, and that the robust risk
  polynomial evaluates to the same indicator under degenerate probabilities.
  The same file checks the `t = 0` foothold, the terminal-edge rule, the
  synchronous within-transition rule, the ungranted-capability rule, and the
  empty-`K` rule.
- **Reference implementation.** `rbco.propagation.engine.transition` is the
  independent oracle for the state walk: the reference builds states through
  the published simulator API with explicit outcomes, not through the bit-mask
  walk under test.
- **Not claimed.** Nothing here is a randomized estimate or a benchmark. The
  note makes no claim about performance beyond the unchanged `2^N` exact
  enumeration documented in `src/rbco/risk/exact.py`.

## Relation to the model contract

`src/rbco/model.py` states the contract invariants that these semantics must
satisfy, including horizon alignment, coordinate completeness, protected-event
coverage, synchronous transition, and persistent compromise. This note gives
the operational reading of those invariants for the protected event and points
at the tests that instantiate them.
