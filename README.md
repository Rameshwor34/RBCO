<div align="center">

# RBCO

[**Open website**](https://rameshwor34.github.io/RBCO/)

**Risk-Bounded Capability Reallocation for Stateful LLM-Agent Networks**

*How likely is it that a compromise reaches the vault within H steps, in the worst case the uncertainty allows, and can that number be certified?*

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Tests](https://img.shields.io/badge/tests-1%2C519%20passing-2ea44f?style=flat-square)](docs/development/RBCO_STATUS_TEST_SNAPSHOT.json)
[![Docker](https://img.shields.io/badge/demo-one%20Docker%20command-2496ED?style=flat-square&logo=docker&logoColor=white)](docs/development/deployment.md)
[![Status](https://img.shields.io/badge/status-research%20artifact-orange?style=flat-square)](docs/research/IEEE_TIFS_READINESS_REVIEW.md)

<br>

<a href="https://cdn.jsdelivr.net/gh/Rameshwor34/RBCO@40a62d5/docs/media/rbco-studio-demo.mp4" title="Play rbco-studio-demo.mp4 (0:20)">
  <img src="docs/media/rbco-studio-demo-thumbnail.jpg" alt="Play the 20-second RBCO Simulation Studio demo: the 3D Agent mesh network with compromised nodes in red, the step counter, compromised count, vault status and full-horizon risk estimate" width="100%">
</a>

<sub><b>rbco-studio-demo.mp4</b> · 0:20 · click the thumbnail to play the demo in your browser · <a href="docs/media/rbco-studio-demo.mp4">MP4 in this repo</a> (1.8 MB)<br>The clip was drawn by the studio's own renderer (<code>src/rbco_studio/web/scene.js</code>) from the built-in Agent mesh run: seed 8, 12 steps, Budget-aware policy. The 23.3% figure is a Monte Carlo estimate over 1,024 trials, not a certified bound.</sub>

<br><br>

[Overview](#1-overview) ·
[Quick start](#2-quick-start) ·
[How it works](#3-how-it-works) ·
[Results](#5-results) ·
[Studio](#9-simulation-studio) ·
[Limitations](#11-limitations) ·
[Docs](#12-documentation)

</div>

<br>

## 1. Overview

RBCO is the companion research codebase for **"Risk-Bounded Capability Reallocation for Stateful LLM-Agent Networks under Uncertain Compromise Propagation"** by Rameshwor Poudel and Sudip Dhungana (National College of Engineering, Tribhuvan University). It asks one narrow, checkable question:

> Given a fixed multi-step network of LLM agents, tools, memory stores, APIs
> and databases, a per-transition capability schedule, and a *globally
> budgeted* uncertainty set over the propagation probabilities, what is the
> **worst-case** probability that a protected resource is compromised within
> a finite horizon, and can that number be certified?

<table>
<tr>
<td width="33%" valign="top">

**🧮 Exact by construction**<br>
Every feasibility decision, box bound and gap comparison uses `fractions.Fraction`. No floating-point tie-breaking decides a verdict.

</td>
<td width="33%" valign="top">

**🎯 Coupled worst case**<br>
One horizon-wide budget Γ<sub>U</sub> is spent across *all* edge-time coordinates, so the adversary concentrates uncertainty on the path that matters.

</td>
<td width="33%" valign="top">

**📜 Checkable certificates**<br>
Branch and bound returns rational bounds, a partition and a witness. Four independent checks verify them without trusting the optimizer.

</td>
</tr>
<tr>
<td valign="top">

**🔁 Receding-horizon controller**<br>
A prototype controller re-plans capability grants each step and writes a checksummed JSONL event log you can replay and audit.

</td>
<td valign="top">

**🛰️ 3D Simulation Studio**<br>
An orbitable 3D network with playback, a network editor and policy comparisons, served locally with one Docker command.

</td>
<td valign="top">

**🔬 Reproducible study**<br>
A frozen 800-input synthetic study with paired statistics, negative results, regenerated SVG figures and TeX tables, and one-command replay.

</td>
</tr>
</table>

The repository answers the risk question exactly and verifiably on small
instances, and includes finite-candidate schedule search plus a receding-
horizon controller prototype. The controller is not the PDF's MILP/cut
algorithm and does not establish recursive feasibility; see
[Limitations](#11-limitations).

## 2. Quick start

<table>
<tr>
<th width="50%">🐳 Run the studio with Docker</th>
<th width="50%">🐍 Install the library and CLI</th>
</tr>
<tr>
<td valign="top">

With Docker Desktop running:

```sh
docker compose up --build --wait -d
```

Then open **http://localhost:8765/**. On Windows you can run
`./Start-Demo.ps1` instead. The host port is bound to loopback only, and no
seed files or cloud preview are needed.

</td>
<td valign="top">

Python 3.11+; one runtime dependency, `numpy>=2.0,<3`, for the batched Monte Carlo estimator.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e .   # Windows
# .venv/bin/python -m pip install -e .     # POSIX
rbco serve --results experiments/results
```

</td>
</tr>
</table>

**Reproduce the frozen synthetic service study** (isolated interpreter, checksums verified):

```sh
python -I -S scripts/reproduce_service.py
```

| Read next | |
|---|---|
| [Reproduction guide](docs/development/SERVICE_REPRODUCTION.md) | Exact replay of the service study |
| [Protocol](docs/development/CONFIRMATORY_EXPERIMENT_PLAN.md) · [Measured outcomes](docs/development/CONFIRMATORY_RESULTS_SUMMARY.md) | What was planned and what was measured |
| [Negative results and sensitivity](docs/research/STATISTICAL_AND_ABLATION_ANALYSIS.md) | Paired tests, ablations and every negative finding |
| [Evaluation draft](docs/research/RBCO_MANUSCRIPT_DRAFT.md) · [Claims audit](docs/research/CLAIMS_AUDIT.md) · [Readiness review](docs/research/IEEE_TIFS_READINESS_REVIEW.md) | Manuscript, claim checks and open gaps |

## 3. How it works

### Motivation

An agent network is a capability graph with state. Compromise is not a
one-shot event: it persists, it spreads along authorized attempts, and it
may reach a protected resource several transitions later. Two things are
usually mishandled when such systems are reasoned about informally:

1. **Time and authorization are conflated.** A node compromised at step *t*
   can only attempt propagation at step *t+1*, and only if the schedule
   authorizes that capability.
2. **Probability uncertainty is treated as per-edge.** The interesting
   adversarial model is *coupled*: an adversary spends one global budget
   across all edge-time coordinates, so it can concentrate uncertainty on
   whichever path matters most.

RBCO makes both explicit and keeps every feasibility decision exact.

### Model

| Element | Definition |
|---|---|
| **Nodes** | `agent`, `tool`, `api`, `memory`, `database`, `protected_resource` |
| **Snapshot `G_t`** | nodes, propagation edges, relationship edges, and the fixed propagation probabilities for that transition |
| **Transition `G_t → G_(t+1)`** | synchronous; an attempt fires only if its source is compromised at the *beginning* of the transition **and** the capability owner is *granted* the capability at that transition |
| **Persistence** | newly compromised nodes cannot propagate in the same transition; compromise is persistent; the terminal snapshot `G_H` adds no transition |
| **Protected event** | "the protected resource is compromised at some time in `0..H`", including the initial and terminal states |

**Uncertainty set.** For every edge-time coordinate $i = (e, t)$ with $e \in E_t^{\text{prop}}$:

$$
p_i = \hat p_i + (\bar p_i - \hat p_i)\, d_i,
\qquad 0 \le d_i \le 1,
\qquad \sum_i d_i \le \Gamma_U,
\qquad 0 \le \Gamma_U \le N
$$

One horizon-wide budget, not one per edge, per owner, or per time.

**Robust risk.** $\max_{d \in \mathcal U} R(d)$, where $R$ is the compromise
probability of the protected event under the tensor $p(d)$.

- $R$ is multilinear in $p$ and, after the affine substitution, multilinear in $d$; coordinate-wise nondecreasing; continuous; **not** convex in general.
- The optimum need not be a vertex. The permanent regression fixture is
  $\max_{d_1+d_2 \le 1} d_1 d_2 = 1/4$ at $(1/2, 1/2)$, while every vertex gives 0.
- **Exact arithmetic:** every feasibility question, box bound and gap
  comparison uses `fractions.Fraction`. Probabilities are stored as Python
  floats; exactness is relative to those stored binary values
  (`Fraction.from_float`), which is stated wherever it matters.

### Pipeline

```mermaid
flowchart LR
    G[GraphSequence] --> V{validate}
    A[Allocation schedule] --> V
    U[Budgeted uncertainty set] --> V
    V --> S[Transition and<br/>compromise state]
    S --> T[Event truth table]
    T --> M[Möbius transform<br/>polynomial in d]
    M --> B[Bernstein box bounds<br/>+ branch and bound]
    B --> C[Certificate<br/>rational bounds, partition]
    B --> W[Visible witness d*]
    C --> X[Independent verification]
    X --> X1[certificate]
    X --> X2[partition coverage]
    X --> X3[leaf bounds]
    X --> X4[reported result]
    X --> X5[polynomial identity digest]
```

<details>
<summary>Plain-text version of the pipeline</summary>

```
GraphSequence ─┐
               ├─► (validate) ─► transition/compromise state ─► event truth table
Allocation     │                                              │
Schedule       │                                              ▼
               │                                     Möbius → polynomial in d
Uncertainty    │                                              │
Set ───────────┘                                              ▼
                                              Bernstein box bounds + branch & bound
                                                              │
                              ┌───────────────────────────────┴──────────────┐
                              ▼                                              ▼
                 certificate (rational bounds, partition)        visible witness d*
                              │
                              ▼
   independent verification: certificate · partition coverage · leaf bounds ·
                             reported result · polynomial identity digest
```

</details>

## 4. Repository structure

```
src/rbco/
  cli.py              installed command line: info, run, replay, validate,
                      validate-uncertainty, compare, verify, diagnose,
                      certificate, control, trace, baselines, report, assets
  dependencies.py     the declared runtime range and the installed check
  exact.py            one numeric conversion rule (rational preserved,
                      other reals exact as binary floats)
  graphs/             node/edge/snapshot/sequence types and validation
  allocations/        capability grants and per-transition schedules
  propagation/        synchronous transition, persistent state, sampling
  reallocation/       finite candidate search, receding horizon control,
                      checksummed event logs
  uncertainty/        budgeted set, exact budget arithmetic, canonical
                      serialization, coordinate identity, deviation plans
  risk/               exact fixed-tensor evaluation, polynomial construction,
                      Bernstein bounds, branch and bound, certificate,
                      result validation, partition audit, interval bounds,
                      worst-case attribution
  experiments/        stored-run replay, results validation, statistics
  figures/            SVG bars, budget curve, scaling curves, run report
  command_center/     read-only API over stored runs and scenarios, reports,
                      validation and attacker-selected footholds
  benchmarks/         process memory measurement
  api/                curated public facade over the pipeline
scripts/
  benchmark_robust_optimizer.py   analytical families, audit sweep, summary
  check_repository.py             structural repository checks
tests/                unit, adversarial, and independent-reference suites
docs/research/        model specification, robust-optimization design, and
                      the uncertainty/allocation semantics documents
docs/development/     milestone ledger, environment, scalability analysis
```

The interactive studio lives in `src/rbco_studio/` (local server, simulation
engine, controller bridge and the `web/` front end with the 3D renderer).

## 5. Results

**Service-v2 study.** A frozen, pre-registered **synthetic** two-transition
experiment: 800 generated inputs per policy, common budget Γ = 1, risk
threshold ρ = 1/5, churn weight λ = 1/40. Primary score
Y = 1[R ≤ 0.20] (U − 0.025 C). Values below are copied from
[`CONFIRMATORY_RESULTS_SUMMARY.md`](docs/development/CONFIRMATORY_RESULTS_SUMMARY.md)
(generated by `scripts/service_summary.py`).

| Policy | Inputs | Met threshold | Mean worst-case risk | Mean reward U | Mean changes C | **Mean net score Y** | Stress failures |
|---|---:|---:|---:|---:|---:|---:|---:|
| static | 800 | 550 | 0.1637 | 0.5805 | 0.935 | 0.3851 | 252 |
| degree-hardening | 800 | 626 | 0.1108 | 0.5763 | 1.475 | 0.4219 | 181 |
| nominal | 800 | 697 | 0.0590 | 0.7781 | 2.533 | 0.6184 | 166 |
| sample-cvar | 800 | 741 | 0.0338 | 0.7704 | 2.533 | 0.6504 | 126 |
| fixed-robust | 800 | 739 | 0.0380 | 0.6525 | 1.413 | 0.5729 | 62 |
| greedy | 800 | 791 | 0.0169 | 0.7565 | 2.653 | 0.6852 | 98 |
| **robust** | 800 | **800** | **0.0111** | 0.7574 | 2.570 | **0.6931** | 70 |

> [!NOTE]
> **What this shows, and what it does not.** Allowing the capability owner to
> change raised the mean feasible net score from **0.572875 to 0.693125**, at
> the cost of more changes (**1.4125 → 2.5700**). Because the robust candidate
> set contains the fixed set, that direction is structural; the size and the
> operational cost are the outcomes of interest. A one-pass greedy repair chose
> the same pair in 733 of 800 cases, and 70 robust schedules exceeded the
> threshold under an out-of-set probability shift. No deployed agents or
> external workflows were measured.

<table>
<tr>
<td width="50%"><img src="reports/service/assets/F1-budget.svg" alt="Threshold failures under specified and shifted probabilities, per policy"></td>
<td width="50%"><img src="reports/service/assets/F2-paired.svg" alt="Feasible net service: dynamic minus fixed robust, by graph, size and foothold"></td>
</tr>
<tr>
<td align="center"><sub><b>F1</b> · Threshold failures under specified and shifted probabilities</sub></td>
<td align="center"><sub><b>F2</b> · Paired difference, dynamic minus fixed robust</sub></td>
</tr>
</table>

Full tables (including the eight secondary variants), paired sign tests with
Holm correction and every negative finding are in
[`STATISTICAL_AND_ABLATION_ANALYSIS.md`](docs/research/STATISTICAL_AND_ABLATION_ANALYSIS.md).

## 6. Command-line usage

The library has one runtime dependency (NumPy 2.x, pinned in
[`pyproject.toml`](pyproject.toml)) and installs the `rbco` command
(see [Quick start](#2-quick-start)).

`rbco run --config` reads a strict JSON grid. `families` and `seeds` are
required; `family_parameters`, `absolute_tolerance` (a rational string), and
attacker settings are optional. Unknown keys and duplicate JSON keys are
rejected before a run directory is created. The manifest stores the SHA-256
of the exact config file bytes and includes it in the run provenance digest.

For example, `experiment-grid.json` can contain:

```json
{
  "families": ["chain"],
  "seeds": [0],
  "family_parameters": {"chain": {"length": 2}},
  "absolute_tolerance": "1/64"
}
```

```bash
rbco run --config experiment-grid.json --out experiments/results/config-run
```

<details>
<summary><b>Reports, assets and verified bundles</b></summary>

`rbco report` writes a Markdown report from a run's stored manifest and
`results.csv`. By default, it saves `report.md` in that run directory. The
asset command rebuilds the comparison SVG and LaTeX table from a stored run,
plus the reference budget curve; it requires the stored scaling CSV.

```bash
rbco report --run experiments/results/cli
rbco assets --results experiments/results --assets reports/assets \
  --scaling experiments/results/scaling/scaling.csv
rbco bundle --run experiments/results/cli --out reports/bundles/cli
rbco bundle --verify reports/bundles/cli --source-run experiments/results/cli
```

The bundle copies the run manifest and rebuilds its report, SVG figure, and
LaTeX table from stored results. It records the source results SHA-256 and
size without copying the results file. `checksums.sha256` uses the standard
`sha256sum` format and covers every bundle file except the index itself;
`rbco bundle --verify` also rejects missing, extra, or altered files; adding
`--source-run` checks the original manifest and results digests too. Missing
inputs return exit code 2 and do not produce empty reports, assets, or bundles.

</details>

<details>
<summary><b>Controller runs and replayable event logs</b></summary>

The controller library stores the graph, exact risk fractions, applied grants,
and sampled transition outcomes in a checksummed JSONL event log. `rbco trace`
validates the log and prints its per-step grants, risk interval, fallback
status, and evidence class. The trajectory is a simulation estimate; its risk
intervals are analytical bounds.

```bash
rbco control --family chain --seed 0 --risk-budget 1/10 \
  --out experiments/results/controller
rbco trace --file experiments/results/controller/events.jsonl
```

`rbco control` runs one bounded controller trajectory and writes its graph,
uncertainty model, allocation decisions, risk intervals, edge outcomes, and
provenance to `events.jsonl`. It does not add the controller trajectory to a
confirmatory experiment matrix.

</details>

<details>
<summary><b>Local studio server</b></summary>

Start the local studio with `rbco serve --results experiments/results`.
Run history lists saved simulations and verified controller events. The
read-only Command Center is still available at `/classic`. The server
binds to loopback by default. A version-pinned Docker Compose setup is
documented in [`docs/development/deployment.md`](docs/development/deployment.md);
its host port is also restricted to loopback.

</details>

## 7. Tests and benchmarks

```bash
.venv/Scripts/python -m unittest discover -s tests
```

The last recorded full run passed **1,519 tests**
([snapshot](docs/development/RBCO_STATUS_TEST_SNAPSHOT.json)). The suite
covers unit behaviour, adversarial certificate mutations, and independent
reference implementations that do not call the production function they
check (exact vertex enumeration for multilinear box bounds, an exact bilinear
optimizer, a separate propagation simulator, a separate Möbius transform, and
a membership-test allocation feasibility model). Reference implementations
establish agreement on those cases; they are not proofs for arbitrary inputs.
See [`docs/research/evidence_classification.md`](docs/research/evidence_classification.md)
for the evidence levels used throughout.

```bash
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --quick
.venv/Scripts/python scripts/benchmark_robust_optimizer.py                 # all cases
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --audit-sweep
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --measure-memory
```

Benchmark output is CSV with `#` provenance lines and a `# summary` block.
Each case checks its certificate against a closed-form optimum before
printing, so a broken bound cannot be reported as a measurement. Every number
in [`optimizer_scalability_analysis.md`](docs/development/optimizer_scalability_analysis.md)
came from a stated command on a stated environment.

## 8. Verification and errors

| Layer | Module | Question answered |
|---|---|---|
| 🧾 Certificate | `risk/robust_certificate.py` | Are the partition, the bounds and the witness internally sound for *this* polynomial? |
| 🧩 Partition audit | `risk/partition_audit.py` | Do the children tile the parent box, and is the union complete? |
| 📐 Leaf bounds | `risk/interval_bounds.py` | Is each leaf's claimed upper bound at least its true maximum? |
| ✅ Result validation | `risk/result_validation.py` | Is the *reported* status supported by the reported gap? |

These are deliberately independent: none of them is a wrapper around the
optimizer's own conclusions.

**Error model**

| Error | Meaning |
|---|---|
| `TypeError` | Wrong type (including `bool` where an `int` is required) |
| `ValueError` | Right type, invalid value or infeasible model |
| `CertificateVerificationLimitError` | The check did not finish. This is **not** a verdict on the certificate |

## 9. Simulation Studio

<table>
<tr>
<td width="62%" valign="top">

![RBCO Studio at step five, with the network, playback timeline, setup, event log and vault risk](reports/verification/studio.png)

<sub>Actual Chromium capture of the built-in seed 8 simulation. Red nodes show
one replay at step 5. The 23.3% estimate is for the **full 12 steps** across
1,024 evaluation trials, not a certified bound.</sub>

</td>
<td width="38%" valign="top">

**Open it.** Run the Docker command from [Quick start](#2-quick-start), then
open [http://localhost:8765/](http://localhost:8765/) on the same computer.
**Agent mesh** loads by default. To return to it, choose **Simulation setup →
Network preset → Agent mesh** and click **Run simulation**.

If the page doesn't open or you see the old dashboard, start Docker Desktop,
run the command again from the updated RBCO folder and reload the page.

| Key | Action |
|---|---|
| <kbd>Space</kbd> | Play / pause |
| <kbd>←</kbd> <kbd>→</kbd> | Step backward / forward |
| <kbd>C</kbd> | Cinematic orbit |
| <kbd>F</kbd> | Fullscreen |

</td>
</tr>
</table>

<details>
<summary><b>🎬 How to demonstrate it to an audience</b></summary>

1. Open the **Agent mesh** simulation. Click an empty part of the network view so the keyboard shortcuts work.
2. Press **F** for fullscreen.
3. Press **C** to activate cinematic camera rotation.
4. Press **Space** to start propagation playback.
5. Point out the red compromised nodes. Press **F** again to leave fullscreen, then scrub the timeline to show how the step risk in **Event log** changes. The **Risk monitor** headline shows the full-horizon estimate.
6. Reduce **Risk budget** under **Simulation setup** and click **Run simulation** again.
7. Open **Network editor** and modify the topology. For example, use **Edit links** to add a directed link, then click **Run simulation**.
8. Open **Experiments** and click **Start comparison** to compare mean risk and active grants across the three allocation policies.

Once the studio is running, you can demonstrate the engine without entering additional terminal commands.

</details>

<table>
<tr>
<td width="50%" valign="top">

**Command Center · mesh replay**

![RBCO Command Center showing the mesh network, capability grants, risk timeline and evidence at step two](reports/verification/mesh.png)

<sub>Actual browser capture of `mesh`, scenario seed 9. This is a stored synthetic
controller trajectory, not an observed security incident.</sub>

</td>
<td width="50%" valign="top">

**Command Center · chain replay**

![RBCO Command Center showing the fourth step of the chain simulation and its decision record](reports/verification/chain.png)

<sub>Actual browser capture of `chain`, scenario seed 7. Run the
[Docker demo](docs/development/deployment.md) and open
**http://localhost:8765** on the same computer.</sub>

</td>
</tr>
</table>

## 10. Reproduction

Exact commands, environment, and test counts are recorded in
[`docs/development/RBCO_60_MILESTONE_PROGRESS.md`](docs/development/RBCO_60_MILESTONE_PROGRESS.md),
[`docs/development/RBCO_90_MILESTONE_PROGRESS.md`](docs/development/RBCO_90_MILESTONE_PROGRESS.md)
and [`docs/development/environment.md`](docs/development/environment.md).
The project was built one verified milestone per commit (`RBCO-NNN`), with
the ledger in [`RBCO_90_MILESTONE_LEDGER.json`](docs/development/RBCO_90_MILESTONE_LEDGER.json)
and a hand-off summary in [`HANDOFF.md`](HANDOFF.md).

## 11. Limitations

- **Shared weaknesses.** Conditional independence can understate chain risk
  when one input affects several agents. A certificate only covers its stated
  propagation law. The [shared-risk study](docs/research/SHARED_RISK.md)
  tests a finite latent-state extension separately from the frozen benchmark.

> [!IMPORTANT]
> RBCO is a reproducible **small-instance research artifact**. The current
> evidence does not justify a general security claim for deployed LLM agents.
> See the [readiness review](docs/research/IEEE_TIFS_READINESS_REVIEW.md).

- **Finite-candidate optimization only.** The outer search is exact over the
  supplied candidate schedules and is capped at 256 schedules by default.
  There is no implemented PDF MILP/cut solver.
- **Controller model is a proxy.** Generated scenarios lack workflow utility
  and dependency tables. The current controller uses the documented
  one-active-grant-per-transition proxy; it is not task-fidelity evidence.
- **No recursive-feasibility guarantee.** Each accepted bound covers its
  finite look-ahead under the fixed M1 model. Replanning does not guarantee an
  indefinitely safe process.
- **Small instances only.** Branch and bound is exact but exponential in the
  coordinate count; the default caps are 8 coordinates and 4096 nodes.
- **Probabilities are stored as floats.** Exactness is relative to stored
  binary values, never to a discarded decimal literal.
- **No calibration claim.** `p̂`, `p̄` and `Γ_U` are modelling inputs; the
  code does not estimate them from data, and the local dataset is not part
  of any guarantee.
- **No formal verification.** The argument is mathematical reasoning plus
  exact computation on finite cases, not machine-checked proof.
- **Single-machine timings.** Performance numbers are wall clock on one
  desktop, one run per case, with no CPU isolation.

## 12. Documentation

| Document | Content |
|---|---|
| [`propagation_model_specification.md`](docs/research/propagation_model_specification.md) | Full model specification |
| [`ROBUST_OPTIMIZATION_DESIGN.md`](docs/research/ROBUST_OPTIMIZATION_DESIGN.md) | Bound, search, certificate, and audit record |
| [`uncertainty_set_semantics.md`](docs/research/uncertainty_set_semantics.md) | Exact uncertainty-set contract |
| [`capability_allocation_model.md`](docs/research/capability_allocation_model.md) | Allocation semantics and non-goals |
| [`evidence_classification.md`](docs/research/evidence_classification.md) | What is proved, computed, tested, observed, or assumed |
| [`RECEDING_HORIZON_CONTROLLER.md`](docs/research/RECEDING_HORIZON_CONTROLLER.md) | Controller design and scope |
| [`RBCO_ARCHITECTURE.md`](docs/architecture/RBCO_ARCHITECTURE.md) | Module map and public interfaces |
| [`RBCO_LIMITATIONS_AND_REPRODUCIBILITY.md`](docs/research/RBCO_LIMITATIONS_AND_REPRODUCIBILITY.md) | Limitations and reproduction report |
| [`environment.md`](docs/development/environment.md) | Environment and commands |
| [`optimizer_scalability_analysis.md`](docs/development/optimizer_scalability_analysis.md) | Measured optimizer behaviour |
| [`target_diagrams/`](docs/reference/target_diagrams) | Original design-brief diagrams (target state, not all implemented) |

## 13. Authors

| | |
|---|---|
| **Rameshwor Poudel** | [@Rameshwor34](https://github.com/Rameshwor34) · National College of Engineering, Tribhuvan University |
| **Sudip Dhungana** | National College of Engineering, Tribhuvan University |

<br>

<div align="center">
<sub>Built milestone by milestone, one verified <code>RBCO-NNN</code> commit at a time. Synthetic results only; read the <a href="#11-limitations">limitations</a> before citing a number.</sub>
</div>
