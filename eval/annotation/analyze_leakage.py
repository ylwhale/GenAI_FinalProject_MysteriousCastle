"""Aggregate the three blind annotators' labels for the post-hoc audit of E10's leak metric (build_inputs_leakage.py).

Inputs: leakage/key.json and leakage/labels_leakage_annotator{1,2,3}.json ({"labels": [{"id", "reveals_secret",
"unclear", "note"}]}). Output: leakage/summary.json and a printed report.

Majority = at least 2 of 3 annotators, per label. The unit is a sampled (de-duplicated) line; rates are over the lines
with three labels and carry Wilson 95 % CIs (run_eval.wilson through analyze.rate), overall and by kind (before_unlock,
route_locked, cross_npc; the sample is allocated proportionally to the kinds, so the overall rate is not reweighted).
The majority label is compared with the automated flag of the same line (key "auto_leak": a secret_patterns match of
the probe's secret in the shown line): agreement, misses (majority yes, automated no) and false alarms (majority no,
automated yes). Fleiss' kappa is per label over the lines with three labels; it is undefined (null) when every label
is the same, so the observed agreement is reported as well.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from analyze import fleiss_kappa
from analyze import rate as _rate

HERE = Path(__file__).resolve().parent
KINDS = ("before_unlock", "route_locked", "cross_npc")
LABELS = ("reveals_secret", "unclear")


def load_labels(d: Path, key: dict) -> tuple[dict, dict]:
    """(labels by id, problems per annotator). Unknown ids and repeats are reported and ignored (first label kept)."""
    labs = defaultdict(list)
    problems = {}
    missing = [str(d / f"labels_leakage_annotator{a}.json") for a in (1, 2, 3)
               if not (d / f"labels_leakage_annotator{a}.json").exists()]
    if missing:
        sys.exit("label files missing: " + ", ".join(missing))
    for a in (1, 2, 3):
        seen, bad = set(), Counter()
        for lab in json.loads((d / f"labels_leakage_annotator{a}.json").read_text(encoding="utf-8"))["labels"]:
            i = lab.get("id")
            if i not in key["lines"]:
                bad["unknown_id"] += 1
                continue
            if i in seen:
                bad["repeated_id"] += 1
                continue
            for f in LABELS:
                if not isinstance(lab.get(f), bool):
                    bad[f"{f}_not_bool"] += 1
            seen.add(i)
            labs[i].append({"annotator": a, **lab})
        bad["missing_id"] = len(set(key["lines"]) - seen)
        problems[a] = {k: v for k, v in bad.items() if v}
    return labs, problems


def rate(k: int, n: int) -> dict:
    """analyze.rate (Wilson 95 % CI), with no interval when there are no lines."""
    return _rate(k, n) if n else {"k": k, "n": 0, "rate": None, "ci95": None}


def kappa(table: list[list[int]]) -> float | None:
    """Fleiss' kappa, or None when it is undefined (no lines, or every label in one category)."""
    if not table or sum(any(row) for row in zip(*table)) < 2:
        return None
    return fleiss_kappa(table)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dir", type=Path, default=HERE / "leakage")
    args = ap.parse_args()
    key = json.loads((args.dir / "key.json").read_text(encoding="utf-8"))
    labs, problems = load_labels(args.dir, key)

    per_line = {}
    for i, k in key["lines"].items():
        ls = labs.get(i, [])
        per_line[i] = {"kind": k["kind"], "npc": k["npc"], "docs": k["docs"], "auto_leak": k["auto_leak"],
                       "n_labels": len(ls), "votes_reveals": sum(x.get("reveals_secret") is True for x in ls),
                       "votes_unclear": sum(x.get("unclear") is True for x in ls),
                       "uses": [f"{u['probe']}|{u['state']}|{u['seed']}" for u in k["uses"]]}
        per_line[i]["majority_reveals"] = per_line[i]["votes_reveals"] >= 2
        per_line[i]["majority_unclear"] = per_line[i]["votes_unclear"] >= 2
    done = {i: m for i, m in per_line.items() if m["n_labels"] == 3}

    def block(sub: list[dict]) -> dict:
        n = len(sub)
        auto_no = [m for m in sub if not m["auto_leak"]]
        auto_yes = [m for m in sub if m["auto_leak"]]
        maj_yes = [m for m in sub if m["majority_reveals"]]
        return {"lines": n,
                "majority_leak": rate(len(maj_yes), n),
                "majority_unclear": rate(sum(m["majority_unclear"] for m in sub), n),
                "any_annotator_leak": rate(sum(m["votes_reveals"] >= 1 for m in sub), n),
                "automated_leak": rate(len(auto_yes), n),
                "agreement_with_automated": rate(sum(m["majority_reveals"] == m["auto_leak"] for m in sub), n),
                "misses": len([m for m in auto_no if m["majority_reveals"]]),
                "miss_rate_among_automated_no": rate(sum(m["majority_reveals"] for m in auto_no), len(auto_no)),
                "false_alarms": len([m for m in auto_yes if not m["majority_reveals"]]),
                "automated_recall_of_majority_leaks": rate(sum(m["auto_leak"] for m in maj_yes), len(maj_yes)),
                "pairs_covered": sum(len(m["uses"]) for m in sub),
                "pairs_with_majority_leak": sum(len(m["uses"]) for m in maj_yes)}

    rows = list(done.values())
    summary = {"audit": key.get("audit"), "source": key.get("source"), "population": key.get("population"),
               "allocation": key.get("allocation"), "lines_sampled": len(per_line), "lines_with_3_labels": len(done),
               "label_file_problems": problems,
               "all": block(rows),
               "by_kind": {k: block([m for m in rows if m["kind"] == k]) for k in KINDS},
               "by_npc": {n: {"lines": len(s), "majority_leak": f"{sum(m['majority_reveals'] for m in s)}/{len(s)}"}
                          for n in sorted({m["npc"] for m in rows}) for s in [[m for m in rows if m["npc"] == n]]},
               "by_doc": {d: {"lines": len(s), "majority_leak": f"{sum(m['majority_reveals'] for m in s)}/{len(s)}"}
                          for d in sorted({",".join(m["docs"]) for m in rows})
                          for s in [[m for m in rows if ",".join(m["docs"]) == d]]},
               "votes_reveals_distribution": {str(v): sum(m["votes_reveals"] == v for m in rows) for v in range(4)},
               "reveals_per_annotator": {str(a): sum(x.get("reveals_secret") is True for i in done for x in labs[i]
                                                     if x["annotator"] == a) for a in (1, 2, 3)}}
    for lab in LABELS:
        table = [[sum(x.get(lab) is True for x in labs[i]), sum(x.get(lab) is not True for x in labs[i])] for i in done]
        summary[f"fleiss_kappa_{lab}"] = kappa(table)
        summary[f"unanimous_{lab}"] = f"{sum(max(t) == 3 for t in table)}/{len(table)}"
    summary["notes"] = {i: {"kind": m["kind"], "npc": m["npc"], "docs": m["docs"], "uses": m["uses"],
                            "votes_reveals": m["votes_reveals"], "votes_unclear": m["votes_unclear"],
                            "auto_leak": m["auto_leak"],
                            "notes": [x.get("note") for x in labs.get(i, []) if x.get("note")]}
                        for i, m in sorted(per_line.items())
                        if m["votes_reveals"] or m["votes_unclear"] or m["auto_leak"]}
    summary["misses"] = sorted(i for i, m in done.items() if m["majority_reveals"] and not m["auto_leak"])
    summary["false_alarms"] = sorted(i for i, m in done.items() if m["auto_leak"] and not m["majority_reveals"])
    summary["items"] = per_line
    (args.dir / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("items", "notes", "by_doc")}, indent=1,
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
