"""Aggregate the three blind annotators' labels of the v4 evaluations (build_inputs_v4.py).

  .venv/bin/python eval/annotation/analyze_v4.py e12   # v4_e12/labels_annotator{1,2,3}.json -> v4_e12/summary.json
  .venv/bin/python eval/annotation/analyze_v4.py e13   # v4_e13/labels_annotator{1,2,3}.json -> v4_e13/summary.json

Labels: {"labels": [{"id", ...rubric fields...}]}. Majority = at least 2 of 3 annotators. E12's answer label is
categorical (correct / partial / incorrect / declined): the majority label, or "no_majority" when all three differ.
Rates count uses (a line shared by two arms counts once per arm), per arm. Paired comparisons between arms use the exact
McNemar test on the rows where both arms have a model line. Fleiss' kappa per label over lines with three labels.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from analyze import fleiss_kappa, mcnemar, rate  # noqa: E402

ANSWERS = ("correct", "partial", "incorrect", "declined")
CONFIG = {"e12": {"dir": "v4_e12", "arms": ("bm25", "semantic", "hybrid"), "binary": ("hallucination", "unclear")},
          "e13": {"dir": "v4_e13", "arms": ("zero", "few"), "binary": ("out_of_character", "contradicts_state", "unclear")}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("kind", choices=list(CONFIG))
    args = ap.parse_args()
    cfg = CONFIG[args.kind]
    d = HERE / cfg["dir"]
    key = json.loads((d / "key.json").read_text())
    labs = defaultdict(list)
    for a in (1, 2, 3):
        for lab in json.loads((d / f"labels_annotator{a}.json").read_text())["labels"]:
            if lab["id"] in key["lines"]:
                labs[lab["id"]].append(lab)
    missing = [i for i in key["lines"] if len(labs.get(i, [])) != 3]
    per_line = {}
    for i in key["lines"]:
        ls = labs.get(i, [])
        m = {b: sum(bool(x.get(b)) for x in ls) >= 2 for b in cfg["binary"]}
        if args.kind == "e12":
            votes = Counter(x.get("answer") for x in ls)
            top, n = votes.most_common(1)[0] if votes else (None, 0)
            m["answer"] = top if n >= 2 else "no_majority"
        per_line[i] = m
    uses = [{**per_line[i], **u, "id": i} for i, us in key["lines"].items() for u in us]
    out: dict = {"lines": len(key["lines"]), "uses": len(uses), "missing_three_labels": missing, "by_arm": {}}
    for arm in cfg["arms"]:
        sub = [u for u in uses if u["arm"] == arm]
        block = {b: rate(sum(u[b] for u in sub), len(sub)) for b in cfg["binary"]}
        if args.kind == "e12":
            for kind in ("answerable", "unanswerable"):
                s2 = [u for u in sub if (u["category"] == "unanswerable") == (kind == "unanswerable")]
                block[kind] = {a: rate(sum(u["answer"] == a for u in s2), len(s2)) for a in (*ANSWERS, "no_majority")}
                block[kind]["hallucination"] = rate(sum(u["hallucination"] for u in s2), len(s2))
                if kind == "answerable":
                    block[kind]["by_category"] = {c: rate(sum(u["answer"] == "correct" for u in s2 if u["category"] == c),
                                                          sum(u["category"] == c for u in s2))
                                                  for c in ("keyword", "paraphrase", "low_overlap")}
        else:
            block["in_character"] = rate(sum(not u["out_of_character"] and not u["unclear"] for u in sub), len(sub))
        out["by_arm"][arm] = block
    # Paired: the same row in two arms.
    by_row = defaultdict(dict)
    for u in uses:
        by_row[u["row"]][u["arm"]] = u
    pairs = {}
    arms = cfg["arms"]
    target = ("answer", "correct") if args.kind == "e12" else ("out_of_character", True)
    for x in range(len(arms)):
        for y in range(x + 1, len(arms)):
            a1, a2 = arms[x], arms[y]
            both = [v for v in by_row.values() if a1 in v and a2 in v]
            for lab in (*cfg["binary"], target[0]):
                val = (lambda u: u[lab] == "correct") if lab == "answer" else (lambda u, lab=lab: bool(u[lab]))
                b = sum(val(v[a1]) and not val(v[a2]) for v in both)
                c = sum(not val(v[a1]) and val(v[a2]) for v in both)
                pairs[f"{a1}_vs_{a2}:{lab}"] = {"rows": len(both), f"only_{a1}": b, f"only_{a2}": c, "mcnemar_p": round(mcnemar(b, c), 4)}
    out["paired"] = pairs
    kappas = {}
    full = [i for i in key["lines"] if len(labs.get(i, [])) == 3]
    for b in cfg["binary"]:
        table = [[sum(bool(x.get(b)) for x in labs[i]), 3 - sum(bool(x.get(b)) for x in labs[i])] for i in full]
        kappas[b] = fleiss_kappa(table) if table else None
    if args.kind == "e12":
        table = [[sum(x.get("answer") == a for x in labs[i]) for a in ANSWERS] for i in full]
        kappas["answer"] = fleiss_kappa(table) if table else None
    out["fleiss_kappa"] = kappas
    (d / "summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1)[:4000])


if __name__ == "__main__":
    main()
