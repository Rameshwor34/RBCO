# Service-v2 freeze — RBCO-160, before seeds 3000–3049

This is an internal Git freeze, not independent registration. It replaces the
unexecutable storage proposal by explicit permission. No outcome-dependent
extensions or omissions. The estimand is the distribution over generator
seeds, conditional on a family, size and known initial foothold rule. This
is a new restricted synthetic study, **not** the legacy v3 comparison, PDF
MILP or public workflows. No cross-stratum independence assumption.

## Inputs, denominator, provenance

`configs/confirmatory_plan.json` gives exact cells: ER, BA and two-group
SBM at 3/4 agents, WS at 4/5; generator defaults, including ER 40%, BA one
attachment, SBM 60/20%, WS two neighbours and 10% rewiring. One random or
maximum first-layer outdegree foothold (lowest index tie). H=2. Each of 16
strata has 50 paired seeds: 800 inputs, 5,600 primary method rows plus
7,200 diagnostics. No held-out seed was used in the pilot. The graph and
probabilities use the existing same-seed generator (possible dependence);
service-v2, foothold, cvar, event and feedback use separate string-prefixed
Python Random streams as in the frozen source. Same service and random
foothold across families of equal size. Scenarios are not observed incidents.

Keep empty ER topologies: service eligibility is independent. Keep ties,
abstentions, fallback and unsupported rows in denominators. A generator limit
or MemoryError is resource-limited; store all method slots and flag incomplete
strata, suppress tests for incomplete pairs. Unexpected exceptions stop, never
replace seeds. No trimming. Chain/fanout/layered legacy controls and generic
v3 are regression tests only. Mesh excluded as outside the four random graph
families. No trace adapters, greedy-adaptive or lateral threat processes;
no claim about them. Upper sizes deliberately chosen so even complete ER/SBM
have ≤16 coordinates. General search caps unchanged. CPU only.

## Policies and evidence

Use the independent service construction and restricted proof in
`docs/research/TASK_PROXY_AND_TOPOLOGY_AUDIT.md`. Evaluate every returned
open-loop pair under common gamma=1, rho=1/5 and lambda=1/40. Normalized
reward U, unit additions plus removals C. Minimize positive risk excess,
then maximize U−lambda C, then lower selection risk, then lexicographic pair.
Positive minimum excess means fallback, not certification of feasibility.

1. static: minimum-change fixed eligible owner, then smallest pair.
2. degree-hardening: least sum of first-layer outdegrees, churn then pair.
3. nominal: enumerate at zero deviations.
4. sample-cvar: empirical upper 10% mean of 40 path probabilities, uniform
   simplex deviations including slack via normalized exponentials. This is
   scenario risk, not CVaR of sampled binary losses.
5. fixed-robust: robust enumeration restricted to a=b.
6. greedy: best unconstrained net pair, then best feasible-ranked repair
   changing at most one step. Not a global search guarantee.
7. robust: enumerate all eligible pairs using exact common budget risk.

These are task-aware counterparts, not aliases of the old registry. Fixed
candidates are a subset, so feasible net dominance over fixed-robust is
structural. Measure its size, **not discovery of optimizer superiority**.
The same selection objective favors robust by design; report raw utility,
churn, violations and computational burden as well.

Secondary one-at-a-time selection variants: churn weights 0 and 0.10,
gamma 0.5 and 2 (full route box), rho 0.1 and 0.3, abstain instead of
fallback, constant reward with the same eligibility, and nominal simulation
of replan. Replan executes the first robust grant, observes the full state,
then minimizes conditional one-step excess at reset rho, net cost, risk,
index in that order. Store the initial plan and state-to-action map. Compare
its nominal frequency to open-loop simulation only; no feedback certificate.
Stress: for each used edge set true p=min(1,upper+0.10), not a new bound.
Report stress threshold failures, nominal risk, simulated frequency, and
certified risk separately. 512 coupled inverse-CDF nominal event draws per
open-loop schedule; feedback uses independent transition draws. No trial is
a new seed. Time and tracemalloc peak cover selection including policy
construction, excluding input, assessment, simulation and IO. Fixed order,
no warm-up correction; not RSS, no GPU or Windows performance inference.

## Statistics and pilot

Primary score Y=1[R≤0.2](U−0.025 C), abstention zero. In [0,1] since
U≥0.2 and C≤4. Primary contrast robust minus fixed-robust. In every stratum
compare robust to each of six baselines using the same Y. Two-sided exact
sign test conditional on nonzero differences (all ties p=1), Holm across
all 96 comparisons at 0.05. Null: equal direction probabilities, not mean
zero. Report win/tie/loss, paired standardized mean (undefined if zero SD),
midrank signed rank-biserial (undefined with no nonzeros). Report marginal
paired t intervals for means as nominal, potentially poor with spikes;
also 95% Hoeffding intervals for independent bounded seed differences in
[-1,1], clipped to support. Neither interval is simultaneous. All diagnostics
are descriptive without extra hypothesis testing. Report separately, never
use pooled seeds as independent evidence. No claim of generalization past
this seed mechanism. Rounding only at presentation (Y differences rounded
to 6 decimals before comparisons, exact on the score lattice).

Design pilot `python scripts/service_pilot.py`, seeds 2000–2011, all 16
strata. Observed maximum paired SD 0.2808; maximum projected t half-widths
0.1048, 0.0898, 0.0798 at n=30,40,50. Choose 50 for a planning half-width
0.08 vs decision scale 0.10 (one reward point). Target set after pilot,
not guaranteed precision or power. Largest observed compact JSON cell
7,368 bytes including inputs, witnesses and policy, giving 5,894,400 bytes
at 800 such cells before manifests/filesystem overhead; reserve 25 MB for
raw local records. This is a planning estimate, not a bound. Compact study
replaces the bulk storage target, no external data or dummy padding.
