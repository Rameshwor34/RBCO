# When does changing a capability owner help? A two-service risk experiment

**Evaluation draft • synthetic only • not a submission.** Claims C1–C12 are
indexed in [the audit](CLAIMS_AUDIT.md). This draft reports a restricted
experiment rather than the full motivating platform.

## Abstract

We ask how much feasible service value is lost by requiring a fixed owner
when two tasks have different eligibility and quality. A direct formula
certifies each fixed schedule on a synchronous two-transition propagation
model with a known initial compromise. Across 800 generated inputs, allowing
changes increased the mean feasible net score from 0.572875 to 0.693125,
but increased mean changes from 1.4125 to 2.5700. The change in score is
nonnegative by construction; its magnitude and operational cost are the
outcomes of interest. A one-pass repair chose the same pair in 733 cases.
Seventy selected schedules exceeded the threshold under an out-of-set
probability shift. No deployed agents or external workflows were measured.

## I. Question and model [C1–C3]

The original task proxy tied service eligibility to outgoing exposure. All
valid choices earned identical utility. We instead draw a quality score for
each agent and task independently of exposure, exclude one agent per task,
and require exactly one eligible grant at each transition. Service quality
is an input, not observed completion. An authorized but compromised agent
can still earn points. With n agents the dynamic set contains (n−1)² ordered
pairs versus at least n−2 fixed pairs. The initial owner is drawn separately.
Let U be the sum of the two selected scores divided by ten, C the number of
unit grant changes including initial changes, and R the maximum modeled
vault compromise probability. The primary outcome is

**Y = 1[R ≤ 0.20] (U − 0.025 C).**

This metric discards all service value for a threshold miss; it is a design
choice, not an empirical damage function. We report components separately.

One known agent starts compromised and compromise persists. Only the selected
first agent can transmit in the first layer; only the second can reach the
vault in the last. Conditional independent edge attempts, fixed schedules,
a clean vault and horizon-wide nonnegative fractional edge deviations with
total at most one imply a zero, single-edge or two-edge product objective.
The latter reduces to a concave quadratic on the budget segment. The
[derivation](TASK_PROXY_AND_TOPOLOGY_AUDIT.md) gives the clipped maximizing
deviation. The stored rational witness attains both bounds. This is not
an evaluation of generic Bernstein solver speed. All dynamic instances
have a zero-risk pair: choose an eligible non-foothold at both times. The
first choice cannot propagate and the second cannot infect the vault.
Therefore 100% dynamic feasibility is a design property, not a safety discovery.

## II. Evaluation design [C4–C5]

We froze the [protocol](../development/CONFIRMATORY_EXPERIMENT_PLAN.md)
after a disjoint design pilot. Four random graph families, two sizes per
family (3–5 agents), and random or largest-degree initial compromise give
16 strata. The same 50 seed indices are reused within and across strata.
There are seven main methods and nine diagnostics per input. The six
comparators are fixed least-change, degree hardening, nominal optimization,
sampled tail-risk selection, fixed robust optimization and one-pass repair.
Only the fixed versus changing robust comparison isolates the feasible-set
restriction with identical assessment and objective. These counterparts are
not interchangeable with older CLI baselines. The feedback diagnostic uses
perfect observation and a reset budget; it has no fixed-schedule certificate.

We summarize equally sized strata descriptively. Inference uses seed-level
paired differences within strata, not individual simulation draws. For
96 contrasts we report exact conditional sign tests with Holm correction,
nominal paired t intervals and conservative bounded-mean intervals. The
latter two are marginal, not simultaneous. The sign null is direction
symmetry conditional on a difference, not equality of mean utility. Since
robust optimizes Y over the common candidate space, the null has little
scientific content: an infeasible competitor gets zero and a feasible one
cannot beat the maximizer. The intervals and tie rates are more informative.

## III. Results [C6–C9]

**Utility and switching.** Scores varied across admissible schedules on
780 inputs; the 20 constant cases remain. The robust policy changed owners
between tasks 476 times. Its 800 decisions met the common budget, versus
739 fixed robust decisions. Mean U was 0.757375 versus 0.652500. Mean
worst-case R was 0.011119 versus 0.038025; 717 dynamic selections had zero
risk. The fixed policy had fewer changes. Nominal selection achieved higher
raw U (0.778125) and beat robust on that component in 88 inputs, but only
697 nominal decisions met the common budget. See T1 and F3.

**Paired uncertainty.** Robust tied fixed robust on 365 inputs. Stratum
mean differences ranged from 0.078 to 0.203; ten were below the planning
scale of 0.10. All primary bounded intervals included zero even though
nominal t intervals excluded it. All 16 comparisons each against static,
degree and fixed robust rejected the conditional sign null after Holm;
none against nominal, sampled CVaR or greedy did. The latter differences
were sparse: greedy tied the score 753 times, including identical schedules
on 733 inputs. We cannot claim practical superiority to this heuristic.
F2 and T3 show marginal t results; both interval types, exact p-values and
effects are retained in the [full table](../../reports/service/paired.csv).

**Sensitivity and negative results.** No-fallback did not change decisions.
Removing the churn penalty increased U to 0.760375 but changes to 2.945.
With half the uncertainty budget, 32 decisions missed the common threshold.
Under an out-of-set increase of 0.10 beyond each upper endpoint, capped at
one, dynamic robust missed 70 thresholds versus 62 for fixed robust. Full
box selection reduced these failures to 27 at a lower mean U of 0.749875.
These are model calculations, not observed compromises (F1, T2).

**Simulation.** Nominal open-loop simulation produced 1,383 events in
409,600 draws versus 588 for feedback. The feedback calculation changes
both information and decision timing and uses a separate random stream.
The contrast is descriptive only, not a guarantee that replanning improves
security. The open-loop event simulation samples a Bernoulli variable at
its calculated probability; it is not an independent model validation (F4).

**Resources.** [C10] No row reached a resource limit. Median traced selection
was 0.396 ms and 2,976 peak Python bytes for robust versus 0.155 ms and
2,600 bytes for fixed robust (T4). These measurements exclude shared input,
assessment, logging and simulation, include tracing overhead, use fixed
order on one Linux environment, and do not characterize process RSS, GPU
speedup, Windows latency or large graphs.

## IV. Limitations [C10]

Task scores are uncalibrated, agents share one capability, graph and
probability generators reuse seeds, and the attacker is not adaptive. A
known foothold makes avoidance trivial; persistent compromise, independent
attempts and a two-layer graph preclude many correlated or delayed events.
Results condition on a chosen uncertainty set, not evidence that real
probabilities lie inside it. A different loss for threshold violations could
change rankings. The benchmark neither validates the general controller
nor demonstrates a scalable solver, intrinsic security of language models,
recursive feasibility, or priority over prior research.

## V. Reproducibility [C11–C12]

Run `python -I -S scripts/reproduce_service.py` on a clean checkout with
CPython 3.11.2. The archive includes the graph probabilities, rewards,
foothold, decisions, rational risks, deviations, simulated counts and host
measurements. Its manifest records the engine revision and hashes. The
command independently reruns deterministic computations with the same
implementation and compares canonical outputs. Timing and peak allocation
are checked against archived hashes, not reproduced measurements. Separate
checks verify witness attainment and first-order optimality. See the
[reproduction record](../development/SERVICE_REPRODUCTION.md) and
[full diagnostics](STATISTICAL_AND_ABLATION_ANALYSIS.md). Figures F1–F4 and
TeX fragments T1–T4 are in [the asset directory](../../reports/service/assets/).
The browser demo uses different controller logs. No Docker result is claimed.
