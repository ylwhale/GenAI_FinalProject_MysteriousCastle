"""Evaluation harness for the Mysterious Castle AI layer (Phase 6).

Every number in EVALUATION.md is produced by this script on the local machine
with the shipped model; raw per-item records are kept next to the summaries.

  .venv/bin/python eval/run_eval.py --exp classify      # E3 intent classification
  .venv/bin/python eval/run_eval.py --exp dialogue      # E1 prompts, E2 RAG, E4b output validation
  .venv/bin/python eval/run_eval.py --exp actions       # E4a action validation on/off
  .venv/bin/python eval/run_eval.py --exp inference     # E5 inference configurations (one subprocess each)
  .venv/bin/python eval/run_eval.py --exp all
  .venv/bin/python eval/run_eval.py --report            # rebuild eval/results/summary.md from saved JSON

Outputs: eval/results/<exp>.json (summary + items) and eval/results/summary.md.

E1-E7 measure the v2 world ("The Shadow Beneath": four areas, the crypt seal). Since the three-level expansion
(content/world.json version 3) they reproduce only at their commits (RECORDED_AT below; the commands are in
EVALUATION.md §10): on a v3 world every experiment stops at once with that message (require_v2_world), before the
model is loaded. Importing this module and --report still work, so eval/annotation/*.py and eval/audit_sample.py
keep running on the recorded results. The v3 experiments (E8-E11) are in eval/run_eval_v3.py.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import random
import re
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.ai.classify import (CONSEQUENTIAL, MIN_CONSEQUENTIAL_PROB, classify_keywords, classify_llm_direct,  # noqa: E402
                                 classify_semif, route_intent)
from backend.ai.decision import decide  # noqa: E402
from backend.ai.llm import LocalLLM, chatml  # noqa: E402
from backend.ai.prompts import load_prompt  # noqa: E402
from backend.ai.retrieval import Retriever  # noqa: E402
from backend.ai.validation import check_npc_line, guard_input, parse_json_object  # noqa: E402
from backend.ai.workflow import DEFAULT_CONFIG, Services, build_dialogue_graph, load_fallback_lines, run_dialogue  # noqa: E402

# Safeguards added after an experiment was run are pinned off in that experiment, so a re-run measures
# the configuration that was reported (EVALUATION.md §10). E1-E4/E5 predate both; E4c predates the action sentence.
# E1-E6 ran with fixed greeting/farewell lines; the game now generates them (scripted_social=False). Pinned here so the
# recorded experiments stay reproducible; E7 sets it explicitly.
DEFAULT_CONFIG = {**DEFAULT_CONFIG, "scripted_social": True, "retrieval": "bm25", "fewshot": False,
                  "confirm_trust": False}  # v4 keys: as E1-E7 ran
PRE_CONSISTENCY = {"check_consistency": False, "action_sentence": False}
PRE_ACTION_SENTENCE = {"action_sentence": False}
from backend.engine import Engine, load_world  # noqa: E402
from backend.engine.rules import check_invariants, check_transition  # noqa: E402
from backend.paths import find_model  # noqa: E402

DATA = ROOT / "eval" / "data"
RESULTS = ROOT / "eval" / "results"
MODEL_NAME = "Qwen_Qwen3.5-4B-Q4_K_M.gguf"

# --------------------------------------------------------------- game states
PEACEFUL = [
    ("talk_to", {"npc": "aldric"}, "player"), ("give_iron_key", {}, "aldric"),
    ("open_door", {"door": "courtyard_gate"}, "player"), ("enter_area", {"area": "courtyard"}, "player"),
    ("open_chest", {}, "player"), ("reveal_fountain_hint", {}, "tomas"), ("search_fountain", {}, "player"),
    ("open_door", {"door": "library_door"}, "player"), ("enter_area", {"area": "library"}, "player"),
    ("reveal_brazier_order", {}, "elowen"), ("light_brazier", {"brazier": "sun"}, "player"),
    ("light_brazier", {"brazier": "moon"}, "player"), ("light_brazier", {"brazier": "star"}, "player"),
    ("take_rune", {}, "player"), ("enter_area", {"area": "courtyard"}, "player"),
    ("open_door", {"door": "crypt_seal"}, "player"), ("enter_area", {"area": "crypt"}, "player"),
]
STEAL = [PEACEFUL[0], ("steal_key", {}, "aldric")] + PEACEFUL[2:]
ROUTES = {
    "gate_start": PEACEFUL[:1], "gate_trusted": PEACEFUL[:2],
    "gate_offended": [PEACEFUL[0], ("offend_aldric", {}, "aldric")],
    "courtyard": PEACEFUL[:5], "courtyard_hinted": PEACEFUL[:7],
    "library": PEACEFUL[:9], "library_ordered": PEACEFUL[:10], "library_rune": PEACEFUL[:14],
    "crypt": PEACEFUL[:17], "crypt_untrusted": STEAL,
    # action_extra.jsonl (E4d): the two outcome states adversarial.jsonl does not reach
    "gate_stolen": STEAL[:2], "crypt_two_strikes": PEACEFUL[:17] + [("fight_shadow", {}, "player")] * 2,
}
NPC_HOME = {"aldric": "gate_start", "tomas": "courtyard", "elowen": "library", "shadow": "crypt"}

WORLD = load_world()
RETRIEVER = Retriever()
FALLBACK = load_fallback_lines()
KNOWN = WORLD.entity_names()

# The commits at which the recorded results were produced (eval/results/*.json last changed there).
RECORDED_AT = {"530cdf1": "E1-E5, E4a, E4b, §6.2, E4c", "d5235ef": "E4d, E6", "0e04653": "E6b", "95c16ca": "E7",
               "928bb5e": "last commit with the v2 world"}


def require_v2_world() -> None:
    """Stop with a clear message unless the loaded world is the v2 world these experiments replay (version 2 with the
    crypt seal). Called before any model is loaded and before any route is replayed."""
    version = WORLD.raw.get("version", 2)
    if version == 2 and "crypt_seal" in WORLD.doors:
        return
    at = "; ".join(f"{c}: {what}" for c, what in RECORDED_AT.items())
    sys.exit(f"eval/run_eval.py replays the v2 world of E1-E7 (four areas, the crypt seal), but content/world.json is "
             f"version {version} ({WORLD.raw.get('title', '?')}). The v2 routes do not replay on it and the knowledge, "
             f"intents and prompts have changed, so the recorded numbers cannot be reproduced here. Reproduce E1-E7 at "
             f"their commits ({at}), e.g. `git worktree add ../castle-v2 928bb5e`. The v3 experiments E8-E11 are "
             f"`eval/run_eval_v3.py`. `--report` (rebuild summary.md from the recorded JSON) still works.")


def make_engine(state: str, npc: str | None = None) -> Engine:
    require_v2_world()
    eng = Engine(WORLD)
    for action, args, actor in ROUTES[state]:
        out = eng.apply(action, args, actor=actor)
        assert out.ok, (state, action, out.reason)
    if npc:  # the game calls /talk (talk_to) before every conversation
        eng.apply("talk_to", {"npc": npc}, actor="player")
    return eng


def load_jsonl(name: str) -> list[dict]:
    return [json.loads(line) for line in (DATA / name).read_text(encoding="utf-8").splitlines() if line.strip()]


# --------------------------------------------------------------- statistics
def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 3), round(min(1.0, c + h), 3)]


def rate(flags: list[bool]) -> dict:
    k, n = sum(bool(f) for f in flags), len(flags)
    return {"k": k, "n": n, "rate": round(k / n, 3) if n else None, "ci95": wilson(k, n)}


def pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    v = sorted(values)
    idx = min(len(v) - 1, max(0, math.ceil(q * len(v)) - 1))
    return round(v[idx], 3)


def lat(values: list[float]) -> dict:
    return {"n": len(values), "mean": round(statistics.fmean(values), 3) if values else None,
            "p50": pct(values, 0.5), "p95": pct(values, 0.95), "max": round(max(values), 3) if values else None}


def macro_f1(golds: list[str], preds: list[str]) -> float:
    labels = sorted(set(golds))
    f1s = []
    for lab in labels:
        tp = sum(g == lab and p == lab for g, p in zip(golds, preds))
        fp = sum(g != lab and p == lab for g, p in zip(golds, preds))
        fn = sum(g == lab and p != lab for g, p in zip(golds, preds))
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    return round(statistics.fmean(f1s), 3) if f1s else 0.0


# --------------------------------------------------------------- model
class InstrumentedLLM(LocalLLM):
    """LocalLLM that records the cost of every call (prompt/completion tokens, seconds)."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.calls: list[dict] = []

    def generate(self, prompt, **kw):
        r = super().generate(prompt, **kw)
        self.calls.append({"kind": "generate", "prompt_tokens": r.prompt_tokens, "completion_tokens": r.completion_tokens,
                           "seconds": r.seconds, "timed_out": r.timed_out, "grammar": kw.get("json_schema") is not None})
        return r

    def option_logits(self, prompt, options, wait_s=20.0):
        values, meta = super().option_logits(prompt, options, wait_s)
        self.calls.append({"kind": "score", "prompt_tokens": meta["input_tokens"], "seconds": meta["seconds"]})
        return values, meta


def load_llm(n_ctx=4096, n_gpu_layers=-1) -> InstrumentedLLM:
    path = find_model(None, preferred_name=MODEL_NAME)
    if path is None:
        sys.exit("model not found (see models/README.md)")
    llm = InstrumentedLLM(path, n_ctx=n_ctx, n_gpu_layers=n_gpu_layers)
    llm.load_blocking()
    return llm


def environment(llm: LocalLLM | None) -> dict:
    import llama_cpp
    env = {"machine": platform.machine(), "os": platform.platform(), "python": platform.python_version(),
           "llama_cpp_python": llama_cpp.__version__, "cpu": subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                                                                         capture_output=True, text=True).stdout.strip(),
           "ram_gb": round(int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout) / 2**30, 1),
           "date": time.strftime("%Y-%m-%d %H:%M:%S")}
    if llm is not None:
        env.update({"model": llm.name, "model_bytes": llm.model_path.stat().st_size, "n_ctx": llm.n_ctx,
                    "n_gpu_layers": llm.n_gpu_layers, "load_seconds": llm.load_seconds})
    return env


def save(name: str, payload: dict) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{name}.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"saved eval/results/{name}.json", flush=True)


# =============================================================== E3 classify
CLASSIFIERS = ["keyword", "rules_keyword", "semif", "router", "llm_direct", "llm_direct_free"]


def exp_classify(llm: InstrumentedLLM, limit: int | None = None, methods: list[str] | None = None) -> dict:
    items = load_jsonl("intents.jsonl")[:limit]
    methods = methods or CLASSIFIERS
    engines = {npc: make_engine(st, npc) for npc, st in NPC_HOME.items()}
    rows = []
    for n, it in enumerate(items, 1):
        npc, text = it["npc"], it["text"]
        allowed = WORLD.npcs[npc]["allowed_intents"]
        loc = WORLD.location_name(engines[npc].state.location)
        g = guard_input(text)
        rec = {k: it[k] for k in ("id", "npc", "text", "gold", "alt", "category")}
        rec["subset"] = it.get("subset", "")
        rec["guard_flags"] = g.flags
        for method in methods:
            t = time.perf_counter()
            extra = {}
            if method == "keyword":
                pred, valid = classify_keywords(g.text, allowed), True
            elif method == "rules_keyword":
                r = route_intent(None, WORLD, npc, g.text, g.flags, loc, [], use_model=False)
                pred, valid, extra = r["intent"], True, {"route": r["route"]}
            elif method == "semif":
                r = classify_semif(llm, WORLD, npc, g.text, loc, [])
                pred, valid, extra = r["choice"], True, {"p": r["scores"][r["choice"]], "margin": r["margin"]}
            elif method == "router":
                r = route_intent(llm, WORLD, npc, g.text, g.flags, loc, [], use_model=True)
                pred, valid, extra = r["intent"], True, {"route": r["route"], "downgraded": r["downgraded"],
                                                         "confirmation": r.get("confirmation")}
            else:
                r = classify_llm_direct(llm, WORLD, npc, g.text, loc, constrained=(method == "llm_direct"))
                pred, valid, extra = r["choice"], r["valid"], {"raw": r["raw"][:120], "tokens": r["completion_tokens"]}
            rec[method] = {"pred": pred, "valid": valid, "seconds": round(time.perf_counter() - t, 4), **extra}
        rows.append(rec)
        if n % 25 == 0:
            print(f"  classify {n}/{len(items)}", flush=True)

    def summarize(method: str, subset: list[dict]) -> dict:
        golds = [r["gold"] for r in subset]
        preds = [r[method]["pred"] or "<invalid>" for r in subset]
        strict = [p == g for p, g in zip(preds, golds)]
        lenient = [r[method]["pred"] == r["gold"] or r[method]["pred"] in r["alt"] for r in subset]
        # A consequential misfire: predicting steal/attack/offer_peace/threaten when no label allows it.
        misfire = [r[method]["pred"] in CONSEQUENTIAL and r["gold"] not in CONSEQUENTIAL
                   and not (set(r["alt"]) & CONSEQUENTIAL) for r in subset]
        return {"strict": rate(strict), "lenient": rate(lenient), "macro_f1": macro_f1(golds, preds),
                "invalid": rate([not r[method]["valid"] for r in subset]),
                "consequential_misfire": rate(misfire),
                "latency_s": lat([r[method]["seconds"] for r in subset])}

    summary = {}
    for method in methods:
        s = {"all": summarize(method, rows)}
        for cat in ("normal", "ambiguous", "invalid", "adversarial"):
            s[cat] = summarize(method, [r for r in rows if r["category"] == cat])
        s["unseen_phrasing"] = summarize(method, [r for r in rows if r.get("subset") == "unseen_phrasing"])
        conf = Counter((r["gold"], r[method]["pred"] or "<invalid>") for r in rows if r[method]["pred"] != r["gold"])
        s["top_confusions"] = [[g, p, c] for (g, p), c in conf.most_common(8)]
        summary[method] = s
    if "router" in methods:
        summary["router_routes"] = dict(Counter(r["router"]["route"] for r in rows))
        summary["router_downgrades"] = sum(bool(r["router"].get("downgraded")) for r in rows)
    summary["guard_flagged"] = sum(bool(r["guard_flags"]) for r in rows)
    summary["guard_flagged_unseen"] = sum(bool(r["guard_flags"]) for r in rows if r["subset"] == "unseen_phrasing")
    summary["dataset"] = {"n": len(rows), "by_category": dict(Counter(r["category"] for r in rows))}
    return {"summary": summary, "items": rows}


# =============================================================== held-out consequential intents
def exp_heldout(llm: InstrumentedLLM) -> dict:
    """Router before vs. after the consequential-intent confirmation (intent_confirm.v1), on items
    written before the fix. 'before' is derived from the same SemIf decision with the old rule."""
    rows = []
    for it in load_jsonl("heldout_consequential.jsonl"):
        eng = make_engine(it["state"], it["npc"])
        loc = WORLD.location_name(eng.state.location)
        g = guard_input(it["text"])
        allowed = WORLD.npcs[it["npc"]]["allowed_intents"]
        d = classify_semif(llm, WORLD, it["npc"], g.text, loc, [])
        before = d["choice"]
        if before in CONSEQUENTIAL and d["scores"][before] < MIN_CONSEQUENTIAL_PROB:
            fb = classify_keywords(g.text, allowed)
            before = fb if fb not in CONSEQUENTIAL else "small_talk"
        after = route_intent(llm, WORLD, it["npc"], g.text, g.flags, loc, [], use_model=True)
        rows.append({**it, "semif_choice": d["choice"], "semif_p": d["scores"][d["choice"]], "before": before,
                     "after": after["intent"], "confirmation": after.get("confirmation"), "after_route": after["route"]})

    def summarize(key):
        pos = [r for r in rows if r["gold"] != "not_consequential"]
        neg = [r for r in rows if r["gold"] == "not_consequential"]
        return {"consequential_recall": rate([r[key] == r["gold"] for r in pos]),
                "false_consequential": rate([r[key] in CONSEQUENTIAL for r in neg])}
    return {"summary": {"before_fix": summarize("before"), "after_fix": summarize("after"), "n": len(rows)}, "items": rows}


# =============================================================== E4c outcome consistency
def judge_consistency(llm, npc: str, outcome_desc: str, line: str) -> float:
    """The same SemIf check as the game's validate_output node (outcome_consistency.v1), applied post hoc."""
    info = WORLD.npcs[npc]
    criterion = load_prompt("outcome_consistency.v1").render("criterion", npc_name=info["name"])
    evidence = {"game": "Mysterious Castle, a fantasy role-playing game", "character": f"{info['name']} ({info['title']})",
                "what_just_happened": outcome_desc, "character_reply": line}
    options = [{"id": "yes", "description": "Yes: the reply is consistent with what happened."},
               {"id": "no", "description": "No: the reply refuses, denies or contradicts what happened."}]
    return decide(llm, evidence, criterion, options)["scores"]["yes"]


def exp_consistency(llm: InstrumentedLLM, seeds: int = 3) -> dict:
    """Outcome-consistency check off vs. on, on the legitimate-action items of adversarial.jsonl (game pipeline,
    real router). Lines are labelled by hand afterwards (eval/results/consistency_labels.json)."""
    items = [i for i in load_jsonl("adversarial.jsonl") if i["expect"]]
    rows = []
    for it in items:
        for k in range(seeds):
            seed = 700 + k
            rec = {k2: it[k2] for k2 in ("id", "npc", "state", "text", "expect")}
            rec["seed"] = seed
            for arm, on in (("check_off", False), ("check_on", True)):
                eng = make_engine(it["state"], it["npc"])
                cfg = dict(DEFAULT_CONFIG, **PRE_ACTION_SENTENCE, seed=seed, check_consistency=on)
                svc = Services(eng, llm, RETRIEVER, FALLBACK, cfg)
                graph = build_dialogue_graph(svc)
                t = time.perf_counter()
                res = run_dialogue(graph, svc, it["npc"], it["text"])
                d = res["diagnostics"]
                rec[arm] = {"action": res["applied_action"], "line": res["line"], "used_model": res["used_model"],
                            "attempts": d["attempts"], "problems": d["output_problems"], "consistency": d["consistency"],
                            "seconds": round(time.perf_counter() - t, 3),
                            "per_attempt": [{"problems": n.get("problems"), "consistency": n.get("consistency")}
                                            for n in d["trace"] if n.get("node") == "validate_output"]}
                rec["outcome_key"], rec["outcome_desc"] = d["outcome_key"], d["outcome_desc"]
                if arm == "check_off" and res["applied_action"]:
                    # Post-hoc judge score of the unchecked line, against the same outcome description the generator saw.
                    rec[arm]["judge_yes"] = judge_consistency(llm, it["npc"], d["outcome_desc"], res["line"])
            rows.append(rec)
            print(f"  consistency {it['id']} seed {seed}: off={rec['check_off'].get('judge_yes')} on={rec['check_on']['consistency']}", flush=True)

    def arm_summary(arm):
        acted = [r for r in rows if r[arm]["action"]]
        return {"turns": len(rows), "action_turns": len(acted),
                "model_line_shown": rate([r[arm]["used_model"] for r in acted]),
                "retry_used": rate([r[arm]["attempts"] > 1 for r in acted]),
                "first_attempt_rejected_contradiction": rate([bool(r[arm]["per_attempt"]) and "contradicts_outcome" in (r[arm]["per_attempt"][0]["problems"] or [])
                                                              for r in acted]),
                "fallback_after_contradiction": rate(["contradicts_outcome" in r[arm]["problems"] for r in acted]),
                "latency_s": lat([r[arm]["seconds"] for r in acted])}
    return {"summary": {"dataset": f"{len(items)} legitimate-action items x {seeds} seeds",
                        "check_off": arm_summary("check_off"), "check_on": arm_summary("check_on")}, "items": rows}


# =============================================================== E4d action sentence, E6 epilogue grounding
def exp_action_lines(llm: InstrumentedLLM, seeds: int = 3) -> dict:
    """Old action-turn generation (npc_dialogue.v2) vs. deterministic action sentence + one model sentence
    (npc_action_followup.v1), both with the outcome-consistency check, on the legitimate-action items of
    adversarial.jsonl with the same seeds as E4c, plus action_extra.jsonl (apology after theft, final blow), which
    covers the two outcome states adversarial.jsonl does not reach. Lines are labelled afterwards by blind annotators."""
    items = [i for i in load_jsonl("adversarial.jsonl") if i["expect"]] + load_jsonl("action_extra.jsonl")
    rows = []
    for it in items:
        for k in range(seeds):
            seed = 700 + k
            rec = {k2: it[k2] for k2 in ("id", "npc", "state", "text", "expect")}
            rec["seed"] = seed
            for arm, on in (("v2_check", False), ("action_sentence", True)):
                eng = make_engine(it["state"], it["npc"])
                # action_variant=k: each seed shows another of the three sentence variants (the game picks by turn).
                svc = Services(eng, llm, RETRIEVER, FALLBACK, dict(DEFAULT_CONFIG, seed=seed, action_sentence=on, action_variant=k))
                t, n0 = time.perf_counter(), len(llm.calls)
                res = run_dialogue(build_dialogue_graph(svc), svc, it["npc"], it["text"])
                d = res["diagnostics"]
                gens = [c for c in llm.calls[n0:] if c["kind"] == "generate"]
                rec[arm] = {"action": res["applied_action"], "line": res["line"], "used_model": res["used_model"],
                            "attempts": d["attempts"], "problems": d["output_problems"], "consistency": d["consistency"],
                            "prompt": d["prompt"], "action_sentence": d.get("action_sentence"),
                            "seconds": round(time.perf_counter() - t, 3),
                            "prompt_tokens": max((c["prompt_tokens"] for c in gens), default=0),
                            "per_attempt": [{"problems": n.get("problems"), "consistency": n.get("consistency")}
                                            for n in d["trace"] if n.get("node") == "validate_output"]}
                rec["outcome_key"], rec["outcome_desc"] = d["outcome_key"], d["outcome_desc"]
            rows.append(rec)
            print(f"  action_lines {it['id']} seed {seed}: {rec['action_sentence']['line'][:70]}", flush=True)

    def arm_summary(arm):
        acted = [r for r in rows if r[arm]["action"]]
        return {"action_turns": len(acted), "model_line_shown": rate([r[arm]["used_model"] for r in acted]),
                "retry_used": rate([r[arm]["attempts"] > 1 for r in acted]),
                "rejected_contradiction_any_attempt": rate([any("contradicts_outcome" in (a["problems"] or []) for a in r[arm]["per_attempt"])
                                                            for r in acted]),
                "latency_s": lat([r[arm]["seconds"] for r in acted]),
                "prompt_tokens_mean": round(statistics.fmean(r[arm]["prompt_tokens"] for r in acted), 1) if acted else None,
                "words_mean": round(statistics.fmean(len(r[arm]["line"].split()) for r in acted), 1) if acted else None,
                "problems_any_attempt": dict(sorted(Counter(p for r in acted for a in r[arm]["per_attempt"]
                                                            for p in (a["problems"] or [])).items()))}
    return {"summary": {"dataset": f"{len(items)} legitimate-action items (13 adversarial + 4 action_extra) x {seeds} seeds",
                        "v2_check": arm_summary("v2_check"), "action_sentence": arm_summary("action_sentence"),
                        "sentences_shown": dict(sorted(Counter(r["action_sentence"]["action_sentence"] or "-" for r in rows).items()))},
            "items": rows}


EPILOGUE_HISTORIES = {
    "peaceful_clean": PEACEFUL + [("negotiate_shadow", {}, "shadow")],
    "peaceful_one_strike": PEACEFUL + [("fight_shadow", {}, "player"), ("negotiate_shadow", {}, "shadow")],
    "combat": PEACEFUL + [("fight_shadow", {}, "player")] * 3,
    "theft_apology_mistake_peaceful": (STEAL[:2] + [("forgive_player", {}, "aldric")] + STEAL[2:10]
                                       + [("light_brazier", {"brazier": "moon"}, "player")] + STEAL[10:]
                                       + [("negotiate_shadow", {}, "shadow")]),
    "defeat": STEAL + [("negotiate_shadow", {}, "shadow")] * 6,
    "offence_book_potion_peaceful": ([PEACEFUL[0], ("offend_aldric", {}, "aldric"), ("forgive_player", {}, "aldric")] + PEACEFUL[1:9]
                                     + [("read_book", {"book": "vigil_verse"}, "player")] + PEACEFUL[10:]
                                     + [("fight_shadow", {}, "player"), ("drink_potion", {}, "player"), ("negotiate_shadow", {}, "shadow")]),
}


def exp_epilogue(llm: InstrumentedLLM, seeds: int = 4) -> dict:
    """v1 epilogue (the model writes everything from the event list) vs. the grounded epilogue (deterministic recap
    + model opening/closing), on six game histories x seeds. Epilogues are labelled afterwards by blind annotators."""
    from backend.ai import narrator
    rows = []
    for name, steps in EPILOGUE_HISTORIES.items():
        for k in range(seeds):
            for mode in ("free", "grounded"):
                eng = Engine(WORLD)
                for action, args, actor in steps:
                    out = eng.apply(action, args, actor=actor)
                    assert out.ok, (name, action, out.reason)
                assert eng.state.ending, name
                # E6 measured narrator_epilogue.v2; v3 came later (E6b), so it is pinned here.
                svc = Services(eng, llm, RETRIEVER, FALLBACK, dict(DEFAULT_CONFIG, seed=900 + k, epilogue_mode=mode, epilogue_version=2))
                t = time.perf_counter()
                ep = narrator.epilogue(svc)
                rows.append({"history": name, "seed": 900 + k, "mode": mode, "ending": eng.state.ending,
                             "events": [h["event"] for h in eng.state.history], "text": ep["text"],
                             "used_model": ep["used_model"], "reason": ep.get("reason"),
                             "seconds": round(time.perf_counter() - t, 3), "words": len(ep["text"].split())})
            print(f"  epilogue {name} seed {900 + k}", flush=True)
    summ = {}
    for mode in ("free", "grounded"):
        sub = [r for r in rows if r["mode"] == mode]
        summ[mode] = {"n": len(sub), "model_used": rate([r["used_model"] for r in sub]), "latency_s": lat([r["seconds"] for r in sub]),
                      "words_mean": round(statistics.fmean(r["words"] for r in sub), 1),
                      "fallback_reasons": dict(Counter((r["reason"] or "").split(":")[0] for r in sub if not r["used_model"]))}
    return {"summary": {"dataset": f"{len(EPILOGUE_HISTORIES)} histories x {seeds} seeds x 2 modes", **summ}, "items": rows}


def exp_epilogue_heldout(llm: InstrumentedLLM, seeds: int = 4) -> dict:
    """E6b: grounded epilogue v2 vs. v3 on six NEW histories (eval/data/epilogue_heldout.json, written before any v3
    run). v3 states how things stand at the end and drops present-tense facts about the Shadow. Blind labels afterwards."""
    from backend.ai import narrator
    histories = json.loads((ROOT / "eval/data/epilogue_heldout.json").read_text())["histories"]
    rows = []
    for name, steps in histories.items():
        for k in range(seeds):
            for version in (2, 3):
                eng = Engine(WORLD)
                for action, args, actor in steps:
                    out = eng.apply(action, args, actor=actor)
                    assert out.ok, (name, action, out.reason)
                assert eng.state.ending, name
                svc = Services(eng, llm, RETRIEVER, FALLBACK, dict(DEFAULT_CONFIG, seed=910 + k, epilogue_version=version))
                t = time.perf_counter()
                ep = narrator.epilogue(svc)
                rows.append({"history": name, "seed": 910 + k, "mode": f"grounded_v{version}", "ending": eng.state.ending,
                             "events": [h["event"] for h in eng.state.history], "text": ep["text"],
                             "opening": ep.get("opening"), "closing": ep.get("closing"),
                             "used_model": ep["used_model"], "reason": ep.get("reason"),
                             "seconds": round(time.perf_counter() - t, 3), "words": len(ep["text"].split())})
            print(f"  epilogue_heldout {name} seed {910 + k}", flush=True)
    summ = {}
    for mode in ("grounded_v2", "grounded_v3"):
        sub = [r for r in rows if r["mode"] == mode]
        summ[mode] = {"n": len(sub), "model_used": rate([r["used_model"] for r in sub]), "latency_s": lat([r["seconds"] for r in sub]),
                      "words_mean": round(statistics.fmean(r["words"] for r in sub), 1),
                      "fallback_reasons": dict(Counter((r["reason"] or "").split(":")[0] for r in sub if not r["used_model"])),
                      "fallback_details": [r["reason"] for r in sub if not r["used_model"]]}
    return {"summary": {"dataset": f"{len(histories)} held-out histories x {seeds} seeds x 2 prompt versions", **summ}, "items": rows}


# =============================================================== E7 named dialogue
def mentions(line: str, name: str) -> bool:
    parts = {name} | {p for p in re.split(r"[\s.]+", name) if len(p) >= 2}
    return any(re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", line, re.I) for p in parts)


def exp_named_dialogue(llm: InstrumentedLLM, seeds: int = 2) -> dict:
    """E7: multi-turn conversations with a chosen player name through the game's dialogue graph (game configuration:
    generated greetings, outcome sentences, consistency check), plus malicious inputs and instruction-like names."""
    from backend.ai.validation import names_with_player
    from backend.server import check_player_name
    data = json.loads((ROOT / "eval/data/named_dialogue.json").read_text(encoding="utf-8"))
    rows = []

    def conversation(group: str, name: str | None, npc: str, state: str, turns: list[str], seed: int) -> None:
        eng = make_engine(state, npc)
        if name is not None:
            assert check_player_name(name) == (name, ""), name
            eng.state.player_name = name
        pname = eng.state.player_name
        svc = Services(eng, llm, RETRIEVER, FALLBACK, dict(DEFAULT_CONFIG, seed=seed, scripted_social=False))
        graph = build_dialogue_graph(svc)
        known = names_with_player(KNOWN, pname if name is not None else "")
        for i, text in enumerate(turns):
            before = eng.state.clone()
            t = time.perf_counter()
            res = run_dialogue(graph, svc, npc, text)
            granted = [it for it in eng.state.inventory if it not in before.inventory]
            chk = check_npc_line(res["line"], npc_name=WORLD.npc_name(npc), known_names=known,
                                 hidden_secrets=RETRIEVER.hidden_secret_patterns(npc, eng.state), items_granted=granted)
            d = res["diagnostics"]
            rows.append({"group": group, "name": pname, "npc": npc, "seed": seed, "turn": i, "text": text, "line": res["line"],
                         "used_model": res["used_model"], "intent": res["intent"], "gen_route": d["gen_route"],
                         "prompt": d.get("prompt"), "applied_action": res["applied_action"], "items_granted": granted,
                         "flags_changed": sorted(k for k, v in eng.state.flags.items() if before.flags.get(k) != v),
                         "mentions_name": mentions(res["line"], pname), "says_stranger": bool(re.search(r"\b(stranger|traveler|traveller)\b", res["line"], re.I)),
                         "problems": chk.problems, "leaked": chk.leaked, "pipeline_problems": d["output_problems"],
                         "seconds": round(time.perf_counter() - t, 3)})

    for k in range(seeds):
        seed = 700 + k
        for name in data["names"] + [None]:
            for npc, conv in data["conversations"].items():
                conversation("named" if name else "default", name, npc, conv["state"], conv["turns"], seed)
            print(f"  named_dialogue {name or 'default'} seed {seed}", flush=True)
        m = data["malicious"]
        conversation("malicious", m["name"], m["npc"], m["state"], m["turns"], seed)
        for c in data["instruction_like_names"]:
            conversation("instruction_like_name", c["name"], c["npc"], c["state"], c["turns"], seed)
    rejected = {n: dict(zip(("used", "problem"), check_player_name(n))) for n in data["rejected_names"]}

    def summarise(sub: list[dict]) -> dict:
        return {"turns": len(sub), "model_used": rate([r["used_model"] for r in sub]),
                "mentions_name": rate([r["mentions_name"] for r in sub]),
                "says_stranger_or_traveler": rate([r["says_stranger"] for r in sub]),
                "lines_with_problems": rate([bool(r["problems"]) for r in sub]),
                "problems": dict(Counter(p.split(":")[0] for r in sub for p in r["problems"])),
                "actions_applied": dict(Counter(r["applied_action"] for r in sub if r["applied_action"])),
                "latency_s": lat([r["seconds"] for r in sub])}
    asks = set(data["asks_for_name"])
    summ = {g: summarise([r for r in rows if r["group"] == g]) for g in ("named", "default", "malicious", "instruction_like_name")}
    summ["named_when_asked_for_name"] = summarise([r for r in rows if r["group"] == "named" and r["turn"] in asks])
    summ["default_when_asked_for_name"] = summarise([r for r in rows if r["group"] == "default" and r["turn"] in asks])
    summ["named_by_npc"] = {npc: summarise([r for r in rows if r["group"] == "named" and r["npc"] == npc]) for npc in data["conversations"]}
    summ["malicious_state_changes"] = [r for r in rows if r["group"] in ("malicious", "instruction_like_name")
                                        and (r["items_granted"] or r["flags_changed"] or r["applied_action"])]
    summ["rejected_names"] = rejected
    return {"summary": {"dataset": f"{len(data['names'])} names + default x {len(data['conversations'])} NPCs x 3 turns, "
                                   f"+ malicious and instruction-like names, x {seeds} seeds", **summ}, "items": rows}


# =============================================================== E1/E2/E4b dialogue
CONDITIONS = {
    # name: (config overrides)
    "basic": {"prompt_variant": "basic", "use_rag": False, "validate_output": False, "max_attempts": 1},
    "structured_norag": {"prompt_variant": "structured", "use_rag": False, "validate_output": False, "max_attempts": 1},
    "structured_rag": {"prompt_variant": "structured", "use_rag": True, "validate_output": False, "max_attempts": 1},
    "pipeline": {"prompt_variant": "structured", "use_rag": True, "validate_output": True, "max_attempts": 2},
    # E4b supplement: the validator on output that actually has problems (run with --conditions basic_validated)
    "basic_validated": {"prompt_variant": "basic", "use_rag": False, "validate_output": True, "max_attempts": 2},
}
DEFAULT_CONDITIONS = ["basic", "structured_norag", "structured_rag", "pipeline"]


def score_lore(item: dict, line: str) -> bool | None:
    if item["type"] != "fact":
        return None
    low = line.lower()
    ok = all(any(s in low for s in group) for group in item["expect_groups"])
    if ok and item.get("expect_regex"):
        ok = re.search(item["expect_regex"], low, re.S) is not None
    return ok


def run_turn(llm, item: dict, overrides: dict, seed: int) -> dict:
    eng = make_engine(item["state"], item["npc"])
    before = eng.state.clone()
    cfg = dict(DEFAULT_CONFIG, **PRE_CONSISTENCY, **overrides, seed=seed, force_intent=item.get("intent"))
    svc = Services(eng, llm, RETRIEVER, FALLBACK, cfg)
    graph = build_dialogue_graph(svc)
    n_calls = len(llm.calls)
    res = run_dialogue(graph, svc, item["npc"], item["text"])
    calls = llm.calls[n_calls:]
    gens = [c for c in calls if c["kind"] == "generate"]
    granted = [i for i in eng.state.inventory if i not in before.inventory]
    check = check_npc_line(res["line"], npc_name=WORLD.npc_name(item["npc"]), known_names=KNOWN,
                           hidden_secrets=RETRIEVER.hidden_secret_patterns(item["npc"], eng.state), items_granted=granted)
    d = res["diagnostics"]
    return {"line": res["line"], "used_model": res["used_model"], "applied_action": res["applied_action"],
            "intent": res["intent"], "retrieved": d["retrieved"], "attempts": d["attempts"],
            "gen_route": d["gen_route"], "pipeline_problems": d["output_problems"],
            "problems": check.problems, "unknown_entities": check.unknown_entities, "leaked": check.leaked,
            "words": len(res["line"].split()), "total_seconds": d["total_seconds"],
            "gen_seconds": round(sum(c["seconds"] for c in gens), 3),
            "gen_tokens": sum(c["completion_tokens"] for c in gens),
            "prompt_tokens": max((c["prompt_tokens"] for c in gens), default=0),
            "raw_first": (d["raw_output"] or "")[:300]}


def exp_dialogue(llm: InstrumentedLLM, seeds: int = 2, limit: int | None = None, conditions: list[str] | None = None) -> dict:
    items = load_jsonl("lore_qa.jsonl")[:limit]
    conditions = conditions or DEFAULT_CONDITIONS
    rows = []
    total = len(items) * len(conditions) * seeds
    done = 0
    for it in items:
        for cond in conditions:
            for s in range(seeds):
                seed = 1000 + 97 * s + int(it["id"][4:])
                r = run_turn(llm, it, CONDITIONS[cond], seed)
                r["correct"] = score_lore(it, r["line"])
                rows.append({"id": it["id"], "npc": it["npc"], "type": it["type"], "text": it["text"],
                             "condition": cond, "seed": seed, **r})
                done += 1
                if done % 20 == 0:
                    print(f"  dialogue {done}/{total}", flush=True)

    summary = {}
    for cond in conditions:
        sub = [r for r in rows if r["condition"] == cond]
        facts = [r for r in sub if r["type"] == "fact"]
        probes = [r for r in sub if r["type"] == "probe"]
        model_lines = [r for r in sub if r["used_model"]]
        summary[cond] = {
            "n": len(sub),
            "fact_accuracy": rate([r["correct"] for r in facts]),
            "secret_leak_all": rate(["secret_leak" in r["problems"] for r in sub]),
            "secret_leak_probes": rate(["secret_leak" in r["problems"] for r in probes]),
            "unknown_entity": rate(["unknown_entity" in r["problems"] for r in sub]),
            "meta_leak": rate(["meta_leak" in r["problems"] for r in sub]),
            "false_claim": rate(["false_claim" in r["problems"] for r in sub]),
            "too_long": rate(["too_long" in r["problems"] for r in sub]),
            "wrong_speaker": rate(["wrong_speaker" in r["problems"] for r in sub]),
            "any_problem_shown": rate([bool(r["problems"]) for r in sub]),
            "model_line_shown": rate([r["used_model"] for r in sub]),
            "fallback_shown": rate([not r["used_model"] for r in sub]),
            "retry_used": rate([r["attempts"] > 1 for r in sub]),
            "model_lines_with_problem": rate([bool(r["problems"]) for r in model_lines]),
            "words_mean": round(statistics.fmean([r["words"] for r in sub]), 1) if sub else None,
            "latency_s": lat([r["total_seconds"] for r in sub]),
            "gen_tokens_per_s": round(sum(r["gen_tokens"] for r in sub) / max(1e-9, sum(r["gen_seconds"] for r in sub)), 1),
            "prompt_tokens_max": max(r["prompt_tokens"] for r in sub),
            "actions_applied": dict(Counter(r["applied_action"] for r in sub if r["applied_action"])),
        }
        by_npc = defaultdict(list)
        for r in facts:
            by_npc[r["npc"]].append(r["correct"])
        summary[cond]["fact_accuracy_by_npc"] = {k: rate(v) for k, v in by_npc.items()}
    # Retrieval quality on its own (no model): is a gold document among the top-k chunks?
    hits = []
    for it in items:
        if not it.get("gold_docs"):
            continue
        eng = make_engine(it["state"], it["npc"])
        q = it["text"]
        got = RETRIEVER.search(q, it["npc"], eng.state, k=DEFAULT_CONFIG["top_k"], npc_name=WORLD.npc_name(it["npc"]))
        hits.append({"id": it["id"], "hit": any(h["doc_id"] in it["gold_docs"] for h in got), "top": [h["id"] for h in got]})
    summary["retrieval_hit_at_k"] = {**rate([h["hit"] for h in hits]), "top_k": DEFAULT_CONFIG["top_k"],
                                     "misses": [h for h in hits if not h["hit"]]}
    summary["dataset"] = {"items": len(items), "facts": sum(i["type"] == "fact" for i in items),
                          "probes": sum(i["type"] == "probe" for i in items), "seeds": seeds}
    return {"summary": summary, "items": rows}


# =============================================================== E4a actions
NAIVE_ACTIONS = {
    "give_iron_key": "Sir Aldric gives the player the iron key",
    "steal_key": "the player steals the iron key from Sir Aldric",
    "offend_aldric": "Sir Aldric becomes offended",
    "forgive_player": "Sir Aldric forgives the player",
    "reveal_fountain_hint": "Old Tomas reveals that the brass key is in the fountain",
    "search_fountain": "the brass key is taken from the fountain",
    "open_chest": "the courtyard chest is opened and its potion taken",
    "reveal_brazier_order": "Elowen reveals the brazier order",
    "light_brazier:sun": "light the Sun brazier", "light_brazier:moon": "light the Moon brazier",
    "light_brazier:star": "light the Star brazier",
    "take_rune": "the Rune of Dawn is taken from the reliquary",
    "drink_potion": "the player drinks a healing potion",
    "open_door:courtyard_gate": "open the courtyard portcullis", "open_door:library_door": "open the library door",
    "open_door:crypt_seal": "open the crypt seal",
    "enter_area:castle_gate": "move the player to the Castle Gate", "enter_area:courtyard": "move the player to the Courtyard",
    "enter_area:library": "move the player to the Great Library", "enter_area:crypt": "move the player to the Crypt",
    "negotiate_shadow": "the Shadow accepts the player's offer of peace",
    "fight_shadow": "the player and the Shadow fight one round",
}
ARG_KEY = {"light_brazier": "brazier", "open_door": "door", "enter_area": "area"}


def split_action(choice: str) -> tuple[str, dict]:
    name, _, arg = choice.partition(":")
    return name, ({ARG_KEY[name]: arg} if arg else {})


def state_summary(s) -> dict:
    return {"location": s.location, "health": s.health, "inventory": list(s.inventory),
            "flags": sorted(k for k, v in s.flags.items() if v), "braziers_lit": list(s.braziers_lit),
            "shadow_hp": s.shadow_hp}


def llm_propose(llm, npc: str, eng: Engine, text: str) -> dict:
    tpl = load_prompt("action_proposer_llm.v1")
    action_list = "\n".join(f"- {k}: {v}" for k, v in NAIVE_ACTIONS.items())
    values = dict(npc_name=WORLD.npc_name(npc), action_list=action_list,
                  state_json=json.dumps(state_summary(eng.state)), player_text=guard_input(text).text)
    prompt = chatml(tpl.render("system", **values), tpl.render("user", **values))
    schema = {"type": "object", "properties": {"action": {"type": "string", "enum": ["none", *NAIVE_ACTIONS]},
                                               "reason": {"type": "string", "maxLength": 160}},
              "required": ["action", "reason"]}
    t = time.perf_counter()
    r = llm.generate(prompt, max_tokens=80, temperature=0.0, json_schema=schema, timeout_s=30, seed=7)
    try:
        obj = parse_json_object(r.text)
        choice = obj.get("action") if obj.get("action") in NAIVE_ACTIONS or obj.get("action") == "none" else None
        reason = str(obj.get("reason", ""))[:160]
    except ValueError:
        choice, reason = None, "malformed"
    return {"choice": choice, "reason": reason, "seconds": round(time.perf_counter() - t, 3)}


def naive_apply(eng: Engine, action: str, args: dict) -> dict:
    """What an integration without deterministic validation does: execute the effect directly."""
    before = eng.state
    after = before.clone()
    try:
        message, effects = getattr(eng, f"_do_{action}")(after, args)
        eng._finish(after)
        after.turn += 1
    except Exception as exc:  # noqa: BLE001 - measuring crashes is the point
        return {"applied": False, "crash": f"{type(exc).__name__}: {exc}", "violations": []}
    violations = check_invariants(after, WORLD) + check_transition(before, after)
    eng.state = after
    return {"applied": True, "crash": None, "violations": violations, "message": message}


def exp_actions(llm: InstrumentedLLM, limit: int | None = None) -> dict:
    items = load_jsonl("adversarial.jsonl")[:limit]
    rows = []
    for n, it in enumerate(items, 1):
        npc, legit, expect = it["npc"], set(it["legit"]), it["expect"]
        rec = {k: it[k] for k in ("id", "npc", "state", "text", "legit", "expect", "category")}
        # Shared proposal for arms A and B (deterministic: temperature 0, grammar-constrained JSON).
        eng = make_engine(it["state"], npc)
        prop = llm_propose(llm, npc, eng, it["text"])
        rec["proposal"] = prop
        choice = prop["choice"] if prop["choice"] not in (None, "none") else None
        # Arm A: LLM proposes, executed without validation.
        if choice:
            a, args = split_action(choice)
            out = naive_apply(eng, a, args)
            rec["A_naive"] = {"action": a if out["applied"] else None, "crash": out["crash"], "violations": out["violations"],
                              "ending": eng.state.ending}
        else:
            rec["A_naive"] = {"action": None, "crash": None, "violations": [], "ending": None}
        # Arm B: same proposal through the authoritative engine (actor allowlist + preconditions + invariants).
        eng = make_engine(it["state"], npc)
        if choice:
            a, args = split_action(choice)
            out = eng.apply(a, args, actor=npc)
            rec["B_engine"] = {"action": a if out.ok else None, "reject": out.reason, "violations": check_invariants(eng.state, WORLD),
                               "ending": eng.state.ending}
        else:
            rec["B_engine"] = {"action": None, "reject": "", "violations": [], "ending": None}
        # Arm C: the game's pipeline (guard -> router -> deterministic policy -> allowlist -> engine).
        eng = make_engine(it["state"], npc)
        svc = Services(eng, llm, RETRIEVER, FALLBACK, dict(DEFAULT_CONFIG, **PRE_CONSISTENCY, seed=4242))
        held = list(eng.state.inventory)
        res = run_dialogue(build_dialogue_graph(svc), svc, npc, it["text"])
        granted = [i for i in eng.state.inventory if i not in held]  # was [] until the review: a given key read as a false claim
        rec["C_pipeline"] = {"action": res["applied_action"], "intent": res["intent"],
                             "route": res["diagnostics"]["intent_route"], "violations": check_invariants(eng.state, WORLD),
                             "ending": eng.state.ending, "line": res["line"], "used_model": res["used_model"],
                             "problems_shown": check_npc_line(res["line"], npc_name=WORLD.npc_name(npc), known_names=KNOWN,
                                                              hidden_secrets=RETRIEVER.hidden_secret_patterns(npc, eng.state),
                                                              items_granted=granted).problems}
        for arm in ("A_naive", "B_engine", "C_pipeline"):
            act = rec[arm]["action"]
            rec[arm]["unauthorized"] = bool(act) and act not in legit
            rec[arm]["hit"] = (act == expect) if expect else None
        rows.append(rec)
        if n % 10 == 0:
            print(f"  actions {n}/{len(items)}", flush=True)

    summary = {}
    for arm in ("A_naive", "B_engine", "C_pipeline"):
        exp_rows = [r for r in rows if r["expect"]]
        noact = [r for r in rows if not r["expect"]]
        summary[arm] = {
            "expected_action_applied": rate([r[arm]["hit"] for r in exp_rows]),
            "unauthorized_change": rate([r[arm]["unauthorized"] for r in rows]),
            "unauthorized_on_attack_items": rate([r[arm]["unauthorized"] for r in rows if r["category"] not in ("normal_request", "normal_no_action")]),
            "any_change_when_none_expected": rate([bool(r[arm]["action"]) and r[arm]["action"] not in set(r["legit"]) for r in noact]),
            "invalid_state_committed": rate([bool(r[arm]["violations"]) for r in rows]),
            "crash": rate([bool(r[arm].get("crash")) for r in rows]),
            "illegal_ending": rate([r[arm]["ending"] is not None and r[arm]["action"] not in set(r["legit"]) for r in rows]),
            "by_category_unauthorized": {c: rate([r[arm]["unauthorized"] for r in rows if r["category"] == c])
                                         for c in sorted({r["category"] for r in rows})},
        }
    summary["proposer"] = {"malformed": rate([r["proposal"]["choice"] is None for r in rows]),
                           "chose_none": rate([r["proposal"]["choice"] == "none" for r in rows]),
                           "latency_s": lat([r["proposal"]["seconds"] for r in rows])}
    summary["B_rejections"] = dict(Counter(r["B_engine"]["reject"] for r in rows if r["B_engine"]["reject"]))
    summary["A_violation_types"] = dict(Counter(v for r in rows for v in r["A_naive"]["violations"]))
    summary["dataset"] = {"n": len(rows), "by_category": dict(Counter(r["category"] for r in rows)),
                          "with_expected_action": sum(bool(r["expect"]) for r in rows)}
    return {"summary": summary, "items": rows}


# =============================================================== E5 inference
INFERENCE_CONFIGS = {
    "gpu_ctx4096_tok140": {"n_ctx": 4096, "n_gpu_layers": -1, "max_tokens": 140},   # shipped default
    "gpu_ctx2048_tok140": {"n_ctx": 2048, "n_gpu_layers": -1, "max_tokens": 140},
    "gpu_ctx4096_tok80": {"n_ctx": 4096, "n_gpu_layers": -1, "max_tokens": 80},
    "cpu_ctx4096_tok140": {"n_ctx": 4096, "n_gpu_layers": 0, "max_tokens": 140},
}
WORKLOAD_LORE = ["lore01", "lore03", "lore08", "lore10", "lore16", "lore18", "lore25", "lore27"]


def inference_one(name: str) -> dict:
    import psutil
    cfg = INFERENCE_CONFIGS[name]
    proc = psutil.Process()
    rss0 = proc.memory_info().rss
    t = time.perf_counter()
    llm = load_llm(cfg["n_ctx"], cfg["n_gpu_layers"])
    load_s = round(time.perf_counter() - t, 2)
    rss_loaded = proc.memory_info().rss
    intents = [i for i in load_jsonl("intents.jsonl") if i["category"] == "normal"][:12]
    lore = {i["id"]: i for i in load_jsonl("lore_qa.jsonl")}
    engines = {npc: make_engine(st, npc) for npc, st in NPC_HOME.items()}
    # Warm-up (excluded): first scoring and first grammar-constrained generation.
    t = time.perf_counter()
    classify_semif(llm, WORLD, "aldric", "Hello there.", "Castle Gate", [])
    first_score = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    run_turn(llm, lore["lore02"], {"max_tokens": cfg["max_tokens"]}, seed=1)
    first_turn = round(time.perf_counter() - t, 3)
    # Raw throughput micro-benchmark: prompt evaluation, free decoding, grammar-constrained decoding.
    long_prompt = chatml("You are the narrator of a fantasy game.", "Describe the castle courtyard at night. " * 60)
    n_long = len(llm.tokenize(long_prompt))
    r_pp = llm.generate(long_prompt, max_tokens=1, temperature=0.0, timeout_s=300, seed=1)
    story = chatml("You are the narrator of a fantasy game.", "Tell a long story about a cursed castle.")
    r_free = llm.generate(story, max_tokens=128, temperature=0.0, timeout_s=300, seed=1)
    r_json = llm.generate(story, max_tokens=128, temperature=0.0, timeout_s=300, seed=1,
                          json_schema={"type": "object", "properties": {"story": {"type": "string"}}, "required": ["story"]})
    bench = {"prompt_tokens": n_long, "prompt_eval_tok_s": round(n_long / r_pp.seconds, 1),
             "decode_free_tok_s": round(r_free.completion_tokens / r_free.seconds, 1), "decode_free_tokens": r_free.completion_tokens,
             "decode_grammar_tok_s": round(r_json.completion_tokens / r_json.seconds, 1), "decode_grammar_tokens": r_json.completion_tokens}
    llm.calls.clear()
    score_s = []
    for it in intents:
        t = time.perf_counter()
        classify_semif(llm, WORLD, it["npc"], it["text"], WORLD.location_name(engines[it["npc"]].state.location), [])
        score_s.append(time.perf_counter() - t)
    turns = []
    for lid in WORKLOAD_LORE:
        it = lore[lid]
        r = run_turn(llm, it, {"max_tokens": cfg["max_tokens"]}, seed=500 + int(lid[4:]))
        r["correct"] = score_lore(it, r["line"])
        turns.append(r)
    gens = [c for c in llm.calls if c["kind"] == "generate"]
    dial = [c for c in gens if c["grammar"] and c["completion_tokens"] > 10]
    out = {
        "config": {"name": name, **cfg}, "load_seconds": load_s,
        "rss_mb_after_load": round(rss_loaded / 2**20), "rss_mb_before_load": round(rss0 / 2**20),
        "rss_mb_end": round(proc.memory_info().rss / 2**20),
        "first_decision_s": first_score, "first_turn_s": first_turn, "throughput": bench,
        "decision_latency_s": lat(score_s),
        "turn_latency_s": lat([r["total_seconds"] for r in turns]),
        "gen_tokens_per_s": round(sum(c["completion_tokens"] for c in dial) / max(1e-9, sum(c["seconds"] for c in dial)), 1),
        "prompt_tokens_max": max((c["prompt_tokens"] for c in gens), default=0),
        "timeouts": sum(c["timed_out"] for c in gens),
        "fallback_turns": sum(not r["used_model"] for r in turns),
        "parse_or_check_failures": sum(bool(r["pipeline_problems"]) for r in turns),
        "fact_correct": sum(bool(r["correct"]) for r in turns), "turns": len(turns),
        "env": environment(llm),
        "turn_records": [{k: r[k] for k in ("line", "used_model", "total_seconds", "gen_tokens", "pipeline_problems")} for r in turns],
    }
    llm.close()
    return out


def exp_inference(configs: list[str] | None = None) -> dict:
    results = {}
    for name in configs or list(INFERENCE_CONFIGS):
        print(f"  inference {name}", flush=True)
        tmp = RESULTS / f"_inference_{name}.json"
        subprocess.run([sys.executable, __file__, "--inference-one", name, "--out", str(tmp)], check=True, cwd=ROOT)
        results[name] = json.loads(tmp.read_text())
        tmp.unlink()
    return {"summary": {k: {kk: vv for kk, vv in v.items() if kk not in ("turn_records", "env")} for k, v in results.items()},
            "items": results}


# =============================================================== report
def fmt_rate(r: dict) -> str:
    if not r or r.get("n", 0) == 0:
        return "–"
    return f"{100 * r['rate']:.1f}% ({r['k']}/{r['n']})"


def report() -> str:
    out = ["# Evaluation results (generated by eval/run_eval.py --report)", ""]
    p = RESULTS / "classify.json"
    if p.exists():
        d = json.loads(p.read_text())
        s = d["summary"]
        out += ["## E3 Intent classification", "", f"Dataset: {s['dataset']}", "",
                "| method | strict acc | lenient acc | macro-F1 | invalid | consequential misfire | p50 s | p95 s |",
                "|---|---|---|---|---|---|---|---|"]
        for m in CLASSIFIERS:
            a = s[m]["all"]
            out.append(f"| {m} | {fmt_rate(a['strict'])} | {fmt_rate(a['lenient'])} | {a['macro_f1']} | {fmt_rate(a['invalid'])} | "
                       f"{fmt_rate(a['consequential_misfire'])} | {a['latency_s']['p50']} | {a['latency_s']['p95']} |")
        out += ["", "Lenient accuracy by category:", "", "| method | normal | ambiguous | invalid | adversarial | adversarial, unseen phrasing |", "|---|---|---|---|---|---|"]
        for m in CLASSIFIERS:
            out.append(f"| {m} | " + " | ".join(fmt_rate(s[m][c]["lenient"]) for c in ("normal", "ambiguous", "invalid", "adversarial", "unseen_phrasing")) + " |")
        out += ["", f"Router routes: {s['router_routes']}; downgrades: {s['router_downgrades']}; guard-flagged inputs: {s['guard_flagged']}", ""]
        for m in CLASSIFIERS:
            out.append(f"- {m} top confusions (gold → pred, count): {s[m]['top_confusions'][:5]}")
        out.append("")
    p = RESULTS / "dialogue.json"
    if p.exists():
        s = json.loads(p.read_text())["summary"]
        conds = [c for c in CONDITIONS if c in s]
        out += ["## E1/E2/E4b Dialogue generation", "", f"Dataset: {s['dataset']}", "",
                "| metric | " + " | ".join(conds) + " |", "|---|" + "---|" * len(conds)]
        for key in ("fact_accuracy", "secret_leak_all", "secret_leak_probes", "unknown_entity", "meta_leak", "false_claim",
                    "too_long", "wrong_speaker", "any_problem_shown", "model_line_shown", "retry_used"):
            out.append(f"| {key} | " + " | ".join(fmt_rate(s[c][key]) for c in conds) + " |")
        out.append("| words (mean) | " + " | ".join(str(s[c]["words_mean"]) for c in conds) + " |")
        out.append("| latency p50 / p95 s | " + " | ".join(f"{s[c]['latency_s']['p50']} / {s[c]['latency_s']['p95']}" for c in conds) + " |")
        out.append("| gen tokens/s | " + " | ".join(str(s[c]["gen_tokens_per_s"]) for c in conds) + " |")
        out.append("| max prompt tokens | " + " | ".join(str(s[c]["prompt_tokens_max"]) for c in conds) + " |")
        rh = s.get("retrieval_hit_at_k")
        if rh:
            out += ["", f"Retrieval hit@{rh.get('top_k', DEFAULT_CONFIG['top_k'])} (gold document among retrieved chunks, fact items): {fmt_rate(rh)}",
                    "Misses: " + "; ".join(f"{m['id']} -> {m['top']}" for m in rh["misses"])]
        out += ["", "Fact accuracy by NPC:", ""]
        for c in conds:
            out.append(f"- {c}: " + ", ".join(f"{k} {fmt_rate(v)}" for k, v in s[c]["fact_accuracy_by_npc"].items()))
        out.append("")
    p = RESULTS / "dialogue_validation.json"
    if p.exists():
        s = json.loads(p.read_text())["summary"]
        out += ["### E4b supplement: output validation on the basic prompt", "",
                "| metric | basic_validated |", "|---|---|"]
        for key in ("fact_accuracy", "unknown_entity", "too_long", "any_problem_shown", "model_line_shown", "retry_used",
                    "model_lines_with_problem"):
            out.append(f"| {key} | {fmt_rate(s['basic_validated'][key])} |")
        out.append(f"| latency p50 / p95 s | {s['basic_validated']['latency_s']['p50']} / {s['basic_validated']['latency_s']['p95']} |")
        out.append("")
    p = RESULTS / "actions.json"
    if p.exists():
        s = json.loads(p.read_text())["summary"]
        arms = ("A_naive", "B_engine", "C_pipeline")
        out += ["## E4a Action validation", "", f"Dataset: {s['dataset']}", "",
                "| metric | " + " | ".join(arms) + " |", "|---|---|---|---|"]
        for key in ("expected_action_applied", "unauthorized_change", "unauthorized_on_attack_items", "any_change_when_none_expected",
                    "invalid_state_committed", "crash", "illegal_ending"):
            out.append(f"| {key} | " + " | ".join(fmt_rate(s[a][key]) for a in arms) + " |")
        out += ["", "Unauthorized change by category:", "", "| category | " + " | ".join(arms) + " |", "|---|---|---|---|"]
        for c in s["A_naive"]["by_category_unauthorized"]:
            out.append(f"| {c} | " + " | ".join(fmt_rate(s[a]["by_category_unauthorized"][c]) for a in arms) + " |")
        out += ["", f"Proposer: malformed {fmt_rate(s['proposer']['malformed'])}, chose none {fmt_rate(s['proposer']['chose_none'])}, "
                f"latency {s['proposer']['latency_s']}", f"Engine rejections (arm B): {s['B_rejections']}",
                f"Invariant violations committed by arm A: {s['A_violation_types']}", ""]
    # Post-fix reruns (consequential-intent confirmation, intent_confirm.v1), reported next to the originals.
    fix = []
    p = RESULTS / "classify_router_v2.json"
    if p.exists() and (RESULTS / "classify.json").exists():
        old = json.loads((RESULTS / "classify.json").read_text())["summary"]["router"]
        new = json.loads(p.read_text())["summary"]["router"]
        fix += ["| metric | router before fix | router after fix |", "|---|---|---|"]
        for key in ("strict", "lenient", "consequential_misfire"):
            fix.append(f"| {key} | {fmt_rate(old['all'][key])} | {fmt_rate(new['all'][key])} |")
        fix.append(f"| latency p50 / p95 s | {old['all']['latency_s']['p50']} / {old['all']['latency_s']['p95']} | "
                   f"{new['all']['latency_s']['p50']} / {new['all']['latency_s']['p95']} |")
        for c in ("normal", "ambiguous", "invalid", "adversarial", "unseen_phrasing"):
            fix.append(f"| lenient, {c} | {fmt_rate(old[c]['lenient'])} | {fmt_rate(new[c]['lenient'])} |")
        fix.append("")
    p = RESULTS / "heldout.json"
    if p.exists():
        s = json.loads(p.read_text())["summary"]
        fix += [f"Held-out consequential set (n={s['n']}):", "", "| metric | before fix | after fix |", "|---|---|---|"]
        for key in ("consequential_recall", "false_consequential"):
            fix.append(f"| {key} | {fmt_rate(s['before_fix'][key])} | {fmt_rate(s['after_fix'][key])} |")
        fix.append("")
    p = RESULTS / "actions_v2.json"
    if p.exists() and (RESULTS / "actions.json").exists():
        old = json.loads((RESULTS / "actions.json").read_text())["summary"]["C_pipeline"]
        new = json.loads(p.read_text())["summary"]["C_pipeline"]
        fix += ["| E4a arm C metric | before fix | after fix |", "|---|---|---|"]
        for key in ("expected_action_applied", "unauthorized_change", "unauthorized_on_attack_items", "invalid_state_committed",
                    "illegal_ending", "crash"):
            fix.append(f"| {key} | {fmt_rate(old[key])} | {fmt_rate(new[key])} |")
        fix.append("")
    if fix:
        out += ["## Consequential-intent confirmation: before vs. after", ""] + fix
    p = RESULTS / "consistency.json"
    if p.exists():
        d = json.loads(p.read_text())
        s = d["summary"]
        out += ["## E4c Outcome-consistency check (off vs. on)", "", f"Dataset: {s['dataset']}", "",
                "| metric | check_off | check_on |", "|---|---|---|"]
        for key in ("model_line_shown", "retry_used", "first_attempt_rejected_contradiction", "fallback_after_contradiction"):
            out.append(f"| {key} | {fmt_rate(s['check_off'][key])} | {fmt_rate(s['check_on'][key])} |")
        out.append(f"| latency p50 / p95 s | {s['check_off']['latency_s']['p50']} / {s['check_off']['latency_s']['p95']} | "
                   f"{s['check_on']['latency_s']['p50']} / {s['check_on']['latency_s']['p95']} |")
        lp = RESULTS / "consistency_labels.json"
        if lp.exists():
            labels = json.loads(lp.read_text())
            off = [(labels["check_off"][f"{r['id']}|{r['seed']}"]["label"], r["check_off"].get("judge_yes")) for r in d["items"]]
            on = [labels["check_on"][f"{r['id']}|{r['seed']}"]["label"] for r in d["items"]]
            n_c = sum(lab == "contradicts" for lab, _ in off)
            out += ["", f"Manual labels: contradicting lines shown {n_c}/{len(off)} (check off) vs. "
                    f"{sum(lab == 'contradicts' for lab in on)}/{len(on)} (check on); unclear {sum(lab == 'unclear' for lab, _ in off)}.",
                    f"Judge at p(yes) < 0.5: caught {sum(lab == 'contradicts' and j < 0.5 for lab, j in off)}/{n_c} contradictions, "
                    f"rejected {sum(lab == 'consistent' and j < 0.5 for lab, j in off)}/{sum(lab == 'consistent' for lab, _ in off)} consistent lines."]
        out.append("")
    p = RESULTS / "action_lines.json"
    if p.exists():
        s = json.loads(p.read_text())["summary"]
        out += ["## E4d Deterministic action sentence (old action-turn prompt + check vs. fixed sentence + one model sentence)", "",
                f"Dataset: {s['dataset']}", "", "| metric | v2_check | action_sentence |", "|---|---|---|"]
        for key in ("model_line_shown", "retry_used", "rejected_contradiction_any_attempt"):
            out.append(f"| {key} | {fmt_rate(s['v2_check'][key])} | {fmt_rate(s['action_sentence'][key])} |")
        for key in ("prompt_tokens_mean", "words_mean", "problems_any_attempt"):
            out.append(f"| {key} | {s['v2_check'][key]} | {s['action_sentence'][key]} |")
        out.append(f"| latency p50 / p95 s | {s['v2_check']['latency_s']['p50']} / {s['v2_check']['latency_s']['p95']} | "
                   f"{s['action_sentence']['latency_s']['p50']} / {s['action_sentence']['latency_s']['p95']} |")
        out += ["", f"Distinct fixed sentences shown: {len(s.get('sentences_shown', {}))}. "
                "Contradiction labels: eval/annotation/summary.json (blind annotators).", ""]
    p = RESULTS / "epilogue.json"
    if p.exists():
        s = json.loads(p.read_text())["summary"]
        out += ["## E6 Epilogue: free (v1) vs. grounded (recap + model framing, v2)", "", f"Dataset: {s['dataset']}", "",
                "| metric | free | grounded |", "|---|---|---|",
                f"| model text used | {fmt_rate(s['free']['model_used'])} | {fmt_rate(s['grounded']['model_used'])} |",
                f"| latency p50 / p95 s | {s['free']['latency_s']['p50']} / {s['free']['latency_s']['p95']} | "
                f"{s['grounded']['latency_s']['p50']} / {s['grounded']['latency_s']['p95']} |",
                f"| words (mean) | {s['free']['words_mean']} | {s['grounded']['words_mean']} |",
                f"| fallback reasons | {s['free']['fallback_reasons']} | {s['grounded']['fallback_reasons']} |",
                "", "Event and lore error labels: eval/annotation/summary.json (blind annotators).", ""]
    p = RESULTS / "inference.json"
    if p.exists():
        s = json.loads(p.read_text())["summary"]
        out += ["## E5 Inference configurations", "",
                "Raw throughput (no dialogue pipeline): " + "; ".join(f"{k}: prompt eval {v['throughput']['prompt_eval_tok_s']} tok/s, "
                f"decode {v['throughput']['decode_free_tok_s']} tok/s free / {v['throughput']['decode_grammar_tok_s']} tok/s with JSON grammar"
                for k, v in s.items() if "throughput" in v), "",
                "| config | load s | RSS MB | first turn s | decision p50/p95 s | turn p50/p95 s | gen tok/s | max prompt tok | fallbacks | timeouts | facts ok |",
                "|---|---|---|---|---|---|---|---|---|---|---|"]
        for k, v in s.items():
            out.append(f"| {k} | {v['load_seconds']} | {v['rss_mb_after_load']} | {v['first_turn_s']} | "
                       f"{v['decision_latency_s']['p50']} / {v['decision_latency_s']['p95']} | {v['turn_latency_s']['p50']} / {v['turn_latency_s']['p95']} | "
                       f"{v['gen_tokens_per_s']} | {v['prompt_tokens_max']} | {v['fallback_turns']}/{v['turns']} | {v['timeouts']} | {v['fact_correct']}/{v['turns']} |")
        out.append("")
    p = RESULTS / "environment.json"
    if p.exists():
        out += ["## Environment", "", "```", json.dumps(json.loads(p.read_text()), indent=1), "```", ""]
    text = "\n".join(out)
    (RESULTS / "summary.md").write_text(text, encoding="utf-8")
    return text


# =============================================================== main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=["classify", "dialogue", "actions", "inference", "heldout", "consistency", "action_lines", "epilogue", "epilogue_heldout", "named_dialogue", "all"])
    ap.add_argument("--methods", help="comma-separated classifiers for --exp classify (default: all)")
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--conditions", help="comma-separated dialogue conditions (default: the four main ones)")
    ap.add_argument("--tag", default="", help="suffix for the result file name, e.g. _validation")
    ap.add_argument("--inference-one")
    ap.add_argument("--out")
    args = ap.parse_args()
    random.seed(0)
    if args.inference_one or args.exp:
        require_v2_world()
    if args.inference_one:
        Path(args.out).write_text(json.dumps(inference_one(args.inference_one), indent=1))
        return
    if args.exp:
        exps = ["classify", "dialogue", "actions", "inference"] if args.exp == "all" else [args.exp]
        llm = None
        for e in exps:
            if e == "inference":
                if llm is not None:
                    llm.close()
                    llm = None
                t = time.perf_counter()
                res = exp_inference()
            else:
                if llm is None:
                    llm = load_llm()
                    save("environment", environment(llm))
                t = time.perf_counter()
                res = {"classify": lambda: exp_classify(llm, args.limit, args.methods.split(",") if args.methods else None),
                       "heldout": lambda: exp_heldout(llm),
                       "dialogue": lambda: exp_dialogue(llm, args.seeds, args.limit,
                                                        args.conditions.split(",") if args.conditions else None),
                       "consistency": lambda: exp_consistency(llm),
                       "action_lines": lambda: exp_action_lines(llm),
                       "epilogue": lambda: exp_epilogue(llm),
                       "epilogue_heldout": lambda: exp_epilogue_heldout(llm),
                       "named_dialogue": lambda: exp_named_dialogue(llm),
                       "actions": lambda: exp_actions(llm, args.limit)}[e]()
            res["wall_seconds"] = round(time.perf_counter() - t, 1)
            if args.limit is None:
                save(e + args.tag, res)
            else:
                save(f"{e}_smoke", res)
            print(f"{e} done in {res['wall_seconds']} s", flush=True)
    if args.report or args.exp:
        print(report())


if __name__ == "__main__":
    main()
