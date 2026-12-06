"""Aggregate the blind labels for E6b (EVALUATION.md §6.7): grounded epilogue v2 vs. v3 on held-out histories.

Inputs: e6b/key.json and e6b/labels_epilogues_annotator{1,2,3}.json. Output: e6b/summary.json and a printed report.
Majority = at least 2 of 3 annotators. A claim is an "ending contradiction" when the annotator's reason says it
contradicts the ending or the Shadow's fate (the error class v3 targets); every other error is counted as well.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from analyze import fleiss_kappa, mcnemar, rate

HERE = Path(__file__).resolve().parent / "e6b"
ENDING = re.compile(r"contradict\w*\s+(?:the\s+)?(?:\w+\s+)?ending|unravel|laid down|remembered|was destroyed|destroyed|"
                    r"shadow (?:was )?gone|no longer|ending", re.I)


def main() -> None:
    key = json.loads((HERE / "key.json").read_text())
    labs = defaultdict(list)
    for a in (1, 2, 3):
        for lab in json.loads((HERE / f"labels_epilogues_annotator{a}.json").read_text())["labels"]:
            labs[lab["id"]].append(lab)
    rows = defaultdict(list)
    paired = defaultdict(dict)
    hist = defaultdict(lambda: defaultdict(list))
    items = {}
    for i, uses in key["epilogues"].items():
        ls = labs.get(i, [])
        ev = sum(bool(l["event_errors"]) for l in ls) >= 2
        lo = sum(bool(l["lore_errors"]) for l in ls) >= 2
        end = sum(any(ENDING.search(e.split(" -- ", 1)[-1]) for e in l["event_errors"]) for l in ls) >= 2
        for u in uses:
            m = u["mode"]
            rows[m].append({"event": ev, "lore": lo, "ending": end, "any": ev or lo, "n_labels": len(ls)})
            paired[(u["history"], u["seed"])][m] = {"any": ev or lo, "event": ev, "lore": lo}
            hist[u["history"]][m].append(ev or lo)
            items[i] = {"mode": m, "history": u["history"], "seed": u["seed"], "event": ev, "lore": lo, "ending": end}
    out = {"by_version": {}}
    for m, rs in sorted(rows.items()):
        n = len(rs)
        out["by_version"][m] = {k: rate(sum(r[k] for r in rs), n) for k in ("any", "event", "lore", "ending")}
        out["by_version"][m]["items_missing_labels"] = sum(r["n_labels"] < 3 for r in rs)
    for k in ("any", "event", "lore"):
        ps = [v for v in paired.values() if "grounded_v2" in v and "grounded_v3" in v]
        b = sum(v["grounded_v2"][k] and not v["grounded_v3"][k] for v in ps)
        c = sum(v["grounded_v3"][k] and not v["grounded_v2"][k] for v in ps)
        out[f"paired_{k}_v2_vs_v3"] = {"pairs": len(ps), "only_v2": b, "only_v3": c, "mcnemar_p": mcnemar(b, c)}
    out["by_history_any_error"] = {h: {m: f"{sum(v)}/{len(v)}" for m, v in sorted(d.items())} for h, d in sorted(hist.items())}
    for kind in ("event_errors", "lore_errors"):
        t = [[sum(bool(l[kind]) for l in ls), sum(not l[kind] for l in ls)] for ls in labs.values() if len(ls) == 3]
        out[f"fleiss_kappa_{kind}"] = fleiss_kappa(t)
    out["items"] = items
    (HERE / "summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "items"}, indent=1))


if __name__ == "__main__":
    main()
