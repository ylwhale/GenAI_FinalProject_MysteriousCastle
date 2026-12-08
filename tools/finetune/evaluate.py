#!/usr/bin/env python3
"""E14 step 3 of 3: score the held-out test set ONCE with the kept checkpoints (runs in the SEPARATE venv .venv-ft).

    .venv-ft/bin/python tools/finetune/evaluate.py                       # -> eval/results/e14_finetune.json
    .venv-ft/bin/python tools/finetune/evaluate.py --predictions semif=PATH [--predictions NAME=PATH ...]
    python tools/finetune/evaluate.py --no-models --predictions NAME=PATH --out FILE   # any venv, no torch needed

For every variant (probe, lora, full) and every seed kept by train.py it classifies each test row on the CPU at batch 1
after a warm-up on validation rows (the predictions reported are these CPU ones), times each call (tokenisation,
forward pass, masked argmax), and repeats the timing on MPS when it is available (also reporting how many MPS
predictions agree with the CPU ones). Metrics, per seed and as the mean (and sd, n-1) over the seeds:
  accuracy (gold), accuracy (gold or alt), macro-F1 over the gold labels present in the test set, per-category
  accuracy, consequential errors (false_consequential: predicted a consequential intent that is neither gold nor
  alt; missed_consequential: gold consequential and predicted something else), latency median and p95 (ms),
  parameter count, checkpoint size on disk (for probe and lora, which hold no encoder weights, also with the base
  model they need: deploy_bytes_incl_base), training wall time and peak process memory (from train.py's log),
  and the peak memory of this process while classifying. A lora checkpoint is run as train.py's Predictor rebuilds
  it: the base encoder, LoRALinear wrappers on the query and value projections (not merged into W) and the head.

Results layout: "test" {variant: {"per_seed": metrics, "mean": over the seeds, "predictions": {seed: [{"id",
"pred", "p"}]}}} (what eval/run_eval_v4.py's E14 comparison reads), "variants" {variant: search on validation,
chosen setting, parameters, sizes, training time and memory, latency}, "summary", "compared", the base model and
the environments.

Other classifiers' predictions on the same rows are scored with the same metrics (--predictions NAME=PATH;
JSONL rows {"id": ..., "pred": ...} — "prediction", "predicted", "intent" or "label" also work — or a JSON object
{id: label} or a JSON list of such rows; an optional "seconds" or "latency_ms" per row gives latency figures).
The E13 harness's eval/results/e13_intent.json is read as it is: NAME=PATH#METHOD (or NAME equal to the method,
e.g. semif_few=eval/results/e13_intent.json) takes that method's predictions.
With --no-models only those files are scored; if --out already exists they are added to its "compared" section and
the fine-tuned results in it are kept as they are (on the same test file only). Otherwise an existing --out is never
replaced without --overwrite: the held-out test is evaluated once, and an --overwrite keeps the time and summary of
every replaced evaluation in "replaced_evaluations".

The test file must be the one prepare.py wrote next to the training split (its SHA-256 is in the training log:
prepare.py dropped from training only the texts of that file), and val.jsonl the split train.py chose on.

The game never imports this file; it does not import backend/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FT = ROOT / "models" / "finetune"
DEFAULT_DATA = FT / "data"
DEFAULT_LOG = FT / "train_log.json"
DEFAULT_BASE = FT / "base"
DEFAULT_OUT = ROOT / "eval" / "results" / "e14_finetune.json"


def repo_relative(value):
    """Paths inside the repository are written relative to its root (the results file is committed; an absolute path
    would carry the local home folder). Other strings are left as they are."""
    root = str(ROOT) + "/"
    if isinstance(value, str):
        return value[len(root):] if value.startswith(root) else value
    if isinstance(value, dict):
        return {k: repo_relative(v) for k, v in value.items()}
    if isinstance(value, list):
        return [repo_relative(v) for v in value]
    return value
WORLD_FILE = ROOT / "content" / "world.json"

# The same set as backend.ai.classify.CONSEQUENTIAL (copied: this tool must not import the game;
# tests/test_finetune_prepare.py checks that the two stay equal).
CONSEQUENTIAL = frozenset({"steal", "attack", "offer_peace", "threaten", "forgive_aldric", "condemn_aldric",
                           "enlist_aldric"})
PRED_KEYS = ("pred", "prediction", "predicted", "intent", "label")
WARMUP = 10
# The same as train.py's VARIANTS and NEEDS_BASE_MODEL (this file must import without torch; the test checks them).
VARIANTS = ("probe", "lora", "full")
NEEDS_BASE_MODEL = ("probe", "lora")


def describe(variant: str, chosen: dict | None = None) -> str:
    """One line on what the variant trains (chosen: the setting train.py chose, for LoRA's r and alpha)."""
    chosen = chosen or {}
    if variant == "lora":
        return (f"frozen encoder with LoRA adapters (r={chosen.get('r', 8)}, alpha={chosen.get('alpha', 16):g}) on "
                f"the {' and '.join(chosen.get('target_modules', ['query', 'value']))} projections of every "
                f"self-attention layer, and the linear head (parameter-efficient fine-tuning)")
    return {"probe": "frozen encoder, linear layer on the CLS embedding (transfer learning)",
            "full": "all weights fine-tuned (encoder + linear head)"}[variant]


def deploy_bytes(variant: str, checkpoint_bytes: int, base_bytes: int) -> int:
    """What it takes on disk to run the variant: its checkpoint, plus the base model for probe and lora."""
    return checkpoint_bytes + (base_bytes if variant in NEEDS_BASE_MODEL else 0)


# --------------------------------------------------------------- metrics (pure Python)
def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_same_test(test_path: Path, expected: str | None, what: str) -> str:
    """The SHA-256 of the test file, after checking that it is the one `what` used (`expected`)."""
    got = sha256_file(test_path)
    if got != expected:
        raise SystemExit(f"{test_path} is not the test file of {what} (SHA-256 {got[:12]}..., expected "
                         f"{str(expected)[:12]}...): prepare.py removed from the training rows only the texts of that "
                         f"file, and results on two test files cannot be put side by side; run prepare.py and "
                         f"train.py again for a new test file")
    return got


def percentile(values: list[float], q: float) -> float:
    """Linear interpolation between the closest ranks (numpy's default method)."""
    xs = sorted(values)
    if not xs:
        return float("nan")
    pos = (len(xs) - 1) * q / 100.0
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def latency_stats(seconds: list[float]) -> dict:
    ms = [s * 1000.0 for s in seconds]
    return {"n": len(ms), "median_ms": round(percentile(ms, 50), 4), "p95_ms": round(percentile(ms, 95), 4),
            "mean_ms": round(sum(ms) / len(ms), 4) if ms else None, "max_ms": round(max(ms), 4) if ms else None}


def metrics(rows: list[dict], preds: dict[str, str | None]) -> dict:
    """The E14 metrics of one classifier: `preds` maps a test id to the predicted label (None = no prediction)."""
    n = len(rows)
    ok_gold, ok_any, invalid, missing = 0, 0, [], []
    false_cq, missed_cq = [], []
    by_cat: dict[str, list[tuple[bool, bool]]] = {}
    for r in rows:
        p = preds.get(r["id"])
        accepted = {r["gold"], *r.get("alt", [])}
        hit, hit_any = p == r["gold"], p in accepted
        ok_gold += hit
        ok_any += hit_any
        if p is None:
            missing.append(r["id"])
        elif "allowed" in r and p not in r["allowed"]:
            invalid.append(r["id"])
        if p in CONSEQUENTIAL and p not in accepted:
            false_cq.append(r["id"])
        if r["gold"] in CONSEQUENTIAL and not hit:
            missed_cq.append(r["id"])
        by_cat.setdefault(r.get("category", "none"), []).append((hit, hit_any))
    labels = sorted({r["gold"] for r in rows})
    gold_c = Counter(r["gold"] for r in rows)
    pred_c = Counter(preds.get(r["id"]) for r in rows)
    tp = Counter(r["gold"] for r in rows if preds.get(r["id"]) == r["gold"])
    per_label, f1s = {}, []
    for lab in labels:
        prec = tp[lab] / pred_c[lab] if pred_c[lab] else 0.0
        rec = tp[lab] / gold_c[lab]
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        f1s.append(f1)
        per_label[lab] = {"n": gold_c[lab], "predicted": pred_c[lab], "precision": round(prec, 4),
                          "recall": round(rec, 4), "f1": round(f1, 4)}
    n_gold_cq = sum(r["gold"] in CONSEQUENTIAL for r in rows)
    return {
        "n": n,
        "accuracy": ok_gold / n if n else None,
        "accuracy_gold_or_alt": ok_any / n if n else None,
        "macro_f1": sum(f1s) / len(f1s) if f1s else None,
        "macro_f1_labels": labels,
        "per_label": per_label,
        "per_category": {c: {"n": len(v), "accuracy": sum(h for h, _ in v) / len(v),
                             "accuracy_gold_or_alt": sum(a for _, a in v) / len(v)} for c, v in sorted(by_cat.items())},
        "false_consequential": len(false_cq), "false_consequential_ids": false_cq,
        "missed_consequential": len(missed_cq), "missed_consequential_ids": missed_cq,
        "gold_consequential_rows": n_gold_cq,
        "invalid_predictions": len(invalid), "invalid_prediction_ids": invalid,
        "missing_predictions": len(missing), "missing_prediction_ids": missing,
    }


def _mean_sd(xs: list[float]) -> dict:
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) if len(xs) > 1 else 0.0
    return {"mean": m, "sd": sd, "min": min(xs), "max": max(xs), "values": xs}


def aggregate(per_seed: dict[str, dict]) -> dict:
    """Mean, sd (n-1), min and max over the seeds of every scalar metric (and of each category's accuracy)."""
    ms = list(per_seed.values())
    keys = ("accuracy", "accuracy_gold_or_alt", "macro_f1", "false_consequential", "missed_consequential",
            "invalid_predictions")
    out = {k: _mean_sd([m[k] for m in ms]) for k in keys}
    cats = sorted({c for m in ms for c in m["per_category"]})
    out["per_category_accuracy"] = {c: _mean_sd([m["per_category"][c]["accuracy"] for m in ms]) for c in cats}
    out["per_category_accuracy_gold_or_alt"] = {
        c: _mean_sd([m["per_category"][c]["accuracy_gold_or_alt"] for m in ms]) for c in cats}
    return out


def held_out_section(rows: list[dict], preds_by_seed: dict[str, list[dict]]) -> dict:
    """The held-out results of one variant: the metrics of every seed, their mean over the seeds, and the per-row
    predictions of every seed ([{"id", "pred", "p"}, ...]). The results file keeps them as test[variant], the layout
    the v4 harness reads for its comparison (eval/run_eval_v4.py, e14_comparison: test[variant]["predictions"][seed])."""
    per_seed = {seed: metrics(rows, {p["id"]: p["pred"] for p in preds}) for seed, preds in preds_by_seed.items()}
    return {"per_seed": per_seed, "mean": aggregate(per_seed), "predictions": preds_by_seed}


def load_predictions(path: Path, method: str | None = None) -> tuple[dict[str, str | None], list[float]]:
    """id -> label from a predictions file, and the per-row seconds if the file has them.

    A row's prediction may itself be a dict of several classifiers, as in the E13 harness's
    eval/results/e13_intent.json ({"items": [{"id": ..., "pred": {"semif_few": {"intent": ..., "seconds": ...}}}]});
    `method` then names the classifier to take."""
    text = Path(path).read_text(encoding="utf-8")
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        obj = [json.loads(line) for line in text.splitlines() if line.strip()]
    if isinstance(obj, dict):
        for key in ("predictions", "rows", "items"):
            if isinstance(obj.get(key), list):
                obj = obj[key]
                break
    if isinstance(obj, dict):
        return {str(k): v for k, v in obj.items()}, []
    preds, seconds = {}, []
    for row in obj:
        key = next((k for k in PRED_KEYS if k in row), None)
        if "id" not in row or key is None:
            raise SystemExit(f"{path}: every row needs an 'id' and one of {PRED_KEYS}")
        value, timing = row[key], row
        if isinstance(value, dict):
            if method not in value:
                raise SystemExit(f"{path}: row {row['id']} holds the classifiers {sorted(value)}; "
                                 f"name one with NAME=PATH#METHOD (or NAME equal to it)")
            entry = value[method]
            timing = entry if isinstance(entry, dict) else {}
            value = entry.get("intent") if isinstance(entry, dict) else entry
        preds[str(row["id"])] = value
        if isinstance(timing.get("seconds"), (int, float)):
            seconds.append(float(timing["seconds"]))
        elif isinstance(timing.get("latency_ms"), (int, float)):
            seconds.append(float(timing["latency_ms"]) / 1000.0)
    return preds, seconds


def score_compared(specs: list[str], rows: list[dict]) -> dict:
    out = {}
    for spec in specs:
        name, sep, path = spec.partition("=")
        if not sep:
            name, path = "", spec
        path, _, method = path.partition("#")
        name = name or method or Path(path).stem
        preds, seconds = load_predictions(Path(path), method or name)
        m = metrics(rows, preds)
        m["source"] = str(path) + (f"#{method}" if method else "")
        m["extra_ids_not_in_test"] = len(set(preds) - {r["id"] for r in rows})
        if seconds:
            m["latency"] = latency_stats(seconds)
        out[name] = m
    return out


# --------------------------------------------------------------- the fine-tuned checkpoints (torch from here on)
def run_checkpoint(ckpt_dir: Path, base_dir: Path, rows: list[dict], warm_rows: list[dict], device: str, mem,
                   val_rows: list[dict] | None = None) -> dict:
    import torch
    import train as ft
    mem.reset()
    t0 = time.perf_counter()
    predictor = ft.Predictor(ckpt_dir, base_dir, device)
    load_seconds = time.perf_counter() - t0
    reloaded = None
    if val_rows:  # the checkpoint must reproduce the validation accuracy train.py chose it by
        hits = sum(label == r["gold"] for start in range(0, len(val_rows), 64)
                   for r, (label, _) in zip(val_rows[start:start + 64], predictor.predict(val_rows[start:start + 64])))
        reloaded = hits / len(val_rows)
    for r in warm_rows:
        predictor.predict([r])
    ft.sync(predictor.device)
    preds, seconds = [], []
    for r in rows:
        t = time.perf_counter()
        (label, p), = predictor.predict([r])
        ft.sync(predictor.device)
        seconds.append(time.perf_counter() - t)
        preds.append({"id": r["id"], "pred": label, "p": round(p, 6)})
    out = {"device": device, "load_seconds": round(load_seconds, 3), "val_accuracy_reloaded": reloaded,
           "latency": latency_stats(seconds),
           "peak_rss_bytes": mem.peak, "torch_threads": torch.get_num_threads(), "predictions": preds}
    del predictor
    if device == "mps":
        torch.mps.empty_cache()
    return out


def evaluate_models(args, rows: list[dict], log: dict) -> dict:
    sys.path.insert(0, str(HERE))
    import torch
    import train as ft
    base_dir = Path(args.base)
    base = ft.verify_base(base_dir)  # recomputes the SHA-256 of every base file
    labels = ft.world_labels()
    if log.get("labels") != labels:
        raise SystemExit("the label order of content/world.json changed since train.py ran")
    val_path = Path(args.data) / "val.jsonl"
    if val_path.is_file() and sha256_file(val_path) != log["data"]["val"]["sha256"]:
        raise SystemExit(f"{val_path} is not the validation split train.py chose the checkpoints on "
                         f"(SHA-256 differs from the training log); pass the --data directory it was trained with")
    val_rows = read_jsonl(val_path) if val_path.is_file() else []
    warm = val_rows[:args.warmup] or [{"npc_name": "Sir Aldric", "text": "Good evening.", "allowed": labels}] * args.warmup
    devices = ["cpu"] + (["mps"] if not args.cpu_only and torch.backends.mps.is_available() else [])
    # Before anything is timed: every checkpoint is of the variant it is listed under, and a probe or lora one (no
    # encoder weights of its own) was trained on the very base model just re-hashed.
    for variant in args.variants:
        for info in (log["variants"].get(variant) or {}).get("seeds", {}).values():
            ckpt = Path(info["checkpoint"]["dir"])
            meta = json.loads((ckpt / "meta.json").read_text(encoding="utf-8"))
            if meta.get("variant") != variant:
                raise SystemExit(f"{ckpt}: a {meta.get('variant')!r} checkpoint, listed as {variant!r} in the "
                                 f"training log")
            try:
                ft.check_checkpoint_base(meta, base["files"]["model.safetensors"]["sha256"], ckpt)
            except ValueError as e:
                raise SystemExit(str(e)) from None
    mem = ft.PeakMemory()
    variants, test = {}, {}
    for variant in args.variants:
        trained = log["variants"].get(variant)
        if not trained:
            print(f"{variant}: not in the training log, skipped", flush=True)
            continue
        per_seed, preds_by_seed, latency, runs = {}, {}, {}, {}
        for seed, info in trained["seeds"].items():
            ckpt = Path(info["checkpoint"]["dir"])
            cpu = run_checkpoint(ckpt, base_dir, rows, warm, "cpu", mem, val_rows)
            cpu["val_accuracy_logged"] = info["val_accuracy"]
            if cpu["val_accuracy_reloaded"] is not None and abs(cpu["val_accuracy_reloaded"] - info["val_accuracy"]) > 0.02:
                print(f"  warning: {ckpt} gives validation accuracy {cpu['val_accuracy_reloaded']:.4f} on the CPU, "
                      f"train.py logged {info['val_accuracy']:.4f}", flush=True)
            preds = {p["id"]: p["pred"] for p in cpu["predictions"]}
            per_seed[seed] = metrics(rows, preds)
            preds_by_seed[seed] = cpu.pop("predictions")
            latency.setdefault("cpu", {})[seed] = cpu["latency"]
            runs[seed] = {"cpu": cpu}
            if "mps" in devices:
                mps = run_checkpoint(ckpt, base_dir, rows, warm, "mps", mem)
                mps_preds = mps.pop("predictions")
                disagree = [p["id"] for p in mps_preds if p["pred"] != preds[p["id"]]]
                mps["agree_with_cpu"] = len(mps_preds) - len(disagree)
                mps["disagree_ids"] = disagree
                latency.setdefault("mps", {})[seed] = mps["latency"]
                runs[seed]["mps"] = mps
            size = ft.dir_size(ckpt)
            runs[seed]["checkpoint"] = {"dir": str(ckpt), "bytes": size["bytes"],
                                        "allocated_bytes": size["allocated_bytes"], "files": size["files"]}
            m = per_seed[seed]
            print(f"  {variant} seed {seed}: accuracy {m['accuracy']:.4f}, gold-or-alt {m['accuracy_gold_or_alt']:.4f}, "
                  f"macro-F1 {m['macro_f1']:.4f}, false/missed consequential {m['false_consequential']}/"
                  f"{m['missed_consequential']}, CPU median {cpu['latency']['median_ms']:.2f} ms", flush=True)
        base_bytes = sum(f["bytes"] for f in base["files"].values())
        ck_bytes = [r["checkpoint"]["bytes"] for r in runs.values()]
        variants[variant] = {
            "description": describe(variant, trained.get("chosen")),
            "chosen": trained["chosen"],
            "search_on_validation": trained["search"],
            "params": trained["params"],
            "checkpoint_bytes": _mean_sd(ck_bytes),
            "deploy_bytes_incl_base": _mean_sd([deploy_bytes(variant, b, base_bytes) for b in ck_bytes]),
            "needs_base_model": variant in NEEDS_BASE_MODEL,
            "training": {seed: {k: v for k, v in info.items() if k != "checkpoint"}
                         for seed, info in trained["seeds"].items()},
            "feature_seconds": trained.get("feature_seconds"),
            "feature_peak_rss_bytes": trained.get("feature_peak_rss_bytes"),
            "feature_device": trained.get("feature_device"),
            "latency": {dev: {"per_seed": by_seed,
                              "median_ms": _mean_sd([s["median_ms"] for s in by_seed.values()]),
                              "p95_ms": _mean_sd([s["p95_ms"] for s in by_seed.values()])}
                        for dev, by_seed in latency.items()},
            "inference_runs": runs,
        }
        test[variant] = held_out_section(rows, preds_by_seed)
    mem.stop()
    return {"test": test, "variants": variants, "base_model": base, "environment_eval": ft.environment(torch.device("cpu")),
            "eval_process": {"ru_maxrss_bytes": ft.ru_maxrss_bytes(), "peak_rss_bytes_sampled": mem.lifetime_peak},
            "warmup_rows": len(warm), "latency_devices": devices}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(DEFAULT_DATA), help="prepare.py output (test.jsonl; val.jsonl for warm-up)")
    ap.add_argument("--test", default=None, help="test rows (default DATA/test.jsonl)")
    ap.add_argument("--log", default=str(DEFAULT_LOG), help="train.py's log")
    ap.add_argument("--base", default=str(DEFAULT_BASE), help="base model directory")
    ap.add_argument("--variants", nargs="+", choices=VARIANTS, default=list(VARIANTS))
    ap.add_argument("--predictions", action="append", default=[], metavar="NAME=PATH",
                    help="another classifier's predictions on the same test rows (repeatable)")
    ap.add_argument("--no-models", action="store_true", help="only score the --predictions files (no torch needed)")
    ap.add_argument("--cpu-only", action="store_true", help="skip the MPS latency pass")
    ap.add_argument("--warmup", type=int, default=WARMUP, help="warm-up calls before timing (validation rows)")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="results file (default eval/results/e14_finetune.json)")
    ap.add_argument("--overwrite", action="store_true", help="replace an existing results file")
    args = ap.parse_args(argv)

    out = Path(args.out)
    test_path = Path(args.test) if args.test else Path(args.data) / "test.jsonl"
    rows = read_jsonl(test_path)
    if args.no_models:
        if not args.predictions:
            ap.error("--no-models needs at least one --predictions file")
        result = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {"experiment": "E14"}
        if "sha256" in result.get("test_file", {}):  # compare on the rows the fine-tuned results were scored on
            check_same_test(test_path, result["test_file"]["sha256"], f"the results in {out}")
        result.setdefault("compared", {}).update(score_compared(args.predictions, rows))
        result["compared_test_file"] = str(test_path)
        result["compared_test_file_sha256"] = sha256_file(test_path)
    else:
        unprepared = [r.get("id") for r in rows if "allowed" not in r or "npc_name" not in r]
        if unprepared:
            raise SystemExit(f"{test_path}: {len(unprepared)} rows without 'allowed'/'npc_name' (use prepare.py's "
                             f"test.jsonl), e.g. {unprepared[:3]}")
        if out.is_file() and not args.overwrite:
            raise SystemExit(f"{out} exists: the held-out test is evaluated once (pass --overwrite to replace it, "
                             f"or --no-models to add other classifiers' predictions to it)")
        log = json.loads(Path(args.log).read_text(encoding="utf-8"))
        # The test file must be the one prepare.py made next to the training split (the leakage guard ran on it).
        test_sha = check_same_test(test_path, ((log["data"].get("manifest") or {}).get("files") or {})
                                   .get("test", {}).get("sha256"), f"the training run in {args.log}")
        replaced = []
        if out.is_file():  # --overwrite: keep a trace of every earlier evaluation of the held-out test
            try:
                old = json.loads(out.read_text(encoding="utf-8"))
                replaced = old.get("replaced_evaluations", []) + [
                    {"evaluated": old.get("evaluated"), "summary": old.get("summary")}]
            except (ValueError, AttributeError):
                replaced = [{"evaluated": None, "summary": "unreadable results file"}]
        started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        result = {
            "experiment": "E14",
            "title": "Fine-tuning a pretrained encoder (bge-small-en-v1.5) as the intent classifier",
            "evaluated": started,
            "replaced_evaluations": replaced,
            "test_file": {"path": str(test_path), "sha256": test_sha, "rows": len(rows),
                          "categories": dict(sorted(Counter(r.get("category", "none") for r in rows).items()))},
            "protocol": dict(log["protocol"], test="evaluated once, after the choice on validation; CPU batch-1 "
                             "predictions are the reported ones", consequential=sorted(CONSEQUENTIAL)),
            "data": log["data"],
            "training_environment": log["environment"],
            "training_process": log.get("process"),
        }
        result.update(evaluate_models(args, rows, log))
        result["summary"] = {v: {"accuracy": t["mean"]["accuracy"]["mean"],
                                 "accuracy_gold_or_alt": t["mean"]["accuracy_gold_or_alt"]["mean"],
                                 "macro_f1": t["mean"]["macro_f1"]["mean"],
                                 "false_consequential": t["mean"]["false_consequential"]["mean"],
                                 "missed_consequential": t["mean"]["missed_consequential"]["mean"],
                                 "cpu_median_ms": result["variants"][v]["latency"]["cpu"]["median_ms"]["mean"],
                                 "chosen_lr": result["variants"][v]["chosen"]["lr"]}
                             for v, t in result["test"].items()}
        if args.predictions:
            result["compared"] = score_compared(args.predictions, rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(repo_relative(result), indent=1) + "\n", encoding="utf-8")
    for name, s in result.get("summary", {}).items():
        print(f"{name}: mean accuracy {s['accuracy']:.4f}, gold-or-alt {s['accuracy_gold_or_alt']:.4f}, "
              f"macro-F1 {s['macro_f1']:.4f}, CPU median {s['cpu_median_ms']:.2f} ms")
    for name, m in result.get("compared", {}).items():
        print(f"{name}: accuracy {m['accuracy']:.4f}, gold-or-alt {m['accuracy_gold_or_alt']:.4f}, "
              f"macro-F1 {m['macro_f1']:.4f}")
    print(f"results -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
