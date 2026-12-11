# RBCO Propagation Model Specification

**Project:** Risk-Bounded Capability Reallocation for Stateful LLM-Agent Networks under Uncertain Compromise Propagation

**Document status:** Formal specification — version 1.0

**Implementation status:** Fixed-tensor risk evaluation, exact polynomial construction, and small-instance certified robust-risk search are implemented; robust allocation optimization is not.

**Validation status:** Every claim in the implemented sections is exercised by the repository test suite, which runs with `python -m unittest discover -s tests` from an editable install. The milestone ledger records the test count at each stage; see the robust-optimization design record for the audit's specific commands and limits.

**Source alignment:** This repository document expands and formalizes parts
of the supplied two-page brief. Its local section numbering, including
Sections 20–21, is not PDF section numbering. The PDF-to-repository mapping
and the source-verified proof review are in
`docs/reference/SPECIFICATION_GAP_MAP.md` and
`docs/research/WP1_PROOF_OBLIGATION_REVIEW.md`.

---

## 1. Purpose and scope

This document defines the initial stochastic compromise-propagation model used by RBCO.

The model represents a stateful network of agents, tools, APIs, memory systems, databases, and protected resources. Capability allocations determine which propagation edges are enabled. Compromise can persist over time and propagate through multiple active incoming edges.

The model is intended to support:

- Reproducible finite-horizon compromise simulation.
- Capability-dependent attack propagation.
- Multiple-neighbour propagation.
- Uncertain edge-propagation probabilities.
- Risk-aware capability allocation.
- Independent analytical and simulation-based validation.

This document specifies model semantics and summarizes current implementation boundaries. It does not claim that its assumptions describe every real-world agent system or that probability calibration is valid. The robust-risk search only supports the exact polynomial it is given and makes an optimality claim only when its verified rational bounds justify that claim.

## 2. Version-one modelling assumptions

The initial model uses the following assumptions.

1. Time is discrete, with steps indexed by \(t=0,\ldots,H\).
2. The network is directed.
3. Propagation occurs only along explicitly defined propagation edges.
4. Each propagation edge has one required capability grant.
5. A propagation attempt is possible only when its source is compromised and its required capability is allocated.
6. Compromise is persistent during the simulated horizon.
7. All propagation attempts during a transition use the compromise state at the beginning of that transition.
8. Conditional on the current state, allocation, and probability parameters, attempts on distinct active edges are independent.
9. Multiple compromised neighbours can independently attempt to compromise the same target.
10. Propagation probabilities belong to a specified admissible uncertainty set.

These assumptions define a tractable initial model. Correlated attacks, adaptive probability selection, capability-forging attacks, host-level exploitation, and recovery are not included in version one.

## 3. Typed network representation

At time \(t\), define the directed network:

\[
G_t=(V,E_t,\tau_V,\tau_E)
\]

where:

- \(V\) is the set of network entities.
- \(E_t\) is the set of directed edges at time \(t\).
- \(\tau_V\) assigns a type to each node.
- \(\tau_E\) assigns a type to each edge.

### 3.1 Node types

The initial node-type vocabulary is:

| Type | Meaning |
|---|---|
| agent | Autonomous or semi-autonomous LLM agent |
| tool | Executable tool available to an agent |
| api | External or internal API |
| memory | Persistent or temporary agent memory |
| database | Structured or unstructured data store |
| protected_resource | Resource whose compromise contributes to security risk |

A node has a stable identifier and a type. Additional attributes may describe ownership, criticality, trust level, and operational metadata.

Not every node must be compromise-eligible. The implementation must explicitly identify the set of compromise-eligible nodes.

### 3.2 Edge types

The network may contain:

- access edges,
- dependency edges,
- propagation edges.

Only propagation edges participate directly in the stochastic compromise-transition equation.

Access and dependency edges describe system relationships. They must not automatically be interpreted as evidence of compromise propagation.

Each propagation edge \(e\) contains:

- a unique edge identifier,
- source node \(s(e)\),
- target node \(d(e)\),
- required capability identifier \(c(e)\),
- capability-owning agent \(o(e)\),
- a propagation probability parameter \(p_{e,t}\).

The capability-owning agent must be explicitly defined. It need not be inferred from node ordering or graph structure.

## 4. Capability allocation

Let:

\[
x_{i,c,t}\in\{0,1\}
\]

represent whether capability \(c\) is granted to agent \(i\) at time \(t\).

For a propagation edge \(e\), define its capability gate:

\[
a_{e,t}=x_{o(e),c(e),t}
\]

Thus:

\[
a_{e,t}=
\begin{cases}
1 & \text{if the required capability is granted}\\
0 & \text{otherwise}
\end{cases}
\]

An edge is active for propagation only if its capability gate is enabled.

This version uses one required capability per propagation edge. Future versions may support multiple required grants, policy expressions, contextual conditions, or more general authorization predicates.

Capability allocation is distinct from compromise state. Granting a capability does not itself imply that its owner is compromised.

## 5. Compromise state

For each compromise-eligible node \(v\), define:

\[
z_{v,t}\in\{0,1\}
\]

where:

- \(z_{v,t}=1\): node \(v\) is compromised at time \(t\).
- \(z_{v,t}=0\): node \(v\) is not compromised at time \(t\).

The initial compromise state is:

\[
z_{v,0}\in\{0,1\}
\]

Initial footholds are supplied by the scenario configuration.

The initial model assumes persistent compromise:

\[
z_{v,t+1}\geq z_{v,t}
\]

Once compromised, a node remains compromised throughout the simulated horizon.

Recovery, remediation, and compromise-state reset are outside the version-one model.

## 6. Stochastic propagation dynamics

For each propagation edge \(e\), define:

\[
Y_{e,t}\sim\operatorname{Bernoulli}(p_{e,t})
\]

where \(Y_{e,t}=1\) represents a successful propagation attempt.

An edge can produce a successful attempt only when:

1. Its source is compromised at time \(t\).
2. Its capability gate is enabled at time \(t\).
3. Its stochastic attempt succeeds.

The effective edge-attempt indicator is:

\[
A_{e,t}=z_{s(e),t}\,a_{e,t}\,Y_{e,t}
\]

The target of an edge becomes compromised at the next time step if it is already compromised or at least one incoming active edge succeeds.

For each eligible node \(j\):

\[
z_{j,t+1}
=
z_{j,t}
\lor
\left(
\bigvee_{e:d(e)=j} A_{e,t}
\right)
\]

The Boolean expression is the definitive state-transition rule.

### 6.1 Multiple-neighbour probability

Let \(\operatorname{In}(j)\) denote the incoming propagation edges of node \(j\).

Conditional on the current compromise state, allocation, and edge probabilities, the probability of at least one successful incoming attempt is:

\[
q_{j,t}
=
1-
\prod_{e\in\operatorname{In}(j)}
\left(
1-z_{s(e),t}a_{e,t}p_{e,t}
\right)
\]

Therefore, the conditional probability that node \(j\) is compromised at the next step is:

\[
\Pr(z_{j,t+1}=1\mid z_t,x_t,p_t)
=
z_{j,t}+(1-z_{j,t})q_{j,t}
\]

This expression handles multiple compromised neighbours without treating their attempts as mutually exclusive.

The product formula relies on conditional independence of distinct edge attempts. It must not be used unchanged if the implementation introduces correlated attack attempts.

### 6.2 No incoming active attempts

If node \(j\) has no incoming active attempts, then:

\[
q_{j,t}=0
\]

If it is already compromised, persistence keeps it compromised. Otherwise, it remains uncompromised during that transition.

## 7. Synchronous transition semantics

All propagation attempts in transition \(t\rightarrow t+1\) use the same beginning-of-transition state \(z_t\).

Newly compromised nodes cannot propagate further until the next transition.

For example, consider:

\[
A\rightarrow B\rightarrow C
\]

If only \(A\) is compromised at time \(t\), then:

- During transition \(t\rightarrow t+1\), \(A\) may compromise \(B\).
- \(B\) cannot compromise \(C\) during that same transition.
- During transition \(t+1\rightarrow t+2\), compromised \(B\) may compromise \(C\).

This rule prevents accidental within-step cascading and makes the temporal semantics reproducible.

The implementation must use an immutable snapshot of the previous state when calculating each transition.

## 8. Finite-horizon protected-resource risk

Let \(K\subseteq V\) be the set of protected resources.

For the v1 evaluator, every member of the protected set K must be a
stable node identity that occurs at least once in the graph sequence,
has node type `protected_resource`, and is explicitly
compromise-eligible. A protected identifier that is missing, has a
different node type, or is not compromise-eligible is an invalid
scenario and must be rejected during validation; it must not be
silently interpreted as a zero-risk protected resource. If a valid
protected identity temporarily disappears from a snapshot, its
compromise state remains persistent under the temporal identity rules.

Define the horizon compromise event:

\[
\mathcal{E}_H
=
\left\{
\exists v\in K,\ \exists t\in\{0,\ldots,H\}:
z_{v,t}=1
\right\}
\]

For a fixed capability-allocation policy \(x\) and fixed propagation-probability model \(P\), define:

\[
R_H(x,P)=\Pr_P(\mathcal{E}_H\mid x)
\]

This is the probability that at least one protected resource is compromised at some point during the specified horizon.

Important distinctions:

- This is a probability of a horizon-wide event, not a per-step probability.
- It is not the expected number of compromised nodes.
- It is not the expected number of successful propagation attempts.
- It is not a direct measure of operational task utility.
- A protected-resource compromise at time zero must be included in the event.

If the initial scenario already compromises a protected resource, its horizon risk is one for that scenario.

## 9. Uncertain propagation probabilities

In practice, propagation probabilities may not be known exactly.

Let:

\[
p=(p_{e,t})_{e,t}
\]

be the collection of propagation probabilities over the relevant edges and time steps.

Let:

\[
\mathcal{P}
\]

be a nonempty admissible uncertainty set containing valid probability tensors.

At minimum:

\[
0\leq p_{e,t}\leq 1
\]

for every edge and time step.

The robust finite-horizon risk is:

\[
R_H^{\mathrm{rob}}(x)
=
\sup_{p\in\mathcal{P}} R_H(x,p)
\]

The robust risk constraint is:

\[
R_H^{\mathrm{rob}}(x)\leq\Gamma
\]

where \(\Gamma\in[0,1]\) is the specified risk tolerance.

The uncertainty set must be documented and justified by its calibration procedure. It must not be treated as an automatically valid representation of real-world uncertainty.

### 9.1 Initial uncertainty-set family

The research may investigate:

- interval or box uncertainty,
- budgeted uncertainty,
- scenario-based uncertainty,
- data-calibrated uncertainty sets.

The selected uncertainty-set family, calibration procedure, dependence assumptions, and sensitivity parameters must be recorded in experiment metadata.

### 9.2 Version-one interpretation

For the initial implementation, the uncertainty set is interpreted as a set of admissible probability tensors fixed over a simulated horizon.

An adversary selects an admissible tensor when evaluating worst-case risk.

Adaptive adversarial probability selection based on the evolving compromise state is a separate extension. It requires an explicit dynamic uncertainty model and must not be silently assumed.

## 10. Capability reallocation objective

The propagation model is one component of the larger RBCO optimization problem.

A general finite-horizon allocation objective may be written as:

\[
\max_x
\quad
U(x)-\lambda C(x)
\]

subject to:

\[
R_H^{\mathrm{rob}}(x)\leq\Gamma
\]

where:

- \(U(x)\) represents task utility under allocation \(x\).
- \(C(x)\) represents capability reconfiguration cost.
- \(\lambda\geq0\) controls the utility-versus-reconfiguration trade-off.
- \(\Gamma\) is the maximum permitted robust risk.

The precise utility, cost, operational constraints, and optimization formulation require their own specification.

This document does not assert that the robust risk constraint can already be solved exactly or efficiently for arbitrary networks.

## 11. Reference validation requirements

The implementation must be tested against independent reference calculations.

### 11.1 Deterministic boundary tests

Required cases include:

- zero propagation probability,
- certain propagation probability,
- disabled capability gate,
- uncompromised source,
- already-compromised target,
- no incoming propagation edges,
- persistent compromise.

### 11.2 Multiple-neighbour analytical test

For two independently attempting incoming edges with probabilities \(p_1\) and \(p_2\), both active and both sourced by compromised nodes:

\[
q=1-(1-p_1)(1-p_2)
\]

The implementation must agree with this reference within floating-point tolerance.

### 11.3 Synchronous chain test

For the chain:

\[
A\rightarrow B\rightarrow C
\]

with \(A\) initially compromised and edge probabilities \(p_{AB}\) and \(p_{BC}\):

\[
\Pr(B\text{ compromised at }t=1)=p_{AB}
\]

\[
\Pr(C\text{ compromised at }t=1)=0
\]

\[
\Pr(C\text{ compromised at }t=2)=p_{AB}p_{BC}
\]

This test assumes no other incoming edges or initial footholds.

### 11.4 Small-network exact reference

For sufficiently small networks, enumerate possible edge-attempt outcomes and calculate the exact horizon-event probability.

Compare the simulator and any risk estimator against this reference.

The exact reference implementation must be independent of the production transition implementation to reduce shared-bug risk.

### 11.5 Monte Carlo validation

Monte Carlo estimates must record:

- random seed,
- trial count,
- network configuration,
- capability allocation,
- probability parameters,
- estimated event probability,
- uncertainty interval or standard error,
- software and model version.

A tolerance check against a reference value is a test, not by itself a formal risk guarantee.

## 12. Reproducibility requirements

Every experiment must make it possible to recover:

- graph structure and node types,
- edge identifiers and required capabilities,
- capability allocation history,
- initial compromise state,
- propagation-probability configuration,
- uncertainty-set configuration,
- horizon length,
- random seed,
- simulation parameters,
- model version,
- source revision,
- experiment identifier.

Randomness must be managed explicitly. Unrelated experiments should not depend on accidental global random-number-generator state.

## 13. Version-one exclusions

The following are not included in the initial model:

- recovery and remediation dynamics,
- correlated edge-attempt outcomes,
- capability forgery,
- host-level exploits,
- arbitrary code execution outside represented graph edges,
- continuous-time propagation,
- adaptive adversarial probability selection,
- endogenous attacker learning,
- multi-stage exploit prerequisites,
- endogenous capability creation,
- formal guarantees for arbitrary uncertainty sets.

These exclusions must be revisited during model extensions and sensitivity analysis.

## 14. Evidence and claim discipline

RBCO will distinguish four types of evidence:

1. **Formal guarantee:** A mathematically established statement under explicitly stated assumptions.
2. **Analytical result:** A derived expression or bound whose assumptions are documented.
3. **Simulation estimate:** An estimate obtained through stochastic experiments.
4. **Observed result:** An empirical measurement from a specified dataset or experiment.

A successful unit test does not establish a formal guarantee.

A small synthetic graph does not establish scalability to large networks.

A risk bound is only as defensible as its mathematical derivation and assumptions.

No publication, novelty, security, or performance claim should be made solely because the implementation passes its own tests.

## 15. Implementation sequence

The planned implementation sequence is:

1. Define typed graph and propagation-edge data structures.
2. Define and validate capability-allocation representations.
3. Implement a transparent scalar reference transition.
4. Implement an optimized vectorized transition.
5. Test equivalence between scalar and vectorized transitions.
6. Implement multi-step simulation with explicit random-number generators.
7. Implement independent small-network exact risk enumeration.
8. Implement Monte Carlo horizon-risk estimation.
9. Introduce uncertainty-set representations.
10. Implement robust risk evaluation and independently validate it.
11. Integrate the risk engine with capability reallocation.

Each stage must have tests and documented assumptions before the next stage is treated as complete.

---


## 16. Temporal stochastic-process semantics

The independence assumptions in Section 2 and Section 6.1 apply across both edges and time steps.

For a fixed probability tensor \(p=(p_{e,t})_{e,t}\), define the collection of edge-attempt variables:

\[
\mathcal{Y}=\{Y_{e,t}:e\in E_{\mathrm{prop}},\ t=0,\ldots,H-1\}
\]

Version one assumes that all distinct variables in this collection are mutually independent conditional on the fixed probability tensor and the scenario configuration.

Each variable follows:

\[
Y_{e,t}\mid p
\sim \operatorname{Bernoulli}(p_{e,t})
\]

In particular, repeated attempts on the same edge at different time steps are independent conditional on the fixed probability tensor.

This is a modelling assumption. It does not assert that real attacks are necessarily temporally independent.

### 16.1 Consequence for multi-step propagation

For a chain:

\[
A\rightarrow B\rightarrow C
\]

with \(A\) initially compromised, no other incoming edges, and fixed probabilities \(p_{AB}\) and \(p_{BC}\), the chain probability is:

\[
\Pr(C\text{ compromised at }t=2)
=
p_{AB}p_{BC}
\]

This follows because the successful attempt on \(A\rightarrow B\) and the subsequent attempt on \(B\rightarrow C\) are independent under the version-one stochastic assumptions.

If temporal dependence is introduced, the correct expression becomes:

\[
\Pr(Y_{AB,0}=1,\ Y_{BC,1}=1)
\]

which cannot generally be replaced by the product of marginal probabilities.

### 16.2 Scope of the uncertainty realization

For robust-risk evaluation, the adversary selects one admissible probability tensor:

\[
p\in\mathcal{P}
\]

for the horizon evaluation.

The selected tensor remains fixed during that simulated horizon. Random edge attempts are then sampled conditional on that tensor.

This separates:

- uncertainty about the propagation-probability parameters;
- stochastic variation in individual propagation attempts.

The version-one robust objective is therefore:

\[
R_H^{\mathrm{rob}}(x)
=
\sup_{p\in\mathcal{P}}
\Pr_p(\mathcal{E}_H\mid x)
\]

It does not represent an adversary that observes every realized transition and adaptively changes future probabilities.

An adaptive adversary would require a separate dynamic model specifying its information, decision timing, admissible actions, and probability-selection constraints.

## 17. Graph and capability-reference validation

The implementation must reject malformed network configurations before simulation.

### 17.1 Node validation

Every node must have:

- a nonempty stable identifier;
- exactly one recognized node type;
- an explicit compromise-eligibility designation;
- any required ownership or authorization metadata.

Node identifiers must be unique within a graph configuration.

Every propagation-edge source and target must reference an existing node.

Both endpoints must be represented in the compromise-state model used by the transition engine.

### 17.2 Propagation-edge validation

Every propagation edge must have:

- a unique edge identifier;
- a valid source-node identifier;
- a valid target-node identifier;
- a valid capability identifier;
- a valid capability-owning agent;
- a valid propagation-probability specification.

The source and target must be compromise-eligible.

The capability-owning agent must reference an existing node of type `agent`.

The required capability must exist in the declared capability domain of that agent.

A propagation edge with an unresolved owner or capability reference must not be silently treated as active or inactive. It must produce a validation error.

### 17.3 Capability-owner semantics

The capability owner identifies the authorization principal whose grant controls the edge.

The gate remains:

\[
a_{e,t}=x_{o(e),c(e),t}
\]

The owner is not automatically required to be compromised.

The propagation rule requires a compromised edge source and an enabled capability gate. It does not additionally require the authorization principal to be compromised.

For edges originating directly from an agent, the authorization principal should ordinarily be that initiating agent.

For edges originating from tools, APIs, or other non-agent nodes, the configuration must explicitly represent the delegated authorization relationship that permits the source to exercise the capability.

This is a deliberate version-one abstraction. It must not be interpreted as a universal description of how every agent framework enforces delegated permissions.

### 17.4 Probability validation

Every propagation probability must be finite and satisfy:

\[
0\leq p_{e,t}\leq1
\]

NaN, positive infinity, negative infinity, and values outside the probability interval must be rejected.

Every propagation edge used in a transition must have a defined probability for that transition.

The implementation must not silently substitute a default probability for missing or invalid values.

### 17.5 Edge-type separation

Access and dependency edges must not be passed to the propagation transition unless they have explicitly been represented as propagation edges.

A graph may contain multiple edge types between the same pair of nodes, provided that each edge has a unique identifier and unambiguous semantics.

Self-loop propagation edges are excluded from the initial benchmark configuration unless a scenario explicitly enables and documents them.

## 18. Analytical-test assumptions and interpretation

The analytical chain test in Section 11.3 is valid under all of the following conditions:

1. A is the only initially compromised node.
2. The only propagation path to C is \(A\rightarrow B\rightarrow C\).
3. Both required capability gates are enabled.
4. The two propagation probabilities are fixed during the two transitions.
5. The two edge-time attempt variables are independent.
6. Compromise persists once established.
7. Transitions are synchronous.
8. There are no other initial footholds or propagation paths to C.

Under these conditions:

\[
\Pr(B_1=1)=p_{AB}
\]

\[
\Pr(C_1=1)=0
\]

\[
\Pr(C_2=1)=p_{AB}p_{BC}
\]

The implementation test must explicitly encode these assumptions.

A test that violates any of these conditions must use an independently derived analytical reference rather than reuse the chain formula.

## 19. Clarification revision record

This clarification supplements the initial version-one specification.

It does not establish empirical validity, formal security guarantees, or production implementation correctness.

The following assumptions are now explicit:

- independence across distinct edge-time attempts;
- a fixed probability tensor within each robust-risk horizon evaluation;
- separation of parameter uncertainty from stochastic attempt outcomes;
- graph-reference validation requirements;
- capability-owner authorization semantics;
- conditions for the two-step chain probability.

Future revisions must preserve a documented history of changes to the mathematical model.


## 20. Horizon evaluation contract

This section defines the complete information and decision boundary for one version-one robust-risk evaluation.

Let the evaluation horizon contain \(H\) transitions, indexed by:

\[
t=0,\ldots,H-1
\]

The compromise state is evaluated at:

\[
t=0,\ldots,H
\]

### 20.1 Initial compromise state

The initial compromise state \(z_0\) is an explicit input to the evaluation.

It is fixed before propagation simulation begins.

The initial foothold configuration must satisfy the node and compromise-state validation requirements in Section 17.

The model does not infer initial compromise states from propagation outcomes within the same evaluation.

### 20.2 Graph sequence

The graph sequence:

\[
G_{0:H}=(G_0,G_1,\ldots,G_H)
\]

is specified before the evaluation begins.

The topology may vary between time steps, but any changes must be part of the supplied scenario sequence.

A node identifier denotes one persistent entity identity throughout a version-one evaluation horizon. Whenever the same node identifier appears in multiple snapshots, its node type and compromise-eligibility designation must remain unchanged. A sequence that changes either property for an existing identifier is invalid.

A node may be absent from intermediate snapshots and later reappear under the same identifier. Its identity metadata must remain unchanged across that absence, and its compromise state remains persistent under the compromise-state contract.

A genuinely new entity must use a new node identifier. New identifiers are not automatically compromised. Node identifiers must not be reused for different entities within one evaluation horizon.

Other time-varying node attributes, including declared capabilities, may change between snapshots subject to the structural validation requirements of each snapshot. This identity invariant does not freeze capability allocations or capability domains.


Graph changes are not selected adaptively in response to random propagation outcomes in version one.

Every graph in the sequence must satisfy the structural validation requirements in Section 17.

Only propagation edges active in the corresponding transition may participate in that transition.

### 20.3 Capability allocation schedule

The capability allocation schedule is:

\[
x_{0:H-1}=(x_0,x_1,\ldots,x_{H-1})
\]

where each \(x_t\) specifies the capability grants for transition \(t\).

The schedule is deterministic and fixed before the stochastic propagation simulation begins.

It may contain different allocations at different time steps. However, allocations cannot be changed in response to realized compromise events, random edge attempts, or observations generated during that same evaluation.

This defines an open-loop allocation schedule for version one.

An adaptive allocation policy would instead require an explicitly defined mapping from available observations or belief states to allocation decisions. Such policies are outside the version-one risk evaluator.

### 20.4 Probability tensor

The probability tensor:

\[
p=(p_{e,t})
\]

is selected from the admissible uncertainty set before the stochastic simulation begins.

It remains fixed throughout the evaluation.

Its entries must correspond to propagation edges active in the relevant transitions and satisfy Section 17.4.

The adversarial supremum in the robust-risk objective is over admissible fixed tensors, not over policies that react to realized propagation outcomes.

### 20.5 Complete risk-function notation

The risk function is written explicitly as:

\[
R_H(x,p;G_{0:H},z_0)
=
\Pr_p\left(
\mathcal{E}_H
\mid
x,G_{0:H},z_0
\right)
\]

where:

\[
\mathcal{E}_H
=
\left\{
\exists v\in K,\ 
\exists t\in\{0,\ldots,H\}:
z_{v,t}=1
\right\}
\]

Here, \(K\) is the specified protected-resource set.

The corresponding robust risk is:

\[
R_H^{\mathrm{rob}}(x;G_{0:H},z_0)
=
\sup_{p\in\mathcal{P}}
R_H(x,p;G_{0:H},z_0)
\]

The uncertainty set must be defined for the same graph sequence and horizon being evaluated.

The risk constraint is:

\[
R_H^{\mathrm{rob}}(x;G_{0:H},z_0)
\leq \Gamma
\]

This notation makes the initial state, graph scenario, allocation schedule, and probability uncertainty explicit.

### 20.6 Relationship to receding-horizon optimization

A receding-horizon controller may perform repeated evaluations.

At each new decision time, it may receive updated observations, construct a new initial-state estimate, update the graph scenario and uncertainty set, and calculate a new allocation schedule.

Each individual version-one risk evaluation nevertheless uses the fixed inputs defined in Sections 20.1–20.4.

The validity of a sequence of such evaluations does not by itself establish a global risk guarantee across an indefinitely repeated control process.

Any such guarantee requires a separate analysis of inter-horizon risk accumulation, state estimation, policy adaptation, and constraint enforcement.

### 20.7 Version-one evaluation boundary

The version-one risk evaluator therefore assumes:

- a specified initial compromise state;
- a predetermined graph sequence;
- a deterministic allocation schedule;
- a fixed probability tensor within the evaluation;
- independent edge-time attempt variables under Section 16;
- synchronous persistent-compromise transitions;
- a specified protected-resource set and finite horizon.

These assumptions define the evaluation contract. They do not establish that the model captures every real-world agent-system attack mechanism.


### 20.8 Graph-to-transition mapping

The graph snapshot used for transition \(t\) is explicitly \(G_t\).

For every transition:

\[
z_t \longrightarrow z_{t+1},
\qquad t=0,\ldots,H-1
\]

the propagation engine uses the following inputs:

\[
(G_t,x_t,p_t,z_t)
\]

where:

- \(G_t\) determines the nodes and propagation edges active during transition \(t\);
- \(x_t\) determines the capability grants governing that transition;
- \(p_t\) supplies the probabilities for the active propagation edges;
- \(z_t\) is the compromise state at the beginning of the transition.

Only propagation edges belonging to \(G_t\) may generate attempts during transition \(t\).

The resulting compromise state is \(z_{t+1}\), evaluated after all attempts for that transition have been resolved synchronously.

The terminal snapshot \(G_H\) describes the graph at the end of the evaluation horizon. It is available for terminal-state and scenario validation but does not generate an additional propagation transition within the horizon.

Consequently, the version-one transition sequence is:

\[
(G_0,x_0,p_0,z_0)
\rightarrow z_1
\]

\[
(G_1,x_1,p_1,z_1)
\rightarrow z_2
\]

\[
\cdots
\]

\[
(G_{H-1},x_{H-1},p_{H-1},z_{H-1})
\rightarrow z_H
\]

This convention fixes the graph-time indexing used by the mathematical risk evaluator, simulator, tests, and experiment configurations.



## 21. Global edge-time budgeted uncertainty set

This section selects a version-one uncertainty-set family for the robust finite-horizon risk model. It specifies the mathematical uncertainty set; the repository also contains a small-instance certified robust-risk maximizer. That implementation does not solve the outer capability-allocation optimization.

### 21.1 Edge-time uncertainty coordinates

For a graph sequence \(G_{0:H}\), define the set of propagation edge-time coordinates:

\[
\mathcal I(G_{0:H})
=
\left\{
(e,t):
t\in\{0,\ldots,H-1\},
e\in E_t^{\mathrm{prop}}
\right\}.
\]

Here, \(E_t^{\mathrm{prop}}\) contains only the propagation edges active in transition graph \(G_t\).

The same edge identifier appearing at different time steps represents distinct uncertainty coordinates. The terminal graph \(G_H\) contributes no propagation coordinates because it does not generate an additional transition.

Let \(N=|\mathcal I(G_{0:H})|\). For compactness, write \(\mathcal I:=\mathcal I(G_{0:H})\) below. When \(N=0\), the uncertainty set contains the unique empty probability tensor.

### 21.2 Global upward budgeted uncertainty set

For each coordinate \(i=(e,t)\in\mathcal I(G_{0:H})\), let:

- \(\hat p_i\) denote its nominal propagation probability;
- \(\bar p_i\) denote its calibrated upper probability;
- \(d_i\) denote its normalized upward deviation.

Require:

\[
0\leq \hat p_i\leq \bar p_i\leq 1,
\qquad
0\leq d_i\leq 1.
\]

The uncertain probability is:

\[
p_i
=
\hat p_i+
(\bar p_i-\hat p_i)d_i.
\]

The version-one global upward budgeted uncertainty set is:

\[
\mathcal P_U(G_{0:H})
=
\left\{
p:
\begin{array}{l}
p_i=\hat p_i+(\bar p_i-\hat p_i)d_i,\\
0\leq d_i\leq 1,\quad \forall i\in\mathcal I,\\
\displaystyle\sum_{i\in\mathcal I}d_i\leq\Gamma_U
\end{array}
\right\}.
\]

For this version-one specification, the generic uncertainty set \(\mathcal P\) used in Sections 9 and 20 is instantiated as \(\mathcal P_U(G_{0:H})\) for the graph sequence and horizon being evaluated. Thus:

\[
\mathcal P:=\mathcal P_U(G_{0:H}).
\]

Accordingly, the generic supremum in Section 20.5 is taken over this selected global upward budgeted family.

The uncertainty budget satisfies:

\[
0\leq\Gamma_U\leq N.
\]

The budget is global across all propagation edge-time coordinates in the evaluated horizon. It is not independently reset for each edge, agent, or transition.

The following properties follow directly from the definition:

1. Nominal inclusion: \(\hat p\in\mathcal P_U\).
2. Zero budget: \(\Gamma_U=0\) permits only the nominal tensor.
3. Full budget: \(\Gamma_U=N\) permits the complete coordinate-wise upper box.
4. Set monotonicity: increasing \(\Gamma_U\) cannot shrink the admissible set.
5. Empty coordinate set: when \(N=0\), the set contains the unique empty tensor.

The uncertainty budget \(\Gamma_U\) is distinct from the protected-resource risk tolerance \(\Gamma\) in Sections 9 and 20. The former controls admissible probability deviations; the latter limits robust protected-resource compromise risk.

### 21.3 Horizon-wide uncertainty realization

One admissible probability tensor is selected before stochastic simulation begins and remains fixed throughout the evaluated horizon.

The selected tensor contains the probabilities corresponding to the active propagation edges in their respective transition graphs. Its selection does not change the graph sequence, allocation schedule, initial compromise state, or transition timing.

Conditional independence of edge-time propagation attempts remains as specified in Section 16.

The uncertainty budget is shared across the entire finite horizon. This is not an adaptive adversary that observes propagation outcomes and changes future probabilities.

Repeated receding-horizon evaluations do not, by themselves, establish an indefinitely repeated process risk guarantee. Section 20.6 remains applicable.

### 21.4 Robust risk under the selected uncertainty set

Using the complete risk-function notation from Section 20.5, define:

\[
R_H^{\mathrm{rob},U}
(x;G_{0:H},z_0)
=
\sup_{p\in\mathcal P_U(G_{0:H})}
R_H(x,p;G_{0:H},z_0).
\]

The corresponding finite-horizon risk constraint is:

\[
R_H^{\mathrm{rob},U}
(x;G_{0:H},z_0)
\leq\Gamma.
\]

This definition specifies the objective of worst-case risk evaluation over the selected admissible probability tensors. It does not establish that the supremum can be computed exactly or efficiently for arbitrary networks.

### 21.5 Coordinate-wise monotonicity of protected-event risk

Under the propagation assumptions already specified in this document, protected-event risk is nondecreasing when any propagation probability is increased while all other inputs remain fixed.

Consider two admissible fixed probability tensors \(p\) and \(q\) satisfying:

\[
p_i\leq q_i
\qquad
\forall i\in\mathcal I.
\]

Couple the two simulations using the same independent uniform random variable \(U_i\sim\operatorname{Uniform}(0,1)\) for every edge-time attempt coordinate.

An attempt succeeds under tensor \(p\) when \(U_i<p_i\), and under tensor \(q\) when \(U_i<q_i\). Therefore, every attempt that succeeds under \(p\) also succeeds under \(q\).

For the same initial compromise state, graph sequence, and deterministic allocation schedule, synchronous propagation and persistent compromise imply by induction over transitions that every node compromised under the \(p\) simulation is also compromised under the \(q\) simulation at the corresponding time.

Consequently, the protected-resource event under \(p\) is contained in the protected-resource event under \(q\). Taking probabilities gives:

\[
R_H(x,p;G_{0:H},z_0)
\leq
R_H(x,q;G_{0:H},z_0).
\]

This establishes coordinate-wise monotonicity under the stated coupling assumptions.

It does not establish convexity of the risk function, submodularity, greedy optimality, or computational tractability of the budgeted worst-case optimization.

### 21.6 Calibration and evidence requirements

The nominal and upper probabilities must be justified by an explicit calibration procedure.

Experiment metadata must identify, at minimum:

- the source data and collection procedure;
- the operational interpretation and mapping of propagation events to typed graph edges;
- the estimation procedure for nominal probabilities;
- the estimation procedure for upper probabilities;
- sample sizes and observation windows;
- pooling, stratification, and smoothing choices;
- the selected global uncertainty budget;
- sensitivity analyses and limitations on transfer to LLM-agent networks.

A calibrated upper probability is not automatically a statistically valid confidence bound. Any claimed coverage level requires a separately justified statistical procedure and its assumptions.

Network intrusion datasets may inform selected attack-pattern or event-frequency components, but they do not directly establish the transition probabilities of typed, stateful LLM-agent capability networks.

### 21.7 Separation from Monte Carlo sampling error

The fixed-probability Hoeffding interval described in the implementation applies to Monte Carlo sampling error for a specified probability tensor.

It does not quantify uncertainty in the propagation probabilities, certify the supremum over \(\mathcal P_U\), or provide a robust-risk confidence bound.

A robust-risk evaluation and every associated report must distinguish:

1. uncertainty-set construction and calibration error;
2. worst-case probability-tensor search error;
3. Monte Carlo sampling error for evaluated tensors;
4. optimization error in the outer capability-allocation problem.

Maximizing noisy Monte Carlo point estimates over candidate tensors does not, by itself, establish a valid upper bound on worst-case risk.

Any approximation, numerical tolerance, search restriction, or statistical correction must be explicitly documented before making a robust-risk guarantee.

### 21.8 Implementation and revision boundary

This section specifies the mathematical uncertainty-set design only.

The repository provides immutable edge-time uncertainty-set types and an
exact evaluator for a supplied fixed probability tensor on small instances.
The evaluator enumerates all \(2^N\) edge-time attempt assignments, returns
an exact rational probability (including for floats interpreted as their
exact binary values), and rejects more than 16 coordinates by default. Its
coordinate limit is configurable. It does not optimize over the uncertainty
set.

The repository also provides an exact rational multilinear polynomial
builder, Bernstein box bounds, and a small-instance branch-and-bound search
with a certificate verifier. For a polynomial built from validated inputs,
the search returns a feasible lower bound and a rational upper bound over the
global budgeted domain. A verified zero gap supports an exact optimum claim;
a verified gap at most the requested positive tolerance supports only an
epsilon-optimal claim. A resource-limited certificate may have a larger gap
and must not be described as optimal. The verifier independently reconstructs
partition coverage and recomputes multilinear corner bounds, but the codebase
is not formally verified.

The implementation does not supply calibrated nominal/upper probabilities,
establish that the calibration procedure is valid, guarantee scalable
worst-case optimization, or provide a capability-allocation optimizer that
enforces the robust constraint. The fixed-probability simulator and estimator
retain their existing semantics.

The global budgeted uncertainty set is a version-one research choice. Alternative uncertainty families and adaptive adversarial models remain possible extensions requiring separate specifications.


**End of specification.**
