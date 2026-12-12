# Finite-candidate receding-horizon controller

## Scope

The checked-in PDF's Algorithm 1 is a proposal for a MILP/cut loop. The brief
does not specify the MILP's full feasible-set encoding, belief update,
task-utility function, reconfiguration-cost function, or a critical-task
construction. The repository therefore implements a finite-candidate
controller prototype around its existing exact risk certificates. It does
not claim to implement that MILP, its lazy cuts, or a full-scale optimizer.

At each transition, the prototype rebuilds the remaining finite-horizon
problem from the current observed compromise state, evaluates the supplied
allocation schedules, and accepts the first allocation only when its
certified upper risk bound is at most the configured risk budget. It then
applies that allocation to one seeded synchronous propagation step and
repeats from the resulting state. The risk certificate covers the specified
look-ahead horizon, fixed M1 propagation model, and encoded uncertainty set.
Replanning after an observation does not prove recursive feasibility or an
indefinite-horizon risk guarantee.

## Finite task proxy

Generated scenarios do not include workflow dependency or utility tables.
The experiment adapter records the versioned proxy
`one-active-grant-per-transition-v1`: a transition's task is counted as
complete when at least one grant active on that transition is retained. Its
utility is the fraction of these requirements met. Reconfiguration cost is
the number of grant additions and removals, first measured against the
initial allocation and then between consecutive decisions. The fallback
uses the next transition's task requirement as its critical-task set,
minimizes the certified upper risk bound among the finite candidates, and
uses `utility - lambda * churn` only to break equal-bound ties.

This proxy keeps examples reproducible; it does not model a real workflow,
dependencies among capabilities, task weights, revocation costs, or service
availability. It cannot support confirmatory claims about task utility.

## Resource and safety behavior

When finite-horizon enumeration is within the configured schedule limit,
the selected allocation has a risk certificate whether its status is exact,
epsilon-optimal, or resource-limited. A plan is accepted only when the
certificate's upper bound meets the risk budget. If no candidate meets the
budget, the fallback reports a violation and the selected risk interval.

When full-horizon enumeration exceeds its candidate limit, the controller
uses a one-transition risk search to choose an explicit fallback action. The
event reports `fallback_resource`, a one-transition bound horizon, and an
unverified full-horizon budget (`risk_budget_violated: null`). A cell with
more than the exact fixed-tensor coordinate limit, or no valid one-step
candidate, is reported as `infeasible`; the prior allocation may be applied
for trajectory continuity but is not represented as an accepted plan.

The trajectory is a seeded simulation estimate. Each risk interval is an
analytical bound. Neither label is an empirical observed-risk claim.

## Reproduction

`run_receding_horizon` is in `src/rbco/reallocation/controller.py` and is
covered by `tests/test_reallocation/test_controller.py`. The tests exercise a
safe plan, a budget-violating fallback, and a candidate-limit fallback. The
underlying optimizer's independent root-certificate check for the
eight-coordinate resource ceiling is in
`tests/test_risk/test_robust_optimizer.py`.

`write_event_log` stores every graph snapshot, edge probability, applied
allocation, sampled edge outcome, compromise-state transition, rational risk
interval, fallback flag, and evidence class. Header and step records have a
SHA-256 chain; `read_event_log` validates the chain and checks each state
transition against the stored graph, grants, and outcomes. `rbco trace --file`
reads only a validated log and prints its step timeline.
