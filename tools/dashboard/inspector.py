"""Logic of the optional AI dashboard (tools/dashboard/app.py), as plain functions that need no Streamlit.

The dashboard is a developer tool next to the Godot game, never part of it: nothing in backend/ imports it, and the game
launches without Streamlit. It inspects and evaluates the game's AI components by calling the backend itself; it does not
re-implement any AI logic:

  * retrieval      backend.ai.retrieval.Retriever.retrieve, in the three modes of RETRIEVAL_MODES (bm25 | semantic |
                   hybrid), with the character and quest-phase gate of the game;
  * a dialogue turn backend.ai.workflow.build_dialogue_graph / run_dialogue with the game's DEFAULT_CONFIG (and the
                   dashboard's choice of `retrieval` and `fewshot`);
  * the model      backend.ai.llm.LocalLLM, wrapped in a RecordingLLM that records every prompt the graph sends (intent
                   decision, consequential confirmation, respect judgement, NPC reply, outcome consistency) and what came
                   back. Without a loaded model a PromptPreviewLLM stands in: `ready` is True, so the graph builds the
                   prompts it would send, but generate / option_logits record the prompt and raise LLMUnavailable, so the
                   graph falls back exactly as the game does without a model (keyword route, fixed line). Such a turn is
                   a PROMPT PREVIEW: its intent and reply are the model-less fallback, not what the model would answer;
  * saved results  eval/results/summary*.md and the summary sections of the result JSON files (E12-E14 when present).

ISOLATION GUARANTEE (tested in tests/test_dashboard.py)
  * Every turn runs on a fresh Engine built in memory from a named evaluation state (eval/v3_common.make_engine replays
    eval/data/v3_states.json; only the states in which the player can talk to the character, eval/v4_common.states_for).
    The engine is discarded with the report; nothing of it is persisted.
  * This module never saves, loads or lists saved games and never imports backend.engine.saves (nor backend.server).
  * It writes no file. The only thing the dashboard keeps is Streamlit's own in-memory cache (st.cache_resource for the
    loaded model and the retriever, st.session_state for the last results), in app.py.
  * It never calls the game server and opens no network connection: the dialogue model and the embedding model are
    local GGUF files, found by the game's own lookup (backend/paths.find_model, find_embedding_model: MC_MODEL_PATH /
    MC_EMBED_MODEL_PATH, then the models/ folder of the game's data directory, then the repository's models/). That
    lookup only looks for *.gguf files in those models/ folders; it never opens or lists the saves/ folder.
"""
from __future__ import annotations

import atexit
import difflib
import json
import math
import re
import sys
import time
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.ai.classify import CONSEQUENTIAL, MIN_CONFIRM_PROB, MIN_CONSEQUENTIAL_PROB, allowed_intents  # noqa: E402
from backend.ai.decision import softmax  # noqa: E402
from backend.ai.fewshot import dialogue_examples, intent_examples  # noqa: E402
from backend.ai.llm import LLMUnavailable, LocalLLM  # noqa: E402
from backend.ai.policy import phase_of  # noqa: E402
from backend.ai.prompts import load_prompt  # noqa: E402
from backend.ai.retrieval import RETRIEVAL_MODES, Retriever, get_retriever, is_visible  # noqa: E402
from backend.ai.validation import guard_input  # noqa: E402
from backend.ai.workflow import (DEFAULT_CONFIG, Services, build_dialogue_graph, load_fallback_lines,  # noqa: E402
                                 resolve_confirmation, run_dialogue)
from backend.engine.rules import objective  # noqa: E402
from backend.paths import find_model  # noqa: E402
from eval.v3_common import WORLD, make_engine, state_spec  # noqa: E402
from eval.v4_common import states_for  # noqa: E402

PREFERRED_MODEL = "Qwen_Qwen3.5-4B-Q4_K_M.gguf"
RESULTS_DIR = ROOT / "eval" / "results"
PREVIEW_REASON = "prompt preview: no model is loaded, so the prompt was recorded and not sent"
DEFAULT_QUESTION = "Who was Corvin?"

# The v4 experiments. `files` are the result files eval/run_eval_v4.py (RESULT_NAMES) and tools/finetune/evaluate.py
# write, in the order shown; any other file matching `glob` is shown after them (tests check the names against
# RESULT_NAMES).
V4_EXPERIMENTS = (
    {"id": "E12", "title": "Retrieval methods: BM25, semantic, hybrid",
     "files": ("e12_retrieval.json", "e12_dev.json", "e12_answers.json", "e12_leakage.json"), "glob": "e12_*.json"},
    {"id": "E13", "title": "Prompting methods: zero-shot vs few-shot",
     "files": ("e13_intent.json", "e13_dialogue.json", "e13_proposer.json"), "glob": "e13_*.json"},
    {"id": "E14", "title": "Fine-tuning an intent classifier", "files": ("e14_finetune.json",), "glob": "e14_*.json"},
    {"id": "V4R", "title": "Post-decision check: E8/E11's game arm with the v4 defaults",
     "files": ("v4_defaults_regression.json",), "glob": "v4_defaults_*.json"},
    {"id": "V4C", "title": "Post-hoc check: the same arm with the trust confirmation (per067)",
     "files": ("v4_confirm_check.json",), "glob": "v4_confirm_*.json"},
)

# Who sent a prompt (the function on the call stack) -> what the prompt is for. The tags of the yes/no decisions are the
# prompt files those functions load (tests check that each exists).
CALLERS = {
    ("classify", "classify_semif"): "intent_decision",
    ("classify", "confirm_intent"): "intent_confirmation",
    ("classify", "classify_llm_direct"): "intent_llm_direct",
    ("policy", "judge_respect"): "respect_judgement",
    ("workflow", "consistency_score"): "outcome_consistency",
    ("workflow", "generate"): "npc_reply",
}
FIXED_TAGS = {"intent_confirmation": "intent_confirm.v1", "respect_judgement": "respect_criterion.v1",
              "outcome_consistency": "outcome_consistency.v1"}
KIND_LABELS = {"intent_decision": "Intent decision (SemIf)", "intent_confirmation": "Consequential confirmation (SemIf yes/no)",
               "intent_llm_direct": "Intent label (generative)", "respect_judgement": "Respect judgement (SemIf yes/no)",
               "outcome_consistency": "Outcome consistency (SemIf yes/no)", "npc_reply": "NPC reply", "other": "Other"}


# =============================================================== characters and states
def npcs() -> list[str]:
    return list(WORLD.npcs)


def npc_label(npc: str) -> str:
    return f"{WORLD.npcs[npc]['name']} ({npc})"


def states(npc: str) -> list[str]:
    """The named states in which the player can talk to `npc` (eval/v4_common.states_for)."""
    if npc not in WORLD.npcs:
        raise ValueError(f"unknown character {npc!r}")
    return list(states_for(npc))


def state_description(state: str) -> str:
    return state_spec()["states"].get(state, {}).get("desc", "")


def _check_state(npc: str, state: str) -> None:
    if state not in states(npc):
        raise ValueError(f"the player cannot talk to {npc} in state {state!r} (choose one of states({npc!r}))")


def fresh_engine(npc: str, state: str):
    """A new in-memory Engine at the named state, after talking to `npc` (as the game's /talk does)."""
    _check_state(npc, state)
    return make_engine(state, npc)


def shared_retriever() -> Retriever:
    """The game's retriever over content/knowledge (stateless; the semantic backend loads on first use)."""
    return get_retriever()


def state_overview(npc: str, state: str, retriever: Retriever | None = None) -> dict:
    eng = fresh_engine(npc, state)
    s = eng.state
    r = retriever or shared_retriever()
    allowed = allowed_intents(WORLD, npc, s)
    return {
        "npc": npc, "npc_name": WORLD.npcs[npc]["name"], "state": state, "description": state_description(state),
        "location": WORLD.location_name(s.location), "phase": phase_of(npc, s), "objective": objective(s),
        "health": f"{s.health}/{s.max_health}", "inventory": [WORLD.item_name(i) for i in s.inventory],
        "flags": sorted(k for k, v in s.flags.items() if v), "intent_options": allowed,
        "consequential_options": [i for i in allowed if i in CONSEQUENTIAL],
        "visible_chunks": sum(1 for c in r.chunks if is_visible(c.doc, npc, s)), "total_chunks": len(r.chunks),
        "fewshot_intent_examples": len(intent_examples(npc, allowed, s)),
        "fewshot_dialogue_examples": len(dialogue_examples(npc, s)),
    }


# =============================================================== retrieval
def _hit_row(rank: int, hit: dict) -> dict:
    row = {"rank": rank, "chunk": hit["id"], "title": hit["title"], "score": hit["score"]}
    for key in ("bm25", "cosine", "rank_bm25", "rank_semantic"):
        if key in hit:
            row[key] = hit[key]
    row["text"] = hit["text"]
    return row


def retrieve(npc: str, state: str, question: str, mode: str = "bm25", k: int = 3, *, retriever: Retriever | None = None,
             with_objective: bool = False, engine=None) -> dict:
    """The game's retrieval for `question` (guarded as the graph guards it) in one mode: the hits with their scores (and
    the BM25 rank, semantic rank and cosine for hybrid), the visible-chunk count, the latency and any fallback.
    with_objective appends the quest objective, as the graph does for ask_hint / request_item / offer_help."""
    if mode not in RETRIEVAL_MODES:
        raise ValueError(f"unknown retrieval mode {mode!r} (one of {RETRIEVAL_MODES})")
    if not question.strip():
        raise ValueError("enter a question")
    eng = engine or fresh_engine(npc, state)
    r = retriever or shared_retriever()
    query = guard_input(question).text
    if with_objective:
        query += " " + objective(eng.state)
    res = r.retrieve(query, npc, eng.state, k=k, npc_name=WORLD.npcs[npc]["name"], mode=mode)
    return {"mode": res.mode, "mode_used": res.mode_used, "fallback": res.fallback, "ms": res.ms,
            "candidates": res.candidates, "query": query, "k": k,
            "hits": [_hit_row(i, h) for i, h in enumerate(res.hits, 1)], "semantic": r.semantic_status()}


def compare_retrieval(npc: str, state: str, question: str, k: int = 3, *, retriever: Retriever | None = None,
                      with_objective: bool = False) -> dict[str, dict]:
    """retrieve() in every mode, on one engine (retrieval changes nothing)."""
    eng = fresh_engine(npc, state)
    return {m: retrieve(npc, state, question, m, k, retriever=retriever, with_objective=with_objective, engine=eng)
            for m in RETRIEVAL_MODES}


def retrieval_overlap(comparison: dict[str, dict]) -> list[dict]:
    """One row per chunk any mode returned: its rank in each mode (None = not in that mode's top k)."""
    order: list[str] = []
    ranks: dict[str, dict] = {}
    for mode, res in comparison.items():
        for h in res["hits"]:
            if h["chunk"] not in ranks:
                order.append(h["chunk"])
                ranks[h["chunk"]] = {"chunk": h["chunk"], "title": h["title"]}
            ranks[h["chunk"]][mode] = h["rank"]
    return [{"chunk": c, "title": ranks[c]["title"], **{m: ranks[c].get(m) for m in comparison}} for c in order]


# =============================================================== recording proxies around the model
@dataclass
class PromptCall:
    kind: str                      # CALLERS value, e.g. "intent_decision", "npc_reply"
    method: str                    # "generate" | "option_logits"
    prompt: str
    tag: str | None = None         # the prompt file, e.g. "intent_criterion.v2", "npc_dialogue.v5"
    options: list | None = None    # option letters (option_logits)
    logits: list | None = None
    probs: list | None = None
    output: str | None = None      # generated text (generate)
    seconds: float | None = None
    tokens: int | None = None
    error: str | None = None
    preview: bool = False

    @property
    def label(self) -> str:
        return KIND_LABELS.get(self.kind, self.kind)

    def to_dict(self) -> dict:
        return {**asdict(self), "label": self.label}


def _caller() -> tuple[str, str | None]:
    """What the prompt being sent is for and its prompt file, read from the backend function on the call stack."""
    f = sys._getframe(1)
    while f is not None:
        kind = CALLERS.get((Path(f.f_code.co_filename).stem, f.f_code.co_name))
        if kind:
            local = f.f_locals
            if kind == "npc_reply":
                tpl = local.get("tpl")
                return kind, getattr(tpl, "tag", None)
            if kind == "intent_decision":   # classify_semif: intent_criterion.v2 with fewshot=True, else v1
                return kind, "intent_criterion.v2" if local.get("fewshot") else "intent_criterion.v1"
            if kind == "intent_llm_direct":
                return kind, getattr(local.get("template"), "tag", None)
            return kind, FIXED_TAGS.get(kind)
        f = f.f_back
    return "other", None


def _probs(values) -> list | None:
    try:
        return [round(p, 4) for p in softmax(list(values))]
    except (ValueError, TypeError):
        return None


class RecordingLLM:
    """Wraps a LocalLLM (or a test fake): every prompt and its result are recorded in `calls`, nothing else changes."""
    preview = False

    def __init__(self, inner):
        self.inner = inner
        self.calls: list[PromptCall] = []

    @property
    def name(self) -> str:
        return getattr(self.inner, "name", "model")

    @property
    def ready(self) -> bool:
        return bool(self.inner.ready)

    @property
    def status(self) -> str:
        return getattr(self.inner, "status", "ready" if self.ready else "unavailable")

    def generate(self, prompt: str, **kwargs):
        kind, tag = _caller()
        call = PromptCall(kind, "generate", prompt, tag)
        self.calls.append(call)
        started = time.perf_counter()
        try:
            result = self.inner.generate(prompt, **kwargs)
        except Exception as exc:
            call.error, call.seconds = f"{type(exc).__name__}: {exc}", round(time.perf_counter() - started, 3)
            raise
        call.output, call.seconds, call.tokens = result.text, result.seconds, result.completion_tokens
        if getattr(result, "timed_out", False):
            call.error = "timeout"
        return result

    def option_logits(self, prompt: str, options: list[str], wait_s: float = 20.0):
        kind, tag = _caller()
        call = PromptCall(kind, "option_logits", prompt, tag, options=list(options))
        self.calls.append(call)
        started = time.perf_counter()
        try:
            values, meta = self.inner.option_logits(prompt, options, wait_s=wait_s)
        except Exception as exc:
            call.error, call.seconds = f"{type(exc).__name__}: {exc}", round(time.perf_counter() - started, 3)
            raise
        call.logits, call.probs = [round(float(v), 4) for v in values], _probs(values)
        call.seconds, call.tokens = meta.get("seconds", round(time.perf_counter() - started, 3)), meta.get("input_tokens")
        return values, meta

    def info(self) -> dict:
        return self.inner.info() if hasattr(self.inner, "info") else {"model": self.name}


class PromptPreviewLLM:
    """Stands in for the model when none is loaded. `ready` is True, so the dialogue graph builds every prompt it would
    send; generate / option_logits record the prompt and raise LLMUnavailable, so the graph takes the game's model-less
    fallback (keyword route, fixed line). The prompts are real; the intent and the reply of such a turn are not the
    model's."""
    preview = True
    name = "prompt-preview"
    status = "ready"
    ready = True

    def __init__(self):
        self.calls: list[PromptCall] = []

    def _record(self, method: str, prompt: str, options=None):
        kind, tag = _caller()
        self.calls.append(PromptCall(kind, method, prompt, tag, options=list(options) if options else None,
                                     error="LLMUnavailable (preview)", preview=True))
        raise LLMUnavailable(PREVIEW_REASON)

    def generate(self, prompt: str, **kwargs):
        self._record("generate", prompt)

    def option_logits(self, prompt: str, options: list[str], wait_s: float = 20.0):
        self._record("option_logits", prompt, options)

    def info(self) -> dict:
        return {"status": "preview", "model": self.name}


# =============================================================== prompts
_TURN = re.compile(r"<\|im_start\|>(\w+)\n(.*?)(?:<\|im_end\|>\n?|\Z)", re.S)


def chatml_messages(prompt: str) -> list[dict]:
    """The ChatML turns of a prompt as [{"role", "content"}] (the open assistant turn included, e.g. the empty think)."""
    return [{"role": m.group(1), "content": m.group(2)} for m in _TURN.finditer(prompt)]


def decision_payload(prompt: str) -> dict | None:
    """The JSON user turn {evidence, criterion, options} of a SemIf decision prompt, else None."""
    for msg in chatml_messages(prompt):
        if msg["role"] == "user":
            try:
                data = json.loads(msg["content"])
            except ValueError:
                return None
            return data if isinstance(data, dict) and "criterion" in data and "options" in data else None
    return None


def readable_prompt(prompt: str) -> str:
    """The prompt with each ChatML turn under a heading and a decision payload pretty-printed (for reading and diffs)."""
    parts = []
    for msg in chatml_messages(prompt):
        content = msg["content"]
        if msg["role"] == "user":
            payload = decision_payload(prompt)
            if payload is not None:
                content = json.dumps(payload, indent=1, ensure_ascii=False)
        parts.append(f"=== {msg['role']} ===\n{content.rstrip()}")
    return "\n\n".join(parts) if parts else prompt


def prompt_diff(a: str | None, b: str | None, names: tuple[str, str] = ("zero-shot", "few-shot")) -> str:
    """Unified diff of two prompts in their readable form ('' when equal)."""
    lines_a = readable_prompt(a).splitlines() if a else []
    lines_b = readable_prompt(b).splitlines() if b else []
    return "\n".join(difflib.unified_diff(lines_a, lines_b, names[0], names[1], lineterm="", n=2))


def option_table(call: PromptCall) -> list[dict]:
    """For a recorded decision: letter, option description and probability (when the model answered)."""
    payload = decision_payload(call.prompt) or {}
    rows = []
    for i, opt in enumerate(payload.get("options", [])):
        rows.append({"letter": opt.get("letter"), "option": opt.get("description"),
                     "p": call.probs[i] if call.probs and i < len(call.probs) else None})
    return rows


def p_yes(call: PromptCall) -> float | None:
    """p(yes) of a recorded yes/no decision: the probability of the option whose description starts with "Yes"."""
    if not call.probs:
        return None
    for row in option_table(call):
        if str(row["option"]).startswith("Yes") and row["p"] is not None:
            return row["p"]
    return None


# =============================================================== a dialogue turn
@lru_cache(maxsize=1)
def fallback_lines() -> dict:
    return load_fallback_lines()


FEWSHOT_CHOICES = (False, "intent", True)  # workflow.DEFAULT_CONFIG "fewshot": none / intent decision only / intent + dialogue


def turn_config(retrieval: str = "bm25", fewshot: bool | str = False, seed: int | None = 1, **overrides) -> dict:
    """The game's DEFAULT_CONFIG with the dashboard's choices (retrieval mode, few-shot prompts, sampling seed)."""
    if retrieval not in RETRIEVAL_MODES:
        raise ValueError(f"unknown retrieval mode {retrieval!r} (one of {RETRIEVAL_MODES})")
    if fewshot not in FEWSHOT_CHOICES:
        raise ValueError(f"unknown fewshot setting {fewshot!r} (one of {FEWSHOT_CHOICES})")
    unknown = set(overrides) - set(DEFAULT_CONFIG)
    if unknown:
        raise ValueError(f"unknown config keys {sorted(unknown)}")
    return {**DEFAULT_CONFIG, "retrieval": retrieval, "fewshot": fewshot, "seed": seed, **overrides}


def _state_changes(before: dict, after: dict) -> list[dict]:
    """What the turn changed on its in-memory engine (conversation memory and the turn counter left out)."""
    rows = []
    for key in before:
        if key in ("memory", "history", "turn"):
            continue
        a, b = before[key], after.get(key)
        if a == b:
            continue
        if key == "flags":
            for flag in sorted(set(a) | set(b)):
                if a.get(flag) != b.get(flag):
                    rows.append({"field": f"flag {flag}", "before": a.get(flag), "after": b.get(flag)})
        else:
            rows.append({"field": key, "before": a, "after": b})
    return rows


def _first(calls: list[PromptCall], kind: str) -> PromptCall | None:
    return next((c for c in calls if c.kind == kind), None)


def answered_by(trace: list[dict]) -> str:
    """Which node produced the line, read from the graph's trace: "model", "template" (a fixed line chosen before any
    generation: refusal, pending verdict, scripted social line) or "fallback" (the fixed line after the model could not
    answer, or after its attempts were rejected). gen_route alone says what was *planned* ("llm" in a preview too)."""
    nodes = [t.get("node") for t in trace]
    if "template" in nodes:
        return "template"
    if "fallback" in nodes:
        return "fallback"
    return "model" if "generate" in nodes else "unknown"


def validation_attempts(trace: list[dict]) -> list[dict]:
    """One row per validate_output node of the turn, so one per generation attempt: whether the line passed, the
    problems found, unknown names, leaked documents and the consistency p(yes). run_dialogue's output_problems holds the
    last attempt only, so a line rejected and then regenerated would otherwise look as if it had passed first time."""
    rows = []
    for t in trace:
        if t.get("node") == "validate_output":
            rows.append({"attempt": len(rows) + 1, "ok": t.get("ok", not t.get("problems")),
                         "problems": t.get("problems") or [], "unknown": t.get("unknown") or [],
                         "leaked": t.get("leaked") or [], "consistency": t.get("consistency"),
                         "skipped": bool(t.get("skipped"))})
    return rows


def _seconds(calls: list[PromptCall]) -> float | None:
    """The summed model time of the calls (None when no call was timed, e.g. a prompt preview)."""
    timed = [c.seconds for c in calls if c.seconds is not None]
    return round(sum(timed), 3) if timed else None


def inspect_turn(npc: str, state: str, question: str, *, llm=None, retrieval: str = "bm25", fewshot: bool | str = False,
                 seed: int | None = 1, config: dict | None = None, retriever: Retriever | None = None) -> dict:
    """Run one dialogue turn through the game's graph on a fresh in-memory engine and report everything about it.

    llm=None: a prompt preview (PromptPreviewLLM). Otherwise the model (a loaded LocalLLM, or a test fake) behind a
    RecordingLLM. The report holds the reply, the routing and validation diagnostics, the recorded prompts, the
    per-node latencies and what the turn changed on its own engine (which is discarded with the report)."""
    if not question.strip():
        raise ValueError("enter a question")
    if llm is not None and not getattr(llm, "ready", False):
        # The graph would quietly take the model-less route, and the report would still name the model.
        raise ValueError(f"the model {getattr(llm, 'name', '?')} is not ready ({getattr(llm, 'status', '?')}): load it, "
                         "or run a prompt preview (llm=None)")
    cfg = turn_config(retrieval, fewshot, seed, **(config or {}))
    proxy = PromptPreviewLLM() if llm is None else RecordingLLM(llm)
    engine = fresh_engine(npc, state)
    before = engine.state.to_dict()
    svc = Services(engine, proxy, retriever or shared_retriever(), fallback_lines(), cfg)
    graph = build_dialogue_graph(svc)
    result = run_dialogue(graph, svc, npc, question)
    d = result["diagnostics"]
    scores = d.get("intent_scores") or {}
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    choice = ranked[0][0] if ranked else None
    calls = proxy.calls
    confirm_call = _first(calls, "intent_confirmation")
    intent_call = _first(calls, "intent_decision")
    retrieve_trace = next((t for t in d.get("trace", []) if t.get("node") == "retrieve"), {})
    return {
        "preview": proxy.preview, "model": proxy.name, "npc": npc, "npc_name": result["npc_name"], "state": state,
        "question": question,
        "config": {k: cfg[k] for k in ("retrieval", "top_k", "fewshot", "seed", "classifier", "use_llm", "temperature",
                                       "max_tokens")},
        "reply": result["line"], "emotion": result["emotion"], "intent": result["intent"],
        "intent_route": d.get("intent_route"), "intent_options": d.get("intent_options"),
        "intent_scores": [{"intent": i, "p": p} for i, p in ranked], "decision_choice": choice,
        "consequential": choice in CONSEQUENTIAL if choice else False, "downgraded": bool(d.get("intent_downgraded")),
        "confirmation_p_yes": p_yes(confirm_call) if confirm_call else None,
        "confirmation_asked": confirm_call is not None,
        "thresholds": {"MIN_CONSEQUENTIAL_PROB": MIN_CONSEQUENTIAL_PROB, "MIN_CONFIRM_PROB": MIN_CONFIRM_PROB},
        "guard_flags": d.get("guard_flags"), "retrieved": d.get("retrieved"), "retrieval_trace": retrieve_trace,
        "proposal": d.get("proposal"), "action_valid": d.get("action_valid"), "action_reject": d.get("action_reject"),
        "applied_action": result["applied_action"], "event": result["event"], "pending_confirm": result["confirm"],
        "outcome_key": d.get("outcome_key"), "output_problems": d.get("output_problems", []),
        "validation_attempts": validation_attempts(d.get("trace", [])),
        "gen_route": d.get("gen_route"), "answered_by": answered_by(d.get("trace", [])),
        "prompt_tag": d.get("prompt"), "attempts": d.get("attempts", 0),
        "used_model": result["used_model"], "consistency": d.get("consistency"), "raw_output": d.get("raw_output", ""),
        "trace": d.get("trace", []), "gen_seconds": d.get("gen_seconds"), "total_seconds": d.get("total_seconds"),
        # gen_seconds is the last generation attempt only (run_dialogue); these sum every recorded call.
        "generation_seconds_all": _seconds([c for c in calls if c.kind == "npc_reply"]), "model_seconds": _seconds(calls),
        "calls": calls,
        "intent_prompt": intent_call.prompt if intent_call else None,
        "intent_prompt_tag": intent_call.tag if intent_call else None,
        "reply_prompts": [c for c in calls if c.kind == "npc_reply"],
        "state_changes": _state_changes(before, engine.state.to_dict()),
        "diagnostics": d,
        "services": svc,   # the turn's in-memory engine, for resolve_pending (never persisted)
    }


def reply_prompt(report: dict) -> str | None:
    """The first NPC reply prompt of a turn (None when a fixed line answered without a prompt)."""
    calls = report.get("reply_prompts") or []
    return calls[0].prompt if calls else None


def no_reply_prompt_reason(report: dict) -> str:
    if report.get("reply_prompts"):
        return ""
    if report.get("gen_route") == "template":
        return "This turn is answered by a fixed line (template route: a refusal, a pending verdict or a scripted line); no reply prompt is built."
    if report.get("gen_route") == "fallback":
        return "The graph used its fallback line without building a reply prompt (no usable model)."
    return "No reply prompt was recorded."


def no_intent_prompt_reason(report: dict) -> str:
    if report.get("intent_prompt"):
        return ""
    route = report.get("intent_route")
    if route == "rules":
        return ("Decided by the deterministic rules before the model (a greeting or farewell pattern, an injection flag "
                "or empty input); no decision prompt is built.")
    if route == "forced":
        return "The intent was forced by the configuration (evaluation only)."
    if route == "keyword":
        return "The keyword classifier was configured; no decision prompt is built."
    return "No intent decision prompt was recorded."


def resolve_pending(report: dict, accept: bool) -> dict:
    """Accept or decline the verdict a turn left pending (workflow.resolve_confirmation) on that turn's in-memory engine."""
    pending = report.get("pending_confirm")
    if not pending:
        raise ValueError("this turn has no pending confirmation")
    svc = report["services"]
    before = svc.engine.state.to_dict()
    out = resolve_confirmation(svc, pending, accept)
    report["pending_confirm"] = None
    return {"accept": accept, "line": out["line"], "applied_action": out["applied_action"], "event": out["event"],
            "action_reject": out["diagnostics"]["action_reject"],
            "state_changes": _state_changes(before, svc.engine.state.to_dict())}


def compare_fewshot(npc: str, state: str, question: str, *, llm=None, retrieval: str = "bm25", seed: int | None = 1,
                    config: dict | None = None, retriever: Retriever | None = None) -> dict:
    """The same turn with config fewshot False and True, each on its own fresh engine: both constructed prompts (intent
    decision and NPC reply) and, with a model, both results. `config`: further DEFAULT_CONFIG overrides for both arms
    (e.g. top_k); "fewshot" itself is what the comparison sets."""
    config = {k: v for k, v in (config or {}).items() if k != "fewshot"}
    zero = inspect_turn(npc, state, question, llm=llm, retrieval=retrieval, fewshot=False, seed=seed, config=config,
                        retriever=retriever)
    few = inspect_turn(npc, state, question, llm=llm, retrieval=retrieval, fewshot=True, seed=seed, config=config,
                       retriever=retriever)
    eng = fresh_engine(npc, state)
    allowed = allowed_intents(WORLD, npc, eng.state)
    return {
        "zero_shot": zero, "few_shot": few,
        "intent_prompt_diff": prompt_diff(zero["intent_prompt"], few["intent_prompt"]),
        "reply_prompt_diff": prompt_diff(reply_prompt(zero), reply_prompt(few)),
        "examples": {"intent": len(intent_examples(npc, allowed, eng.state)),
                     "dialogue": len(dialogue_examples(npc, eng.state))},
    }


# =============================================================== the local model
def dialogue_model_path() -> Path | None:
    return find_model(None, preferred_name=PREFERRED_MODEL)


def load_local_model(path: str | Path | None = None, close_at_exit: bool = True) -> LocalLLM:
    """Load the dialogue model (blocking; raises LLMUnavailable if it is missing or fails). app.py caches the result.

    close_at_exit: close it when the interpreter exits. A model still open when the process ends (as one kept in
    Streamlit's cache is) made llama.cpp's Metal backend abort the exit (GGML_ASSERT in ggml_metal_device_free, exit
    code 134; seen with AppTest). The game's server closes its model the same way (backend/server.py)."""
    llm = LocalLLM(path or dialogue_model_path())
    llm.load_blocking()
    if close_at_exit:
        atexit.register(llm.close)
    return llm


# =============================================================== saved results
def _table_cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_rule(line: str) -> bool:
    return bool(re.fullmatch(r"\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?", line.strip()))


def parse_markdown_blocks(text: str) -> list[dict]:
    """Split markdown into {"type": "text", "text"} and {"type": "table", "columns", "rows"} blocks, in order."""
    lines = text.splitlines()
    blocks: list[dict] = []
    buf: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("|") and i + 1 < len(lines) and _is_rule(lines[i + 1]):
            if any(b.strip() for b in buf):
                blocks.append({"type": "text", "text": "\n".join(buf).strip()})
            buf = []
            columns = _table_cells(line)
            # Repeated header names (e.g. two "n" columns) get a suffix, so rows stay dictionaries.
            seen: dict[str, int] = {}
            for j, c in enumerate(columns):
                seen[c] = seen.get(c, 0) + 1
                if seen[c] > 1:
                    columns[j] = f"{c} ({seen[c]})"
            rows = []
            i += 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                cells = _table_cells(lines[i])
                cells += [""] * (len(columns) - len(cells))
                rows.append(dict(zip(columns, cells[:len(columns)])))
                i += 1
            blocks.append({"type": "table", "columns": columns, "rows": rows})
            continue
        buf.append(line)
        i += 1
    if any(b.strip() for b in buf):
        blocks.append({"type": "text", "text": "\n".join(buf).strip()})
    return blocks


def parse_markdown_sections(text: str) -> list[dict]:
    """The '## ' and '### ' sections of a summary file: [{"title", "level", "blocks"}] (text before the first heading is
    a section titled by the '# ' heading, or "Introduction")."""
    sections: list[dict] = []
    title, level, buf = "Introduction", 1, []

    def flush():
        if any(b.strip() for b in buf):
            sections.append({"title": title, "level": level, "blocks": parse_markdown_blocks("\n".join(buf))})

    for line in text.splitlines():
        m = re.match(r"^(#{1,3})\s+(.*)$", line)
        if m:
            if len(m.group(1)) == 1 and not sections and not any(b.strip() for b in buf):
                title = m.group(2).strip()
                continue
            flush()
            title, level, buf = m.group(2).strip(), len(m.group(1)), []
            continue
        buf.append(line)
    flush()
    return sections


def summary_documents(results_dir: Path = RESULTS_DIR) -> list[dict]:
    """eval/results/summary*.md (summary.md: E1-E7, summary_v3.md: E8-E11, summary_v4.md when present), parsed."""
    docs = []
    for path in sorted(Path(results_dir).glob("summary*.md")):
        text = path.read_text(encoding="utf-8")
        first = next((ln[2:].strip() for ln in text.splitlines() if ln.startswith("# ")), path.stem)
        docs.append({"file": path.name, "title": first, "sections": parse_markdown_sections(text)})
    return docs


def format_value(v: Any) -> Any:
    """A leaf of a result summary as one cell: {"k", "n", "rate", "ci95"} -> "k/n (rate %, CI lo-hi %)", a latency
    dict -> "mean / p50 / p95", other dicts and lists as compact JSON."""
    if isinstance(v, dict):
        if {"k", "n", "rate"} <= set(v):
            ci = v.get("ci95")
            rate = v["rate"]
            if rate is None:
                return f"{v['k']}/{v['n']}"
            text = f"{v['k']}/{v['n']} ({100 * rate:.1f} %"
            if isinstance(ci, (list, tuple)) and len(ci) == 2 and None not in ci:
                text += f", CI {100 * ci[0]:.0f}-{100 * ci[1]:.0f} %"
            return text + ")"
        if {"p50", "p95"} <= set(v):
            mean = v.get("mean")
            return (f"mean {mean} / " if mean is not None else "") + f"p50 {v['p50']} / p95 {v['p95']}"
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, (list, tuple)):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, float) and not math.isfinite(v):
        return str(v)
    return v


def _is_leaf(v: Any) -> bool:
    return not isinstance(v, dict) or {"k", "n", "rate"} <= set(v) or {"p50", "p95"} <= set(v) or not v


def flatten_summary(summary: Any, prefix: str = "", max_depth: int = 4) -> list[tuple[str, Any]]:
    """(metric path, formatted value) pairs of a nested summary dict."""
    if _is_leaf(summary) or max_depth == 0:
        return [(prefix or "value", format_value(summary))]
    out: list[tuple[str, Any]] = []
    for key, value in summary.items():
        path = f"{prefix} / {key}" if prefix else str(key)
        out += flatten_summary(value, path, max_depth - 1)
    return out


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def summary_arms(summary: dict) -> list[str]:
    """The entries of a summary that are methods or arms (bm25 / semantic / hybrid, zero / few, the E14 variants, ...):
    the largest group (two or more) of nested dicts whose own keys mostly agree (Jaccard >= 0.5), in the file's order.
    Other nested dicts (row counts, a per-mode block of another measurement) are not arms."""
    nested = [k for k, v in summary.items() if isinstance(v, dict) and not _is_leaf(v)]
    best: list[str] = []
    for k in nested:
        group = [j for j in nested if _jaccard(set(summary[k]), set(summary[j])) >= 0.5]
        if len(group) > len(best):
            best = group
    return best if len(best) >= 2 else []


def _list_table(values: list) -> dict | None:
    """A list of flat dicts (e.g. a parameter grid) as a table, else None."""
    if not values or not all(isinstance(v, dict) for v in values):
        return None
    columns: list[str] = []
    for v in values:
        columns += [k for k in v if k not in columns]
    rows = [{c: format_value(v.get(c)) for c in columns} for v in values]
    return {"columns": columns, "rows": rows, "meta": [], "extra": []}


def summary_table(summary: Any, max_depth: int = 3) -> dict:
    """A result summary as tables: {"columns", "rows", "meta", "extra"}.

    When the summary holds two or more arms (summary_arms), the arms are the columns and their flattened metrics the
    rows. Scalar entries go to `meta`; every other nested entry becomes a titled sub-table in `extra` (built the same way,
    so a per-mode block such as E12's "e10_ladder_retrieval" again has the modes as columns)."""
    if not isinstance(summary, dict):
        return {"columns": ["metric", "value"], "rows": [{"metric": "value", "value": format_value(summary)}], "meta": [],
                "extra": []}
    arms = summary_arms(summary)
    meta, extra = [], []
    if arms:
        for key, value in summary.items():
            if key in arms:
                continue
            sub = _list_table(value) if isinstance(value, list) else None
            if sub is None and isinstance(value, dict) and not _is_leaf(value) and max_depth > 0:
                sub = summary_table(value, max_depth - 1)
            if sub is not None:
                extra.append({"title": str(key), "table": sub})
            else:
                meta.append({"metric": key, "value": format_value(value)})
        metrics: dict[str, dict] = {}
        for arm in arms:
            for path, value in flatten_summary(summary[arm]):
                metrics.setdefault(path, {"metric": path})[arm] = value
        columns = ["metric", *arms]
        rows = [{c: row.get(c) for c in columns} for row in metrics.values()]   # every row in column order
        return {"columns": columns, "rows": rows, "meta": meta, "extra": extra}
    rows = []
    for key, value in summary.items():
        sub = _list_table(value) if isinstance(value, list) else None
        if sub is not None:
            extra.append({"title": str(key), "table": sub})
        else:
            rows += [{"metric": p, "value": v} for p, v in flatten_summary(value, str(key))]
    return {"columns": ["metric", "value"], "rows": rows, "meta": [], "extra": extra}


def load_result(path: Path) -> dict:
    """A result JSON file without its per-item lists: summary, wall_seconds, provenance and environment."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {"file": Path(path).name, "summary": None, "error": "not a JSON object"}
    items = data.get("items")
    return {"file": Path(path).name, "summary": data.get("summary"), "wall_seconds": data.get("wall_seconds"),
            "items": len(items) if isinstance(items, (list, dict)) else None,
            "provenance": data.get("provenance"), "environment": data.get("environment"),
            "other_keys": sorted(k for k in data if k not in ("summary", "items", "wall_seconds", "provenance",
                                                               "environment"))}


def result_files(results_dir: Path = RESULTS_DIR) -> list[str]:
    """The result JSON files of eval/results/ that have a summary section."""
    names = []
    for path in sorted(Path(results_dir).glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and "summary" in data:
            names.append(path.name)
    return names


def v4_results(results_dir: Path = RESULTS_DIR) -> list[dict]:
    """E12-E14: for each experiment the result files present (with their summary sections), or "not run yet"."""
    out = []
    results_dir = Path(results_dir)
    for exp in V4_EXPERIMENTS:
        names = list(exp["files"]) + sorted(p.name for p in results_dir.glob(exp["glob"]) if p.name not in exp["files"])
        found = []
        for name in names:
            path = results_dir / name
            if not path.is_file():
                continue
            try:
                found.append(load_result(path))
            except (OSError, ValueError) as exc:
                found.append({"file": name, "summary": None, "error": f"unreadable: {exc}"})
        out.append({"id": exp["id"], "title": exp["title"], "expected": list(exp["files"]), "results": found,
                    "status": f"{len(found)} result file(s)" if found else "not run yet"})
    return out


def prompt_file_exists(tag: str) -> bool:
    try:
        load_prompt(tag)
        return True
    except (OSError, KeyError, ValueError):
        return False
