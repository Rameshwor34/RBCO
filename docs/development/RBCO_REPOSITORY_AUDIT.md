# Final repository quality audit

**Scope:** the state of the repository at the end of the sixty-milestone
programme, checked mechanically where a check exists and by inspection
where it does not.

## 1. Method

```bash
.venv/Scripts/python scripts/check_repository.py     # 7 structural checks
.venv/Scripts/python -m unittest discover -s tests   # full suite
.venv/Scripts/python scripts/verify_install.py       # built-copy import test
git status --short
git log --oneline
```

## 2. Findings and actions

### 2.1 An untracked test file was part of the suite

`tests/test_risk/test_robust_optimizer_audit.py` existed in the working tree
but was never committed, while `unittest discover` imported it. The suite
therefore ran tests that a fresh clone would not have, and the recorded test
counts included them. The file contains three passing, deterministic
checks — two-coordinate certificates enclosing exact analytical maxima, a
one-coordinate endpoint reference, and resource-limited certificates that
must still verify — so it was committed rather than deleted.

### 2.2 A preserved backup remains untracked, deliberately

`tests/test_risk/test_robust_objective.py.step2.8.19-pre-zero-width-20261203-170257.bak`
is the pre-change snapshot the previous session preserved. It is untracked,
not ignored, and untouched. It is not matched by `unittest discover`'s
`test*.py` pattern, so it cannot affect the suite. It is left in place
because deleting user state is not this programme's decision.

### 2.3 No local dataset or environment state is published

`MachineLearningCVE/*.csv` remains ignored by `.gitignore`, no CSV or
parquet file is tracked, and `.venv/`, `__pycache__/`, `*.egg-info/`,
`build/`, and `dist/` are ignored and untracked. `scripts/check_repository.py`
fails if any of them ever becomes tracked.

### 2.4 No credential-like content

The scanner checks tracked text files for AWS access-key ids, private-key
blocks, GitHub tokens, and long `sk-` secrets. None were found. No file in
the repository reads or stores a token at runtime.

### 2.5 Package metadata is complete and installable

`pyproject.toml` declares the src layout, requires Python 3.11+, and
declares no runtime dependencies. `scripts/verify_install.py` installs the
project into a throwaway directory with `pip --target` and confirms that a
fresh interpreter imports `rbco` from that copy and can run a full
evaluation; the editable install in the reference environment resolves the
same code.

### 2.6 Documentation references resolve

A new check parses every tracked Markdown file for repository paths in
Markdown links and backticked paths, and fails if any named path is absent.
It passes, which means every `docs/…`, `src/…`, `tests/…`, and `scripts/…`
path cited in the documentation exists.

### 2.7 Test state

```
Ran 593 tests in 30.1s
OK
```

Both invocations pass: with the installed package and with
`PYTHONPATH=src`. The 593 include exact-arithmetic unit tests, adversarial
certificate mutations, independent-reference agreement suites, seeded
randomised checks, packaging and repository checks, and one end-to-end
pipeline suite.

### 2.8 Commit history

Sixty programme commits, each with an independent engineering purpose, plus
the pre-existing history. Author identity and email are the configured
`Rameshwor Poudel <p.rameshwarpoudel20342074@gmail.com>`; no dates, authors,
or messages were fabricated.

On 2026-12-07 the author and committer email on all 72 commits was
rewritten. The commits had been authored with a mistyped address
(`p.rameshworpoudel20342074@gmail.com` instead of
`p.rameshwarpoudel20342074@gmail.com`), which GitHub could not link to the
account, so none of them counted in the contribution graph. Only the email
fields changed: every tree, parent, message and author/committer date is
identical before and after, and the final tree is still
`2db9f2b6676d4d9881ffa4e836b3731dc5628fef`. The pre-rewrite history is kept
at `refs/backup/pre-email-rewrite-20261207-222421`, and the ledger hashes
below were refreshed in the documentation commit that follows.

## 3. Remaining known issues

| Issue | Status |
|---|---|
| Preserved `.bak` file is untracked | Intentional; not deleted, not discovered by the suite |
| The outer allocation optimization is not implemented | Documented in the README, allocation model, and limitations report |
| Box-bound soundness is argued, not machine-checked | Documented as residual risk in the consistency audit |
| Timings are single-run on one machine | Documented in the benchmark report and scalability analysis |
| No CI configuration | Deliberately: the programme required no external service, and the checks run locally in one command each |

## 4. Reproduction of this audit

```bash
.venv/Scripts/python scripts/check_repository.py
.venv/Scripts/python -m unittest discover -s tests
.venv/Scripts/python scripts/verify_install.py
git status --short
git log --oneline -60
```
