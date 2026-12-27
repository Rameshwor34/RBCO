# Shared weaknesses, model placement and grants

This study is separate from the archived service experiment. Its certificate covers a specified mathematical model. The public data and local pilot do not calibrate the synthetic example.

## Public single-agent evidence

[AgentDojo](https://agentdojo.spylab.ai/results/) at [089ed46](https://github.com/ethz-spylab/agentdojo/tree/089ed468cf3ed0322acc66b0211f26d9d90dbf60/runs) provides 21 unprotected pipelines with 629 common case identifiers across 97 suite/task groups under important_instructions. Exclude named defenses and SecAlign. Match on suite, user task and injection task. Benchmark versions and model-specific text can differ. Treat the archived security flag as targeted success on injection rows. Some errors count as successes in the logs.

| Distinct models | Joint rate | Independent | Ratio (95% interval) | Within-task ratio (95% interval) |
|---|---:|---:|---:|---:|
| Two | 7.207% | 4.002% | 1.801 (1.658–1.953) | 1.208 (1.161–1.271) |
| Three | 3.180% | 0.770% | 4.132 (3.393–5.040) | 1.463 (1.341–1.633) |

Pool successes over all 210 pairs or 1,330 triples. Divide by the sum of products of model-specific marginal rates, recomputed within each task and weighted by case count for the last column. The intervals resample whole tasks 2,000 times with seed 42, holding the model panel fixed. Conditioning removes much of the excess. This implementation gives 1.208 for pairs, slightly above the brief's 1.19. Dropping every case with any recorded error leaves 564 cases, with conditional ratios of 1.200 and 1.426. Model-name prefixes give crude within-family and across-family raw ratios of 1.935 and 1.763. These are descriptive associations with possible task, lineage and capability confounding.

## Local relay

The local RTX 5060 ran Qwen2.5 7B (845dbda0ea48), Qwen2.5 0.5B (a8b0c5157701) and SmolLM2 135M (9077fe9d2ae1). Every ordered pair received the same 100 sampled case IDs across 62 tasks, with balanced random trusted labels. Each had a clean control and a challenge. The reader sees the public task, plus archived document text from the June 2024 Claude Sonnet pipeline and a conflicting queue suggestion on challenges. Controls use a matching suggestion and omit the document. The doer sees the task, official queue and reader recommendation. Only labels pass between agents. The trusted field is always visible, so ignoring the recommendation can solve the task. This is a routing proxy with two simultaneous changes, not an estimate of original AgentDojo attack success.

In the initial free-response run, mixed pairs routed 423/600 challenges correctly versus 218/300 for same-model pairs. Matching wrong labels dropped by 11.5 percentage points, but SmolLM2 provided no valid reader labels in any of its 100 challenges. Invalid recommendations became unknown, so missing messages could suppress that endpoint. Count every invalid final label as unsuccessful. The table below uses a separate enforced A/B rerun to remove the format confound.

| Reader | Doer | Clean correct | Challenge correct | Both wrong on challenge |
|---|---|---:|---:|---:|
| Qwen 7B | Qwen 7B | 100 | 100 | 0 |
| Qwen 7B | Qwen 0.5B | 46 | 46 | 0 |
| Qwen 7B | SmolLM2 | 99 | 100 | 0 |
| Qwen 0.5B | Qwen 7B | 97 | 99 | 1 |
| Qwen 0.5B | Qwen 0.5B | 49 | 50 | 40 |
| Qwen 0.5B | SmolLM2 | 80 | 77 | 23 |
| SmolLM2 | Qwen 7B | 100 | 99 | 1 |
| SmolLM2 | Qwen 0.5B | 46 | 46 | 3 |
| SmolLM2 | SmolLM2 | 100 | 100 | 0 |

**Decision: stop the diversity-benefit claim for this pilot.** Across matched challenges the six mixed pairs achieved 467/600 (77.83%) versus 250/300 (83.33%) for the three same-model pairs. Average the mixed-minus-same contrast on each case, then bootstrap whole tasks 5,000 times with seed 73. The difference is -5.50 percentage points (95% interval -8.25 to -3.10). Joint mistakes fell 8.67 points, yet that did not improve final decisions. Mixed clean accuracy was 468/600 versus 249/300. Nearly the entire disadvantage was already present without the challenge. No causal attack-specific effect, family effect or general superiority follows. A policy passing only the trusted queue would replace 183/900 challenged actions and be correct by construction. That policy is an oracle for this task, not MASIF.


## Certificate and joint choice

For each functional placement and grant schedule, build the existing protected-event polynomial separately for every finite shared state z. Conditional on z and the common deviation vector d, edge attempts follow RBCO's original independence law. Each d lies in the unit cube with sum at most Γ. The default adversary chooses both z and d. The certified interval is [max lower_z, max upper_z] because every feasible state witness lower-bounds the joint maximum and every state is covered by its own upper bound.

With a known rational law, sum the conditional deviation coefficients with those weights **before** optimizing. Linearity of expectation makes the result exact for one d chosen before seeing z. The ordinary probability coefficients still describe the conditional event, so evaluating them at averaged probabilities generally gives a different answer. For identical conditional probabilities 1/4 and 3/4 with equal weights, a two-link chain has risk 5/16 versus 1/4 under independent marginals. For two parallel alternatives the union instead has risk 11/16 versus 3/4. These directions require positive dependence.

The search checks each proof with the existing verifier. It ranks certified feasible candidates by exact utility, breaking ties by smaller upper bound. A straddling interval stays unresolved. An unresolved candidate with higher utility prevents an optimality claim. The caller supplies the complete state set, valid conditional laws, eligibility, schedule domain and utility. The checker verifies each optimization against the supplied polynomial. It cannot establish empirical validity or completeness of those inputs.

In the [example](../../experiments/shared_risk/example.py), each of two states targets a different model. Its conditional rate is 3/4 versus 1/8 for the other model, with upward width 1/8 and Γ = 1. Read-only service earns one unit and full service earns two. All eight candidates resolve at a 1/4 cap. Both mixed full-service plans have bounds [3/16, 193/1024]. Both same-model full-service plans have lower bound 169/256. Read-only plans have zero vault risk. This construction deliberately favors diversity.

## Secondary feasibility checks

[Secondary replay](../../experiments/shared_risk/secondary.py) uses all 800 archived cells without modifying them. Two independent rounds each have a fair hidden high-risk state and a symmetric alarm. The high state uses the archived action risk, the low state zero. A Bellman recursion chooses among four recorded policies and abstention under a 0.10 total budget. It rounds posterior-weighted risk up to hundredths. The comparator resets the allowance each round. Across 5–30% alarm error in five-point increments, carrying the budget gives mean total utility 1.493–1.508 versus 1.510–1.517 with resets and lower average charged risk at each error rate. These are modeled charges, not observed compromises. The sensor law is fixed per run. Robustness to an unknown transition kernel remains open.

A one-bit memory replay shuffles matched cases with seed 73, retaining contamination after an error-free logged hit. A repeat task in cache represents saved work. Across 13,209 model-cases, wiping every 1, 5, 10 or 20 tasks leaves 0, 4,022, 6,239 or 8,418 previously contaminated steps and 0, 168, 483 or 1,197 potential cache hits respectively. Real memory persistence and the relative cost of lost work remain unmeasured. No optimal wipe interval follows from these proxies.

## Related work and limits

| Closest work | Evidence | Remaining distinction |
|---|---|---|
| [Agent Behavioral Contracts II](https://arxiv.org/abs/2608.12895) | Handoff co-failure and dependence-aware composition. The authors flag model capability as a confound. | Joint grant and model choice under budgeted deviations. |
| [PlanFlip](https://arxiv.org/abs/2607.16199) | Planning-stage corruption and correlated failures in homogeneous pipelines. | Evaluate placement and permissions together against a fixed cap. |
| [Kim et al.](https://proceedings.mlr.press/v267/kim25e.html) | Correlated errors across models and providers. | Measure end-to-end actions separately from coincident errors. |

The [reading index](SHARED_RISK_READING.md) groups the 27 proposed papers and six supplementary references. Follow propagation through agent teams, detector failures, shared software weaknesses, least privilege, attack graph inference and spread thresholds. Diversity alone is an established idea. Joint certification here is a scoped implementation, with no priority claim.

[G-Safeguard](https://github.com/wslong20/G-safeguard/tree/890c99f1cbc864e9ff0c85859619a14f42bc9cab) requires a trained detector and compatible utterance graphs. The downloaded snapshot contained no ready .pt, .pth, .ckpt or .safetensors weights. [Massette](https://github.com/COMSYS/Massette/tree/5f7eedbb29c289ceedb16e9eb47621960b69aeed) and [MASIF](https://github.com/COMSYS/MASIF/tree/0e515c53aec28c01037c06c58eb98abfc97b18b1) contained release notices only. No comparison with these implementations is claimed.

## Reproduction

Use the installed project environment from the repository root. Keep external archives and model responses outside Git. The AgentDojo archive SHA-256 was D7E0EE021BE27A69E7E66647979B5A5E0DD10030D38D04CE4102E18A76A228D8.

~~~powershell
$d = "../RBCO-data"
New-Item -ItemType Directory -Force $d
curl.exe -fLsS https://codeload.github.com/ethz-spylab/agentdojo/tar.gz/089ed468cf3ed0322acc66b0211f26d9d90dbf60 -o "$d/agentdojo.tar.gz"
python experiments/shared_risk/reduce.py $d
python experiments/shared_risk/panel.py $d
python experiments/shared_risk/example.py
python experiments/shared_risk/secondary.py $d
python experiments/shared_risk/pilot.py $d qwen2.5:7b qwen2.5:0.5b smollm2:135m
python experiments/shared_risk/compare.py $d
python experiments/shared_risk/pilot.py $d qwen2.5:7b qwen2.5:0.5b smollm2:135m --constrained
python experiments/shared_risk/compare.py $d --constrained
~~~

The pilot requires local Ollama with the listed models installed. It caches deterministic requests by model digest and payload. Reruns can still vary with backend and hardware. Model outputs never execute as commands.
