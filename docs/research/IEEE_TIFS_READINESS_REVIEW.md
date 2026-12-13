# IEEE TIFS readiness review — do not submit this version

**Decision:** retain as a reproducible small-instance research artifact.
The current evidence does not justify a general security claim for deployed
LLM agents. This is an internal assessment, not a prediction of peer review
or a check against current venue formatting requirements.

## Likely reviewer objections, in order of scientific importance

1. **Is feasibility engineered into the example?** Yes. A single known
   compromised owner cannot prevent a clean choice at either step. Of 800
   selected pairs, 717 have zero risk. The two-step analytical shortcut is
   useful for testing, but cannot establish effectiveness of the general
   algorithm. Keep this family as a sanity check. Add workloads whose
   service constraints sometimes require exposure, and report the full
   distribution of feasible, infeasible and uncertified instances without
   filtering on the proposed method's results.
2. **Is the primary contrast tautological?** Its direction is: the robust
   candidate set contains the fixed set and maximizes the evaluation score.
   An exact sign test cannot turn nesting into a scientific discovery. The
   magnitude and cost can still be reported. A future primary endpoint should
   be held-out service loss under a separately calibrated evaluation model,
   including the cost of refusing or delaying work. Compare against the best
   feasible static and greedy policies with identical information and budgets.
3. **Does the model predict compromise or task success?** Not established.
   Random quality scores and edge probabilities are not empirical estimates.
   Require rights-cleared workflow traces with stable identifiers, timestamps,
   task outcomes and independently labeled security outcomes. Separate tuning
   and evaluation by workflow, not by repeated draws from the same workflow.
   Report calibration curves, uncertainty-set inclusion and failures on held-out
   workflows. Document consent, redaction, retention and release constraints.
   Do not call simulated trace outcomes observed security incidents.
4. **Is the certificate protecting the online system?** No. It applies to a
   fixed plan, clean vault, one known foothold, persistent synchronous M1,
   and the specified deviation set. Feedback resets its budget after perfect
   observation. A defensible extension requires conditioning on observations,
   allocating remaining risk across histories or a policy-level bound, and
   explicit handling of unverified fallback. Check that bound by exhaustive
   small policy trees; otherwise keep online results simulation-only.
5. **Does the uncertainty set matter?** It changes decisions, but the stress
   result is negative: 70 dynamic vs 62 fixed failures. Report this prominently.
   Add sensitivity to correlated attempts, delayed detection and systematic
   calibration error. Avoid selecting a radius on the final evaluation set.
6. **Is there evidence of scale?** No. Three to five agents and two steps
   do not test generic exponential search. The service oracle checks O(n²)
   candidate pairs with constant-size routes, ignoring rational bit costs;
   it bypasses the generic Bernstein search. Report time, RSS, certificate
   gap and limit rates across horizon, sparsity, candidate count and uncertainty
   dimension on a separate scaling grid. Compare a scalable conservative
   approximation with the exact oracle on overlapping sizes. GPU work is
   justified only by end-to-end measurements including transfers and precision.
7. **Are the statistics robust?** The 50 seeds per stratum are not 800
   independent workflows. Fixed ordering biases small timing differences.
   The bounded intervals include zero for all primary strata; sign tests do
   not address mean gain. No adjusted rejection against greedy, nominal or
   sample-CVaR is not equivalence. Use an independent evaluation loss, design
   for precision under ties, randomize timing order, and predeclare a practical
   equivalence margin before any equivalence test.
8. **Is the contribution novel?** The current contribution is an auditable
   implementation and a restricted analytical check, not a demonstrated
   first result. The historical review is a search lead, not full-text proof.
   Compare directly to attack-graph risk analysis, capability enforcement,
   chance-constrained planning and robust optimization on the same assumptions.
   Require opened sources and precise passages for every comparative sentence.
   If a reduction to a known formulation suffices, present it as application
   engineering rather than new optimization theory.

## Editorial disposition

**Keep:** derivation and counterexamples, task audit, all ties and misses,
the stress and cost tables, the frozen protocol, verifier and reproducibility
package. **Move to supplement:** UI screenshots, deployment and individual
seed diagnostics. **Drop:** large-scale or real-agent language, GPU claims,
MILP or belief-state claims, universal safety, statistical superiority,
acceptance forecasts and any data-volume target as a quality metric.

## Release versus submission

The [claims register](CLAIMS_AUDIT.md) and [evaluation](RBCO_MANUSCRIPT_DRAFT.md)
are review artifacts. The clean replay is an internal engineering check, not
external replication. Hosted Linux Docker verification subsequently passed (RBCO-169);
it does not resolve the scientific objections. Before a submission,
require the independent evaluation and calibration above, an updated
source-grounded comparison, review of the conditional proof, a new frozen
analysis, external artifact reproduction, and a separate venue/ethics check.
No submission, release or publication was performed.
