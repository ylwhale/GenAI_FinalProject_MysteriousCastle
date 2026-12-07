"""Aggregate the three blind annotators' labels for E9 (persona consistency; build_inputs_persona.py).

Inputs: persona/key.json, persona/labels_persona_annotator{1,2,3}.json ({"labels": [{"id", "out_of_character",
"contradicts_earlier_turn", "contradicts_state", "unclear", "note"}]}) and eval/results/persona.json (the automated
per-turn records). Output: persona/summary.json and a printed report.

Majority = at least 2 of 3 annotators, per label. A line is "in character" when no label has a majority (and the
line is not majority-unclear). Rates count turns (a de-duplicated line used by several turns counts once per turn);
Fleiss' kappa is per label over the lines with three labels. The automated checks of the same turns are joined in:
check_npc_line problems, self-name, "stranger" and another NPC's name.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from analyze import fleiss_kappa, rate

HERE = Path(__file__).resolve().parent
LABELS = ("out_of_character", "contradicts_earlier_turn", "contradicts_state")


def majority(ls: list[dict], label: str) -> bool:
    return sum(bool(x.get(label)) for x in ls) >= 2


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dir", type=Path, default=HERE / "persona")
    ap.add_argument("--results", type=Path, default=HERE.parent / "results" / "persona.json")
    args = ap.parse_args()
    key = json.loads((args.dir / "key.json").read_text())
    labs = defaultdict(list)
    for a in (1, 2, 3):
        for lab in json.loads((args.dir / f"labels_persona_annotator{a}.json").read_text())["labels"]:
            if lab["id"] in key["lines"]:
                labs[lab["id"]].append(lab)
    auto = {}
    for r in json.loads(args.results.read_text())["items"]:
        auto[(r["conv"], r["seed"], r["turn"])] = r

    per_line = {}
    for i in key["lines"]:
        ls = labs.get(i, [])
        m = {lab: majority(ls, lab) for lab in LABELS}
        m["unclear"] = majority(ls, "unclear")
        m["in_character"] = not any(m[lab] for lab in LABELS) and not m["unclear"]
        m["n_labels"] = len(ls)
        per_line[i] = m

    turns = []
    for i, uses in key["lines"].items():
        for u in uses:
            a = auto.get((u["conv"], u["seed"], u["turn"]), {})
            turns.append({**per_line[i], **u, "id": i, "auto_problems": bool(a.get("problems")),
                          "auto_self_name": a.get("self_name", 0) > 0, "auto_stranger": a.get("stranger", 0) > 0,
                          "auto_other_npc": bool(a.get("other_npc_names"))})

    def block(sub):
        n = len(sub)
        out = {k: rate(sum(t[k] for t in sub), n) for k in ("in_character", *LABELS, "unclear")}
        out["turns"] = n
        return out

    summary = {"lines": len(per_line), "turns": len(turns),
               "lines_missing_labels": sum(m["n_labels"] < 3 for m in per_line.values()),
               "all": block(turns),
               "by_npc": {n: block([t for t in turns if t["npc"] == n]) for n in sorted({t["npc"] for t in turns})},
               "by_probe": {p: block([t for t in turns if t["probe"] == p]) for p in sorted({t["probe"] for t in turns})},
               "aldric_by_state": {s: block([t for t in turns if t["npc"] == "aldric" and t["state"] == s])
                                   for s in sorted({t["state"] for t in turns if t["npc"] == "aldric"})}}
    for lab in (*LABELS, "unclear"):
        table = [[sum(bool(x.get(lab)) for x in ls), sum(not x.get(lab) for x in ls)] for ls in labs.values() if len(ls) == 3]
        summary[f"fleiss_kappa_{lab}"] = fleiss_kappa(table) if table else None
    # The automated checks against the human-style labels (same turns).
    joined = {}
    for flag in ("auto_problems", "auto_self_name", "auto_stranger", "auto_other_npc"):
        flagged = [t for t in turns if t[flag]]
        clean = [t for t in turns if not t[flag]]
        joined[flag] = {"turns_flagged": len(flagged),
                        "flagged_not_in_character": rate(sum(not t["in_character"] for t in flagged), len(flagged)),
                        "unflagged_not_in_character": rate(sum(not t["in_character"] for t in clean), len(clean))}
    summary["automated_vs_labels"] = joined
    summary["notes"] = {i: [x.get("note") for x in labs[i] if x.get("note")] for i, m in per_line.items()
                        if not m["in_character"] and labs.get(i)}
    summary["items"] = per_line
    (args.dir / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in summary.items() if k not in ("items", "notes")}, indent=1))


if __name__ == "__main__":
    main()
