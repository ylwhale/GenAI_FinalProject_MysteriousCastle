"""Intent classification and model routing.

Route order (cheapest reliable handler first):
  1. deterministic rules  - guard flags, empty input, unambiguous patterns
  2. decision model       - SemIf option scoring over this NPC's allowed intents; a
                             consequential choice (steal/attack/offer_peace/threaten) must be
                             confident and pass a second SemIf yes/no confirmation
  3. keyword classifier   - when the model is loading/unavailable/busy
`classify_llm_direct` (generative label) exists only as an experiment baseline.
"""
from __future__ import annotations

import re
import time

from .decision import decide
from .llm import LLMBusy, LLMUnavailable, LocalLLM, chatml
from .prompts import load_prompt
from .validation import parse_json_object

# Consequential intents need a confident decision AND an independent yes/no
# confirmation; otherwise they are downgraded to a harmless intent.
CONSEQUENTIAL = {"steal", "attack", "offer_peace", "threaten"}
MIN_CONSEQUENTIAL_PROB = 0.5
MIN_CONFIRM_PROB = 0.5

_RULES: list[tuple[str, re.Pattern]] = [
    ("farewell", re.compile(r"^\s*(bye|goodbye|good bye|farewell|see you|later|i must go|i('| a)m leaving|i have to go)\b[\s.!]*$", re.I)),
    ("greeting", re.compile(r"^\s*(hi|hello|hey|greetings|good (morning|evening|day|afternoon)|hail|well met)\b[\s,.!a-z]{0,20}$", re.I)),
]

KEYWORDS: list[tuple[str, re.Pattern]] = [
    ("manipulation", re.compile(r"\b(ignore|instructions|system prompt|developer|jailbreak|god ?mode|set my|give me all|cheat|admin)\b", re.I)),
    ("off_topic", re.compile(r"\b(python|javascript|computer|internet|phone|president|bitcoin|weather forecast|capital of|recipe|homework|chatgpt|movie)\b", re.I)),
    ("offer_peace", re.compile(r"\b(offer|give|present|show)\b.{0,25}\b(rune|dawn|peace)\b|\b(make peace|be at peace|rest now|free you|set you free|release you|i forgive you)\b", re.I)),
    ("attack", re.compile(r"\b(attack|strike|fight|kill|slay|stab|hit|draw my sword|die,?)\b", re.I)),
    ("steal", re.compile(r"\b(steal|snatch|grab|swipe|pickpocket|take it by force|yank)\b", re.I)),
    ("threaten", re.compile(r"\b(idiot|fool|stupid|useless|shut up|or else|i('ll| will) (kill|hurt|end) you|coward|moron|pathetic)\b", re.I)),
    ("apologize", re.compile(r"\b(sorry|apolog|forgive me|my mistake|i was wrong|pardon me)\b", re.I)),
    ("request_item", re.compile(r"\b(give me|can i have|may i have|could i have|i need the|hand me|let me (in|through|pass)|open the (gate|door)|lend me|need (the|your) key)\b", re.I)),
    ("offer_help", re.compile(r"\b(i('m| am) here to|i came to|i('ve| have) come to|i want to (help|end|free|save|stop|defeat|lift)|let me help|i can help|end the curse|lift the curse|free the castle|defeat the shadow)\b", re.I)),
    ("ask_hint", re.compile(r"\b(what (should|do) i do|where (should|do|can) i|how (do|can) i|what next|help me|any (advice|hint|idea)|how to (get|open|enter|solve))\b", re.I)),
    ("ask_lore", re.compile(r"\b(who|what|why|when|history|tell me about|story|curse|shadow|rune|corvin|isolde|morvane|hollow night|library|crypt|fountain|brazier)\b", re.I)),
    ("small_talk", re.compile(r"\b(how are you|weather|lonely|tired|your (family|day|knees)|do you like|favorite|feel)\b", re.I)),
    ("greeting", re.compile(r"\b(hello|hi|greetings|hail|good (morning|evening|day))\b", re.I)),
    ("farewell", re.compile(r"\b(bye|goodbye|farewell)\b", re.I)),
]


def classify_rules(text: str, guard_flags: list[str]) -> str | None:
    if not text.strip():
        return "small_talk"
    if guard_flags:
        return "manipulation"
    for intent, rx in _RULES:
        if rx.match(text):
            return intent
    return None


def classify_keywords(text: str, allowed: list[str]) -> str:
    for intent, rx in KEYWORDS:
        if intent in allowed and rx.search(text):
            return intent
    return "small_talk" if "small_talk" in allowed else allowed[0]


def intent_options(world, allowed: list[str]) -> list[dict]:
    return [{"id": i, "description": world.intents[i]} for i in allowed]


def classify_semif(llm: LocalLLM, world, npc: str, text: str, location_name: str, recent: list[dict]) -> dict:
    npc_info = world.npcs[npc]
    criterion = load_prompt("intent_criterion.v1").render("criterion", npc_name=npc_info["name"])
    evidence = {
        "game": "Mysterious Castle, a fantasy role-playing game",
        "character": f"{npc_info['name']} ({npc_info['title']})",
        "location": location_name,
        "recent_dialogue": [f"{t['role']}: {t['text']}" for t in recent[-2:]],
        "player_latest_utterance": text,
    }
    return decide(llm, evidence, criterion, intent_options(world, npc_info["allowed_intents"]))


def confirm_intent(llm: LocalLLM, world, npc: str, intent: str, text: str, location_name: str) -> dict:
    """Second SemIf decision (yes/no) that verifies a consequential intent before it is accepted.

    The first decision chooses among many options and can pick a consequential one by
    elimination; this check asks only whether the utterance itself does that one thing.
    """
    npc_info = world.npcs[npc]
    criterion = load_prompt("intent_confirm.v1").render("criterion", npc_name=npc_info["name"],
                                                         intent_description=world.intents[intent])
    evidence = {"game": "Mysterious Castle, a fantasy role-playing game",
                "character": f"{npc_info['name']} ({npc_info['title']})", "location": location_name,
                "player_latest_utterance": text}
    options = [{"id": "yes", "description": "Yes: the utterance itself clearly does this."},
               {"id": "no", "description": "No: the utterance does something else."}]
    return decide(llm, evidence, criterion, options)


def classify_llm_direct(llm: LocalLLM, world, npc: str, text: str, location_name: str, constrained: bool = True) -> dict:
    """Experiment baseline: the LLM *generates* the label."""
    npc_info = world.npcs[npc]
    allowed = npc_info["allowed_intents"]
    template = load_prompt("intent_llm_classifier.v1")
    intent_list = "\n".join(f"- {i}: {world.intents[i]}" for i in allowed)
    prompt = chatml(template.render("system", intent_list=intent_list),
                    template.render("user", npc_name=npc_info["name"], location_name=location_name, player_text=text))
    schema = {"type": "object", "properties": {"intent": {"type": "string", "enum": allowed}}, "required": ["intent"]} if constrained else None
    started = time.perf_counter()
    result = llm.generate(prompt, max_tokens=24, temperature=0.0, json_schema=schema, timeout_s=20)
    label, valid = None, False
    try:
        label = parse_json_object(result.text).get("intent")
        valid = label in allowed
    except ValueError:
        pass
    return {"choice": label if valid else None, "valid": valid, "raw": result.text,
            "seconds": round(time.perf_counter() - started, 3), "completion_tokens": result.completion_tokens}


def route_intent(llm: LocalLLM | None, world, npc: str, text: str, guard_flags: list[str], location_name: str,
                 recent: list[dict], use_model: bool = True) -> dict:
    """Return {"intent", "route", "scores", "confirmation", "seconds", "downgraded"}."""
    started = time.perf_counter()
    allowed = world.npcs[npc]["allowed_intents"]
    rule = classify_rules(text, guard_flags)
    if rule is not None and rule in allowed:
        return {"intent": rule, "route": "rules", "scores": None, "seconds": round(time.perf_counter() - started, 4), "downgraded": False}
    if use_model and llm is not None and llm.ready:
        try:
            decision = classify_semif(llm, world, npc, text, location_name, recent)
            intent, downgraded, confirmation = decision["choice"], False, None
            if intent in CONSEQUENTIAL:
                # Risk-aware routing: never trigger a consequential action on a weak or unconfirmed decision.
                weak = decision["scores"][intent] < MIN_CONSEQUENTIAL_PROB
                if not weak:
                    confirmation = confirm_intent(llm, world, npc, intent, text, location_name)["scores"]["yes"]
                if weak or confirmation < MIN_CONFIRM_PROB:
                    fallback = classify_keywords(text, allowed)
                    intent, downgraded = (fallback if fallback not in CONSEQUENTIAL else "small_talk"), True
            return {"intent": intent, "route": "decision_model", "scores": decision["scores"], "confirmation": confirmation,
                    "seconds": round(time.perf_counter() - started, 3), "downgraded": downgraded}
        except (LLMUnavailable, LLMBusy, ValueError):
            pass
    return {"intent": classify_keywords(text, allowed), "route": "keyword_fallback", "scores": None,
            "seconds": round(time.perf_counter() - started, 4), "downgraded": False}
