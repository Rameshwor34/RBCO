"""Rebuild the normalized 90-item ledger from its published Git snapshots.

This is a one-time history migration. Normal status regeneration consumes the
resulting JSON and recalculates acceptance state from Git, current files, the
baseline registry, and the full-suite snapshot.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/development/RBCO_90_MILESTONE_LEDGER.json"
HISTORY = {
    "1-40": ("b2a773f", "docs/development/RBCO_90_MILESTONE_PROGRESS.md"),
    "41-50": ("c2ac46b", "docs/development/RBCO_90_MILESTONE_PROGRESS.md"),
    "51-79": ("f3070c7", "docs/development/RBCO_90_MILESTONE_PROGRESS.md"),
    "81-90": ("074cff4", "docs/EXPANSION_BACKLOG.md"),
}
MILESTONE_NUMBER = re.compile(r"^RBCO-(\d{3})$")
EB_NUMBER = re.compile(r"^EB-(\d{2})$")


def git(*arguments: str) -> str:
    completed = subprocess.run(
        ["git", *arguments], cwd=ROOT, text=True, capture_output=True, check=True
    )
    return completed.stdout


def blob(revision: str, path: str) -> list[str]:
    return git("show", f"{revision}:{path}").splitlines()


def cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def commit_index() -> list[tuple[str, str]]:
    rows = []
    for line in git("log", "--all", "--format=%H%x09%s").splitlines():
        full_hash, subject = line.split("\t", 1)
        rows.append((full_hash, subject))
    return rows


COMMITS = commit_index()


def resolve_commit(recorded: str, subject: str, status: str = "") -> str | None:
    token = recorded.strip().strip("`")
    if token and token != "—":
        try:
            return git("rev-parse", "--verify", f"{token}^{{commit}}").strip()
        except subprocess.CalledProcessError:
            pass
    published = re.search(r"(?:origin/main (?:includes|tip) )([0-9a-f]{7,40})", status)
    if published:
        try:
            return git("rev-parse", "--verify", f"{published.group(1)}^{{commit}}").strip()
        except subprocess.CalledProcessError:
            pass
    exact = [full_hash for full_hash, message in COMMITS if message == subject]
    return exact[0] if exact else None


def commit_files(full_hash: str | None) -> list[str]:
    if not full_hash:
        return []
    return [
        path for path in git("diff-tree", "--no-commit-id", "--name-only", "-r", full_hash).splitlines()
        if path
    ]


def historical_rows(revision: str, path: str, first: int, last: int) -> list[dict[str, object]]:
    result = []
    for line in blob(revision, path):
        if not line.startswith("|"):
            continue
        row = cells(line)
        if not row:
            continue
        if row[0].isdigit() and len(row) >= 8:
            number = int(row[0])
            if first <= number <= last:
                title, recorded, subject, files, acceptance, status = row[2:8]
                full_hash = resolve_commit(recorded, subject, status)
                file_list = [part.strip().strip("`") for part in files.split(",") if part.strip()]
                tests = [name for name in file_list if name.startswith("tests/")]
                result.append({
                    "ordinal": number,
                    "id": f"RBCO-{number + 60:03d}",
                    "title": title,
                    "commit": full_hash,
                    "recorded_commit": recorded.strip("`"),
                    "subject": subject.strip("`"),
                    "acceptance": acceptance,
                    "evidence_paths": file_list,
                    "test_paths": tests,
                    "state": "accepted" if full_hash and status.startswith("committed") else "needs_review",
                    "history_source": f"{revision}:{path}",
                })
        elif row[0].startswith("RBCO-") and len(row) >= 4:
            match = MILESTONE_NUMBER.fullmatch(row[0])
            if match:
                milestone_id = int(match.group(1))
                number = milestone_id - 63
                if first <= number <= last:
                    recorded, title, acceptance = row[1:4]
                    full_hash = resolve_commit(recorded, title)
                    files = commit_files(full_hash)
                    result.append({
                        "ordinal": number,
                        "id": row[0],
                        "title": title,
                        "commit": full_hash,
                        "recorded_commit": recorded.strip("`"),
                        "subject": None,
                        "acceptance": acceptance,
                        "evidence_paths": files,
                        "test_paths": [name for name in files if name.startswith("tests/")],
                        "state": "accepted" if full_hash else "needs_review",
                        "history_source": f"{revision}:{path}",
                    })
    return result


def backlog_rows(revision: str, path: str) -> list[dict[str, object]]:
    items = []
    for line in blob(revision, path):
        if not line.startswith("| EB-"):
            continue
        row = cells(line)
        if len(row) < 6:
            continue
        eb = EB_NUMBER.fullmatch(row[0])
        rbco = MILESTONE_NUMBER.fullmatch(row[1])
        if not eb or not rbco:
            continue
        eb_number = int(eb.group(1))
        # EB-44 is milestone 80, so EB-45..54 map to milestones 81..90.
        ordinal = 36 + eb_number
        if ordinal < 80 or ordinal > 90:
            continue
        title, acceptance, _, old_state = row[2:6]
        commit = None
        evidence: list[str] = []
        test_paths: list[str] = []
        state = "queued"
        if ordinal == 80:
            commit = git("rev-parse", "074cff4^{commit}").strip()
            evidence = ["src/rbco/baselines/centrality_hardening.py", "src/rbco/baselines/command.py"]
            test_paths = ["tests/test_cli/test_baselines_command.py"]
            state = "in_progress"
        items.append({
            "ordinal": ordinal,
            "id": row[1],
            "eb_id": row[0],
            "title": title,
            "commit": commit,
            "recorded_commit": None,
            "subject": None,
            "acceptance": acceptance,
            "evidence_paths": evidence,
            "test_paths": test_paths,
            "state": state,
            "history_source": f"{revision}:{path}",
            "historical_backlog_state": old_state,
        })
    return items


def build() -> dict[str, object]:
    rows = historical_rows(*HISTORY["1-40"], 1, 40)
    rows.extend(historical_rows(*HISTORY["41-50"], 41, 50))
    rows.extend(historical_rows(*HISTORY["51-79"], 51, 79))
    rows.extend(backlog_rows(*HISTORY["81-90"]))
    rows.sort(key=lambda item: int(item["ordinal"]))
    if [row["ordinal"] for row in rows] != list(range(1, 91)):
        missing = sorted(set(range(1, 91)) - {int(row["ordinal"]) for row in rows})
        duplicates = [number for number in range(1, 91) if sum(row["ordinal"] == number for row in rows) != 1]
        raise RuntimeError(f"ledger migration produced a non-90 row set; missing={missing}; duplicates={duplicates}")

    # The prior closure claims for these baselines are superseded by the live
    # registry audit. Keep the original commits and acceptance text as history.
    rows[77]["state"] = "reopened"
    rows[77]["audit_reason"] = "B5 static-robust is explicitly unimplemented in the current registry."
    rows[78]["state"] = "reopened"
    rows[78]["audit_reason"] = "The deleted B4 sample-average test showed a static schedule; no B4 optimizer is registered."
    return {
        "schema": "rbco.milestone-ledger.v1",
        "target_count": 90,
        "historical_claim": {"completed": 79, "at_commit": "f3070c7", "note": "Superseded where current acceptance evidence is absent."},
        "history_anchors": {key: {"commit": revision, "path": path} for key, (revision, path) in HISTORY.items()},
        "milestones": rows,
    }


def main() -> int:
    ledger = build()
    OUTPUT.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(ledger['milestones'])} milestones to {OUTPUT.relative_to(ROOT)}")
    print(f"accepted={sum(item['state'] == 'accepted' for item in ledger['milestones'])}; reopened=2; queued=10; in-progress=1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
