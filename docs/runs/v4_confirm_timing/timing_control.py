"""Timing control for the confirmation check (eval/results/v4_confirm_check.json ran on battery with Low Power Mode on,
the recorded v4 arm in v4_defaults_regression.json on AC). Runs the first N E11 items through the recorded v4 arm and
the v4_confirm arm, alternating per item, in one process under the current power state; writes only to the path given.
Usage: timing_control.py N OUT.json LABEL"""
import json, sys, time, statistics as st
sys.path.insert(0, ".")
sys.path.insert(0, "eval")
import run_eval_v4
from run_eval_v4 import V4_DEFAULTS, V4_CONFIRM, _consequential_arm, _load_result, load_llm
import v3_common as v3

n, out_path, label = int(sys.argv[1]), sys.argv[2], sys.argv[3]
reg = _load_result("v4_defaults_regression")
chk = _load_result("v4_confirm_check")
items = {it["id"]: it for it in v3.load_dataset("consequential")}
rows = reg["items"]["consequential"][:n]
chk_by_id = {r["id"]: r for r in chk["items"]["consequential"]}
llm = load_llm()
res = []
t0 = time.time()
for k, r in enumerate(rows):
    order = (("v4", V4_DEFAULTS), ("v4_confirm", V4_CONFIRM)) if k % 2 == 0 else (("v4_confirm", V4_CONFIRM), ("v4", V4_DEFAULTS))
    row = {"id": r["id"], "recorded_v4_s": r["v4"]["seconds"], "check_v4_confirm_s": chk_by_id[r["id"]]["v4_confirm"]["seconds"]}
    for arm, cfg in order:
        x = _consequential_arm(llm, items[r["id"]], r["seed"], cfg)
        row[f"now_{arm}_s"] = x["seconds"]
        row[f"now_{arm}_same_line_as_recorded_v4"] = x["line"] == r["v4"]["line"]
    res.append(row)
    print(json.dumps(row), flush=True)


def med(key):
    return round(st.median(x[key] for x in res), 3)


summary = {"label": label, "n": len(res), "wall_s": round(time.time() - t0, 1),
           "median_s": {k: med(k) for k in ("recorded_v4_s", "check_v4_confirm_s", "now_v4_s", "now_v4_confirm_s")},
           "median_ratio_now_v4_over_recorded_v4": round(st.median(x["now_v4_s"] / x["recorded_v4_s"] for x in res), 3),
           "median_ratio_now_v4_confirm_over_now_v4": round(st.median(x["now_v4_confirm_s"] / x["now_v4_s"] for x in res), 3),
           "same_line_as_recorded_v4": {a: sum(x[f"now_{a}_same_line_as_recorded_v4"] for x in res) for a in ("v4", "v4_confirm")}}
print(json.dumps(summary, indent=1))
json.dump({"summary": summary, "rows": res}, open(out_path, "w"), indent=1)
