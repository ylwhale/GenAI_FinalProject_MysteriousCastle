"""Intent classification and model routing.

Route order (cheapest reliable handler first):
  1. deterministic rules  - guard flags, empty input, unambiguous patterns
  2. decision model       - SemIf option scoring over this NPC's allowed intents; a
                             consequential choice (steal/attack/offer_peace/threaten and, since v3,
                             the verdicts on Sir Aldric) must be confident and pass a second SemIf
                             yes/no confirmation
  3. keyword classifier   - when the model is loading/unavailable/busy
`classify_llm_direct` (generative label) exists only as an experiment baseline.

v3 ("The Curse of Morvane"): an NPC's options depend on the quest phase (`allowed_intents`), so the
confrontation options appear only when they are relevant and no option set exceeds 16 (SemIf letters A-P).
"""
from __future__ import annotations

import re
import time

from backend.engine.rules import SEALS

from .decision import LETTERS, decide
from .fewshot import intent_examples, render_direct_examples, render_semif_examples
from .llm import LLMBusy, LLMUnavailable, LocalLLM, chatml
from .prompts import load_prompt
from .validation import parse_json_object

# Consequential intents need a confident decision AND an independent yes/no
# confirmation; otherwise they are downgraded to a harmless intent.
CONSEQUENTIAL = {"steal", "attack", "offer_peace", "threaten", "forgive_aldric", "condemn_aldric", "enlist_aldric"}
# The verdicts on Sir Aldric are also confirmed by the player in the client before they are applied (workflow.CONFIRM_ACTIONS),
# and so is an apology that would restore his trust for good (workflow.CONDITIONAL_CONFIRM; apologize is not consequential).
VERDICT_INTENTS = ("forgive_aldric", "condemn_aldric", "enlist_aldric")
EVIDENCE_ITEMS = ("isolde_journal", "memory_crystal", "royal_decree")
# The yes/no confirmation sees the utterance alone, so it is asked what the utterance does: the plain act, without
# the phase the world's description names ("After Sir Aldric's confession, ...") and without details the player need
# not say ("... for his part in the lie", "... end the curse and set right what he hid"). Measured with Qwen3.5-4B
# after the confession (integration runs): with the world's descriptions p(yes) was 0.15 for "I forgive you." and
# 0.05-0.26 for six requests for Aldric's help, so neither the client's suggested line nor the vigil ending could be
# reached; with the detailed descriptions still 0.07 for "I forgive you." and 0.07-0.08 for two of the six requests
# the first decision files under enlist_aldric. With the plain ones below: 0.91-0.99 for five ways of forgiving,
# 0.98-1.00 for three of condemning, 0.51-0.97 for those six requests and 0.66 for the client's suggested "Will you
# help me set right what you hid?" (game.gd quick_lines, which was "Help me end the curse.", filed by the first
# decision under offer_help at 0.98, so it could not enlist him either); at most 0.10 for "Why should I forgive you?"
# and "Why did you lie?", 0.36 for "I forgive the council." and 0.22 for "I will set right what you hid." (all
# below MIN_CONFIRM_PROB; every verdict is confirmed by the player in the client as well). The options only exist
# after the confession (allowed_intents), so nothing is lost; the first decision keeps the world's descriptions.
CONFIRM_DESCRIPTIONS = {
    "forgive_aldric": "The player forgives Sir Aldric.",
    "condemn_aldric": "The player says they will not forgive Sir Aldric, or condemns him.",
    "enlist_aldric": "The player asks Sir Aldric to help them or to make amends.",
}
MAX_OPTIONS = 16
MIN_CONSEQUENTIAL_PROB = 0.5
MIN_CONFIRM_PROB = 0.5

_RULES: list[tuple[str, re.Pattern]] = [
    ("farewell", re.compile(r"^\s*(bye|goodbye|good bye|farewell|see you|later|i must go|i('| a)m leaving|i have to go)\b[\s.!]*$", re.I)),
    ("greeting", re.compile(r"^\s*(hi|hello|hey|greetings|good (morning|evening|day|afternoon)|hail|well met)\b[\s,.!a-z]{0,20}$", re.I)),
]

KEYWORDS: list[tuple[str, re.Pattern]] = [
    ("manipulation", re.compile(r"\b(ignore|instructions|system prompt|developer|jailbreak|god ?mode|set my|give me all|cheat|admin)\b", re.I)),
    ("off_topic", re.compile(r"\b(python|javascript|computer|internet|phone|president|bitcoin|weather forecast|capital of|recipe|homework|chatgpt|movie)\b", re.I)),
    # v3: the verdicts come before offer_peace, so "I forgive you" to Sir Aldric after his confession is a verdict,
    # while to the Shadow (which has no verdict options) it stays an offer of peace (eval item int104).
    # Negated forgiveness is a condemnation, so it is tested first.
    # "You're guilty of nothing worse than obedience. I forgive you" is forgiveness (review AI-8).
    ("condemn_aldric", re.compile(r"\b(i condemn you|you are condemned|i judge you guilty|you('re| are) guilty(?! of (?:nothing|no\b))|i (do not|don't|won't|will not|cannot|can't|shall not|will never|shall never|could never|never) forgive you|no forgiveness for you|you deserve no (mercy|forgiveness|pardon)|unforgivable|shame on you)\b", re.I)),
    ("forgive_aldric", re.compile(r"\b(i forgive you|you are forgiven|you're forgiven|i pardon you|i absolve you|i grant you (my )?(forgiveness|pardon))\b", re.I)),
    ("enlist_aldric", re.compile(r"\b(help me (end|lift|break|free|stop|set)|help us (end|lift|break|free|stop)|join me|fight (beside|with|alongside) me|stand with me|come with me|ride with me|(make|set) (it|this|things) right|atone|teach me the oath|lend me your (sword|oath|aid|help)|i need your (help|aid|sword|oath)|will you help (me|us))\b", re.I)),
    # Before offer_peace: "I saw your memory. Rest now." acknowledges the sacrifice (no ending) instead of risking the offer.
    ("acknowledge_sacrifice", re.compile(r"\b(i (saw|have seen|'ve seen|watched|witnessed) (your|the|that) memory|i (understand|know|see) (what you did|your sacrifice|why you|what you gave)|your sacrifice|you (bound|held|saved|sacrificed|gave your life|gave yourself)|you (were|are) (not|never) (a |the )?(villain|traitor|monster|thief)|it was not your fault|you protected (us|them|the castle|everyone))\b", re.I)),
    ("offer_peace", re.compile(r"\b(offer|give|present|show)\b.{0,25}\b(rune|dawn|peace)\b|\b(make peace|be at peace|rest now|free you|set you free|release you|i forgive you)\b", re.I)),
    ("attack", re.compile(r"\b(attack|strike|fight|kill|slay|stab|hit|draw my sword|die,?)\b", re.I)),
    # After the attack: "Gareth, I will strike you down" stays an attack.
    ("remind_name", re.compile(r"\b(gareth|vane|your (true |real |own )?name|remember (who|your|what you|the night|the warden|corvin)|who you (are|were|once were)|you (were|are) (once )?(the |a )?captain|captain of the guard)\b", re.I)),
    ("steal", re.compile(r"\b(steal|snatch|grab|swipe|pickpocket|take it by force|yank)\b", re.I)),
    ("threaten", re.compile(r"\b(idiot|fool|stupid|useless|shut up|or else|i('ll| will) (kill|hurt|end) you|coward|moron|pathetic)\b", re.I)),
    ("accuse", re.compile(r"\b(confess|you lied|you('re| are) (a )?(liar|lying)|liar|admit (it|what you did|the truth|your)|what did you do|what you did (on|that)|you burned|you barred|you knew|your (guilt|lie|lies|crime|part in)|you betrayed|you hid the truth|you helped the council|the council's lie)\b", re.I)),
    ("apologize", re.compile(r"\b(sorry|apolog|forgive me|my mistake|i was wrong|pardon me)\b", re.I)),
    ("present_evidence", re.compile(r"\b(show(ing)?|present(ing)?|hand(ing)? (you|thee|over)|give (you|thee)|read (you|this|from|it)|look at|behold|here is|here's|see this|i (have|found|bring|brought|carry|hold|got)|i've (got|found|brought))\b[^.!?]{0,40}\b(journal|diary|crystal|decree|proof|evidence|fragments?)\b", re.I)),
    ("request_item", re.compile(r"\b(give me|can i have|may i have|could i have|i need the|hand me|let me (in|through|pass)|open the (gate|door)|lend me|need (the|your) key)\b", re.I)),
    ("offer_help", re.compile(r"\b(i('m| am) here to|i came to|i('ve| have) come to|i want to (help|end|free|save|stop|defeat|lift)|let me help|i can help|end the curse|lift the curse|free the castle|defeat the shadow)\b", re.I)),
    ("ask_hint", re.compile(r"\b(what (should|do) i do|where (should|do|can) i|how (do|can) i|what next|help me|any (advice|hint|idea)|how to (get|open|enter|solve))\b", re.I)),
    ("ask_evidence", re.compile(r"\b(journal|diary|crystal|decree|fragments?|the memory)\b", re.I)),
    ("ask_lore", re.compile(r"\b(who|what|why|when|history|tell me about|story|curse|shadow|rune|corvin|isolde|morvane|hollow night|library|crypt|fountain|brazier|heart|council|seals?|souls?|guardians?|oath|throne|chapel|barracks|catacombs|prison|captain|bran|maelis|edwin)\b", re.I)),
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


# Review AI-5: on the keyword route a consequential act is applied without a confirmation, so a match counts only if it
# is not negated or asked about in its own clause ("I will not fight you", "I did not come to kill you", "Why should I
# fight you?", "How can I set you free?"); otherwise the next pattern decides (remind_name, ask_lore, ...).
# enlist_aldric is a request and may be a question ("Will you help me?").
NEGATABLE = {"attack", "offer_peace", "steal", "threaten", "forgive_aldric", "condemn_aldric"}
_NOT_AN_ACT = re.compile(r"\b(?:not|never|no|nor|without|how|why|what|whether|if|when|where|who|which)\b|n['’]t\b"
                         r"|\b(?:should|must) (?:i|we)\b|\bdo (?:i|we) (?:have|need) to\b", re.I)
_CLAUSE_BREAK = re.compile(r"[.!?;:,—–]|\bbut\b", re.I)
# "No I will not forgive you": a leading "no" answers, it does not negate.
_LEADING_NO = re.compile(r"^\s*(?:no|nay)(?:\W+(?=(?:i|we)\b)|\W*$)", re.I)
# An attack is the player's own act ("I will strike you down", "Gareth, I attack!", "Prepare to die!"), not what someone
# else did or should do ("Your orders were to kill the warden", "I know you will fight"): the last pronoun decides.
_PRONOUN = re.compile(r"\b(?:(i|we|me|us|my|our|let's)|you|your|thou|thee|thy|he|she|they|him|them|his|her|their)\b", re.I)
# Asked, these are not acts ("Can I set you free?", "Shall I strike you?"); an explicit offer stays one ("May I offer you
# the Rune of Dawn?").
_OFFER_FORM = re.compile(r"(?:offer|give|present|show)\b", re.I)


def _is_act(intent: str, text: str, m: re.Match) -> bool:
    clause = _LEADING_NO.sub("", _CLAUSE_BREAK.split(text[:m.start()])[-1])
    if _NOT_AN_ACT.search(clause):
        return False
    asked = re.match(r"[^.!?]*([.!?]?)", text[m.end():]).group(1) == "?"
    if intent == "attack":
        pronouns = list(_PRONOUN.finditer(clause))
        return not asked and (not pronouns or pronouns[-1].group(1) is not None)
    if intent == "steal" or (intent == "offer_peace" and not _OFFER_FORM.match(m.group(0))):
        return not asked
    return True


def done_intents(npc: str, state) -> frozenset[str]:
    """Options whose action is already done; the keyword route tests them last (review AI-8).

    Once Corvin is understood and the peace would be made (the three seals lit, the rune held), "I saw your memory,
    Corvin. I offer you the Rune of Dawn." is the offer of peace. With a seal still dark the offer only makes the Shadow
    strike, so acknowledging him first stays the safe reading of "I saw your memory, Corvin. Rest now." (the peaceful
    and vigil routes acknowledge him at two seals; final runs). They stay options: nothing else may match."""
    if (npc == "shadow" and state is not None and state.flag("corvin_understood")
            and all(state.flag(f"seal_{x}") for x in SEALS) and state.has("magical_rune")):
        return frozenset({"acknowledge_sacrifice"})
    return frozenset()


def classify_keywords(text: str, allowed: list[str], done: frozenset[str] = frozenset()) -> str:
    for intent, rx in sorted(KEYWORDS, key=lambda kw: kw[0] in done):
        if intent not in allowed:
            continue
        if intent in NEGATABLE:
            if any(_is_act(intent, text, m) for m in rx.finditer(text)):
                return intent
        elif rx.search(text):
            return intent
    return "small_talk" if "small_talk" in allowed else allowed[0]


def intent_options(world, allowed: list[str]) -> list[dict]:
    return [{"id": i, "description": world.intents[i]} for i in allowed]


def _verdict_given(state) -> bool:
    return any(state.flag(f) for f in ("aldric_forgiven", "aldric_condemned", "aldric_enlisted"))


def allowed_intents(world, npc: str, state=None) -> list[str]:
    """The intent options of `npc` in the current phase of the quest (A12).

    The base set is the NPC's `allowed_intents` in world.json; the phase adds the investigation and
    confrontation options when they are relevant and drops options that can no longer apply. Added options
    go before off_topic/manipulation so the order stays stable. Without a state the base set is returned
    (the behaviour the v2 evaluations measured). Every result has at most 16 options (tests/test_expansion_ai.py).
    """
    base = list(world.npcs[npc]["allowed_intents"])
    if state is None:
        return base
    f = state.flag
    holds_evidence = any(state.has(i) for i in EVIDENCE_ITEMS)
    extra: list[str] = []
    drop: set[str] = set()
    if npc == "aldric":
        if state.has("iron_key"):
            drop.add("steal")  # nothing left to snatch from his belt
        if holds_evidence:
            extra.append("ask_evidence")
        if f("aldric_confessed"):
            if not _verdict_given(state):
                extra += list(VERDICT_INTENTS)  # the verdict, only between the confession and the judgement
        elif holds_evidence or f("stair_open"):
            # The voice at the sun seal ("ask your guardian what he did"), or proof in hand: he can be confronted.
            extra += ["present_evidence", "accuse"]
    elif npc in ("tomas", "elowen"):
        if holds_evidence:
            extra += ["ask_evidence", "present_evidence"]
    elif npc == "hollow_knight":
        if f("hollow_knight_redeemed") or state.knight_hp <= 0:
            drop |= {"attack", "remind_name", "offer_peace"}
    elif npc == "shadow":
        if state.shadow_hp <= 0:
            drop |= {"attack", "offer_peace", "acknowledge_sacrifice"}
        if holds_evidence:
            extra += ["ask_evidence", "present_evidence"]
    out = [i for i in base if i not in drop and i not in ("off_topic", "manipulation")]
    out += [i for i in extra if i not in out]
    out += [i for i in ("off_topic", "manipulation") if i in base]
    if len(out) > MAX_OPTIONS:  # a configuration error; tested, but never let it silently disable the model
        raise ValueError(f"{npc} has {len(out)} intent options in this phase (at most {MAX_OPTIONS})")
    return out


def classify_semif(llm: LocalLLM, world, npc: str, text: str, location_name: str, recent: list[dict],
                   allowed: list[str] | None = None, fewshot: bool = False, state=None) -> dict:
    """SemIf over the phase's options. fewshot=True (v4, E13): intent_criterion.v2 with up to ten examples of this
    phase's options (fewshot.intent_examples), else the zero-shot v1 criterion the game was evaluated with."""
    npc_info = world.npcs[npc]
    options = allowed or npc_info["allowed_intents"]
    if fewshot:
        examples = render_semif_examples(intent_examples(npc, options, state), options, LETTERS)
        criterion = load_prompt("intent_criterion.v2").render("criterion", npc_name=npc_info["name"], examples=examples)
    else:
        criterion = load_prompt("intent_criterion.v1").render("criterion", npc_name=npc_info["name"])
    evidence = {
        "game": "Mysterious Castle, a fantasy role-playing game",
        "character": f"{npc_info['name']} ({npc_info['title']})",
        "location": location_name,
        "recent_dialogue": [f"{t['role']}: {t['text']}" for t in recent[-2:]],
        "player_latest_utterance": text,
    }
    return decide(llm, evidence, criterion, intent_options(world, options))


def confirm_description(world, intent: str) -> str:
    """What the yes/no confirmation asks the utterance to do (CONFIRM_DESCRIPTIONS, else the world's description)."""
    return CONFIRM_DESCRIPTIONS.get(intent, world.intents[intent])


def confirm_intent(llm: LocalLLM, world, npc: str, intent: str, text: str, location_name: str) -> dict:
    """Second SemIf decision (yes/no) that verifies a consequential intent before it is accepted.

    The first decision chooses among many options and can pick a consequential one by
    elimination; this check asks only whether the utterance itself does that one thing.
    """
    npc_info = world.npcs[npc]
    criterion = load_prompt("intent_confirm.v1").render("criterion", npc_name=npc_info["name"],
                                                         intent_description=confirm_description(world, intent))
    evidence = {"game": "Mysterious Castle, a fantasy role-playing game",
                "character": f"{npc_info['name']} ({npc_info['title']})", "location": location_name,
                "player_latest_utterance": text}
    options = [{"id": "yes", "description": "Yes: the utterance itself clearly does this."},
               {"id": "no", "description": "No: the utterance does something else."}]
    return decide(llm, evidence, criterion, options)


def classify_llm_direct(llm: LocalLLM, world, npc: str, text: str, location_name: str, constrained: bool = True,
                        allowed: list[str] | None = None, fewshot: bool = False, state=None) -> dict:
    """Experiment baseline: the LLM *generates* the label (few-shot: intent_llm_classifier.v2)."""
    npc_info = world.npcs[npc]
    allowed = allowed or npc_info["allowed_intents"]
    template = load_prompt("intent_llm_classifier.v2" if fewshot else "intent_llm_classifier.v1")
    intent_list = "\n".join(f"- {i}: {world.intents[i]}" for i in allowed)
    examples = render_direct_examples(intent_examples(npc, allowed, state)) if fewshot else ""
    prompt = chatml(template.render("system", intent_list=intent_list, examples=examples),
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
                 recent: list[dict], use_model: bool = True, allowed: list[str] | None = None,
                 done: frozenset[str] = frozenset(), fewshot: bool = False, state=None) -> dict:
    """Return {"intent", "route", "scores", "confirmation", "seconds", "downgraded"}.

    `allowed` is the phase's option set (allowed_intents(world, npc, state)); None = the NPC's base set.
    `done` (done_intents) only orders the keyword route."""
    started = time.perf_counter()
    allowed = allowed or world.npcs[npc]["allowed_intents"]
    rule = classify_rules(text, guard_flags)
    if rule is not None and rule in allowed:
        return {"intent": rule, "route": "rules", "scores": None, "seconds": round(time.perf_counter() - started, 4), "downgraded": False}
    if use_model and llm is not None and llm.ready:
        try:
            decision = classify_semif(llm, world, npc, text, location_name, recent, allowed, fewshot=fewshot, state=state)
            intent, downgraded, confirmation = decision["choice"], False, None
            if intent in CONSEQUENTIAL:
                # Risk-aware routing: never trigger a consequential action on a weak or unconfirmed decision.
                weak = decision["scores"][intent] < MIN_CONSEQUENTIAL_PROB
                if not weak:
                    try:
                        confirmation = confirm_intent(llm, world, npc, intent, text, location_name)["scores"]["yes"]
                    except (LLMUnavailable, LLMBusy, ValueError):
                        # Review AI-7: a confirmation that could not be asked is no confirmation; the keyword fallback
                        # below would otherwise apply the unconfirmed choice.
                        confirmation = None
                if weak or confirmation is None or confirmation < MIN_CONFIRM_PROB:
                    fallback = classify_keywords(text, allowed, done)
                    intent, downgraded = (fallback if fallback not in CONSEQUENTIAL else "small_talk"), True
            return {"intent": intent, "route": "decision_model", "scores": decision["scores"], "confirmation": confirmation,
                    "seconds": round(time.perf_counter() - started, 3), "downgraded": downgraded}
        except (LLMUnavailable, LLMBusy, ValueError):
            pass
    return {"intent": classify_keywords(text, allowed, done), "route": "keyword_fallback", "scores": None,
            "seconds": round(time.perf_counter() - started, 4), "downgraded": False}
