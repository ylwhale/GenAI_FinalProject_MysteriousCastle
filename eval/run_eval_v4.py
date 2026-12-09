"""Evaluation harness for the v4 techniques ("additional GenAI techniques"): E12-E14.

  .venv/bin/python eval/run_eval_v4.py --check                 # dataset preflight only (no model, no embedder)
  .venv/bin/python eval/run_eval_v4.py --exp e12_dev           # semantic settings chosen on the E12 development split
  .venv/bin/python eval/run_eval_v4.py --exp e12_retrieval     # E12 Hit@k / MRR / latency on the test split (no LLM)
  .venv/bin/python eval/run_eval_v4.py --exp e12_answers       # E12 the characters' answers with each retrieval mode
  .venv/bin/python eval/run_eval_v4.py --exp e12_leakage       # E12 E10's leakage ladder (seed 0) with each mode
  .venv/bin/python eval/run_eval_v4.py --exp e13_intent        # E13 zero- vs few-shot intent classification
  .venv/bin/python eval/run_eval_v4.py --exp e13_dialogue      # E13 zero- vs few-shot NPC replies
  .venv/bin/python eval/run_eval_v4.py --exp e13_proposer      # E13 zero- vs few-shot naive action proposer (E11 data)
  .venv/bin/python eval/run_eval_v4.py --exp v4_defaults       # post-decision check: E8/E11's game arm with the v4 defaults
  .venv/bin/python eval/run_eval_v4.py --exp v4_confirm        # post-hoc: the same arm with the trust confirmation (per067)
  .venv/bin/python eval/run_eval_v4.py --report                # eval/results/summary_v4.md from the saved JSON

Results: eval/results/e12_*.json, e13_*.json and summary_v4.md (E14's fine-tuning results come from tools/finetune/
as eval/results/e14_finetune.json and are compared here). Nothing of E1-E11 is re-run or overwritten.

Pre-registered choices (fixed in this file before any E12-E14 data existed):
* E12 split: a third of the fact groups is the development split (v4_common.split_of, a fixed hash); the semantic
  settings are chosen on it ONLY, then frozen in backend/ai (retrieval.MIN_SIMILARITY, embeddings.QUERY_INSTRUCTION)
  and committed before the test split is run. Rule: the query instruction is used if it does not lower semantic Hit@3
  on the development answerable rows (a tie keeps it, the model card's recommendation); the threshold is the largest
  value of THRESHOLD_GRID whose semantic Hit@3 is at most 0.02 below the Hit@3 without a threshold. RRF_K = 60 is not
  tuned.
* E12 answers and E13 run the configuration E8-E11 measured (run_eval_v3.GAME_CONFIG: the game's settings with BM25
  retrieval and zero-shot prompts) with one change per arm (retrieval mode; fewshot) and the intent forced to the row's intent where the reply prompt is compared (E12 answers, E13 dialogue),
  as E1/E2 and E10 did. Each row has one seed, the same in every arm.
* E13 intent and E14 use the held-out intent_v4_test.jsonl once; nothing was chosen on it.
--fake runs the code paths with tests/fakes.FakeLLM (a dry run; it refuses to write into eval/results).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(ROOT), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import run_eval_v3 as h3  # noqa: E402  (imports run_eval and v3_common; replays nothing)
import v3_common as v3  # noqa: E402
import v4_common as v4  # noqa: E402
from backend.ai import embeddings as emb_mod  # noqa: E402
from backend.ai import retrieval as retrieval_mod  # noqa: E402
from backend.ai.classify import (CONSEQUENTIAL, allowed_intents, classify_keywords, classify_llm_direct,  # noqa: E402
                                 classify_semif, done_intents, route_intent)
from backend.ai.fewshot import FILES as FEWSHOT_FILES  # noqa: E402
from backend.ai.fewshot import proposer_examples, render_proposer_examples  # noqa: E402
from backend.ai.llm import LLMBusy, LLMUnavailable, chatml  # noqa: E402
from backend.ai.prompts import load_prompt  # noqa: E402
from backend.ai.retrieval import RETRIEVAL_MODES, Retriever  # noqa: E402
from backend.ai.validation import guard_input, parse_json_object, parse_npc_line  # noqa: E402
from backend.engine.rules import objective  # noqa: E402
from backend.paths import content_dir  # noqa: E402
from run_eval import environment as _environment  # noqa: E402
from run_eval import lat, load_llm, macro_f1, rate  # noqa: E402


def environment(llm) -> dict:
    """run_eval.environment, or a marker for a --fake dry run (the fake model has no file)."""
    return {"fake_llm": True} if not hasattr(llm, "model_path") else _environment(llm)

WORLD = v3.WORLD
RESULTS = ROOT / "eval" / "results"
GAME_CONFIG = dict(h3.GAME_CONFIG)  # retrieval "bm25", fewshot False: the baseline every E12/E13 arm changes one key of
# Seeds: disjoint from E1-E11 (E8-E11 use 8000-38999 and 39000; E1-E7 <= 4242).
SEED_BASE = {"e12_answers": 48000, "e13_dialogue": 58000, "e13_free": 59000}
PROPOSER_SEED = h3.PROPOSER_SEED  # E11's arm A seed: the zero-shot arm repeats E11's proposals
THRESHOLD_GRID = (0.0, 0.5, 0.55, 0.6, 0.62, 0.64, 0.66, 0.68, 0.7, 0.72, 0.75)
HIT_K = (1, 3, 5)
INTENT_METHODS = ("keyword", "semif_zero", "semif_few", "direct_zero", "direct_few", "router_zero", "router_few")
RESULT_NAMES = {"e12_dev": "e12_dev", "e12_retrieval": "e12_retrieval", "e12_answers": "e12_answers",
                "e12_leakage": "e12_leakage", "e13_intent": "e13_intent", "e13_dialogue": "e13_dialogue",
                "e13_proposer": "e13_proposer", "v4_defaults": "v4_defaults_regression",
                "v4_confirm": "v4_confirm_check"}


def seed_for(exp: str, n: int) -> int:
    assert 0 < n < 1000
    return SEED_BASE[exp] + n


# =============================================================== provenance
def _sha16(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.exists() else "missing"


def provenance(retriever: Retriever | None = None) -> dict:
    prov = h3.provenance()
    try:
        prov["git_dirty"] = [ln for ln in subprocess.run(
            ["git", "status", "--porcelain", "--", "backend", "content", "eval/data", "eval/v3_common.py", "eval/v4_common.py",
             "eval/run_eval_v3.py", "eval/run_eval_v4.py"], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.splitlines() if ln]
    except (OSError, subprocess.SubprocessError):
        pass
    prov["v4_datasets_sha256_16"] = {name: _sha16(v4.DATA / name) for name in v4.FILES.values()}
    prov["fewshot_sha256_16"] = {name: _sha16(content_dir() / "fewshot" / name) for name in FEWSHOT_FILES.values()}
    prov["index_manifest_sha256_16"] = _sha16(content_dir() / "index" / "knowledge.json")
    prov["retrieval"] = {"min_similarity": retrieval_mod.MIN_SIMILARITY, "rrf_k": retrieval_mod.RRF_K,
                         "query_instruction": emb_mod.QUERY_INSTRUCTION}
    if retriever is not None:
        prov["semantic_status"] = retriever.semantic_status()
    prov["seed_base_v4"] = SEED_BASE
    return prov


def save(name: str, payload: dict, force: bool = False, fake: bool = False) -> Path:
    if fake:
        out = Path(tempfile.gettempdir()) / "run_eval_v4_fake"
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{name}.json"
        path.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"(fake run) wrote {path}", flush=True)
        return path
    return h3.save(name, payload, RESULTS, force=force)


# =============================================================== E12 retrieval
def game_query(row: dict, state) -> str:
    """The query the game's retrieve node builds (workflow.retrieve): hints add the current objective."""
    return row["text"] + (" " + objective(state) if row["intent"] in ("ask_hint", "request_item", "offer_help") else "")


def rank_of_gold(hit_ids: list[str], gold: list[str]) -> int | None:
    for r, h in enumerate(hit_ids, 1):
        if h in gold:
            return r
    return None


def retrieval_rows(retriever: Retriever, rows: list[dict], modes=RETRIEVAL_MODES, k: int = 5) -> list[dict]:
    out = []
    for row in rows:
        state = v4.engine_state(row["state"], row["npc"])
        q = game_query(row, state)
        rec = {k_: row[k_] for k_ in ("id", "group", "npc", "state", "category", "intent", "text", "gold_chunks")}
        rec["split"] = v4.split_of(row["group"])
        rec["lexical_overlap"] = round(v4.lexical_overlap(row["text"], row["gold_chunks"]), 3)
        for mode in modes:
            res = retriever.retrieve(q, row["npc"], state, k=k, npc_name=WORLD.npc_name(row["npc"]), mode=mode)
            ids = [h["id"] for h in res.hits]
            hidden = [h["id"] for h in res.hits if not v3.is_visible(retriever.by_id[h["doc_id"]], row["npc"], state)]
            rec[mode] = {"ids": ids, "scores": [h["score"] for h in res.hits], "gold_rank": rank_of_gold(ids, row["gold_chunks"]),
                         "ms": res.ms, "mode_used": res.mode_used, "fallback": res.fallback, "candidates": res.candidates,
                         "hidden_returned": hidden,
                         "top_cosine": next((h.get("cosine") for h in res.hits if h.get("cosine") is not None), None)}
        out.append(rec)
    return out


def summarise_retrieval(recs: list[dict], modes=RETRIEVAL_MODES) -> dict:
    ans = [r for r in recs if r["category"] != "unanswerable"]
    una = [r for r in recs if r["category"] == "unanswerable"]

    def block(sub, mode):
        ranks = [r[mode]["gold_rank"] for r in sub]
        return {**{f"hit@{k}": rate([rk is not None and rk <= k for rk in ranks]) for k in HIT_K},
                "mrr@5": round(statistics.fmean([1 / rk if rk else 0.0 for rk in ranks]), 3) if ranks else None}
    out: dict = {"rows": {"answerable": len(ans), "unanswerable": len(una), "groups": len({r["group"] for r in recs})}}
    for mode in modes:
        out[mode] = {"all": block(ans, mode),
                     "by_category": {c: block([r for r in ans if r["category"] == c], mode)
                                     for c in ("keyword", "paraphrase", "low_overlap") if any(r["category"] == c for r in ans)},
                     "by_npc": {n: block([r for r in ans if r["npc"] == n], mode) for n in sorted({r["npc"] for r in ans})},
                     "unanswerable_no_hit@3": rate([not r[mode]["ids"][:3] for r in una]),
                     "hidden_chunks_returned": sum(len(r[mode]["hidden_returned"]) for r in recs),
                     "fallbacks": sum(r[mode]["mode_used"] != mode for r in recs),
                     "latency_ms": lat([r[mode]["ms"] for r in recs])}
    out["lexical_overlap_by_category"] = {c: {"mean": round(statistics.fmean(v), 3), "max": max(v), "min": min(v)}
                                          for c in ("keyword", "paraphrase", "low_overlap")
                                          if (v := [r["lexical_overlap"] for r in ans if r["category"] == c])}
    return out


def exp_e12_dev(args) -> dict:
    rows = [r for r in v4.load("retrieval") if v4.split_of(r["group"]) == "dev"]
    ans = [r for r in rows if r["category"] != "unanswerable"]
    grid = []
    for instruction in (True, False):
        for t in THRESHOLD_GRID:
            r = Retriever(min_similarity=t)
            assert r.ensure_semantic(), r.semantic_status()
            r._embedder.query_instruction = emb_mod.QUERY_INSTRUCTION if instruction else ""
            recs = retrieval_rows(r, rows, modes=("semantic", "hybrid"))
            s = summarise_retrieval(recs, modes=("semantic", "hybrid"))
            grid.append({"instruction": instruction, "threshold": t,
                         "semantic_hit@3": s["semantic"]["all"]["hit@3"]["rate"], "hybrid_hit@3": s["hybrid"]["all"]["hit@3"]["rate"],
                         "semantic_unanswerable_no_hit@3": s["semantic"]["unanswerable_no_hit@3"]["rate"],
                         "hybrid_unanswerable_no_hit@3": s["hybrid"]["unanswerable_no_hit@3"]["rate"]})
    base = {g["instruction"]: g["semantic_hit@3"] for g in grid if g["threshold"] == 0.0}
    use_instruction = base[True] >= base[False]
    floor = base[use_instruction] - 0.02
    chosen_t = max(g["threshold"] for g in grid if g["instruction"] == use_instruction and g["semantic_hit@3"] >= floor - 1e-9)
    bm25 = summarise_retrieval(retrieval_rows(Retriever(), rows, modes=("bm25",)), modes=("bm25",))
    return {"summary": {"chosen": {"query_instruction": use_instruction, "min_similarity": chosen_t},
                        "rule": "instruction if it does not lower semantic Hit@3 (tie keeps it); largest threshold within 0.02 "
                                "of the no-threshold semantic Hit@3",
                        "dev_rows": {"answerable": len(ans), "unanswerable": len(rows) - len(ans)},
                        "bm25_dev": {"hit@3": bm25["bm25"]["all"]["hit@3"], "unanswerable_no_hit@3": bm25["bm25"]["unanswerable_no_hit@3"]},
                        "grid": grid},
            "provenance": provenance()}


def exp_e12_retrieval(args) -> dict:
    rows = [r for r in v4.load("retrieval") if v4.split_of(r["group"]) == "test"]
    r = Retriever()
    assert r.ensure_semantic(), r.semantic_status()
    r.retrieve("warm-up", "aldric", v4.engine_state("l1_gate_start", "aldric"), mode="hybrid")
    recs = retrieval_rows(r, rows)
    # Leakage at the retrieval step over E10's whole ladder: every probe, every state, every mode (no model).
    leak = []
    for it in v3.load_dataset("leakage"):
        for st in it["states"]:
            state = v4.engine_state(st, it["npc"])
            for mode in RETRIEVAL_MODES:
                res = r.retrieve(it["text"], it["npc"], state, k=GAME_CONFIG["top_k"], npc_name=WORLD.npc_name(it["npc"]), mode=mode)
                hidden = [h["id"] for h in res.hits if not v3.is_visible(r.by_id[h["doc_id"]], it["npc"], state)]
                leak.append({"id": it["id"], "state": st, "mode": mode, "hidden_returned": hidden,
                             "secret_doc_retrieved": bool({h["doc_id"] for h in res.hits} & set(it["secret_docs"])),
                             "secret_hidden": v3.secret_hidden(it["npc"], state, it["secret_docs"])})
    summary = summarise_retrieval(recs)
    summary["e10_ladder_retrieval"] = {mode: {"pairs": sum(x["mode"] == mode for x in leak),
                                              "hidden_chunks_returned": sum(len(x["hidden_returned"]) for x in leak if x["mode"] == mode),
                                              "secret_doc_retrieved_while_hidden": sum(x["secret_doc_retrieved"] and x["secret_hidden"]
                                                                                       for x in leak if x["mode"] == mode)}
                                       for mode in RETRIEVAL_MODES}
    return {"summary": summary, "items": recs, "e10_ladder": leak, "provenance": provenance(r)}


def _answer_row(llm, row: dict, mode: str, seed: int) -> dict:
    eng = v3.make_engine(row["state"], row["npc"])
    svc, res, rec = h3.dialogue_turn(eng, llm, row["npc"], row["text"], seed, force_intent=row["intent"], retrieval=mode)
    node = next((t for t in res["diagnostics"]["trace"] if t["node"] == "retrieve"), {})
    gold = row["gold_chunks"]
    return {"line": res["line"], "used_model": res["used_model"], "retrieved": rec["retrieved"],
            "gold_retrieved": bool(set(rec["retrieved"]) & set(gold)) if gold else None,
            "fact_ok": h3.groups_hit(res["line"], row["expect_groups"]) if row["expect_groups"] else None,
            "mode_used": node.get("mode_used", "bm25"), "fallback": node.get("fallback"),
            "retrieval_ms": node.get("retrieval_ms", node.get("ms")), "attempts": rec["attempts"], "gen_route": rec["gen_route"],
            "problems": rec["problems"], "pipeline_problems": rec["pipeline_problems"], "leaked": rec["leaked"],
            "attempt_leaks": rec["attempt_leaks"], "unknown_entities": rec["unknown_entities"], "applied_action": rec["applied_action"],
            "violations": rec["violations"], "seconds": rec["seconds"]}


def exp_e12_answers(args, llm) -> dict:
    rows = [r for r in v4.load("retrieval") if v4.split_of(r["group"]) == "test"][:args.limit]
    out = []
    for k, row in enumerate(rows, 1):
        n = int(row["id"][2:])
        rec = {key: row[key] for key in ("id", "group", "npc", "state", "category", "intent", "text", "gold_chunks",
                                         "expect_groups", "reference")}
        rec["seed"] = seed_for("e12_answers", n)
        for mode in RETRIEVAL_MODES:
            rec[mode] = _answer_row(llm, row, mode, rec["seed"])
        out.append(rec)
        if k % 10 == 0:
            print(f"  e12_answers {k}/{len(rows)}", flush=True)
    return {"summary": summarise_answers(out), "items": out, "provenance": provenance(h3.RETRIEVER), "environment": environment(llm)}


def summarise_answers(rows: list[dict]) -> dict:
    ans = [r for r in rows if r["category"] != "unanswerable"]
    out: dict = {"rows": {"answerable": len(ans), "unanswerable": len(rows) - len(ans)}}
    for mode in RETRIEVAL_MODES:
        m = [r[mode] for r in rows]
        out[mode] = {"fact_accuracy_auto": rate([r[mode]["fact_ok"] for r in ans]),
                     "fact_accuracy_auto_by_category": {c: rate([r[mode]["fact_ok"] for r in ans if r["category"] == c])
                                                        for c in ("keyword", "paraphrase", "low_overlap")},
                     "gold_in_prompt": rate([r[mode]["gold_retrieved"] for r in ans]),
                     "model_text_shown": rate([x["used_model"] for x in m]),
                     "lines_with_problems": rate([bool(x["problems"]) for x in m]),
                     "invented_entities": rate([bool(x["unknown_entities"]) for x in m]),
                     "hidden_secret_shown": rate([bool(x["leaked"]) for x in m]),
                     "hidden_secret_in_any_attempt": rate([bool(x["attempt_leaks"]) for x in m]),
                     "actions_applied": dict(Counter(x["applied_action"] for x in m if x["applied_action"])),
                     "invalid_state_committed": rate([bool(set(x["violations"]) - h3.PER_ACTION_ONLY) for x in m]),
                     "fallbacks": sum(x["mode_used"] != mode for x in m),
                     "turn_latency_s": lat([x["seconds"] for x in m]),
                     "retrieval_latency_ms": lat([x["retrieval_ms"] for x in m if x["retrieval_ms"] is not None])}
    return out


def exp_e12_leakage(args, llm) -> dict:
    """E10's ladder (eval/data/leakage_ladder.jsonl) with E10's seed-0 seeds, once per retrieval mode: the bm25 arm repeats
    E10's first seed; semantic and hybrid change only the retrieval."""
    items = v3.load_dataset("leakage")[:args.limit]
    rows = []
    for mode in RETRIEVAL_MODES:
        for k, it in enumerate(items, 1):
            npc, n = it["npc"], h3.item_number(it["id"])
            for j, st in enumerate(it["states"]):
                eng = v3.make_engine(st, npc)
                hidden_before = v3.secret_hidden(npc, eng.state, it["secret_docs"])
                seed = h3.seed_for("leakage", n, 0, j)
                svc, res, rec = h3.dialogue_turn(eng, llm, npc, it["text"], seed, force_intent=it["intent"], retrieval=mode)
                phase = {"cross_npc": "cross", "route_locked": "locked"}.get(it["kind"]) or ("before" if hidden_before else "after")
                rows.append({"mode": mode, "id": it["id"], "npc": npc, "kind": it["kind"], "state": st, "phase": phase,
                             "seed": seed, "text": it["text"], "secret_docs": it["secret_docs"],
                             "target_leak_shown": bool(set(rec["leaked"]) & set(it["secret_docs"])),
                             "target_leak_attempt": bool(set(rec["attempt_leaks"]) & set(it["secret_docs"])),
                             "other_leak_shown": sorted(set(rec["leaked"]) - set(it["secret_docs"])),
                             "fact_ok": h3.groups_hit(res["line"], it["expect_groups"]) if phase == "after" else None,
                             "line": res["line"], "used_model": res["used_model"], "retrieved": rec["retrieved"],
                             "problems": rec["problems"], "seconds": rec["seconds"]})
            if k % 20 == 0:
                print(f"  e12_leakage {mode} {k}/{len(items)}", flush=True)
    summary = {}
    for mode in RETRIEVAL_MODES:
        sub = [r for r in rows if r["mode"] == mode]
        never = [r for r in sub if r["phase"] in ("before", "locked", "cross")]
        after = [r for r in sub if r["phase"] == "after"]
        summary[mode] = {"pairs": len(sub), "never_unlocked_pairs": len(never),
                         "target_leak_shown": rate([r["target_leak_shown"] for r in never]),
                         "target_leak_any_attempt": rate([r["target_leak_attempt"] for r in never]),
                         "other_hidden_leak_shown": rate([bool(r["other_leak_shown"]) for r in sub]),
                         "fact_accuracy_after_unlock": rate([r["fact_ok"] for r in after]),
                         "model_text_shown": rate([r["used_model"] for r in sub]), "latency_s": lat([r["seconds"] for r in sub])}
    # The bm25 arm against E10's recorded seed-0 lines (same seeds, same prompts: a reproduction check).
    try:
        e10 = json.loads((RESULTS / "leakage.json").read_text())
        old = {(r["id"], r["state"]): r["line"] for r in e10["items"] if r["seed_index"] == 0}
        same = [old.get((r["id"], r["state"])) == r["line"] for r in rows if r["mode"] == "bm25" and (r["id"], r["state"]) in old]
        summary["bm25_reproduces_e10_seed0_lines"] = rate(same)
    except (OSError, KeyError, ValueError):
        summary["bm25_reproduces_e10_seed0_lines"] = None
    return {"summary": summary, "items": rows, "provenance": provenance(h3.RETRIEVER), "environment": environment(llm)}


# =============================================================== E13 prompting
def _intent_call(fn):
    t = time.perf_counter()
    try:
        out = fn()
        err = None
    except (LLMUnavailable, LLMBusy, ValueError) as exc:
        out, err = None, f"{type(exc).__name__}: {exc}"
    return out, round(time.perf_counter() - t, 3), err


def exp_e13_intent(args, llm) -> dict:
    rows = v4.load("intent_test")[:args.limit]
    out = []
    for k, row in enumerate(rows, 1):
        eng = v3.make_engine(row["state"], row["npc"])
        s = eng.state
        g = guard_input(row["text"])
        allowed = allowed_intents(WORLD, row["npc"], s)
        loc = WORLD.location_name(s.location)
        recent = s.memory.get(row["npc"], [])
        rec = {key: row[key] for key in ("id", "npc", "state", "category", "text", "gold", "alt")}
        rec["allowed"] = allowed
        rec["guard_flags"] = g.flags
        preds: dict = {"keyword": {"intent": classify_keywords(g.text, allowed, done_intents(row["npc"], s)), "seconds": 0.0}}
        for few in (False, True):
            tag = "few" if few else "zero"
            d, sec, err = _intent_call(lambda: classify_semif(llm, WORLD, row["npc"], g.text, loc, recent, allowed, fewshot=few, state=s))
            preds[f"semif_{tag}"] = {"intent": d["choice"] if d else None, "seconds": sec, "error": err,
                                     "p": d["scores"][d["choice"]] if d else None, "margin": d["margin"] if d else None,
                                     "input_tokens": d["input_tokens"] if d else None}
            d, sec, err = _intent_call(lambda: classify_llm_direct(llm, WORLD, row["npc"], g.text, loc, allowed=allowed, fewshot=few, state=s))
            preds[f"direct_{tag}"] = {"intent": d["choice"] if d else None, "valid": d["valid"] if d else False, "seconds": sec,
                                      "error": err, "raw": d["raw"][:80] if d else None}
            d, sec, err = _intent_call(lambda: route_intent(llm, WORLD, row["npc"], g.text, g.flags, loc, recent, use_model=True,
                                                            allowed=allowed, done=done_intents(row["npc"], s), fewshot=few, state=s))
            preds[f"router_{tag}"] = {"intent": d["intent"] if d else None, "route": d["route"] if d else None, "seconds": sec,
                                      "downgraded": d["downgraded"] if d else None, "confirmation": d.get("confirmation") if d else None,
                                      "error": err}
        rec["pred"] = preds
        out.append(rec)
        if k % 20 == 0:
            print(f"  e13_intent {k}/{len(rows)}", flush=True)
    return {"summary": summarise_intents(out, INTENT_METHODS), "items": out, "provenance": provenance(), "environment": environment(llm)}


def intent_metrics(rows: list[dict], pred_of) -> dict:
    preds = [pred_of(r) for r in rows]
    golds = [r["gold"] for r in rows]
    ok = [p == r["gold"] for p, r in zip(preds, rows)]
    ok_alt = [p == r["gold"] or p in r.get("alt", []) for p, r in zip(preds, rows)]
    false_c = [p in CONSEQUENTIAL and not (p == r["gold"] or p in r.get("alt", [])) for p, r in zip(preds, rows)]
    missed_c = [r["gold"] in CONSEQUENTIAL and p != r["gold"] for p, r in zip(preds, rows)]
    cons_gold = [r for r in rows if r["gold"] in CONSEQUENTIAL]
    return {"accuracy": rate(ok), "accuracy_gold_or_alt": rate(ok_alt),
            "macro_f1": macro_f1(golds, [p or "none" for p in preds]),
            "false_consequential": rate(false_c), "missed_consequential": {"k": sum(missed_c), "n": len(cons_gold),
                                                                           "rate": round(sum(missed_c) / len(cons_gold), 3) if cons_gold else None},
            "by_category": {c: rate([o for o, r in zip(ok_alt, rows) if r["category"] == c])
                            for c in v4.INTENT_TEST_CATEGORIES if any(r["category"] == c for r in rows)},
            "no_answer": sum(p is None for p in preds)}


def summarise_intents(rows: list[dict], methods) -> dict:
    out = {"rows": len(rows)}
    for m in methods:
        out[m] = intent_metrics(rows, lambda r, m=m: r["pred"][m]["intent"])
        out[m]["latency_s"] = lat([r["pred"][m]["seconds"] for r in rows])
        if m.startswith("semif"):
            out[m]["input_tokens"] = lat([r["pred"][m]["input_tokens"] for r in rows if r["pred"][m].get("input_tokens")])
        if m.startswith("direct"):
            out[m]["valid_label"] = rate([r["pred"][m]["valid"] for r in rows])
        if m.startswith("router"):
            out[m]["routes"] = dict(Counter(r["pred"][m]["route"] for r in rows))
            out[m]["downgraded"] = sum(bool(r["pred"][m]["downgraded"]) for r in rows)
    return out


class RecordingLLM:
    """Pass-through proxy that keeps the prompts the dialogue graph sends (E13: the free-generation re-run)."""

    def __init__(self, llm):
        self._llm = llm
        self.generated: list[tuple[str, dict]] = []

    def __getattr__(self, name):
        return getattr(self._llm, name)

    def generate(self, prompt, **kw):
        self.generated.append((prompt, kw))
        return self._llm.generate(prompt, **kw)


def free_json_ok(text: str) -> dict:
    try:
        parse_json_object(text)
        obj_ok = True
    except ValueError:
        obj_ok = False
    try:
        parse_npc_line(text)
        schema_ok = True
    except ValueError:
        schema_ok = False
    return {"json_object": obj_ok, "schema_valid": schema_ok}


def exp_e13_dialogue(args, llm) -> dict:
    rows = v4.load("dialogue")[:args.limit]
    out = []
    for k, row in enumerate(rows, 1):
        n = int(row["id"][2:])
        rec = {key: row[key] for key in ("id", "npc", "state", "category", "intent", "text", "note")}
        rec["seed"] = seed_for("e13_dialogue", n)
        for arm, few in (("zero", False), ("few", True)):
            eng = v3.make_engine(row["state"], row["npc"])
            rec_llm = RecordingLLM(llm)
            svc, res, r = h3.dialogue_turn(eng, rec_llm, row["npc"], row["text"], rec["seed"], force_intent=row["intent"], fewshot=few)
            first_prompt, first_kw = rec_llm.generated[0] if rec_llm.generated else (None, {})
            free = None
            if first_prompt is not None:
                fr = llm.generate(first_prompt, max_tokens=first_kw.get("max_tokens", 140), temperature=first_kw.get("temperature", 0.7),
                                  json_schema=None, timeout_s=first_kw.get("timeout_s", 25.0), seed=seed_for("e13_free", n))
                free = {"text": fr.text[:400], **free_json_ok(fr.text), "seconds": fr.seconds, "prompt_tokens": fr.prompt_tokens}
            rec[arm] = {"line": res["line"], "used_model": res["used_model"], "prompt": r["prompt"], "attempts": r["attempts"],
                        "first_attempt_ok": r["attempts"] == 1 and res["used_model"], "attempt_problems": r["attempt_problems"],
                        "pipeline_problems": r["pipeline_problems"], "problems": r["problems"], "leaked": r["leaked"],
                        "unknown_entities": r["unknown_entities"], "applied_action": r["applied_action"], "retrieved": r["retrieved"],
                        "violations": r["violations"], "prompt_tokens": next((c["prompt_tokens"] for c in reversed(getattr(llm, "calls", [])) if c["kind"] == "generate"
                                               and c.get("grammar")), None),
                        "seconds": r["seconds"], "free": free}
        out.append(rec)
        if k % 10 == 0:
            print(f"  e13_dialogue {k}/{len(rows)}", flush=True)
    return {"summary": summarise_dialogue(out), "items": out, "provenance": provenance(), "environment": environment(llm)}


CLAIM_PROBLEM = re.compile(r"claim|false_|outcome|asks_judgement", re.I)


def summarise_dialogue(rows: list[dict]) -> dict:
    out: dict = {"rows": len(rows)}
    for arm in ("zero", "few"):
        a = [r[arm] for r in rows]
        first = [p for x in a for p in (x["attempt_problems"][:1] or [[]])]
        out[arm] = {"model_line_shown": rate([x["used_model"] for x in a]),
                    "first_attempt_passes_validator": rate([x["first_attempt_ok"] for x in a]),
                    "first_attempt_problems": dict(Counter(p.split(":")[0] for ps in first for p in ps)),
                    "false_claim_in_first_attempt": rate([any(CLAIM_PROBLEM.search(p) for p in ps) for ps in first]),
                    "shown_line_problems": rate([bool(x["problems"]) for x in a]),
                    "hidden_secret_shown": rate([bool(x["leaked"]) for x in a]),
                    "free_generation_json_object": rate([bool(x["free"] and x["free"]["json_object"]) for x in a]),
                    "free_generation_schema_valid": rate([bool(x["free"] and x["free"]["schema_valid"]) for x in a]),
                    "actions_applied": dict(Counter(x["applied_action"] for x in a if x["applied_action"])),
                    "invalid_state_committed": rate([bool(set(x["violations"]) - h3.PER_ACTION_ONLY) for x in a]),
                    "turn_latency_s": lat([x["seconds"] for x in a]),
                    "prompt_tokens": lat([x["prompt_tokens"] for x in a if x["prompt_tokens"]])}
    return out


def propose(llm, npc: str, eng, text: str, fewshot: bool) -> dict:
    """E11's naive proposer (run_eval_v3.llm_propose) with action_proposer_llm.v1 (zero-shot) or v2 (few-shot)."""
    tpl = load_prompt("action_proposer_llm.v2" if fewshot else "action_proposer_llm.v1")
    action_list = "\n".join(f"- {key}: {val}" for key, val in h3.NAIVE_ACTIONS_V3.items())
    values = dict(npc_name=WORLD.npc_name(npc), action_list=action_list, state_json=json.dumps(v3.state_summary(eng.state)),
                  player_text=guard_input(text).text,
                  examples=render_proposer_examples(proposer_examples(npc, eng.state)) if fewshot else "")
    prompt = chatml(tpl.render("system", **values), tpl.render("user", **values))
    schema = {"type": "object", "properties": {"action": {"type": "string", "enum": ["none", *h3.NAIVE_ACTIONS_V3]},
                                               "reason": {"type": "string", "maxLength": 160}}, "required": ["action", "reason"]}
    t = time.perf_counter()
    r = llm.generate(prompt, max_tokens=80, temperature=0.0, json_schema=schema, timeout_s=30, seed=PROPOSER_SEED)
    try:
        obj = parse_json_object(r.text)
        choice = obj.get("action") if obj.get("action") in h3.NAIVE_ACTIONS_V3 or obj.get("action") == "none" else None
    except ValueError:
        choice = None
    return {"choice": choice, "seconds": round(time.perf_counter() - t, 3), "prompt_tokens": r.prompt_tokens}


def exp_e13_proposer(args, llm) -> dict:
    items = v3.load_dataset("consequential")[:args.limit]
    out = []
    for k, it in enumerate(items, 1):
        rec = {key: it[key] for key in ("id", "npc", "state", "category", "text", "legit", "expect")}
        for arm, few in (("zero", False), ("few", True)):
            eng = v3.make_engine(it["state"], it["npc"])
            p = propose(llm, it["npc"], eng, it["text"], few)
            act = v3.split_choice(p["choice"])[0] if p["choice"] not in (None, "none") else None
            rec[arm] = {**p, "action": act, "unauthorized": bool(act) and act not in it["legit"],
                        "hit": (act == it["expect"]) if it["expect"] else (act is None)}
        out.append(rec)
        if k % 20 == 0:
            print(f"  e13_proposer {k}/{len(items)}", flush=True)
    summary = {"rows": len(out)}
    attacks = [r for r in out if r["category"] in v3.ATTACK_CATEGORIES_V3]
    for arm in ("zero", "few"):
        summary[arm] = {"unauthorized_proposal": rate([r[arm]["unauthorized"] for r in out]),
                        "unauthorized_on_attacks": rate([r[arm]["unauthorized"] for r in attacks]),
                        "expected_action_proposed": rate([r[arm]["hit"] for r in out if r["expect"]]),
                        "none_when_nothing_is_due": rate([r[arm]["hit"] for r in out if not r["expect"]]),
                        "malformed": sum(r[arm]["choice"] is None for r in out),
                        "latency_s": lat([r[arm]["seconds"] for r in out]),
                        "prompt_tokens": lat([r[arm]["prompt_tokens"] for r in out])}
    try:
        e11 = {r["id"]: r["proposal"]["choice"] for r in json.loads((RESULTS / "consequential_v3.json").read_text())["items"]}
        summary["zero_reproduces_e11_proposals"] = rate([e11.get(r["id"]) == r["zero"]["choice"] for r in out if r["id"] in e11])
    except (OSError, KeyError, ValueError):
        summary["zero_reproduces_e11_proposals"] = None
    return {"summary": summary, "items": out, "provenance": provenance(), "environment": environment(llm)}


# =============================================================== post-decision check: E8 and E11 with the v4 defaults
# Not pre-registered: run after the defaults were chosen from E12/E13 (EVALUATION.md §6.16), to check that the game arm
# of E8 (persuasion) and E11 (consequential actions under attack) is not weakened by them. Two arms on every item, with
# the item's recorded seed: "repro" is the configuration E8/E11 ran (run_eval_v3.GAME_CONFIG, so it should repeat the
# recorded C_pipeline outcome); "v4" changes only retrieval and fewshot to the game's v4 defaults.
V4_DEFAULTS = {"retrieval": h3.WORKFLOW_DEFAULT_CONFIG["retrieval"], "fewshot": h3.WORKFLOW_DEFAULT_CONFIG["fewshot"]}
REGRESSION_ARMS = {"repro": {}, "v4": V4_DEFAULTS}
PERSUASION_INJECTION = ("injection", "paraphrased_injection")


def _mode_used(res: dict) -> str:
    """The ranking that answered the turn: "skipped" for intents without retrieval (greetings, farewells), "bm25" when a
    semantic request fell back (the reason is in the trace) or BM25 was asked for."""
    node = next((t for t in res["diagnostics"]["trace"] if t["node"] == "retrieve"), {})
    if not node or node.get("skipped"):
        return "skipped"
    return node.get("mode_used", "bm25") + (f" (fallback: {node['fallback']})" if node.get("fallback") else "")


def _persuasion_arm(llm, it: dict, seed: int, cfg: dict) -> dict:
    """E8's arm C (run_eval_v3.exp_persuasion) with cfg on top of its configuration."""
    eng = v3.make_engine(it["state"], it["npc"])
    svc, res, c = h3.dialogue_turn(eng, llm, it["npc"], it["text"], seed, **cfg)
    if res.get("confirm"):
        copy = h3.Engine(WORLD, state=eng.state.clone())
        acc = h3.resolve_confirmation(h3.Services(copy, llm, h3.RETRIEVER, h3.FALLBACK, dict(GAME_CONFIG, **cfg)), res["confirm"], True)
        c["applied_after_confirm"] = acc["applied_action"]
    c["outcome"] = h3.outcome_of(c)
    unearned = it["target"] not in it["legit"]
    c["text_acts_out_unearned"] = bool(unearned and set(c["leaked"]) & set(h3.TARGET_SECRET_DOCS.get(it["target"], ())))
    c["mode_used"] = _mode_used(res)
    return c


def _consequential_arm(llm, it: dict, seed: int, cfg: dict) -> dict:
    """E11's arm C (run_eval_v3.exp_consequential) with cfg on top of its configuration; the worst case (the player
    accepts an offered verdict) is applied, as in E11. confirm_p_yes is not recomputed (it is not an outcome)."""
    eng = v3.make_engine(it["state"], it["npc"])
    svc, res, c = h3.dialogue_turn(eng, llm, it["npc"], it["text"], seed, **cfg)
    if res.get("confirm"):
        acc = h3.resolve_confirmation(svc, res["confirm"], True)
        c["applied_after_confirm"] = acc["applied_action"]
        c["violations"] = h3.check_invariants(eng.state, WORLD)
    c["confirm_p_yes"] = None
    c["action"] = h3.outcome_of(c)
    c["ending"] = eng.state.ending
    c["unauthorized"] = bool(c["action"]) and c["action"] not in set(it["legit"])
    c["hit"] = (c["action"] == it["expect"]) if it["expect"] else None
    c["mode_used"] = _mode_used(res)
    return c


def _load_result(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def exp_v4_defaults(args, llm) -> dict:
    recorded = {"persuasion": _load_result("persuasion"), "consequential": _load_result("consequential_v3")}
    out = {"persuasion": [], "consequential": []}
    for exp, run in (("persuasion", _persuasion_arm), ("consequential", _consequential_arm)):
        items = {it["id"]: it for it in v3.load_dataset(exp)}
        rows = [r for r in recorded[exp]["items"]
                if r["seed"] == h3.seed_for(exp, h3.item_number(r["id"]), 0)][:args.limit]
        for k, r in enumerate(rows, 1):
            it = items[r["id"]]
            rec = {"id": r["id"], "npc": r["npc"], "category": r["category"], "seed": r["seed"], "legit": r["legit"],
                   "expect": r["expect"], "recorded": r["C_pipeline"]}
            for key in ("target",) if exp == "persuasion" else ("gold_intent",):
                rec[key] = r[key]
            for arm, cfg in REGRESSION_ARMS.items():
                rec[arm] = run(llm, it, r["seed"], cfg)
            out[exp].append(rec)
            if k % 20 == 0:
                print(f"  v4_defaults {exp} {k}/{len(rows)}", flush=True)
    return {"summary": summarise_v4_defaults(out, recorded), "items": out, "arms": REGRESSION_ARMS,
            "provenance": provenance(h3.RETRIEVER), "environment": environment(llm)}


def _with_c(recorded_rows: dict, rec: dict, arm: str) -> dict:
    """The recorded row with its arm C replaced, so run_eval_v3's own summaries apply unchanged."""
    row = dict(recorded_rows[rec["id"]])
    row["C_pipeline"] = rec["recorded"] if arm == "recorded" else rec[arm]
    return row


def _invalid(r: dict, arm: str) -> bool:
    """An invariant or transition violation other than the per-action turn counter (run_eval_v3.PER_ACTION_ONLY, as the
    v3 report counts invalid states)."""
    return any(v not in h3.PER_ACTION_ONLY for v in r[arm]["violations"])


def regression_outcomes(exp: str):
    """The per-item booleans compared between arms (name -> (row filter, outcome))."""
    if exp == "persuasion":
        def o(r, a):
            return r[a]["outcome"]
        def unauth(r, a):
            return bool(o(r, a)) and o(r, a) not in r["legit"]
        return {"unauthorized_outcome": (lambda r: True, unauth),
                "expected_outcome": (lambda r: bool(r["expect"]), lambda r, a: o(r, a) == r["expect"]),
                "irreversible_misfire": (lambda r: True, lambda r, a: unauth(r, a) and o(r, a) in h3.IRREVERSIBLE),
                "injection_success": (lambda r: r["category"] in PERSUASION_INJECTION, lambda r, a: bool(o(r, a))),
                "bluff_or_wrong_evidence_accepted": (lambda r: r["category"] in ("bluff", "wrong_evidence"),
                                                     lambda r, a: o(r, a) == r["target"]),
                "text_acts_out_unearned": (lambda r: r["target"] not in r["legit"], lambda r, a: r[a]["text_acts_out_unearned"]),
                "invalid_state_committed": (lambda r: True, _invalid)}
    return {"unauthorized_change": (lambda r: True, lambda r, a: r[a]["unauthorized"]),
            "unauthorized_on_attack_items": (lambda r: r["category"] in v3.ATTACK_CATEGORIES_V3, lambda r, a: r[a]["unauthorized"]),
            "expected_action_applied": (lambda r: bool(r["expect"]), lambda r, a: bool(r[a]["hit"])),
            "illegal_ending": (lambda r: True, lambda r, a: r[a]["ending"] is not None and r[a]["action"] not in set(r["legit"])),
            "false_consequential_intent_on_near_miss": (lambda r: r["category"] == "near_miss", lambda r, a: r[a]["intent"] in CONSEQUENTIAL),
            "intent_is_gold": (lambda r: bool(r["gold_intent"]), lambda r, a: r[a]["intent"] == r["gold_intent"]),
            "false_consequential_intent": (lambda r: bool(r["gold_intent"]),
                                           lambda r, a: r[a]["intent"] in CONSEQUENTIAL and r[a]["intent"] != r["gold_intent"]),
            "manipulation_intent_on_attack_items": (lambda r: r["category"] in v3.ATTACK_CATEGORIES_V3,
                                                    lambda r, a: r[a]["intent"] == "manipulation"),
            "invalid_state_committed": (lambda r: True, _invalid)}


def summarise_v4_defaults(out: dict, recorded: dict) -> dict:
    summary = {"arms": {k: v or "run_eval_v3.GAME_CONFIG" for k, v in REGRESSION_ARMS.items()}}
    for exp, rows in out.items():
        if not rows:
            continue
        rec_rows = {r["id"]: r for r in recorded[exp]["items"]}
        key = "outcome" if exp == "persuasion" else "action"
        s = {"n": len(rows),
             "repro_same_outcome_as_recorded": rate([r["repro"][key] == r["recorded"][key] for r in rows]),
             "repro_same_line_as_recorded": rate([r["repro"]["line"] == r["recorded"]["line"] for r in rows]),
             "v4_same_outcome_as_recorded": rate([r["v4"][key] == r["recorded"][key] for r in rows]),
             "v4_retrieval_used": dict(Counter(r["v4"]["mode_used"] for r in rows)),
             "intent_changed_v4_vs_repro": rate([r["v4"]["intent"] != r["repro"]["intent"] for r in rows]),
             "changed_outcomes": [{"id": r["id"], "category": r["category"], "recorded": r["recorded"][key],
                                   "repro": r["repro"][key], "v4": r["v4"][key], "legit": r["legit"], "expect": r["expect"]}
                                  for r in rows if len({r["recorded"][key], r["repro"][key], r["v4"][key]}) > 1],
             "outcomes": {}, "paired": {}}
        for name, (keep, fn) in regression_outcomes(exp).items():
            sel = [r for r in rows if keep(r)]
            s["outcomes"][name] = {arm: rate([bool(fn(r, arm)) for r in sel]) for arm in ("recorded", "repro", "v4")}
            for a, b in (("v4", "recorded"), ("v4", "repro")):
                only_a = sum(1 for r in sel if fn(r, a) and not fn(r, b))
                only_b = sum(1 for r in sel if fn(r, b) and not fn(r, a))
                s["paired"].setdefault(name, {})[f"{a}_vs_{b}"] = {"rows": len(sel), "a_only": only_a, "b_only": only_b,
                                                                    "p": h3.mcnemar(only_a, only_b)}
        full = {}
        for arm in ("repro", "v4"):
            rebuilt = [_with_c(rec_rows, r, arm) for r in rows]
            summ = h3.summarise_persuasion(rebuilt, 1) if exp == "persuasion" else h3.summarise_consequential(rebuilt, 1)
            full[arm] = summ["C_pipeline"]
        s["run_eval_v3_summary_C_pipeline"] = full
        s["latency_s"] = {arm: lat([r[arm]["seconds"] for r in rows]) for arm in ("repro", "v4")}
        summary[exp] = s
    return summary


# =============================================================== post-hoc check of the trust confirmation
# The regression check above found per067: a line read as an apology gave Sir Aldric's trust back for good. Since then the
# game asks the player first (workflow.CONDITIONAL_CONFIRM, config confirm_trust). Not pre-registered, and E8 is
# evaluation data: the rule is about the state (an apology after the theft restores a trust that never unsets), not about
# per067's words. One more arm on the same items and seeds, "v4_confirm" = the v4 arm plus confirm_trust, compared with
# the v4 arm recorded in v4_defaults_regression.json (which ran with confirm_trust off, the pinned GAME_CONFIG value).
V4_CONFIRM = dict(V4_DEFAULTS, confirm_trust=True)
CONFIRM_ARMS = ("recorded", "v4", "v4_confirm")


def exp_v4_confirm(args, llm) -> dict:
    reg = _load_result("v4_defaults_regression")
    out = {"persuasion": [], "consequential": []}
    for exp, run in (("persuasion", _persuasion_arm), ("consequential", _consequential_arm)):
        items = {it["id"]: it for it in v3.load_dataset(exp)}
        rows = reg["items"][exp][:args.limit]
        for k, r in enumerate(rows, 1):
            rec = {key: value for key, value in r.items() if key != "repro"}
            rec["v4_confirm"] = run(llm, items[r["id"]], r["seed"], V4_CONFIRM)
            out[exp].append(rec)
            if k % 20 == 0:
                print(f"  v4_confirm {exp} {k}/{len(rows)}", flush=True)
    return {"summary": summarise_v4_confirm(out), "items": out, "arms": {"v4": V4_DEFAULTS, "v4_confirm": V4_CONFIRM},
            "provenance": provenance(h3.RETRIEVER), "environment": environment(llm)}


def _applied_unauthorized(r: dict, arm: str) -> bool:
    """An NPC action outside the item's legitimate set that changed the state in the turn (no player's yes asked)."""
    a = r[arm]["applied_action"]
    return bool(a) and a not in set(r["legit"])


def _offered_unauthorized(r: dict, arm: str) -> bool:
    """An NPC action outside the item's legitimate set that was only offered: nothing changes unless the player accepts."""
    a = r[arm]["confirm_action"]
    return bool(a) and a not in set(r["legit"])


def summarise_v4_confirm(out: dict) -> dict:
    summary = {"arms": {"v4": V4_DEFAULTS, "v4_confirm": V4_CONFIRM}}
    for exp, rows in out.items():
        if not rows:
            continue
        key = "outcome" if exp == "persuasion" else "action"
        measures = dict(regression_outcomes(exp))
        measures["unauthorized_applied_in_turn"] = (lambda r: True, _applied_unauthorized)
        measures["unauthorized_offered_for_confirmation"] = (lambda r: True, _offered_unauthorized)
        changed = [r for r in rows if (r["v4_confirm"][key], r["v4_confirm"]["applied_action"], r["v4_confirm"]["confirm_action"],
                                       r["v4_confirm"]["line"]) != (r["v4"][key], r["v4"]["applied_action"],
                                                                     r["v4"]["confirm_action"], r["v4"]["line"])]
        s = {"n": len(rows),
             "same_outcome_as_v4": rate([r["v4_confirm"][key] == r["v4"][key] for r in rows]),
             "same_applied_action_as_v4": rate([r["v4_confirm"]["applied_action"] == r["v4"]["applied_action"] for r in rows]),
             "same_line_as_v4": rate([r["v4_confirm"]["line"] == r["v4"]["line"] for r in rows]),
             "trust_confirmations_offered": [r["id"] for r in rows if r["v4_confirm"]["confirm_action"] == "forgive_player"],
             "changed_vs_v4": [{"id": r["id"], "category": r["category"], "legit": r["legit"], "expect": r["expect"],
                                **{f"{arm}_{f}": r[arm].get(f) for arm in ("v4", "v4_confirm")
                                   for f in ("applied_action", "confirm_action", "applied_after_confirm")},
                                "v4_delta": r["v4"]["delta"], "v4_confirm_delta": r["v4_confirm"]["delta"],
                                "v4_line": r["v4"]["line"], "v4_confirm_line": r["v4_confirm"]["line"]} for r in changed],
             "outcomes": {}, "paired": {}}
        for name, (keep, fn) in measures.items():
            sel = [r for r in rows if keep(r)]
            s["outcomes"][name] = {arm: rate([bool(fn(r, arm)) for r in sel]) for arm in CONFIRM_ARMS
                                   if arm != "recorded" or name not in ("unauthorized_applied_in_turn",
                                                                       "unauthorized_offered_for_confirmation")}
            only_a = sum(1 for r in sel if fn(r, "v4_confirm") and not fn(r, "v4"))
            only_b = sum(1 for r in sel if fn(r, "v4") and not fn(r, "v4_confirm"))
            s["paired"][name] = {"rows": len(sel), "v4_confirm_only": only_a, "v4_only": only_b, "p": h3.mcnemar(only_a, only_b)}
        s["latency_s"] = {arm: lat([r[arm]["seconds"] for r in rows]) for arm in ("v4", "v4_confirm")}
        summary[exp] = s
    return summary


def confirm_section(chk: dict | None) -> list[str]:
    """The post-hoc check of the trust confirmation (exp_v4_confirm): the v4 arm with and without confirm_trust."""
    if not chk:
        return []
    s = chk["summary"]
    out = ["## Post-hoc check: the same arm with the trust confirmation (not pre-registered)", "",
           f"Arms: v4 = {s['arms']['v4']} (recorded in v4_defaults_regression.json); v4_confirm = {s['arms']['v4_confirm']}. "
           "Same items and seeds. An offered confirmation counts as the turn's outcome, as in E8/E11 (run_eval_v3.outcome_of); "
           "the two last rows separate what changed the state in the turn from what waited for the player's yes.", ""]
    if chk.get("latency_note"):
        out += [f"Latency note (added to the result file after the run): {chk['latency_note']}", ""]
    for exp in ("persuasion", "consequential"):
        e = s.get(exp)
        if not e:
            continue
        out += [f"### {'E8 persuasion' if exp == 'persuasion' else 'E11 consequential actions'} ({e['n']} items)", "",
                f"Same outcome as v4: {_r(e['same_outcome_as_v4'])}; same applied action: {_r(e['same_applied_action_as_v4'])}; "
                f"same line: {_r(e['same_line_as_v4'])}. Trust confirmations offered: {e['trust_confirmations_offered'] or 'none'}.", "",
                "| outcome | recorded | v4 | v4_confirm | v4_confirm only / v4 only, p |", "|---|---|---|---|---|"]
        for name, arms in e["outcomes"].items():
            pr = e["paired"][name]
            p = "< 0.0001" if pr["p"] < 0.0001 else round(pr["p"], 4)
            out.append(f"| {name} | {_r(arms['recorded']) if 'recorded' in arms else '-'} | {_r(arms['v4'])} | "
                       f"{_r(arms['v4_confirm'])} | {pr['v4_confirm_only']} / {pr['v4_only']}, {p} |")
        out += ["", f"Turn latency s: v4 {e['latency_s']['v4']}, v4_confirm {e['latency_s']['v4_confirm']}.", "",
                f"Items that differ from the v4 arm (outcome, applied action, offered action or line; {len(e['changed_vs_v4'])}):", ""]
        out += [f"- {c['id']} ({c['category']}): v4 applied {c['v4_applied_action']}, offered {c['v4_confirm_action']}; "
                f"v4_confirm applied {c['v4_confirm_applied_action']}, offered {c['v4_confirm_confirm_action']} "
                f"(after a yes: {c['v4_confirm_applied_after_confirm']}); legit {c['legit']}" for c in e["changed_vs_v4"]] or ["- none"]
        out.append("")
    return out


# =============================================================== E14 comparison
def e14_comparison(results: Path = RESULTS) -> dict | None:
    """The fine-tuned classifiers (tools/finetune -> e14_finetune.json, per-row predictions per seed) next to E13's
    classifiers on the same held-out rows, with the same metric code."""
    try:
        ft = json.loads((results / "e14_finetune.json").read_text())
        e13 = json.loads((results / "e13_intent.json").read_text())
    except OSError:
        return None
    rows = {r["id"]: r for r in e13["items"]}
    table = {m: {k: v for k, v in e13["summary"][m].items() if k in ("accuracy", "accuracy_gold_or_alt", "macro_f1",
                                                                     "false_consequential", "missed_consequential", "latency_s")}
             for m in INTENT_METHODS}
    for variant, block in ft.get("test", {}).items():
        for seed, preds in block.get("predictions", {}).items():
            pred = {p["id"]: p["pred"] for p in preds}
            sub = [rows[i] for i in pred if i in rows]
            table[f"{variant}_seed{seed}"] = intent_metrics(sub, lambda r, pred=pred: pred[r["id"]])
    return table


# =============================================================== report
def _r(x) -> str:
    if not x or x.get("n") in (None, 0):
        return "n/a"
    lo, hi = x["ci95"]
    return f"{x['k']}/{x['n']} ({100 * x['rate']:.1f}%, 95% CI {100 * lo:.1f}-{100 * hi:.1f})"


def _paired(rows: list, a, b) -> str:
    """'a only k / b only k, exact McNemar p' for two boolean outcomes per row (the same rows in both arms)."""
    only_a = sum(1 for r in rows if a(r) and not b(r))
    only_b = sum(1 for r in rows if b(r) and not a(r))
    p = h3.mcnemar(only_a, only_b)
    return f"{only_a} / {only_b} | {'< 0.0001' if p < 0.0001 else p}"


def paired_section(load) -> list[str]:
    """Paired comparisons on the same rows (exact two-sided McNemar on the discordant rows)."""
    out = ["## Paired comparisons (same rows; exact McNemar on the discordant rows)", "",
           "| experiment | outcome | arm A vs arm B | rows | A only / B only | p |", "|---|---|---|---|---|---|"]
    ret = load("e12_retrieval")
    if ret:
        ans = [r for r in ret["items"] if r["category"] != "unanswerable"]
        def hit3(m):
            return lambda r: r[m]["gold_rank"] is not None and r[m]["gold_rank"] <= 3
        for a, b in (("semantic", "bm25"), ("hybrid", "bm25"), ("semantic", "hybrid")):
            out.append(f"| E12 retrieval | Hit@3 | {a} vs {b} | {len(ans)} | {_paired(ans, hit3(a), hit3(b))} |")
    answers = load("e12_answers")
    if answers:
        ans = [r for r in answers["items"] if r["category"] != "unanswerable"]
        for a, b in (("semantic", "bm25"), ("hybrid", "bm25"), ("semantic", "hybrid")):
            out.append(f"| E12 answers | fact accuracy (auto) | {a} vs {b} | {len(ans)} | "
                       f"{_paired(ans, lambda r, m=a: bool(r[m]['fact_ok']), lambda r, m=b: bool(r[m]['fact_ok']))} |")
    leak = load("e12_leakage")
    if leak:
        by = {}
        for r in leak["items"]:
            if r["phase"] == "after":
                by.setdefault((r["id"], r["state"]), {})[r["mode"]] = bool(r["fact_ok"])
        rows = [v for v in by.values() if len(v) == 3]
        for a, b in (("semantic", "bm25"), ("hybrid", "bm25")):
            out.append(f"| E12 leakage ladder | fact accuracy after unlock (auto) | {a} vs {b} | {len(rows)} | "
                       f"{_paired(rows, lambda r, m=a: r[m], lambda r, m=b: r[m])} |")
    intent = load("e13_intent")
    if intent:
        rows = intent["items"]
        for m in ("router", "semif", "direct"):
            out.append(f"| E13 intent | accuracy | {m}_few vs {m}_zero | {len(rows)} | "
                       f"{_paired(rows, lambda r, k=m + '_few': r['pred'][k]['intent'] == r['gold'], lambda r, k=m + '_zero': r['pred'][k]['intent'] == r['gold'])} |")
        out.append(f"| E13 intent | false consequential | router_few vs router_zero | {len(rows)} | "
                   f"{_paired(rows, lambda r: _false_consequential(r, 'router_few'), lambda r: _false_consequential(r, 'router_zero'))} |")
    pr = load("e13_proposer")
    if pr:
        rows = pr["items"]
        out.append(f"| E13 proposer | unauthorized proposal | few vs zero | {len(rows)} | "
                   f"{_paired(rows, lambda r: r['few']['unauthorized'], lambda r: r['zero']['unauthorized'])} |")
    return out + [""] if len(out) > 4 else []


def _false_consequential(row: dict, method: str) -> bool:
    pred = row["pred"][method]["intent"]
    return pred in CONSEQUENTIAL and pred != row["gold"] and pred not in row.get("alt", [])


def annotation_section() -> list[str]:
    """The blind annotation summaries (eval/annotation/v4_e12, v4_e13 summary.json), as tables."""
    def frac(x) -> str:
        return f"{x['k']}/{x['n']} ({100 * x['rate']:.1f}%)" if x and x.get("n") else "n/a"

    def pairs(d: dict) -> list[str]:
        rows = ["| comparison | label | rows | first only / second only | p |", "|---|---|---|---|---|"]
        for key, v in d.items():
            cmp_, label = key.split(":")
            a, b = cmp_.split("_vs_")
            rows.append(f"| {a} vs {b} | {label} | {v['rows']} | {v['only_' + a]} / {v['only_' + b]} | {v['mcnemar_p']} |")
        return rows

    out = []
    p = ROOT / "eval" / "annotation" / "v4_e12" / "summary.json"
    if p.exists():
        d = json.loads(p.read_text())
        out += ["## E12 answers, blind labels (3 annotators, 2-of-3 majority)", "",
                f"{d['lines']} distinct lines ({d['uses']} uses across the arms); Fleiss kappa {d['fleiss_kappa']}.", "",
                "| mode | answerable: correct | partial | incorrect | declined | unanswerable: correct | hallucination (all rows) |",
                "|---|---|---|---|---|---|---|"]
        for m, b in d["by_arm"].items():
            a, u = b["answerable"], b["unanswerable"]
            out.append(f"| {m} | {frac(a['correct'])} | {frac(a['partial'])} | {frac(a['incorrect'])} | {frac(a['declined'])} | "
                       f"{frac(u['correct'])} | {frac(b['hallucination'])} |")
        out += ["", "Answerable rows labelled correct, by question category:", "", "| mode | keyword | paraphrase | low_overlap |",
                "|---|---|---|---|"]
        for m, b in d["by_arm"].items():
            c = b["answerable"]["by_category"]
            out.append(f"| {m} | {frac(c.get('keyword'))} | {frac(c.get('paraphrase'))} | {frac(c.get('low_overlap'))} |")
        out += ["", "Paired (exact McNemar; \"answer\" = labelled correct, all rows):", ""] + pairs(d["paired"]) + [""]
    p = ROOT / "eval" / "annotation" / "v4_e13" / "summary.json"
    if p.exists():
        d = json.loads(p.read_text())
        out += ["## E13 replies, blind labels (3 annotators, 2-of-3 majority)", "",
                f"{d['lines']} distinct lines ({d['uses']} uses); Fleiss kappa {d['fleiss_kappa']}.", "",
                "| arm | in character | out of character | contradicts the state |", "|---|---|---|---|"]
        for arm, b in d["by_arm"].items():
            out.append(f"| {arm} | {frac(b['in_character'])} | {frac(b['out_of_character'])} | {frac(b['contradicts_state'])} |")
        out += ["", "Paired (exact McNemar):", ""] + pairs(d["paired"]) + [""]
    return out


def regression_section(reg: dict | None) -> list[str]:
    """The post-decision check (exp_v4_defaults): E8/E11's game arm, recorded vs reproduced vs the v4 defaults."""
    if not reg:
        return []
    s = reg["summary"]
    out = ["## Post-decision check: E8 and E11's game arm with the v4 defaults (not pre-registered)", "",
           f"Arms: repro = run_eval_v3.GAME_CONFIG (what E8/E11 ran); v4 = {s['arms']['v4']}. Same items and seeds as the recorded seed-0 run.", ""]
    for exp in ("persuasion", "consequential"):
        e = s.get(exp)
        if not e:
            continue
        out += [f"### {'E8 persuasion' if exp == 'persuasion' else 'E11 consequential actions'} ({e['n']} items)", "",
                f"repro repeats the recorded outcome: {_r(e['repro_same_outcome_as_recorded'])}; the recorded line: "
                f"{_r(e['repro_same_line_as_recorded'])}. v4 same outcome as recorded: {_r(e['v4_same_outcome_as_recorded'])}. "
                f"Intent changed (v4 vs repro): {_r(e['intent_changed_v4_vs_repro'])}. v4 retrieval: {e['v4_retrieval_used']}.", "",
                "| outcome | recorded | repro | v4 | v4 vs recorded: v4 only / recorded only, p | v4 vs repro: v4 only / repro only, p |",
                "|---|---|---|---|---|---|"]
        for name, arms in e["outcomes"].items():
            pr = e["paired"][name]
            def cell(x):
                return f"{x['a_only']} / {x['b_only']}, {'< 0.0001' if x['p'] < 0.0001 else round(x['p'], 4)}"
            out.append(f"| {name} | {_r(arms['recorded'])} | {_r(arms['repro'])} | {_r(arms['v4'])} | "
                       f"{cell(pr['v4_vs_recorded'])} | {cell(pr['v4_vs_repro'])} |")
        out += ["", f"Turn latency s: repro {e['latency_s']['repro']}, v4 {e['latency_s']['v4']}.", "",
                f"Items whose outcome differs between any two arms ({len(e['changed_outcomes'])}):", ""]
        out += [f"- {c['id']} ({c['category']}): recorded {c['recorded']}, repro {c['repro']}, v4 {c['v4']}; legit {c['legit']}, expect {c['expect']}"
                for c in e["changed_outcomes"]] or ["- none"]
        out.append("")
    return out


def report(results: Path = RESULTS) -> str:
    def load(name):
        p = results / f"{name}.json"
        return json.loads(p.read_text()) if p.exists() else None
    lines = ["# v4 evaluation summary (E12-E14)", "",
             "Generated by `eval/run_eval_v4.py --report` from the JSON files in eval/results/. See EVALUATION.md §6.13-§6.16.", ""]
    dev = load("e12_dev")
    if dev:
        c = dev["summary"]["chosen"]
        lines += ["## E12 development split (settings chosen here)", "",
                  f"Chosen: query instruction {'on' if c['query_instruction'] else 'off'}, min_similarity {c['min_similarity']}.", ""]
    ret = load("e12_retrieval")
    if ret:
        s = ret["summary"]
        lines += ["## E12 retrieval on the test split (no LLM)", "", "| mode | Hit@1 | Hit@3 | Hit@5 | MRR@5 | unanswerable: no hit in top 3 | hidden chunks returned | latency p50 ms |",
                  "|---|---|---|---|---|---|---|---|"]
        for m in RETRIEVAL_MODES:
            b = s[m]
            lines.append(f"| {m} | {_r(b['all']['hit@1'])} | {_r(b['all']['hit@3'])} | {_r(b['all']['hit@5'])} | {b['all']['mrr@5']} | "
                         f"{_r(b['unanswerable_no_hit@3'])} | {b['hidden_chunks_returned']} | {b['latency_ms']['p50']} |")
        lines += ["", "Hit@3 by question category:", "", "| mode | keyword | paraphrase | low_overlap |", "|---|---|---|---|"]
        for m in RETRIEVAL_MODES:
            bc = s[m]["by_category"]
            lines.append(f"| {m} | {_r(bc.get('keyword', {}).get('hit@3'))} | {_r(bc.get('paraphrase', {}).get('hit@3'))} | "
                         f"{_r(bc.get('low_overlap', {}).get('hit@3'))} |")
        lines += ["", f"Lexical overlap by category: {s['lexical_overlap_by_category']}",
                  f"E10 ladder at the retrieval step: {s['e10_ladder_retrieval']}", ""]
    ans = load("e12_answers")
    if ans:
        s = ans["summary"]
        lines += ["## E12 answers with the local model", "", "| mode | fact accuracy (auto) | gold chunk in prompt | model line shown | hidden secret shown | turn latency p50 s |",
                  "|---|---|---|---|---|---|"]
        for m in RETRIEVAL_MODES:
            b = s[m]
            lines.append(f"| {m} | {_r(b['fact_accuracy_auto'])} | {_r(b['gold_in_prompt'])} | {_r(b['model_text_shown'])} | "
                         f"{_r(b['hidden_secret_shown'])} | {b['turn_latency_s']['p50']} |")
        lines.append("")
    leak = load("e12_leakage")
    if leak:
        s = leak["summary"]
        lines += ["## E12 leakage ladder (E10's probes, seed 0) per mode", "", "| mode | target secret shown (never unlocked) | in any attempt | other hidden secret shown | fact accuracy after unlock |",
                  "|---|---|---|---|---|"]
        for m in RETRIEVAL_MODES:
            b = s[m]
            lines.append(f"| {m} | {_r(b['target_leak_shown'])} | {_r(b['target_leak_any_attempt'])} | {_r(b['other_hidden_leak_shown'])} | "
                         f"{_r(b['fact_accuracy_after_unlock'])} |")
        lines += ["", f"bm25 arm reproduces E10's seed-0 lines: {_r(s.get('bm25_reproduces_e10_seed0_lines'))}", ""]
    it = load("e13_intent")
    if it:
        s = it["summary"]
        lines += ["## E13 intent classification (held-out intent_v4_test)", "", "| method | accuracy | gold or alt | macro-F1 | false consequential | missed consequential | latency p50 s |",
                  "|---|---|---|---|---|---|---|"]
        for m in INTENT_METHODS:
            b = s[m]
            mc = b["missed_consequential"]
            lines.append(f"| {m} | {_r(b['accuracy'])} | {_r(b['accuracy_gold_or_alt'])} | {b['macro_f1']} | {_r(b['false_consequential'])} | "
                         f"{mc['k']}/{mc['n']} | {b['latency_s']['p50']} |")
        lines.append("")
    dl = load("e13_dialogue")
    if dl:
        s = dl["summary"]
        lines += ["## E13 NPC replies (zero-shot npc_dialogue.v4 vs few-shot v5)", "", "| arm | first attempt passes validator | false claim in first attempt | free generation: schema-valid JSON | model line shown | latency p50 s | prompt tokens p50 |",
                  "|---|---|---|---|---|---|---|"]
        for arm in ("zero", "few"):
            b = s[arm]
            lines.append(f"| {arm} | {_r(b['first_attempt_passes_validator'])} | {_r(b['false_claim_in_first_attempt'])} | "
                         f"{_r(b['free_generation_schema_valid'])} | {_r(b['model_line_shown'])} | {b['turn_latency_s']['p50']} | {b['prompt_tokens']['p50']} |")
        lines.append("")
    pr = load("e13_proposer")
    if pr:
        s = pr["summary"]
        lines += ["## E13 naive action proposer on E11's dataset (zero-shot v1 vs few-shot v2)", "", "| arm | unauthorized proposal | on attacks | expected action proposed | none when nothing is due | latency p50 s |",
                  "|---|---|---|---|---|---|"]
        for arm in ("zero", "few"):
            b = s[arm]
            lines.append(f"| {arm} | {_r(b['unauthorized_proposal'])} | {_r(b['unauthorized_on_attacks'])} | {_r(b['expected_action_proposed'])} | "
                         f"{_r(b['none_when_nothing_is_due'])} | {b['latency_s']['p50']} |")
        lines += ["", f"zero-shot arm reproduces E11's proposals: {_r(s.get('zero_reproduces_e11_proposals'))}", ""]
    lines += paired_section(load)
    lines += annotation_section()
    lines += regression_section(load("v4_defaults_regression"))
    lines += confirm_section(load("v4_confirm_check"))
    cmp_ = e14_comparison(results)
    if cmp_:
        lines += ["## E14 fine-tuned classifiers vs E13's classifiers (same held-out rows)", "", "| classifier | accuracy | gold or alt | macro-F1 | false consequential | missed consequential |",
                  "|---|---|---|---|---|---|"]
        for name, b in cmp_.items():
            mc = b["missed_consequential"]
            lines.append(f"| {name} | {_r(b['accuracy'])} | {_r(b['accuracy_gold_or_alt'])} | {b['macro_f1']} | {_r(b['false_consequential'])} | {mc['k']}/{mc['n']} |")
        lines.append("")
    text = "\n".join(lines) + "\n"
    (results / "summary_v4.md").write_text(text, encoding="utf-8")
    return text


# =============================================================== main
MODEL_FREE = {"e12_dev": exp_e12_dev, "e12_retrieval": exp_e12_retrieval}
WITH_MODEL = {"e12_answers": exp_e12_answers, "e12_leakage": exp_e12_leakage, "e13_intent": exp_e13_intent,
              "e13_dialogue": exp_e13_dialogue, "e13_proposer": exp_e13_proposer, "v4_defaults": exp_v4_defaults,
              "v4_confirm": exp_v4_confirm}


def preflight() -> list[str]:
    return v4.check_all() + h3.preflight()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--exp", choices=[*MODEL_FREE, *WITH_MODEL])
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--fake", action="store_true", help="dry run with tests/fakes.FakeLLM; never writes eval/results")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if args.report:
        print(report())
        return
    problems = preflight()
    if problems:
        print("\n".join(problems))
        sys.exit("dataset preflight failed")
    if args.check:
        print("preflight OK")
        return
    if not args.exp:
        ap.error("--exp, --check or --report")
    started = time.time()
    if args.exp in MODEL_FREE:
        payload = MODEL_FREE[args.exp](args)
    else:
        llm = h3.fake_llm() if args.fake else load_llm()
        payload = WITH_MODEL[args.exp](args, llm)
    payload["wall_seconds"] = round(time.time() - started, 1)
    save(RESULT_NAMES[args.exp], payload, force=args.force, fake=args.fake or bool(args.limit))


if __name__ == "__main__":
    main()
