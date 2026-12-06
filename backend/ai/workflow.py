"""LangGraph workflows.

dialogue graph (new):
  guard -> classify -> retrieve -> propose -> validate_action -> apply -> select_model
        -> {template | generate -> validate_output -> (generate | fallback) | fallback} -> finalize

turn graph (inherited from HW7 `game/workflow.py`, interpret node removed because
interactions in 3D are explicit):
  validate -> apply_rules -> narrate -> END
"""
from __future__ import annotations

import json
import logging
import random
import re
import time
from dataclasses import dataclass, field
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from backend.engine import Engine
from backend.engine.names import is_custom_name
from backend.engine.rules import NPC_ACTIONS

from .classify import classify_keywords, classify_llm_direct, route_intent
from .decision import decide
from .llm import LLMBusy, LLMUnavailable, LocalLLM, chatml
from .policy import Proposal, outcome_text, propose
from .prompts import load_prompt
from .retrieval import Retriever
from .validation import NPC_LINE_SCHEMA, check_npc_line, guard_input, names_with_player, parse_npc_line, strip_delimiters

log = logging.getLogger("castle.workflow")

# Refusals stay deterministic: manipulation and off-topic turns never reach the model.
SCRIPTED_INTENTS = {"manipulation", "off_topic"}
# Greetings and farewells are generated (so a character can answer what was said and use the player's name);
# their fixed lines are the fallback. scripted_social=True restores the fixed lines evaluated in E1-E6.
SOCIAL_INTENTS = {"greeting", "farewell"}
TEMPLATE_INTENTS = SCRIPTED_INTENTS | SOCIAL_INTENTS
MIN_CONSISTENCY_PROB = 0.5
NO_RETRIEVAL_INTENTS = {"greeting", "farewell", "manipulation", "off_topic"}


@dataclass
class Services:
    engine: Engine
    llm: LocalLLM | None
    retriever: Retriever
    fallback_lines: dict
    config: dict = field(default_factory=dict)

    def cfg(self, key: str, default: Any = None) -> Any:
        return self.config.get(key, default)


DEFAULT_CONFIG = {
    "prompt_variant": "structured",   # structured | basic
    "use_rag": True,
    "classifier": "router",           # router | keyword | llm_direct
    "validate_output": True,
    "use_llm": True,
    "max_attempts": 2,
    "gen_timeout_s": 25.0,
    "temperature": 0.7,
    "max_tokens": 140,
    "top_k": 3,
    "seed": None,
    "force_intent": None,             # evaluation only (eval/run_eval.py); never set by the game
    "check_consistency": True,        # SemIf check that the line agrees with an applied action (outcome_consistency.v1)
    "action_sentence": True,          # action turns: deterministic outcome sentence + one model sentence (npc_action_followup.v1)
    "action_variant": 0,              # evaluation only: offset of the sentence variant (the game picks by turn)
    "scripted_social": False,         # True: greeting/farewell turns use the fixed lines (the behaviour measured in E1-E6)
}


class DialogueState(TypedDict, total=False):
    npc: str
    text: str
    clean_text: str
    guard_flags: list
    intent: str
    intent_route: str
    intent_scores: dict | None
    intent_downgraded: bool
    retrieved: list
    proposal: dict
    action_valid: bool
    action_reject: str
    outcome: dict | None
    outcome_key: str
    consistency: float | None
    action_sentence: str
    followup: str
    outcome_desc: str
    gen_route: str
    prompt_tag: str
    raw_output: str
    line: str
    emotion: str
    attempts: int
    output_problems: list
    retry_feedback: str
    gen_error: str
    gen_seconds: float
    gen_tokens: int
    used_model: bool
    trace: list


def _t(state: DialogueState, node: str, started: float, **info) -> list:
    entry = {"node": node, "ms": round((time.perf_counter() - started) * 1000, 1)}
    entry.update(info)
    return list(state.get("trace", [])) + [entry]


def player_name_of(state) -> str:
    """The name the player chose, or '' for the default name (then the evaluated prompts are rendered unchanged)."""
    name = getattr(state, "player_name", "")
    return name if is_custom_name(name) else ""


def greeting_line(lines: dict, first_meeting: bool, player_name: str) -> str:
    """Scripted greeting. A returning player who chose a name is greeted by it ("greeting_again_named")."""
    if first_meeting:
        return lines["greeting_first"]
    if player_name and "greeting_again_named" in lines:
        return lines["greeting_again_named"].replace("{player}", player_name)
    return lines["greeting_again"]


def build_dialogue_graph(svc: Services):
    world = svc.engine.world
    world_names = world.entity_names()

    def npc_info(state):
        return world.npcs[state["npc"]]

    # --------------------------------------------------------------- nodes
    def guard(state: DialogueState) -> dict:
        t = time.perf_counter()
        g = guard_input(state.get("text", ""))
        return {"clean_text": g.text, "guard_flags": g.flags, "attempts": 0,
                "trace": _t(state, "guard", t, flags=g.flags, truncated=g.truncated)}

    def classify(state: DialogueState) -> dict:
        t = time.perf_counter()
        npc = state["npc"]
        s = svc.engine.state
        loc_name = world.location_name(s.location)
        recent = s.memory.get(npc, [])
        mode = svc.cfg("classifier", "router")
        allowed = world.npcs[npc]["allowed_intents"]
        forced = svc.cfg("force_intent")  # evaluation only: isolate generation from classification
        if forced and forced in allowed:
            res = {"intent": forced, "route": "forced", "scores": None, "downgraded": False}
        elif mode == "keyword":
            res = {"intent": classify_keywords(state["clean_text"], allowed), "route": "keyword", "scores": None, "downgraded": False}
        elif mode == "llm_direct" and svc.llm is not None and svc.llm.ready:
            r = classify_llm_direct(svc.llm, world, npc, state["clean_text"], loc_name)
            res = {"intent": r["choice"] or "small_talk", "route": "llm_direct", "scores": None, "downgraded": False}
        else:
            res = route_intent(svc.llm, world, npc, state["clean_text"], state.get("guard_flags", []), loc_name, recent,
                               use_model=svc.cfg("use_llm", True))
        return {"intent": res["intent"], "intent_route": res["route"], "intent_scores": res["scores"],
                "intent_downgraded": res.get("downgraded", False),
                "trace": _t(state, "classify", t, intent=res["intent"], route=res["route"])}

    def retrieve(state: DialogueState) -> dict:
        t = time.perf_counter()
        if not svc.cfg("use_rag", True) or state["intent"] in NO_RETRIEVAL_INTENTS:
            return {"retrieved": [], "trace": _t(state, "retrieve", t, skipped=True)}
        s = svc.engine.state
        query = state["clean_text"]
        if state["intent"] in ("ask_hint", "request_item", "offer_help"):
            from backend.engine.rules import objective
            query += " " + objective(s)
        hits = svc.retriever.search(query, state["npc"], s, k=svc.cfg("top_k", 3), npc_name=npc_info(state)["name"])
        return {"retrieved": hits, "trace": _t(state, "retrieve", t, ids=[h["id"] for h in hits])}

    def propose_node(state: DialogueState) -> dict:
        t = time.perf_counter()
        s = svc.engine.state
        npc = state["npc"]
        player_texts = [m["text"] for m in s.memory.get(npc, []) if m["role"] == "player"] + [state["clean_text"]]
        p = propose(npc, state["intent"], s, {h["doc_id"] for h in state.get("retrieved", [])},
                    svc.llm if svc.cfg("use_llm", True) else None, world, player_texts)
        prop = {"action": p.action, "args": p.args, "reason": p.reason, "judgement": p.judgement}
        return {"proposal": prop, "trace": _t(state, "propose", t, action=p.action, reason=p.reason)}

    def validate_action(state: DialogueState) -> dict:
        t = time.perf_counter()
        prop = state["proposal"]
        action = prop["action"]
        if action is None:
            return {"action_valid": False, "action_reject": "", "trace": _t(state, "validate_action", t, action=None)}
        if NPC_ACTIONS.get(action) != state["npc"]:  # allowlist per NPC
            return {"action_valid": False, "action_reject": "not_allowed_for_actor",
                    "trace": _t(state, "validate_action", t, action=action, ok=False)}
        check = svc.engine.check(action, prop["args"])
        return {"action_valid": check.ok, "action_reject": check.reason,
                "outcome": None if check.ok else check.to_dict(),
                "trace": _t(state, "validate_action", t, action=action, ok=check.ok, reason=check.reason)}

    def apply(state: DialogueState) -> dict:
        t = time.perf_counter()
        prop = state["proposal"]
        outcome = state.get("outcome")
        if state.get("action_valid"):
            # Engine.apply re-checks preconditions atomically under its lock.
            outcome = svc.engine.apply(prop["action"], prop["args"], actor=state["npc"]).to_dict()
        p = Proposal(prop["action"], prop["args"], prop["reason"], prop.get("judgement"))
        key, desc = outcome_text(state["npc"], p, outcome, svc.engine.state)
        return {"outcome": outcome, "outcome_key": key, "outcome_desc": desc,
                "trace": _t(state, "apply", t, applied=bool(outcome and outcome.get("ok")), key=key)}

    def select_model(state: DialogueState) -> dict:
        t = time.perf_counter()
        if state["intent"] in SCRIPTED_INTENTS or (state["intent"] in SOCIAL_INTENTS and svc.cfg("scripted_social", False)):
            route = "template"
        elif not svc.cfg("use_llm", True) or svc.llm is None or not svc.llm.ready:
            route = "fallback"
        else:
            route = "llm"
        return {"gen_route": route, "trace": _t(state, "select_model", t, route=route)}

    def _knowledge_text(state) -> str:
        hits = state.get("retrieved", [])
        if not hits:
            return "- (Nothing specific in the archives about this. Rely on your persona; do not invent facts.)"
        return "\n".join(f"- {h['text']}" for h in hits)

    def _history_text(state) -> str:
        turns = svc.engine.state.memory.get(state["npc"], [])[-6:]
        if not turns:
            return "(This is the start of your conversation.)"
        name = npc_info(state)["name"]
        lines = [f"{'Player' if t['role'] == 'player' else name}: {t['text']}" for t in turns]
        return "Conversation so far:\n" + "\n".join(lines)

    def pick_action_sentence(state: DialogueState) -> str:
        """Deterministic outcome sentence for a turn in which the engine applied an NPC action ('' otherwise)."""
        outcome = state.get("outcome") or {}
        if not (outcome.get("ok") and svc.cfg("action_sentence", True)):
            return ""
        options = load_action_lines().get(state["npc"], {})
        key = state.get("outcome_key", "")
        if key == "outcome:forgive_player" and svc.engine.state.flag("knight_trust"):
            key += ":trust"
        choices = options.get(key, [])
        return choices[(svc.engine.state.turn + int(svc.cfg("action_variant", 0))) % len(choices)] if choices else ""

    def generate(state: DialogueState) -> dict:
        t = time.perf_counter()
        info = npc_info(state)
        s = svc.engine.state
        attempts = state.get("attempts", 0) + 1
        variant = svc.cfg("prompt_variant", "structured")
        action_sentence = pick_action_sentence(state) if variant != "basic" else ""
        if variant == "basic":
            tpl = load_prompt("npc_dialogue_basic.v1")
            prompt = chatml(tpl.render("system", npc_name=info["name"]), tpl.render("user", player_text=state["clean_text"]))
            schema = None
        elif action_sentence:
            # The outcome is stated by a fixed sentence; the model only adds one follow-up sentence.
            pname = player_name_of(s)
            tpl = load_prompt("npc_action_followup.v2" if pname else "npc_action_followup.v1")
            values = dict(npc_name=info["name"], npc_title=info["title"], speech_style=info["speech_style"], player_name=pname,
                          outcome=_outcome_fact(state.get("outcome_desc", "")), action_sentence=action_sentence,
                          knowledge=_knowledge_text(state), player_text=state["clean_text"],
                          retry_feedback=state.get("retry_feedback", ""))
            prompt = chatml(tpl.render("system", **values), tpl.render("user", **values))
            schema = NPC_LINE_SCHEMA
        else:
            pname = player_name_of(s)
            tpl = load_prompt("npc_dialogue.v3" if pname else "npc_dialogue.v2")
            inv = ", ".join(world.item_name(i) for i in s.inventory) or "nothing"
            from backend.engine.rules import objective
            values = dict(
                npc_name=info["name"], npc_title=info["title"], castle_name=world.raw.get("castle_name", "the castle"),
                persona=info["persona"], speech_style=info["speech_style"], goals=info["goals"],
                knowledge=_knowledge_text(state), location_name=world.location_name(s.location), inventory=inv,
                health=f"{s.health}/{s.max_health}", objective=objective(s), outcome=state.get("outcome_desc", ""),
                history=_history_text(state), player_text=state["clean_text"],
                retry_feedback=state.get("retry_feedback", ""), player_name=pname,
            )
            prompt = chatml(tpl.render("system", **values), tpl.render("user", **values))
            schema = NPC_LINE_SCHEMA
        seed = svc.cfg("seed")
        if seed is None:
            seed = random.randint(0, 2**31 - 1)
        try:
            result = svc.llm.generate(prompt, max_tokens=svc.cfg("max_tokens", 140), temperature=svc.cfg("temperature", 0.7),
                                      json_schema=schema, timeout_s=svc.cfg("gen_timeout_s", 25.0), seed=seed + attempts)
        except (LLMBusy, LLMUnavailable) as exc:
            return {"gen_error": type(exc).__name__, "attempts": attempts, "prompt_tag": tpl.tag,
                    "trace": _t(state, "generate", t, error=type(exc).__name__)}
        if result.timed_out:
            return {"gen_error": "timeout", "attempts": attempts, "prompt_tag": tpl.tag, "raw_output": result.text,
                    "trace": _t(state, "generate", t, error="timeout")}
        line, emotion, err, followup = "", "neutral", "", ""
        if schema is None:
            line = re.sub(r"^\s*[\"']|[\"']\s*$", "", result.text.strip())
            line = strip_delimiters(re.sub(rf"^\s*{re.escape(info['name'])}\s*:\s*", "", line))
            if not line:
                err = "empty"
        else:
            try:
                parsed = parse_npc_line(result.text)
                line, emotion = strip_delimiters(parsed.line), parsed.emotion
                followup = line
                if action_sentence:
                    # A label with the speaker's own name would land mid-line after the fixed sentence (found in review).
                    followup = re.sub(rf"^\W*(?:{re.escape(info['name'])}|{re.escape(info['name'].split()[-1])})\W*:\s*", "",
                                      followup, flags=re.I)
                    line = f"{action_sentence} {followup}".strip()
            except ValueError as exc:
                err = str(exc)
        return {"raw_output": result.text, "line": line, "emotion": emotion, "gen_error": err, "attempts": attempts,
                "action_sentence": action_sentence, "followup": followup,
                "prompt_tag": tpl.tag, "gen_seconds": result.seconds, "gen_tokens": result.completion_tokens,
                "trace": _t(state, "generate", t, tokens=result.completion_tokens, seconds=result.seconds, error=err or None)}

    def validate_output(state: DialogueState) -> dict:
        t = time.perf_counter()
        if state.get("gen_error"):
            return {"output_problems": [f"generation:{state['gen_error']}"],
                    "trace": _t(state, "validate_output", t, ok=False, problems=[state["gen_error"]])}
        if not svc.cfg("validate_output", True):
            return {"output_problems": [], "used_model": True, "trace": _t(state, "validate_output", t, skipped=True)}
        outcome = state.get("outcome") or {}
        granted = outcome.get("effects", {}).get("items_added", []) if outcome.get("ok") else []
        sentence = state.get("action_sentence") or ""
        # On action turns the fixed sentence is pre-validated (tests); the model's follow-up is checked on its own,
        # so speaker labels and sentence-initial words are seen where they occur (found in review).
        text = state.get("followup", "") if sentence else state["line"]
        hidden = svc.retriever.hidden_secret_patterns(state["npc"], svc.engine.state)
        known_names = names_with_player(world_names, player_name_of(svc.engine.state))
        check = check_npc_line(text, npc_name=npc_info(state)["name"], known_names=known_names,
                               hidden_secrets=hidden, items_granted=granted, player_name=player_name_of(svc.engine.state))
        extra = []
        if sentence:
            # A secret may span the fixed sentence and the follow-up (found in review): check the whole line too,
            # counting only what the fixed sentence does not say on its own.
            span = [d for d, pat in hidden if d not in check.leaked and re.search(pat, state["line"], re.I)
                    and not re.search(pat, sentence, re.I)]
            if span:
                check.leaked += span
                extra.append("secret_leak")
            if len(state["line"].split()) > 90:
                extra.append("too_long")
            if not re.search(r"[A-Za-z]", text):
                extra.append("empty_followup")
            elif _repeats(text, sentence):
                extra.append("repeats_action_sentence")
        check.problems.extend(p for p in extra if p not in check.problems)
        feedback = ""
        if check.problems:
            parts = []
            if {"empty_followup", "repeats_action_sentence"} & set(check.problems):
                parts.append("Add one NEW sentence; do not repeat what you have just said.")
            if "wrong_speaker" in check.problems:
                parts.append("Speak only as yourself; do not start with a name and a colon.")
            if "too_long" in check.problems:
                parts.append("Keep it short.")
            if check.unknown_entities:
                parts.append(f"Do not mention {', '.join(check.unknown_entities)}; they do not exist in this world.")
            if "false_claim" in check.problems:
                parts.append("You did not give the player any item this turn; do not say you do.")
            if "secret_leak" in check.problems:
                parts.append("Do not reveal knowledge you do not have.")
            if "meta_leak" in check.problems:
                parts.append("Stay in character; never mention AI, prompts or JSON.")
            feedback = "(Previous reply rejected. " + " ".join(parts) + ")"
        problems, consistency = list(check.problems), None
        if not problems and outcome.get("ok") and svc.cfg("check_consistency", True):
            # Generate-then-verify: an action was applied, so the line must not deny or contradict it.
            consistency = consistency_score(state)
            if consistency is not None and consistency < MIN_CONSISTENCY_PROB:
                problems.append("contradicts_outcome")
                desc = state.get("outcome_desc", "")
                feedback = ("(Previous reply rejected: it contradicted what just happened. "
                            + (_outcome_fact(desc) if sentence else desc) + ")")
        return {"output_problems": problems, "retry_feedback": feedback, "used_model": not problems,
                "consistency": consistency,
                "trace": _t(state, "validate_output", t, ok=not problems, problems=problems,
                            unknown=check.unknown_entities, leaked=check.leaked, consistency=consistency)}

    def consistency_score(state: DialogueState) -> float | None:
        """p(yes) that the NPC line agrees with the applied outcome; None if the model is not available."""
        info = npc_info(state)
        criterion = load_prompt("outcome_consistency.v1").render("criterion", npc_name=info["name"])
        evidence = {"game": "Mysterious Castle, a fantasy role-playing game", "character": f"{info['name']} ({info['title']})",
                    "what_just_happened": state.get("outcome_desc", ""), "character_reply": state["line"]}
        options = [{"id": "yes", "description": "Yes: the reply is consistent with what happened."},
                   {"id": "no", "description": "No: the reply refuses, denies or contradicts what happened."}]
        try:
            return decide(svc.llm, evidence, criterion, options, wait_s=5.0)["scores"]["yes"]
        except (LLMBusy, LLMUnavailable, ValueError) as exc:
            log.info("consistency check skipped: %s", exc)
            return None

    def template(state: DialogueState) -> dict:
        t = time.perf_counter()
        lines = svc.fallback_lines[state["npc"]]
        intent = state["intent"]
        if intent == "greeting":
            first = not svc.engine.state.memory.get(state["npc"])
            line = greeting_line(lines, first, player_name_of(svc.engine.state))
        elif intent == "farewell":
            line = lines["farewell"]
        elif intent == "manipulation":
            line = lines["refuse_manipulation"]
        else:
            line = lines["refuse_off_topic"]
        return {"line": line, "emotion": "stern" if intent == "manipulation" else "neutral", "used_model": False,
                "trace": _t(state, "template", t)}

    def fallback(state: DialogueState) -> dict:
        t = time.perf_counter()
        lines = svc.fallback_lines[state["npc"]]
        key = state.get("outcome_key", "none")
        if key in lines:
            line = lines[key]
        elif state["intent"] == "greeting":
            line = greeting_line(lines, not svc.engine.state.memory.get(state["npc"]), player_name_of(svc.engine.state))
        elif state["intent"] == "farewell":
            line = lines["farewell"]
        elif state["intent"] in ("ask_lore", "ask_hint") and state.get("retrieved"):
            line = lines["lore"].format(fact=state["retrieved"][0]["summary"])
        elif state["intent"] in ("small_talk", "apologize", "threaten", "offer_help", "request_item"):
            line = lines["small_talk"]
        else:
            line = lines["unknown"]
        return {"line": line, "emotion": "neutral", "used_model": False, "trace": _t(state, "fallback", t, key=key)}

    def finalize(state: DialogueState) -> dict:
        t = time.perf_counter()
        svc.engine.remember(state["npc"], "player", state["clean_text"])
        svc.engine.remember(state["npc"], "npc", state["line"])
        return {"trace": _t(state, "finalize", t)}

    # ------------------------------------------------------------- routing
    def after_select(state: DialogueState) -> str:
        return state["gen_route"]

    def after_validate(state: DialogueState) -> str:
        if not state.get("output_problems"):
            return "finalize"
        if state.get("gen_error") in ("LLMBusy", "LLMUnavailable", "timeout"):
            return "fallback"
        if state.get("attempts", 0) < svc.cfg("max_attempts", 2):
            return "generate"
        return "fallback"

    g = StateGraph(DialogueState)
    for name, fn in [("guard", guard), ("classify", classify), ("retrieve", retrieve), ("propose", propose_node),
                     ("validate_action", validate_action), ("apply", apply), ("select_model", select_model),
                     ("generate", generate), ("validate_output", validate_output), ("template", template),
                     ("fallback", fallback), ("finalize", finalize)]:
        g.add_node(name, fn)
    g.add_edge(START, "guard")
    g.add_edge("guard", "classify")
    g.add_edge("classify", "retrieve")
    g.add_edge("retrieve", "propose")
    g.add_edge("propose", "validate_action")
    g.add_edge("validate_action", "apply")
    g.add_edge("apply", "select_model")
    g.add_conditional_edges("select_model", after_select, {"template": "template", "llm": "generate", "fallback": "fallback"})
    g.add_edge("generate", "validate_output")
    g.add_conditional_edges("validate_output", after_validate, {"finalize": "finalize", "generate": "generate", "fallback": "fallback"})
    g.add_edge("template", "finalize")
    g.add_edge("fallback", "finalize")
    g.add_edge("finalize", END)
    return g.compile()


def run_dialogue(graph, svc: Services, npc: str, text: str) -> dict:
    started = time.perf_counter()
    if npc not in svc.engine.world.npcs:
        raise ValueError("unknown npc")
    result = graph.invoke({"npc": npc, "text": text, "trace": []})
    outcome = result.get("outcome")
    return {
        "npc": npc,
        "npc_name": svc.engine.world.npc_name(npc),
        "line": result["line"],
        "emotion": result.get("emotion", "neutral"),
        "intent": result.get("intent"),
        "applied_action": outcome["action"] if outcome and outcome.get("ok") else None,
        "event": outcome.get("message") if outcome and outcome.get("ok") else None,
        "used_model": bool(result.get("used_model")),
        "diagnostics": {
            "intent_route": result.get("intent_route"),
            "intent_scores": result.get("intent_scores"),
            "intent_downgraded": result.get("intent_downgraded"),
            "guard_flags": result.get("guard_flags"),
            "retrieved": [h["id"] for h in result.get("retrieved", [])],
            "proposal": result.get("proposal"),
            "action_valid": result.get("action_valid"),
            "action_reject": result.get("action_reject"),
            "gen_route": result.get("gen_route"),
            "prompt": result.get("prompt_tag"),
            "attempts": result.get("attempts", 0),
            "output_problems": result.get("output_problems", []),
            "consistency": result.get("consistency"),
            "action_sentence": result.get("action_sentence") or None,
            "outcome_key": result.get("outcome_key"),
            "outcome_desc": result.get("outcome_desc"),
            "raw_output": result.get("raw_output", ""),
            "gen_seconds": result.get("gen_seconds"),
            "total_seconds": round(time.perf_counter() - started, 3),
            "trace": result.get("trace", []),
        },
    }


# =================================================================== turn graph
class TurnState(TypedDict, total=False):
    action: str
    args: dict
    valid: bool
    error: str
    outcome: dict
    story: str


def build_turn_graph(svc: Services):
    """HW7 turn graph adapted: validate -> apply_rules -> narrate."""

    def validate(state: TurnState) -> dict:
        check = svc.engine.check(state["action"], state.get("args", {}))
        return {"valid": check.ok, "error": check.message if not check.ok else "",
                "outcome": None if check.ok else check.to_dict()}

    def apply_rules(state: TurnState) -> dict:
        return {"outcome": svc.engine.apply(state["action"], state.get("args", {}), actor="player").to_dict()}

    def narrate(state: TurnState) -> dict:
        # Interactions stay instant: scripted event text. LLM narration is used
        # for first-visit area intros and the epilogue (see narrator.py).
        return {"story": state["outcome"].get("message", "")}

    g = StateGraph(TurnState)
    g.add_node("validate", validate)
    g.add_node("apply_rules", apply_rules)
    g.add_node("narrate", narrate)
    g.add_edge(START, "validate")
    g.add_conditional_edges("validate", lambda s: "apply_rules" if s["valid"] else END, {"apply_rules": "apply_rules", END: END})
    g.add_edge("apply_rules", "narrate")
    g.add_edge("narrate", END)
    return g.compile()


_ACTION_LINES: dict | None = None


def _outcome_fact(desc: str) -> str:
    """The outcome without its instructions to the v2 generator ("Say that you give it."): on action turns the
    fixed sentence already says it, and the instruction pushed the model to repeat it (found in review)."""
    return re.sub(r"\s*\b(?:Say|Tell the player)\b[^.]*\.", "", desc).strip()


def _repeats(followup: str, sentence: str) -> bool:
    """True if the follow-up mostly repeats the fixed action sentence (>= 80 % of its words already said)."""
    words = re.findall(r"[a-z']+", followup.lower())
    said = set(re.findall(r"[a-z']+", sentence.lower()))
    return bool(words) and sum(w in said for w in words) / len(words) >= 0.8


def load_action_lines() -> dict:
    global _ACTION_LINES
    if _ACTION_LINES is None:
        from backend.paths import content_dir
        raw = json.loads((content_dir() / "action_lines.json").read_text(encoding="utf-8"))
        _ACTION_LINES = {k: v for k, v in raw.items() if not k.startswith("_")}
    return _ACTION_LINES


def load_fallback_lines() -> dict:
    from backend.paths import content_dir
    return json.loads((content_dir() / "fallback_lines.json").read_text(encoding="utf-8"))
