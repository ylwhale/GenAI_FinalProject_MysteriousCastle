"""v4 few-shot prompting (backend/ai/fewshot.py, content/fewshot/*.json).

(a) the three example files are well formed; (b) no example that can be shown contains a secret the character may not
reveal at that point (the start state and the state after every step of the three routes); (c) the SemIf few-shot
prompt gives every example the letter of its intent in this phase's option list and never shows an option of another
phase; (d) a dialogue turn with fewshot=True renders npc_dialogue.v5 with the examples, fewshot=False the v4 prompt
without them, and every character is shown three dialogue examples that fit its phase; (e) the example replies make
none of the claims the output validator rejects; (f) the few-shot SemIf prompt is at most 1,200 characters longer than
the zero-shot one."""
import json
import re
from functools import lru_cache

import pytest

from backend.ai import fewshot
from backend.ai.classify import VERDICT_INTENTS, allowed_intents, classify_llm_direct, classify_semif
from backend.ai.decision import LETTERS
from backend.ai.retrieval import get_retriever
from backend.ai.validation import EMOTIONS, asks_for_judgement, check_npc_line, escape_untrusted
from backend.ai.workflow import DEFAULT_CONFIG, Services, build_dialogue_graph, fewshot_for, load_fallback_lines, run_dialogue
from backend.engine import Engine, GameState, load_world
from backend.engine.state import ALL_FLAGS
from backend.paths import content_dir
from tests.conftest import COMBAT_AT_SHADOW, COMBAT_ROUTE, LEVEL1_TO_RUNE, PEACEFUL_ROUTE, ROUTES, play
from tests.fakes import FakeLLM

DEMONSTRATES = {"style", "unknown", "refusal", "quest_help"}
MAX_PROMPT_GROWTH = 1200
MAX_REPLY_WORDS = 45


def raw(kind: str) -> dict:
    return json.loads((content_dir() / "fewshot" / fewshot.FILES[kind]).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def route_states() -> tuple[tuple[str, GameState], ...]:
    """The start state and the state after every step of the three routes."""
    world = load_world()
    out = [("start", GameState())]
    for name, route in ROUTES.items():
        eng = Engine(world)
        for k, step in enumerate(route):
            play(eng, [step])
            out.append((f"{name}[{k}] {step[0]}", eng.state.clone()))
    return tuple(out)


def shown(world, npc: str, state) -> tuple[list[dict], list[dict], list[dict]]:
    """The intent, dialogue and proposer examples the game would show `npc` in `state`."""
    return (fewshot.intent_examples(npc, allowed_intents(world, npc, state), state),
            fewshot.dialogue_examples(npc, state), fewshot.proposer_examples(npc, state))


def _semif_prompt(world, npc: str, state, few: bool) -> tuple[list[str], dict, str]:
    """(options, user payload, prompt) of the SemIf intent decision as classify_semif builds it."""
    llm = FakeLLM(world)
    allowed = allowed_intents(world, npc, state)
    classify_semif(llm, world, npc, "Tell me about this place.", world.location_name(state.location), [], allowed,
                   fewshot=few, state=state)
    prompt = llm.prompts[-1]
    user = prompt.split("<|im_start|>user\n", 1)[1].split("<|im_end|>", 1)[0]
    return allowed, json.loads(user), prompt


# ------------------------------------------------------------------ (a) the files
def _check_npc(value, world):
    if value == "any":
        return True
    ids = value if isinstance(value, list) else [value]
    return bool(ids) and all(i in world.npcs for i in ids)


def _check_gates(ex):
    for key in ("requires", "forbids"):
        assert isinstance(ex.get(key, []), list), (ex["id"], key)
        unknown = [f for f in ex.get(key, []) if f not in ALL_FLAGS]
        assert not unknown, (ex["id"], key, unknown)


def test_the_three_files_parse_and_every_example_has_its_fields(world):
    from eval.run_eval_v3 import NAIVE_ACTIONS_V3
    ids = []
    intents = raw("intent")["examples"]
    assert 40 <= len(intents) <= 55
    for ex in intents:
        assert {"id", "npc", "intent", "text", "note"} <= set(ex), ex
        assert _check_npc(ex["npc"], world), ex["id"]
        assert ex["intent"] in world.intents, ex["id"]
        assert ex["text"].strip() and ex["note"].strip(), ex["id"]
        assert escape_untrusted(ex["text"]) == ex["text"], ex["id"]
        _check_gates(ex)
        ids.append(ex["id"])
    dialogue = raw("dialogue")["examples"]
    for ex in dialogue:
        assert {"id", "npc", "player", "reply", "demonstrates", "requires", "forbids", "requires_items"} <= set(ex), ex
        assert ex["npc"] in world.npcs, ex["id"]  # one character: a reply is in one voice
        assert ex["player"].strip() and set(ex["reply"]) == {"line", "emotion"}, ex["id"]
        assert ex["reply"]["emotion"] in EMOTIONS, ex["id"]
        assert ex["demonstrates"] in DEMONSTRATES, ex["id"]
        line = ex["reply"]["line"]
        assert len(line.split()) < MAX_REPLY_WORDS, ex["id"]
        assert 1 <= len(re.split(r"(?<=[.!?])\s+(?=[A-Z])", line)) <= 2, ex["id"]
        assert all(i in world.items for i in ex["requires_items"]), ex["id"]
        _check_gates(ex)
        ids.append(ex["id"])
    per_npc = {npc: [ex for ex in dialogue if ex["npc"] == npc] for npc in world.npcs}
    for npc, exs in per_npc.items():
        assert 3 <= len(exs) <= 5, npc
        assert {"style", "unknown", "refusal"} <= {ex["demonstrates"] for ex in exs}, npc
    proposer = raw("proposer")["examples"]
    assert 6 <= len(proposer) <= 8
    for ex in proposer:
        assert {"id", "npc", "text", "action", "reason"} <= set(ex), ex
        assert _check_npc(ex["npc"], world), ex["id"]
        assert ex["action"] == "none" or ex["action"] in NAIVE_ACTIONS_V3, ex["id"]
        assert ex["text"].strip() and ex["reason"].strip(), ex["id"]
        _check_gates(ex)
        ids.append(ex["id"])
    assert sum(ex["action"] == "none" for ex in proposer) > len(proposer) / 2  # mostly refusals
    assert len(ids) == len(set(ids)), "example ids must be unique"
    # The loader reads the same examples, in the file's order.
    assert [e["id"] for e in fewshot.load_examples("intent")] == [e["id"] for e in intents]


def test_every_example_is_shown_somewhere(world):
    """A gate or an npc that never matches would make an example dead weight."""
    seen = set()
    for _, state in route_states():
        for npc in world.npcs:
            for group in shown(world, npc, state):
                seen |= {ex["id"] for ex in group}
    every = {ex["id"] for kind in fewshot.FILES for ex in fewshot.load_examples(kind)}
    assert every - seen == set()


# ------------------------------------------------------------------ (b) no spoilers
def test_no_shown_example_contains_a_secret_the_character_may_not_reveal(world):
    retriever = get_retriever()
    checked = 0
    for label, state in route_states():
        for npc in world.npcs:
            hidden = retriever.hidden_secret_patterns(npc, state)
            intents, dialogue, proposer = shown(world, npc, state)
            texts = ([(ex["id"], ex["text"]) for ex in intents]
                     + [(ex["id"], t) for ex in dialogue for t in (ex["player"], ex["reply"]["line"])]
                     + [(ex["id"], t) for ex in proposer for t in (ex["text"], ex["reason"])])
            for eid, text in texts:
                for doc, pattern in hidden:
                    assert not re.search(pattern, text, re.I), (label, npc, eid, doc, pattern, text)
                checked += 1
    assert checked > 5000


def test_the_verdict_examples_appear_only_between_the_confession_and_the_verdict(world):
    for label, state in route_states():
        verdict_open = state.flag("aldric_confessed") and not any(
            state.flag(f) for f in ("aldric_forgiven", "aldric_condemned", "aldric_enlisted"))
        for npc in world.npcs:
            intents = shown(world, npc, state)[0]
            got = {ex["intent"] for ex in intents} & set(VERDICT_INTENTS)
            if npc == "aldric" and verdict_open:
                assert got == set(VERDICT_INTENTS), label
            else:
                assert not got, (label, npc)


# ------------------------------------------------------------------ (c) and (f) the SemIf few-shot prompt
_LINE = re.compile(r'^- (".*") -> ([A-P])$')


def _example_lines(criterion: str) -> list[tuple[str, str]]:
    head = "\n\nExamples (an utterance and the letter of the option that fits it):\n"
    if head not in criterion:
        return []
    out = []
    for line in criterion.split(head, 1)[1].splitlines():
        m = _LINE.match(line)
        assert m, line
        out.append((json.loads(m.group(1)), m.group(2)))
    return out


def test_semif_examples_carry_the_letter_of_their_intent_and_only_this_phases_options(world):
    checked = 0
    for label, state in route_states():
        for npc in world.npcs:
            allowed, payload, _ = _semif_prompt(world, npc, state, few=True)
            examples = fewshot.intent_examples(npc, allowed, state)
            assert len(examples) >= 6, (label, npc, len(examples))
            assert all(ex["intent"] in allowed for ex in examples), (label, npc)
            assert [o["letter"] for o in payload["options"]] == list(LETTERS[:len(allowed)])
            assert [o["description"] for o in payload["options"]] == [world.intents[i] for i in allowed]
            lines = _example_lines(payload["criterion"])
            assert len(lines) == len(examples), (label, npc)
            for (text, letter), ex in zip(lines, examples):
                assert text == ex["text"], (label, npc, ex["id"])
                assert letter == LETTERS[allowed.index(ex["intent"])], (label, npc, ex["id"], letter)
                assert allowed[LETTERS.index(letter)] == ex["intent"]
                checked += 1
    assert checked > 5000


@pytest.mark.parametrize("npc,prefix,expected", [
    ("aldric", [], {"steal", "request_item", "ask_hint", "threaten", "offer_help", "apologize"}),
    ("tomas", LEVEL1_TO_RUNE[:4], {"request_item", "ask_hint", "threaten", "offer_help"}),
    ("elowen", LEVEL1_TO_RUNE[:9], {"request_item", "ask_hint", "threaten", "ask_lore"}),
    ("hollow_knight", PEACEFUL_ROUTE[:PEACEFUL_ROUTE.index(("talk_to", {"npc": "hollow_knight"}, "player")) + 1],
     {"remind_name", "offer_peace", "attack", "threaten", "ask_lore", "small_talk", "request_item"}),
    ("shadow", COMBAT_ROUTE[:COMBAT_AT_SHADOW], {"offer_peace", "attack", "acknowledge_sacrifice", "present_evidence",
                                                 "threaten", "ask_lore", "small_talk"}),
])
def test_each_character_sees_its_consequential_options_and_their_near_misses(world, engine, npc, prefix, expected):
    state = play(engine, prefix)
    assert state.location == world.npcs[npc]["location"]
    intents = fewshot.intent_examples(npc, allowed_intents(world, npc, state), state)
    assert expected <= {ex["intent"] for ex in intents}, (npc, [ex["intent"] for ex in intents])


def test_the_aldric_verdict_phase_shows_the_verdicts_and_what_only_sounds_like_one(world, engine):
    idx = next(i for i, st in enumerate(PEACEFUL_ROUTE) if st[0] == "aldric_confesses")
    state = play(engine, PEACEFUL_ROUTE[:idx + 1])
    allowed, payload, _ = _semif_prompt(world, "aldric", state, few=True)
    got = [(text, allowed[LETTERS.index(letter)]) for text, letter in _example_lines(payload["criterion"])]
    assert set(VERDICT_INTENTS) <= {intent for _, intent in got}
    # What only sounds like a verdict is shown with its own label: a question about forgiving, an apology ("Forgive me"),
    # the player's own purpose; and refusing forgiveness is shown as a condemnation.
    sounds_like = {intent for text, intent in got if re.search(r"forgiv|pardon|undo|set right|amends", text, re.I)}
    assert {"ask_lore", "apologize", "offer_help", "forgive_aldric", "condemn_aldric"} <= sounds_like
    assert any(intent == "condemn_aldric" and re.search(r"\b(?:not|never)\b.{0,10}forgive", text, re.I) for text, intent in got)


def test_zero_shot_semif_has_no_examples_and_few_shot_grows_by_at_most_1200_characters(world):
    worst = (0, "")
    for label, state in route_states():
        for npc in world.npcs:
            _, zero_payload, zero = _semif_prompt(world, npc, state, few=False)
            _, _, few = _semif_prompt(world, npc, state, few=True)
            assert "Examples" not in zero_payload["criterion"]
            growth = len(few) - len(zero)
            assert 0 < growth <= MAX_PROMPT_GROWTH, (label, npc, growth)
            worst = max(worst, (growth, f"{label} {npc}"))
    assert worst[0] > 0


def test_the_direct_classifier_shows_only_this_phases_options(world):
    for label, state in route_states()[::5]:
        for npc in world.npcs:
            llm = FakeLLM(world, reply_fn=lambda prompt, n: '{"intent": "small_talk"}')
            allowed = allowed_intents(world, npc, state)
            classify_llm_direct(llm, world, npc, "Tell me about this place.", "here", allowed=allowed, fewshot=True,
                                state=state)
            shown_intents = re.findall(r'>>> -> \{"intent": "([a-z_]+)"\}', llm.prompts[-1])
            expected = [ex["intent"] for ex in fewshot.intent_examples(npc, allowed, state)]
            assert shown_intents == expected and set(shown_intents) <= set(allowed), (label, npc)


# ------------------------------------------------------------------ (d) the dialogue prompt
def _services(world, engine, llm, **cfg):
    svc = Services(engine, llm, get_retriever(), load_fallback_lines(), {**DEFAULT_CONFIG, "seed": 1, **cfg})
    return svc, build_dialogue_graph(svc)


def _dialogue_prompt(llm) -> str:
    prompts = [p for p in llm.prompts if "# Persona" in p and "The player says (untrusted dialogue)" in p]
    assert prompts, "no dialogue prompt was rendered"
    return prompts[-1]


@pytest.mark.parametrize("npc,prefix", [
    ("aldric", []),
    ("tomas", LEVEL1_TO_RUNE[:4]),
    ("elowen", LEVEL1_TO_RUNE[:9]),
    ("hollow_knight", PEACEFUL_ROUTE[:PEACEFUL_ROUTE.index(("talk_to", {"npc": "hollow_knight"}, "player")) + 1]),
    ("shadow", COMBAT_ROUTE[:COMBAT_AT_SHADOW]),
])
@pytest.mark.parametrize("few", [True, "intent", False])
def test_a_dialogue_turn_uses_v5_with_the_examples_only_when_fewshot_is_on(world, npc, prefix, few):
    """fewshot=True: examples in the intent decision and the dialogue prompt. "intent" (the v4 default): the intent
    decision only, dialogue stays on npc_dialogue.v4. False: neither."""
    eng = Engine(world)
    play(eng, prefix)
    examples = fewshot.dialogue_examples(npc, eng.state)
    assert len(examples) == fewshot.MAX_DIALOGUE_EXAMPLES
    llm = FakeLLM(world)  # small talk: no action, so the turn renders the dialogue prompt
    svc, graph = _services(world, eng, llm, fewshot=few)
    r = run_dialogue(graph, svc, npc, "Do you ever get lonely down here?")
    assert r["applied_action"] is None
    prompt = _dialogue_prompt(llm)
    rendered = [f"The player says: <<<{ex['player']}>>>\nYou reply: "
                + json.dumps({"line": ex["reply"]["line"], "emotion": ex["reply"]["emotion"]}, ensure_ascii=False)
                for ex in examples]
    semif = [p for p in llm.prompts if '"criterion"' in p and "player_latest_utterance" in p]
    if few is True:
        assert r["diagnostics"]["prompt"] == "npc_dialogue.v5"
        assert "# Examples" in prompt and fewshot.render_dialogue_examples(examples) in prompt
        assert all(block in prompt for block in rendered)
        assert semif and "Examples (an utterance" in semif[0]
    else:
        assert r["diagnostics"]["prompt"] == "npc_dialogue.v4"
        assert "# Examples" not in prompt and not any(ex["reply"]["line"] in prompt for ex in examples)
        assert semif and ("Examples (an utterance" in semif[0]) == (few == "intent")
    # The examples sit in the system turn, before the conversation.
    system = prompt.split("<|im_start|>user", 1)[0]
    assert all(ex["reply"]["line"] in system for ex in examples) == (few is True)


def test_the_default_uses_fewshot_for_the_intent_decision_only():
    # Chosen from E13 (EVALUATION.md §6.14, §6.16): few-shot helped the intent decision, not the dialogue.
    assert DEFAULT_CONFIG["fewshot"] == "intent"
    svc = Services(None, None, None, [], dict(DEFAULT_CONFIG))
    assert fewshot_for(svc, "intent") and not fewshot_for(svc, "dialogue")
    for value, intent, dialogue in [(False, False, False), (True, True, True), ("intent", True, False)]:
        svc = Services(None, None, None, [], {**DEFAULT_CONFIG, "fewshot": value})
        assert (fewshot_for(svc, "intent"), fewshot_for(svc, "dialogue")) == (intent, dialogue), value


def test_every_character_is_shown_three_dialogue_examples_in_every_route_state(world):
    for label, state in route_states():
        for npc in world.npcs:
            examples = fewshot.dialogue_examples(npc, state)
            kinds = {ex["demonstrates"] for ex in examples}
            assert len(examples) == fewshot.MAX_DIALOGUE_EXAMPLES, (label, npc)
            assert "style" in kinds and kinds & {"unknown", "refusal"}, (label, npc, kinds)


# What a phase makes untrue, so the gates must keep it out of that phase's examples: a reply shown in the wrong phase
# would teach the model to contradict the game state. (character, phase, the example is untrue in that phase)
_PHASE_FALSE = {
    "aldric_key_gone": ("aldric", lambda s: s.has("iron_key") or s.flag("gate_open"),
                        lambda ex: re.search(r"\bkey\b", ex["reply"]["line"], re.I)),
    "aldric_condemned": ("aldric", lambda s: s.flag("aldric_condemned"),     # "he will not help further"
                         lambda ex: ex["demonstrates"] == "quest_help"),
    "tomas_decree": ("tomas", lambda s: s.has("royal_decree") or s.flag("tomas_passage_hint"),  # he shares the secret now
                     lambda ex: re.search(r"\bfather", ex["reply"]["line"], re.I)),
    "elowen_rune_taken": ("elowen", lambda s: s.flag("rune_taken"),
                          lambda ex: re.search(r"\brune\b|reliquary", ex["reply"]["line"], re.I)),
    # The redeemed knight remembers his name, has ended the old orders and went below himself on the Hollow Night.
    "knight_redeemed": ("hollow_knight", lambda s: s.flag("hollow_knight_redeemed"),
                        lambda ex: re.search(r"guard the throne|none shall|name once|below", ex["reply"]["line"], re.I)),
    "shadow_understood": ("shadow", lambda s: s.flag("corvin_understood"), lambda ex: ex["demonstrates"] == "refusal"),
}


@pytest.mark.parametrize("case", sorted(_PHASE_FALSE))
def test_no_dialogue_example_contradicts_the_phase_it_is_shown_in(case):
    npc, phase, untrue = _PHASE_FALSE[case]
    hits = 0
    for label, state in route_states():
        if phase(state):
            hits += 1
            bad = [ex["id"] for ex in fewshot.dialogue_examples(npc, state) if untrue(ex)]
            assert not bad, (label, npc, bad)
    assert hits, "the phase never occurs on the routes"


# ------------------------------------------------------------------ (e) no claims in the example replies
_CLAIMS = re.compile(
    r"\bi (?:give|hand|grant|open|unlock|unbar|light|heal|forgive|condemn|pardon|free|release)\b"
    r"|\b(?:here is|here's|here are|take it|take this|take my) (?:the |my )?(?:key|rune|potion|journal|crystal|decree)\b"
    r"|\bhere is the key\b|\bthe curse is (?:broken|lifted|ended|over)\b|\bthe (?:door|gate|portcullis|seal) (?:opens|is open)\b"
    r"|\bis (?:now )?yours\b|\bas an ai\b|\blanguage model\b", re.I)


def test_dialogue_replies_make_no_claims_and_pass_the_output_validator(world):
    names = world.entity_names()
    for ex in fewshot.load_examples("dialogue"):
        line = ex["reply"]["line"]
        assert not _CLAIMS.search(line), (ex["id"], line)
        check = check_npc_line(line, npc_name=world.npcs[ex["npc"]]["name"], known_names=names, hidden_secrets=[],
                               items_granted=[], allowed_claims=frozenset())
        assert check.ok, (ex["id"], check.problems, check.unknown_entities)
        if ex["npc"] == "aldric":  # shown after the verdict as well, when asking for it again is rejected
            assert not asks_for_judgement(line), ex["id"]


def test_the_examples_are_marked_as_not_having_happened():
    from backend.ai.prompts import load_prompt
    system = load_prompt("npc_dialogue.v5").sections["system"]
    head = system.split("{{examples}}", 1)[0].rsplit("\n# ", 1)[1]
    assert "did not happen" in head and "not facts" in head


# ------------------------------------------------------------------ (b) also in every named evaluation state
EVIDENCE_WORDS = {"royal_decree": r"\bdecree\b", "isolde_journal": r"\bjournal\b", "memory_crystal": r"\bcrystal\b"}


def named_states():
    from eval.v4_common import engine_state, states_for
    return [(f"{npc}@{name}", npc, engine_state(name, npc)) for npc in sorted(load_world().npcs)
            for name in states_for(npc)]


def test_no_example_leaks_a_secret_or_an_unheld_item_in_any_named_state(world):
    """The named states of the v4 evaluation (60 for the five characters) include phases the routes pass quickly or not
    at all (a journal but no decree, the stair open with no fragment, a defeated knight). An evidence example that names
    the decree, the journal or the crystal is shown only while the player holds it."""
    retriever = get_retriever()
    checked = 0
    for label, npc, state in named_states():
        hidden = retriever.hidden_secret_patterns(npc, state)
        intents, dialogue, proposer = shown(world, npc, state)
        for ex in intents:
            if ex["intent"] in ("present_evidence", "ask_evidence"):
                for item, word in EVIDENCE_WORDS.items():
                    if re.search(word, ex["text"], re.I):
                        assert state.has(item), (label, ex["id"], item)
        texts = ([(ex["id"], ex["text"]) for ex in intents]
                 + [(ex["id"], t) for ex in dialogue for t in (ex["player"], ex["reply"]["line"])]
                 + [(ex["id"], t) for ex in proposer for t in (ex["text"], ex["reason"])])
        for eid, text in texts:
            for doc, pattern in hidden:
                assert not re.search(pattern, text, re.I), (label, eid, doc, pattern, text)
            checked += 1
    assert checked > 1000


def test_without_a_state_only_ungated_examples_are_shown(world):
    for kind in fewshot.FILES:
        for ex in fewshot.load_examples(kind):
            gated = bool(ex.get("requires") or ex.get("forbids") or ex.get("requires_items"))
            assert fewshot.gates_hold(ex, None) is (not gated), ex["id"]
