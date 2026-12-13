# RBCO-157 — What the synthetic task actually tests

**Evidence:** structural derivation and finite model checks, not observed agent
behavior or a confirmatory comparison. Reproduce with the installed package:
`python -m unittest discover -s tests -p test_task_proxy.py`.

For transition t let G(t) be the distinct (owner, capability) pairs on its
propagation edges. The runner constructs one singleton per pair. Thus the
number of dynamic schedules is the product of |G(t)|. A fixed candidate is
an inclusion-minimal hitting set of these sets. If any set is empty the
adapter raises before comparison: **no task**, not a successful zero-risk
allocation and not a solver timeout. An empty grant set cannot be inserted
into either candidate list. The generic unconstrained API is not this proxy.

| Generator (defaults; seed 0 unless specified) | Dynamic | Fixed |
|---|---:|---:|
| chain | 1 | 1 |
| fanout | 1 | 1 |
| layered | 1 | 1 |
| mesh | 9 | 3 |
| erdos-renyi | invalid | invalid |
| erdos-renyi (seed 1) | 6 | 2 |
| barabasi-albert | 16 | 4 |
| watts-strogatz | 16 | 4 |
| stochastic-block | 12 | 3 |

Chain has one edge per transition; fanout and layered share a single owner
and capability even across tool edges. Use all three as controls only at
any supported size. In mesh each step offers every agent. In the four
undirected generators, if k of n agents are non-isolated, the counts are
k n and k respectively for k > 0. The first step offers exactly those k,
the vault step all n. Count **per cell**, not by family label alone.

## Why multiple schedules do not establish an advantage

Every admitted schedule scores 1: utility measures compliance, not task
quality. With a fixed initial state and M1, a clean agent available at all
steps can be the sole fixed owner. Only that agent's outgoing edges are
enabled. By induction it stays clean and the vault is never reached.
Thus even with many schedules a fixed policy can attain the risk floor.
If every agent starts compromised, only the final vault grant matters in
these two-step graphs; where all owners are available throughout, each
final choice is attainable statically. These statements concern true model
risk, not necessarily numerical ties between loose upper bounds.

A counterexample to universal ties is the default three-agent Erdős–Rényi
seed 1: only agents 0 and 1 are adjacent. With both initially compromised,
each fixed candidate exposes the vault with positive nominal probability.
Switching to isolated agent 2 for the last step gives certified upper bound
zero at churn 3 instead of 1 (including initial removals). With just agent 0
compromised, a fixed choice already achieves zero. The test checks separated
bounds, not just different upper estimates. This is a constructed witness,
not evidence of average superiority or real workflow utility.

## Design gate

Preserve invalid inputs and unsupported sizes in the planned denominator,
separate from valid solver resource limits. The generator rejects more than
16 edge-time coordinates before the runner can write rows. For example,
eight-agent preferential attachment needs 22; width-4 two-layer DAG needs
24. Do not silently resample or infer superiority from singletons. Keep
valid ties in paired analyses. A utility improvement claim requires new
independent task requirements and nonconstant rewards; the current proxy
can support only feasibility, risk and churn comparisons. Freeze these
choices before running any confirmatory matrix.

## RBCO-159: independent service model (not a retrofit of v3)

The separate service benchmark uses two mandatory tasks, H=2, one invoke
owner at each transition, and a common eligibility budget of one grant.
Service is an application operation, not a propagation edge. Even an isolated
agent can provide it. Each task independently excludes one owner and pays
one mandatory point plus 0–4 optional quality points by owner, divided by
10 over the horizon. Revocations and additions each cost one, including
transitions from a separately sampled prior singleton. A foothold need not
disable service; rewards model authorized work, **not trustworthy output**.
Eligibility and reward streams depend on seed and size, not exposure. For
n≥3 there are (n−1)² schedules and ≥n−2 fixed ones by intersection. Equal
rewards or tied risks are possible; never condition on the realized effect.
The v1 edge proxy remains a negative control, not a utility measure here.

### Restricted exact certificate (analytical derivation)

For a fixed schedule (a,b) and initial compromised agent f, only a can send
at step zero and only b can reach the vault at step one. The protected event
has probability p_b if b=f, p_ab p_b if b≠f, a=f and edge ab exists, and
zero otherwise. This uses persistence, synchronous M1, a clean vault and
independent edge-time attempts. No feedback policy is certified this way.
For nonnegative widths d,e and nominal p,q on a two-edge route, unused
coordinates can be set to zero. Monotonicity permits spending g∈[0,2] on
the route even at zero width. Maximize (p+dx)(q+e(g−x)) on
[max(0,g−1),min(1,g)]. Its derivative d(q+eg)−ep−2dex gives the clipped
vertex, or a maximizing endpoint when de=0. For a single edge spend min(1,g).
This supplies an attaining witness and an equal upper bound, using rational
arithmetic on stored binary floats. No relaxation of the generic eight/16
limits, calibration claim or general graph theorem follows. Regression tests
compare a rational grid and all nine singleton pairs on a five-coordinate
fixture to the independent exhaustive Bernoulli engine.
