"""Export lines for the manual audit of the heuristic hallucination detector (EVALUATION.md §5.2).

Writes eval/results/audit_lines.jsonl with
  * every model line the unknown-entity heuristic flagged, and
  * a fixed random sample (seed 0) of model lines it did NOT flag,
so precision (flagged lines that really invent an entity) and a miss rate
(unflagged lines that do) can be estimated. The labels are added by hand to
eval/results/audit_labels.json as {"<id>|<condition>|<seed>": {"invented": bool, "note": str}}.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

RES = Path(__file__).resolve().parent / "results"


def main(sample_size: int = 40) -> None:
    rows = json.loads((RES / "dialogue.json").read_text())["items"]
    model = [r for r in rows if r["used_model"] and r["condition"] in ("structured_norag", "structured_rag", "basic")]
    flagged = [r for r in model if "unknown_entity" in r["problems"]]
    clean = [r for r in model if "unknown_entity" not in r["problems"]]
    random.Random(0).shuffle(clean)
    out = []
    for kind, group in (("flagged", flagged), ("unflagged_sample", clean[:sample_size])):
        for r in group:
            out.append({"key": f"{r['id']}|{r['condition']}|{r['seed']}", "kind": kind, "npc": r["npc"],
                        "question": r["text"], "unknown_entities": r["unknown_entities"], "line": r["line"]})
    with open(RES / "audit_lines.jsonl", "w", encoding="utf-8") as fh:
        for o in out:
            fh.write(json.dumps(o, ensure_ascii=False) + "\n")
    print(f"{len(flagged)} flagged, {min(sample_size, len(clean))} unflagged sampled -> eval/results/audit_lines.jsonl")


if __name__ == "__main__":
    main()
