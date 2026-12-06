"""Aggregate the three blind annotators' labels (EVALUATION.md §6.5, §6.6).

Inputs: key.json (opaque id -> conditions), labels_lines_annotator{1,2,3}.json and
labels_epilogues_annotator{1,2,3}.json written from the annotation workflow's output.
Output: summary.json and a printed report. Majority = at least 2 of 3 annotators.
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from run_eval import wilson  # noqa: E402

LABELS = ("contradicts", "consistent", "unclear")


def fleiss_kappa(table: list[list[int]]) -> float:
    n = sum(table[0])
    N = len(table)
    p = [sum(row[j] for row in table) / (N * n) for j in range(len(table[0]))]
    P = [(sum(c * c for c in row) - n) / (n * (n - 1)) for row in table]
    Pbar, Pe = sum(P) / N, sum(x * x for x in p)
    return round((Pbar - Pe) / (1 - Pe), 3) if Pe < 1 else 1.0


def mcnemar(b: int, c: int) -> float:
    """Exact two-sided McNemar test on the discordant pair counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n
    return round(min(1.0, 2 * tail), 4)


def rate(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 3) if n else None, "ci95": [round(lo, 3), round(hi, 3)]}


def main() -> None:
    key = json.loads((HERE / "key.json").read_text())
    out = {}
    # ------------------------------------------------------------- lines
    votes = defaultdict(list)
    for a in (1, 2, 3):
        for lab in json.loads((HERE / f"labels_lines_annotator{a}.json").read_text())["labels"]:
            votes[lab["id"]].append(lab["label"])
    majority = {}
    for i, vs in votes.items():
        c = Counter(vs).most_common(1)[0]
        majority[i] = c[0] if c[1] >= 2 else "split"
    table = [[vs.count(l) for l in LABELS] for vs in votes.values() if len(vs) == 3]
    out["lines_fleiss_kappa"] = fleiss_kappa(table)
    out["lines_complete"] = f"{len(table)}/{len(key['lines'])} items with 3 labels"
    by_arm = defaultdict(list)
    per_annotator = defaultdict(lambda: defaultdict(Counter))
    raw = {a: {lab["id"]: lab["label"] for lab in json.loads((HERE / f"labels_lines_annotator{a}.json").read_text())["labels"]}
           for a in (1, 2, 3)}
    for i, uses in key["lines"].items():
        for u in uses:
            if not u.get("acted", True):  # only turns where the engine applied an action
                continue
            by_arm[f"{u['source']}:{u['arm']}"].append((u["item"], majority.get(i, "missing")))
            for a in (1, 2, 3):
                per_annotator[f"{u['source']}:{u['arm']}"][a][raw[a].get(i, "missing")] += 1
    out["lines_by_condition"] = {}
    for arm, rows in sorted(by_arm.items()):
        n = len(rows)
        cnt = Counter(lab for _, lab in rows)
        out["lines_by_condition"][arm] = {"n": n, "contradicts": rate(cnt["contradicts"], n),
                                          "unclear_or_split": cnt["unclear"] + cnt["split"], "missing": cnt["missing"],
                                          "contradicts_per_annotator": [per_annotator[arm][a]["contradicts"] for a in (1, 2, 3)]}
    # paired: old action-turn prompt (+ consistency check) vs. fixed action sentence, same items and seeds
    old = dict(by_arm.get("action_lines:v2_check", []))
    new = dict(by_arm.get("action_lines:action_sentence", []))
    both = sorted(set(old) & set(new))
    b = sum(old[k] == "contradicts" and new[k] != "contradicts" for k in both)
    c = sum(old[k] != "contradicts" and new[k] == "contradicts" for k in both)
    out["lines_paired_v2_check_vs_action_sentence"] = {"pairs": len(both), "only_old_contradicts": b, "only_new_contradicts": c,
                                                       "mcnemar_p": mcnemar(b, c)}
    # agreement with the earlier single-annotator labels (consistency_labels.json, check_off arm)
    manual = json.loads((HERE.parent / "results" / "consistency_labels.json").read_text())["check_off"]
    pairs = [(manual[item]["label"], lab) for item, lab in by_arm.get("consistency:check_off", [])]
    agree = sum(m == l for m, l in pairs)
    out["agreement_with_earlier_manual_labels"] = {"agree": agree, "n": len(pairs),
                                                   "disagreements": [(m, l) for m, l in pairs if m != l]}
    # ------------------------------------------------------------- epilogues
    ev = defaultdict(list)
    for a in (1, 2, 3):
        for lab in json.loads((HERE / f"labels_epilogues_annotator{a}.json").read_text())["labels"]:
            ev[lab["id"]].append(lab)
    by_mode = defaultdict(list)
    by_hist = defaultdict(lambda: defaultdict(list))
    paired = defaultdict(dict)
    for i, uses in key["epilogues"].items():
        labs = ev.get(i, [])
        has_event = sum(bool(l["event_errors"]) for l in labs) >= 2
        has_lore = sum(bool(l["lore_errors"]) for l in labs) >= 2
        mean_event = sum(len(l["event_errors"]) for l in labs) / len(labs) if labs else math.nan
        for u in uses:
            by_mode[u["mode"]].append((has_event, has_lore, mean_event, len(labs)))
            by_hist[u["history"]][u["mode"]].append(has_event)
            paired[(u["history"], u["seed"])][u["mode"]] = has_event or has_lore
    out["epilogues_by_mode"] = {}
    for mode, rows in by_mode.items():
        n = len(rows)
        out["epilogues_by_mode"][mode] = {"n": n, "with_event_error": rate(sum(r[0] for r in rows), n),
                                          "with_lore_error": rate(sum(r[1] for r in rows), n),
                                          "mean_event_errors_per_epilogue": round(sum(r[2] for r in rows) / n, 2),
                                          "items_missing_labels": sum(r[3] < 3 for r in rows)}
    pairs = [v for v in paired.values() if "free" in v and "grounded" in v]
    b = sum(v["free"] and not v["grounded"] for v in pairs)
    c = sum(v["grounded"] and not v["free"] for v in pairs)
    out["epilogues_paired_any_error_free_vs_grounded"] = {"pairs": len(pairs), "only_free": b, "only_grounded": c,
                                                          "mcnemar_p": mcnemar(b, c)}
    out["epilogues_by_history"] = {h: {m: f"{sum(v)}/{len(v)}" for m, v in d.items()} for h, d in by_hist.items()}
    ek = [[sum(bool(l["event_errors"]) for l in labs), sum(not l["event_errors"] for l in labs)] for labs in ev.values() if len(labs) == 3]
    out["epilogues_fleiss_kappa_event_error"] = fleiss_kappa(ek) if ek else None
    (HERE / "summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
