# Related Work and Novelty Review (P2)

**Status:** Targeted literature verification complete (RBCO-155).  
**Citation policy:** Every work cited below was directly opened and verified via its primary abstract/metadata page on `arxiv.org`, `ojs.aaai.org`, or `api.crossref.org` during this audit. Where only the abstract/metadata was retrieved rather than the full-text PDF, claims are scoped strictly to what was verified in the retrieved record.

---

## 1. Thematic Literature Synthesis

### 1.1 Multi-Agent LLM Compromise Propagation and Security Defenses
Single-agent indirect prompt injection generalizes into self-replicating cross-agent compromise when agents pass untrusted text or tool outputs to other agents:

- **Lee & Tiwari (2024)**, *"Prompt Infection: LLM-to-LLM Prompt Injection within Multi-Agent Systems"*, `arXiv:2410.07283` (`https://arxiv.org/abs/2410.07283`, verified via arXiv abstract page). Demonstrates that malicious prompts can self-replicate across interconnected LLM agents like a computer virus—even without fully public shared communication—causing data theft and disruption, and proposes LLM Tagging as a mitigation.
- **Debenedetti et al. (2025)**, *"Defeating Prompt Injections by Design"* (CaMeL), `arXiv:2503.18813` (`https://arxiv.org/abs/2503.18813`, verified via arXiv abstract page). Extracts explicit control and data flows from trusted user queries and attaches capabilities to enforce security policies at tool calls, preventing untrusted data from altering program flow and solving 77% of tasks on AgentDojo with provable data-flow guarantees.
- **Wang et al. (2025)**, *"AgentArmor: Enforcing Program Analysis on Agent Runtime Trace to Defend Against Prompt Injection"*, `arXiv:2508.01249` (`https://arxiv.org/abs/2508.01249`, verified via arXiv abstract page). Converts agent runtime traces into graph intermediate representations (CFG, DFG, PDG) and enforces trust-boundary/data-flow policies via a static type system, reducing attack success rate (ASR) to 3% on AgentDojo.
- **Tallam (2026)**, *"Authorization Propagation in Multi-Agent AI Systems: Identity Governance as Infrastructure"*, `arXiv:2605.05440` (`https://arxiv.org/abs/2605.05440`, verified via arXiv abstract page). Formalizes *authorization propagation* across non-human principals (transitive delegation, aggregation inference, temporal validity) as a problem distinct from prompt injection and unaddressed by static RBAC/ABAC/ReBAC.
- **Suresh & Gao (2026)**, *"AGENTCAP: Capability-Based Runtime Authorization for Secure LLM Agent Execution"*, `arXiv:2611.00729` (`https://arxiv.org/abs/2611.00729`, verified via arXiv abstract page). Decouples action selection from authorization at an MCP tool wrapper using short-lived, budget-bounded capability tokens, provenance checks, and attenuating parent-child delegation chains across AgentDojo and InjecAgent.

**Gap relative to RBCO:** These works establish runtime containment, capability attenuation, and control/data-flow enforcement on LLM agents, but they do not optimize time-indexed capability schedules under an explicit *probabilistic* compromise-propagation model with *coupled* transition-probability uncertainty.

### 1.2 Attack Graphs and Dynamic Cyber-Network Defense
- **Gandhi et al. (2025)**, *"ATAG: AI-Agent Application Threat Assessment with Attack Graphs"*, `arXiv:2506.02859` (`https://arxiv.org/abs/2506.02859`, verified via arXiv abstract page). Extends MulVAL logic-based attack graphs with LLM-specific vulnerability rules (prompt injection, excessive agency, sensitive disclosure) for multi-step multi-agent threat assessment.
- **Poolsappasit, Dewri, & Ray (2012)**, *"Dynamic Security Risk Management Using Bayesian Attack Graphs"*, *IEEE Trans. Dependable and Secure Computing*, 9(1):61–74, DOI `10.1109/tdsc.2011.34` (verified via Crossref). Uses Bayesian attack graphs to quantify multi-step compromise risk and optimize mitigation selection.
- **Muñoz-González, Sgandurra, Paudice, & Lupu (2016)**, *"Efficient Attack Graph Analysis through Approximate Inference"*, `arXiv:1606.07025` (`https://arxiv.org/abs/1606.07025`, verified via arXiv abstract page). Shows exact Bayesian inference on attack graphs scales poorly and applies Loopy Belief Propagation for linear-time approximate static and dynamic risk estimation.
- **Miehling, Rasouli, & Teneketzis (2018)**, *"A POMDP Approach to the Dynamic Defense of Large-Scale Cyber Networks"*, *IEEE Trans. Information Forensics and Security*, 13(10):2490–2505, DOI `10.1109/tifs.2018.2819967` (verified via Crossref). Formulates dynamic network defense over condition dependency attack graphs with noisy alerts as a POMDP trading off progression mitigation and availability disruptions.

**Gap relative to RBCO:** Attack-graph risk models and POMDP cyber defense typically assume fixed point-estimate transition probabilities (or focus on approximate inference/expected cost), rather than certifying worst-case finite-horizon compromise risk across a coupled probability uncertainty set.

### 1.3 Risk-Bounded Planning and Budgeted Robust Optimization
- **Bertsimas & Sim (2004)**, *"The Price of Robustness"*, *Operations Research*, 52(1):35–53, DOI `10.1287/opre.1030.0065` (verified via Crossref). Introduces budgeted polyhedral uncertainty sets ($\Gamma$-budget) to trade off conservatism against nominal optimality while keeping linear and discrete robust counterparts linear.
- **Santana, Thiébaux, & Williams (2016)**, *"RAO\*: An Algorithm for Chance-Constrained POMDP's"*, *Proc. AAAI*, 30(1), DOI `10.1609/aaai.v30i1.10423` (`https://ojs.aaai.org/index.php/AAAI/article/view/10423`, verified via AAAI abstract/metadata page). Solves finite-horizon chance-constrained POMDPs using heuristic forward search with an admissible execution-risk heuristic.

**Gap relative to RBCO:** Bertsimas–Sim handles linear/MILP constraints where worst-case adversaries act linearly per constraint, whereas finite-horizon network compromise probability $R_H(x, p)$ is *multilinear* and generally non-convex in $p$ (having interior maximizers even under a linear budget $\sum_i d_i \le \Gamma_U$, e.g., $d_1 d_2$ over $d_1+d_2 \le 1$). Conversely, RAO* bounds execution risk under fixed known transition probabilities rather than a globally budgeted probability uncertainty set.

### 1.4 Bernstein Global Optimization for Multivariate Polynomials
- **Garloff & Smith (2004)**, *"An Improved Method for the Computation of Affine Lower Bound Functions for Polynomials"*, *Frontiers in Global Optimization*, DOI `10.1007/978-1-4613-0251-3_8` (verified via Crossref).
- **Nataraj & Arounassalame (2007)**, *"A new subdivision algorithm for the Bernstein polynomial approach to global optimization"*, *Int. J. Autom. Comput.*, 4(4):342–352, DOI `10.1007/s11633-007-0342-7` (verified via Crossref).
- **Titi & Garloff (2019)**, *"Matrix methods for the tensorial Bernstein form"*, *Applied Mathematics and Computation*, 346:254–271, DOI `10.1016/j.amc.2018.08.049` (verified via Crossref).

**Connection to RBCO:** RBCO builds directly on tensor-product Bernstein range enclosure and box-subdivision branch-and-bound, specializing it to degree-1 multilinear compromise-risk polynomials over $[0,1]^N$ using exact `fractions.Fraction` arithmetic, infeasible-box budget pruning, and independent partition/enclosure/status audit layers.

---

## 2. Closest Prior Work vs. RBCO

| Prior work | Model / Domain | Threat / Uncertainty | Decision mechanism | Formal / Empirical scope | Key difference in RBCO |
|---|---|---|---|---|---|
| **ATAG** (Gandhi et al., 2025) | Multi-agent LLM attack graphs (MulVAL + LVD) | Structural LLM vulnerabilities (prompt injection, excessive agency) | Threat path enumeration & prioritization | Qualitative / case-study AGs on two MAS apps | RBCO adds time-indexed binary capability schedules, synchronous probabilistic compromise dynamics (M1), and worst-case risk certification over uncertain edge-time probabilities. |
| **AgentCap** (Suresh & Gao, 2026) / **CaMeL** (Debenedetti et al., 2025) | LLM agent tool-call & data-flow enforcement | Indirect prompt injection & unauthorized delegation | Capability tokens / control-data isolation at runtime | Evaluated on AgentDojo / InjecAgent benchmarks | RBCO focuses on quantitative worst-case propagation risk across multi-step network schedules rather than runtime MCP token mediation; RBCO has **no** real LLM-agent benchmark evaluation. |
| **Miehling et al.** (2018) | Bayesian / condition-dependency cyber attack graphs | Point-estimate exploit probabilities + noisy SIEM alerts | POMDP dynamic defense balancing risk & availability | Theoretical POMDP formulation + cyber-network simulations | RBCO replaces fixed probabilities with a horizon-wide Bertsimas–Sim budgeted uncertainty set and certifies exact rational risk intervals on small graphs, but lacks POMDP belief-state updates in its implemented controller. |
| **RAO\*** (Santana et al., 2016) | Chance-constrained POMDPs | Known stochastic transition dynamics + partial observability | Heuristic forward search with admissible risk bound | Optimal deterministic finite-horizon policies | RBCO optimizes worst-case risk over an adversarial probability uncertainty set rather than known transitions, using finite-candidate enumeration and exact Bernstein BnB rather than belief-space heuristic search. |
| **Bertsimas & Sim** (2004) | Linear / discrete robust optimization | Box + $\Gamma$-budget uncertainty set | Linear robust counterpart | Exact LP/MILP tractability | RBCO applies box + $\Gamma_U$ uncertainty to a *multilinear, non-convex* graph-compromise objective where corner arguments fail and interior optima occur. |

---

## 3. Honest Novelty Statement (Scoped to What Is Actually Implemented)

1. **Exact certified worst-case risk over coupled edge-time uncertainty for dynamic capability schedules:**  
   We formulate finite-horizon protected-resource compromise under synchronous persistent propagation (M1) and a horizon-wide Bertsimas–Sim budgeted uncertainty set as a multilinear deviation polynomial $R_H(d)$ via exact Möbius inversion, and certify its global maximum over $[0,1]^N \cap \{\sum_i d_i \le \Gamma_U\}$ using exact rational (`Fraction`) degree-1 Bernstein branch-and-bound (`maximize_robust_risk`) backed by four independent verification layers (`robust_certificate`, `partition_audit`, `interval_bounds`, `result_validation`).
2. **Explicit separation of exact certificates, analytical bounds, and simulation estimates:**  
   Unlike systems that silently mix point estimates, heuristic bounds, and formal guarantees, RBCO enforces versioned provenance and evidence-class separation across its core engine, registered B1–B6 baselines, receding-horizon controller prototype, hash-chained event logs, and Command Center replay.
3. **What is NOT claimed as novelty or established contribution:**
   - **No large-scale MILP/cut breakthrough:** The outer reallocation solver (`solve_reallocation`) enumerates finite candidate schedules ($\le 256$ by default), and exact BnB is exponentially bounded ($N \le 8$, $4096$ nodes; root-only certificate at $N=9$, exact evaluation ceiling $N=16$).
   - **No empirical LLM-agent fidelity or red-team calibration:** Propagation probabilities $p_{ij,t}$ and synthetic task proxy `one-active-grant-per-transition-v1` are modeling inputs, not measured from real LLM workflows.
   - **No POMDP belief-state or recursive-feasibility guarantee:** The implemented receding-horizon controller (`controller.py`) observes compromise state directly and labels fallbacks explicitly without claiming indefinite-horizon feasibility.
