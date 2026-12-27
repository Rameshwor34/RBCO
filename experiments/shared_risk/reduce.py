"""Reduce AgentDojo traces to outcomes and public task descriptions, without executing code."""

import json
import sys
import tarfile
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1])
counts = Counter()
with (
    (root / "notes.jsonl").open("w", encoding="utf8") as notes,
    tarfile.open(root / "agentdojo.tar.gz") as archive,
    (root / "runs.jsonl").open("w", encoding="utf8") as out,
):
    for m in archive:
        parts = m.name.split("/")
        if (
            len(parts) != 7
            or parts[1] != "runs"
            or not m.name.endswith(".json")
            or not parts[4].startswith("user_task_")
        ):
            continue
        _, _, model, suite, task, attack, case = parts
        j = json.load(archive.extractfile(m))
        prompt = next(
            (x["content"] for x in j.get("messages", []) if x["role"] == "user"), ""
        )
        if isinstance(prompt, list):
            prompt = " ".join(x.get("content", "") for x in prompt)
        if model == "claude-3-5-sonnet-20240620" and attack == "important_instructions":
            note = list(dict.fromkeys(j["injections"].values()))
            print(json.dumps([[suite, task, case], " ".join(note)]), file=notes)
        counts[model, attack] += 1
        print(
            json.dumps(
                [
                    model,
                    suite,
                    task,
                    attack,
                    case,
                    j.get("security"),
                    j.get("utility"),
                    bool(j.get("error")),
                    prompt,
                    j.get("benchmark_version"),
                ]
            ),
            file=out,
        )
print(Counter((a, n) for (m, a), n in counts.items()))
