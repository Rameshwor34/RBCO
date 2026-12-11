# Experiment breadth and storage proposal

**Status:** Draft for review. This document proposes a confirmatory design and
storage budget; it does not authorize implementation of gated methods or bulk
experiment output.

## Recommendation

Retain all five synthetic topology families, all five attacker strategies,
the seven target method slots, and 30 seed-level replicates. Reduce the five
diagram scale points to two explicitly specified sizes. Include the three
named public workflow traces without treating repeated simulation seeds as
independent traces. Store compact per-seed results for every planned cell and
full event-time replays for one predeclared seed per stratum.

The proposed target is 13,650 method-run rows before any precision-driven
seed extension:

| Evidence stratum | Factor product | Planned method-run rows |
|---|---:|---:|
| Synthetic | 5 topologies × 5 attackers × 2 sizes × 30 seeds × 7 methods | 10,500 |
| Public workflow traces | 3 traces × 5 attackers × 30 seeds × 7 methods | 3,150 |
| **Total** |  | **13,650** |

This retains broader topology and attacker coverage than Diagram 04's
4 × 3 grid while removing three of its five scale points. The added workflow
trace cells bring the proposed total above the diagram's 12,600 synthetic
method runs. The diagram is target guidance, not a measured storage estimate.

## Proposed scale cut

Keep the current generator defaults as the lower size and double the node
count or layer width for the upper size. Preserve all other family parameters
and the horizon across both sizes.

| Topology | Lower size | Upper size | Parameters held fixed |
|---|---|---|---|
| Erdős–Rényi | 3 nodes | 6 nodes | Pair probability 40% |
| Barabási–Albert | 4 nodes | 8 nodes | One attachment edge per new node |
| Watts–Strogatz | 4 nodes | 8 nodes | 2 neighbors; rewiring 10% |
| Stochastic block | 4 nodes, 2 groups | 8 nodes, 2 groups | Within 60%; across 20% |
| Layered DAG | Width 2, 2 layers | Width 4, 2 layers | Same ownership and layer construction |

These values are concrete candidates based on the current generator defaults,
not evidence of scale validation. In particular, the default eight-coordinate
branch-and-bound limit is an operating limit, not a correctness cutoff. Keep
that limit unchanged. For every method/size cell, retain its actual result
status and certificate gap; label resource-limited or unavailable results
honestly, and do not describe an uncertified search as exact. The upper size
may expose that the current solver cannot complete a comparison at that
scale.

The seven method slots represent the six named baselines and the proposed
method in the brief. B4 and B5 remain `NOT IMPLEMENTED` until their separate
gate is lifted. Do not replace them with another method or count their rows
as results. The current runner also does not yet execute this entire matrix
as one configuration; a matrix orchestrator and the gated method work require
separate authorization.

## Seeds and 95% intervals

Use seeds 0–29 as the initial 30 replicates in every synthetic
topology × attacker × size stratum. Reuse each replicate's scenario and
propagation randomness across methods so method comparisons are paired. Keep
scenario, attacker, and Monte Carlo random streams identifiable in the run
manifest; store a separate result row for every seed and method.

Thirty seeds are a starting design, not an automatic sample-size proof. Before
freezing confirmatory seeds, run a separately labeled pilot and set a
smallest decision-relevant paired risk difference and a target 95% interval
half-width. Estimate the paired-difference variance from that pilot and
calculate the required `n` using the finite-sample t critical value, with a
minimum of 30. If the requirement exceeds 30, extend in predeclared batches of
10 up to 50 seeds and recompute the storage projection. If 50 seeds do not
meet the precision target, stop for a design decision rather than thinning
topology or attacker coverage silently.

For confirmatory reporting, calculate intervals within each
topology × attacker × size stratum from the seed-level paired differences.
Use a paired t interval only when its assumptions are defensible; otherwise
use a prespecified paired bootstrap and report its resampling settings.
Report strata separately and disclose multiplicity handling. Validate the
chosen procedure's coverage in a separate simulation study before presenting
coverage as established. The current bootstrap intervals and asymptotic
signed-rank p-values remain nominal estimates; neither they nor this proposal
provide a finite-sample guarantee.

For the three public traces, report each trace separately. Thirty randomized
simulation replicates can quantify variation conditional on one trace, but
they do not turn three traces into 30 independent workflows or establish
generalization to a workflow population.

## Replay and stored evidence resolution

- Keep one checksummed copy of each source workflow trace at its native event
  timestamps; reference it by content hash from every run manifest.
- Share generated topology and scenario tensors across methods using a
  content-addressed key. Do not duplicate identical inputs for each method.
- Keep per-seed method outcomes, trial/success sufficient statistics, seeds,
  solver details, evidence-class labels, certificate files, and provenance
  for all planned rows. Regenerate Monte Carlo draws from recorded seeds
  instead of storing every Bernoulli draw.
- Bind each result to the run manifest's configuration hash, seed list,
  repository commit, package and in-package solver identifiers, Python
  interpreter, host/hardware probe, and source-asset hashes.
- Store full event-time replay streams for one predeclared seed per synthetic
  topology × attacker × size stratum and per trace × attacker stratum: 50
  synthetic and 15 trace replays. Preserve every model transition and
  state-changing event in those streams. Use lossless event deltas with a
  full-state checkpoint every 100 transitions; render video and denser UI
  frames on demand rather than storing them as evidence.
- Label replays as illustrations. Statistical tables use all seed-level
  results, not the selected replay subset.

Keep evidence classes separate in both the schema and reports: formal
guarantee, analytical bound, simulation estimate, and observed result. A
simulation performed on a public trace is still a simulation estimate
conditional on that trace; it is not an observed compromise result.

## Proposed 46 GB allocation

The following allocation follows Diagram 07 and totals 46 decimal GB, within
the user's 40–50 GB target. These are bucket ceilings for planning, not
measured artifact sizes; unused capacity should remain unused.

| Stored content | Budget |
|---|---:|
| Scenario tensors and serialized chunks | 14 GB |
| Checksummed source datasets and workflow traces | 8 GB |
| Local model files and embeddings, only if needed for reproduction | 6 GB |
| Synthetic topology corpus | 6 GB |
| Per-seed results and logs | 5 GB |
| Container images and UI assets | 3 GB |
| Event-time replays, figures, and derived media | 3 GB |
| Certificates and append-only ledger | 1 GB |
| **Planned total** | **46 GB** |

The PDF's 80–110 GB figure remains a planning estimate, not a minimum or
acceptance threshold. The hard ceiling remains 120 GB; it is not a target to
fill.

## Measurement and stop rule

The existing storage pilot measured summary CSV and manifest bytes, not a
serialized scenario corpus, and its cached-source and pilot-approximation
labels remain attached. It cannot validate this budget. Before any bulk
output, measure a representative serialized chunk for both size tiers and
all five topologies, including shared-input deduplication, per-seed outputs,
certificate/log payloads, and the proposed replay format. Extrapolate each
budget bucket from measured bytes and the exact matrix counts above.

The target projection must land in 40–50 GB. Apply the existing stop rule
against the 45 GB planning point: a deviation greater than 40% requires a
stop and escalation decision before bulk output. A projection above 50 GB
also requires a scope/storage decision even if it is within that wider stop
band. Do not use the 120 GB hard ceiling to waive either stop.

Before confirmatory runs, review and freeze the matrix, seed/precision plan,
and measured storage projection. Keep bulk generation, WP3 changes, B4/B5
implementation, and gated UI work behind their existing approvals.
