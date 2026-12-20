# Studio evidence contract

This contract defines what the Simulation Studio and its mission-control
dashboard (`src/rbco_studio/`) may claim. It also records two defects and one
measurement caveat that were found while connecting the studio to the frozen
research engine (`src/rbco/`). The frozen engine is not edited: the archived
service study digest (`scripts/service_run.py:inputs()`) hashes every file
under `src/rbco/`.

## 1. Evidence classes

Every rendered number passes through `badge()` in `web/dashboard.js`.
`scripts/check_browser.cjs` fails if a mission-control number has no badge.

| Class | Rule |
|---|---|
| certificate | `maximize_robust_risk` reported `epsilon_optimal` or `exact_optimum` **and** all four audits passed. |
| bound | Sound interval that is not certified optimal: `resource_limit`, a root-only bound for 9–16 coordinates, or any failed audit. |
| estimate | Monte Carlo with a Hoeffding half-width. Never presented as a guarantee. |
| observed | Measured locally (frame time) or copied from a published table (AgentDojo). |
| assumption | User or scenario input: radius, Γ, calibration mapping, grants. |

The certificate endpoint never returns a Monte Carlo value in place of a
certificate. Above 16 relevant coordinates it returns `status: refused` with
no numbers.

## 2. Exact relevance reduction

**Claim.** Let `S` be the scenario's granted links and `H` the horizon. Drop
every coordinate `(e, t)` that fails at least one of these conditions:
(a) `e ∈ S`;
(b) the source of `e` is forward-reachable from the initial footholds within
`t` transitions;
(c) the target of `e` is not an initial foothold;
(d) the target can reach the vault within `H − t − 1` further transitions.
Dropping these coordinates leaves the robust maximum unchanged.

**Proof sketch.** Under M1, an edge's Bernoulli outcome at time `t` affects
the protected event only if the edge is active, its source is compromised at
`t`, the edge changes the state of its target, and that change can still
propagate to the vault before `H`. If any condition fails, the protected-event
indicator is constant in that coordinate on every sample path. Its expectation
`R(d)` therefore has a zero Möbius coefficient on every monomial that contains
it. `R` is nondecreasing in each relevant `d_i` because deviations only raise
probabilities. So an optimal adversary never spends its Γ budget on a dropped
coordinate. The reduced problem with the same Γ has the same maximum.

**Test.** `tests/test_studio_certify.py::ReductionIdentity` compares the
reduced and full polynomials at random rational `d` on three small graphs.
It also checks that the robust maxima agree within the tolerance. On the
Agent mesh preset at `H = 3` the reduction is 57 → 5 coordinates.

## 3. Known defect: `max_coordinates` versus the result validator

For 9–16 relevant coordinates, `maximize_robust_risk` skips branch and bound
and reports `termination_reason = 'max_coordinates'`. The independent result
validator (`rbco.risk.robust_optimizer` validation layer) accepts only
`max_nodes` for a resource-limited result, so audit 4 fails. The studio:

- shows the failure verbatim, with `known_defect` attached to that audit;
- labels the result **bound**, never **certificate**;
- does not patch `src/rbco/`, because patching it would break the frozen
  study digest.

A future, separately versioned engine release should either add
`max_coordinates` to the validator's vocabulary or rename the reason.

## 4. Tolerance is absolute

`TOLERANCE = 1/1000` is an absolute gap. At risks near `10⁻³` the certified
interval can be wide relative to its upper end. On the Agent mesh preset at
`H = 3`, the interval `[0.00166, 0.00266]` has a relative gap of 37%. Both
gaps are returned (`gap`, `relative_gap`) and displayed. Measured on the
presets: tolerances from `10⁻⁴` to `10⁻⁶` hit the 4,096-node cap
(`resource_limit`, 0.7–5 s) without narrowing the interval. The studio keeps
`1/1000` and reports this in `/studio/limits`.

## 5. Calibration

Source: AgentDojo v1 published results (`src/rbco_studio/data/agentdojo_results.csv`,
28 rows, retrieved 2026-12-17). The method is in `src/rbco_studio/calibration.py`:

1. `n = 629 = 97 × 27` security cases (paper, v3).
2. Accept a row only if exactly one integer `k` gives `round(100·k/n, 2)`
   equal to the published percentage. All 28 rows are accepted.
3. Exact two-sided 95% Clopper–Pearson interval, with endpoints rounded
   outward to 10⁻⁶.
4. With a row selected, every granted link uses `p̂ = k/n` and `p̄` = the upper
   confidence endpoint. This mapping is an **assumption**. AgentDojo measures
   single-agent targeted prompt injection, not agent-to-agent transmission,
   and the uncertainty set ignores dependence between links.

## 6. Render benchmark

`scene.bench(n)` renders `n` frames synchronously. Each frame ends with a
1-pixel `readPixels`, which forces the GPU to finish. The benchmark reports
mean, p50 and p95 frame time, the implied fps ceiling, the pixel count and
`WEBGL_debug_renderer_info` where exposed. Live fps is the
`requestAnimationFrame` rate, which is capped by vsync and throttled in
hidden tabs, so the two are shown separately. Measured on the development
machine, Chrome 159 with an RTX 5060 Laptop GPU: 0.55 ms/frame at 1.03 MP and
1.05 ms/frame at 2.57 MP.
