# Claims audit — scope: service-v2 manuscript including abstract

Each row is a group of related assertions, with a verification route and a
boundary. **A** is a mathematical implication under stated assumptions;
**N** a deterministic numerical experiment; **S** a simulation estimate;
**O** an observation on this implementation/host; **D** a design choice or
limitation. N and S are not observations of agent behavior. There are no
external priority or state-of-the-art claims in this evaluation draft.

| ID | Assertion | Class and verification | Boundary |
|---|---|---|---|
| C1 | Old proxy constant; independent rewards, eligibility and change costs | A/D: `docs/research/TASK_PROXY_AND_TOPOLOGY_AUDIT.md`, `tests/test_experiments/test_task_proxy.py`, `tests/test_experiments/test_service.py` | Synthetic compliance and scores, not trustworthy service |
| C2 | Exact risk formula, candidate counts and witness | A: service derivation in the audit above; `src/rbco/experiments/service.py`; `tests/test_service_claims.py` checks 12,000 exact rows by feasibility, attainment and boundary derivatives; independent small Bernoulli fixture in service tests | H=2, known single foothold, fixed singleton grants, M1, stored probabilities only |
| C3 | Zero-risk pair always exists and feasible Y cannot decrease under expanding choices | A: constructive argument in §I and subset argument §II, since U≥0.2 and 0.025 C≤0.1 | Explains the perfect feasibility rate and one-sided contrasts, not general dominance |
| C4 | Freeze, sample, methods and exclusions | D/O: af9f106, `configs/confirmatory_plan.json`, `docs/development/CONFIRMATORY_EXPERIMENT_PLAN.md`, `src/rbco/experiments/service_study.py`, `reports/service/manifest.json` | Internal Git ordering, not external preregistration; not the full brief |
| C5 | Conditional tests, Holm, t and bounded intervals | A/D: formulas and assumptions in `docs/research/STATISTICAL_AND_ABLATION_ANALYSIS.md`; `scripts/service_analysis.py`, `tests/test_service_analysis.py` | Sign symmetry is weak here; independence assumed within strata, not between strata; t nominal |
| C6 | Varying rewards, switches, zero-risk count, budget successes, U/C/Y/R, nominal raw wins | N: `tests/test_service_claims.py` counters and `docs/development/CONFIRMATORY_RESULTS_SUMMARY.md`, T1/F3 | Equal-weight grid descriptions; indicators penalize any violation |
| C7 | 435 positive primary differences, 365 ties, mean range, decision scale and rejection counts | N: `reports/service/paired.csv`, `tests/test_service_claims.py`, `tests/test_service_analysis.py`, F2/T3 | Not independent wins across strata; no equivalence conclusion |
| C8 | No fallback effect, weight sensitivity, 32 misses and 70 vs 62 vs 27 stress failures | N: `reports/service/strata.csv`, generated summary, F1/T2, `scripts/service_summary.py` | Common threshold; one constructed stress tensor, no empirical validation |
| C9 | 1,383 vs 588 simulated hits; nominal comparison | S: `tests/test_service_claims.py`, `reports/service/cells.jsonl.gz`, F4 and T2 | 800×512 draws per policy, conditional on simulated inputs, feedback has no risk certificate |
| C10 | Selection timing, peaks and zero resource limits; threats to validity | O/D: T4, summary, manifest, scope of timers in `src/rbco/experiments/service_study.py` | Python allocations, one machine, fixed order, small instances only |
| C11 | Replay completeness and checksums | O: `scripts/reproduce_service.py`, `reports/service/SHA256SUMS`, `docs/development/SERVICE_REPRODUCTION.md`, `tests/test_service_archive.py` | Same-code reproduction, not independent replication, timing excluded from scientific hash |
| C12 | Host and hosted Linux container verification | O: `docs/development/deployment.md`, `scripts/check_browser.cjs`, `reports/verification/chain.png`, `reports/verification/mesh.png` | Different experiment; hosted Docker receipt in `reports/verification/docker.json`, not a Windows test |

### What is not established

No citation is used as evidence for a result here. The earlier targeted
review is not a systematic review or a full-text verification of priority.
Before citing it in a submission, re-open the underlying papers, verify the
specific passages and dates, compare assumptions directly, and document
search and exclusion criteria. Do not infer a publication claim from the
historical implementation ledger. The acceptance tests do not prove the
absence of bugs; the analytic restriction and the input domain matter.
