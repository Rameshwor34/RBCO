# Dataset review (2026-12-17)

**Goal.** Find a public, licensed source of measured outcomes that can
parameterise RBCO link probabilities. Two kinds would qualify: measured
probabilities that an injected instruction makes an LLM agent take an
unintended tool action, or measured transmission between agents.

| Source | Venue | What it measures | Used? | Reason |
|---|---|---|---|---|
| AgentDojo v1 results | NeurIPS 2024 D&B (A*) | Targeted attack success over 629 fixed security cases per model, defence and attack | **Yes** | Fixed denominator, so counts are recoverable and verified for all 28 rows. Tiny (2.7 KB). |
| Agent Security Bench | ICLR 2025 (A*) | Attack and defence success across 10 scenarios | Not yet | Strong next candidate. Per-configuration counts have not been verified with the same procedure. |
| InjecAgent | ACL Findings 2024 | Indirect prompt-injection success | No | Findings is not CORE A*. |
| AgentHarm | ICLR 2025 (A*) | Harmful-request compliance | No | Measures misuse by the user, not injected propagation. |
| Kaggle: AI Agent Evasion; Prompt-Injection & Jailbreak; incident lists | — | Text labels | No | Label prompts, not tool-call outcomes. No edge probability can be derived. |
| Kaggle: AI agent multi-step tool attack competition | — | Live sandbox | No | No downloadable trace data; needs an account. |
| CIC-IDS2017 (`MachineLearningCVE/`, 847 MB, local, git-ignored) | Q1-cited dataset | Network flows | No | No RBCO code reads it, and it is not agent data. |

**Storage.** CIC-IDS2017 is the largest item in the checkout (847 MB). It
is git-ignored and unused, so deleting the local copy loses nothing that the
repository depends on. The repository's added data is 2.7 KB.
