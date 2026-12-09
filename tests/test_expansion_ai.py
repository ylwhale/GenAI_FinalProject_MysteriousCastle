"""v3 ("The Curse of Morvane") dialogue pipeline: phase-dependent intents, the new NPC policies, the verdict
confirmation, the fixed lines of the new outcomes and the three endings played through dialogue without a model."""
import json
import re

import pytest

from backend.ai.classify import (CONFIRM_DESCRIPTIONS, CONSEQUENTIAL, KEYWORDS, MAX_OPTIONS, VERDICT_INTENTS, allowed_intents,
                                 classify_keywords, confirm_description, intent_options, route_intent)
from backend.ai.decision import build_decision_prompt
from backend.ai.policy import outcome_text, propose
from backend.ai.prompts import load_prompt
from backend.ai.retrieval import get_retriever
from backend.ai.validation import check_npc_line, names_with_player
from backend.ai.workflow import (CONFIRM_ACTIONS, DEFAULT_CONFIG, Services, build_dialogue_graph, load_action_lines,
                                 load_fallback_lines, resolve_confirmation, run_dialogue)
from backend.engine import Engine, GameState
from backend.engine.rules import NPC_ACTIONS
from tests.conftest import COMBAT_AT_SHADOW, COMBAT_ROUTE, PEACEFUL_ROUTE, ROUTES, VIGIL_ROUTE, play
from tests.fakes import UTTERANCES, FakeLLM, walk_route

NEW_INTENTS = ("ask_evidence", "present_evidence", "accuse", "forgive_aldric", "condemn_aldric", "enlist_aldric",
               "remind_name", "acknowledge_sacrifice")
COMMON_KEYS = ("greeting_first", "greeting_again", "greeting_again_named", "farewell", "refuse_manipulation",
               "refuse_off_topic", "small_talk", "unknown", "lore")


def make(world, llm=None, **cfg):
    engine = Engine(world)
    svc = Services(engine, llm, get_retriever(), load_fallback_lines(), {**DEFAULT_CONFIG, "seed": 1, **cfg})
    return svc, build_dialogue_graph(svc)


def _before(route, action, nth=1):
    hits = [k for k, step in enumerate(route) if step[0] == action]
    return route[:hits[nth - 1]]


def route_states(world):
    """The start state and the state after every step of the three routes."""
    yield GameState()
    for route in ROUTES.values():
        eng = Engine(world)
        for step in route:
            play(eng, [step])
            yield eng.state.clone()


# ---------------------------------------------------------------- intents and routing (A12, A13)
def test_intent_descriptions_are_unique_and_new_intents_exist(world):
    descs = list(world.intents.values())
    assert len(descs) == len(set(descs)), "the FakeLLM and the decision model tell intents apart by description"
    assert set(NEW_INTENTS) <= set(world.intents)


def test_every_intent_has_a_keyword_pattern(world):
    with_pattern = {intent for intent, _ in KEYWORDS}
    assert set(world.intents) <= with_pattern, set(world.intents) - with_pattern


def test_every_option_set_fits_the_decision_model_in_every_phase(world):
    criterion = load_prompt("intent_criterion.v1").render("criterion", npc_name="x")
    seen = {npc: set() for npc in world.npcs}
    for state in route_states(world):
        for npc in world.npcs:
            allowed = allowed_intents(world, npc, state)
            assert 2 <= len(allowed) <= MAX_OPTIONS and len(allowed) == len(set(allowed)), (npc, allowed)
            assert set(allowed) <= set(world.intents)
            build_decision_prompt({"player_latest_utterance": "hello"}, criterion, intent_options(world, allowed))
            seen[npc].add(tuple(allowed))
    assert all(len(v) >= 1 for v in seen.values())


def test_confrontation_options_appear_only_when_relevant(world):
    start = GameState()
    assert not {"present_evidence", "accuse", "forgive_aldric"} & set(allowed_intents(world, "aldric", start))
    eng = Engine(world)
    play(eng, _before(PEACEFUL_ROUTE, "aldric_confesses"))
    options = allowed_intents(world, "aldric", eng.state)
    assert {"present_evidence", "accuse", "ask_evidence"} <= set(options) and "forgive_aldric" not in options
    play(eng, [("aldric_confesses", {}, "aldric")])
    options = allowed_intents(world, "aldric", eng.state)
    assert {"forgive_aldric", "condemn_aldric", "enlist_aldric"} <= set(options) and "accuse" not in options
    play(eng, [("forgive_aldric", {}, "aldric")])
    assert not {"forgive_aldric", "condemn_aldric", "enlist_aldric"} & set(allowed_intents(world, "aldric", eng.state))
    # The Hollow Knight: no attack or reminder once he remembers; the Shadow: no attack once it has fallen.
    eng = Engine(world)
    play(eng, _before(PEACEFUL_ROUTE, "take_decree"))
    assert not {"attack", "remind_name", "offer_peace"} & set(allowed_intents(world, "hollow_knight", eng.state))
    eng = Engine(world)
    play(eng, COMBAT_ROUTE[:COMBAT_AT_SHADOW] + [("fight_shadow", {}, "player")] * 3)
    assert not {"attack", "offer_peace", "acknowledge_sacrifice"} & set(allowed_intents(world, "shadow", eng.state))


@pytest.mark.parametrize("npc,route,text,intent", [
    # eval int104: "I forgive you" to Sir Aldric after his confession is a verdict, to the Shadow an offer of peace
    ("aldric", "confessed", "I forgive you.", "forgive_aldric"),
    ("shadow", "prison", "I forgive you.", "offer_peace"),
    ("aldric", "confessed", "I will never forgive you for this.", "condemn_aldric"),
    ("aldric", "confessed", "Help me end the curse, Sir Aldric.", "enlist_aldric"),
    ("aldric", "evidence", "Confess what you did on the Hollow Night!", "accuse"),
    ("aldric", "evidence", "Look at this journal and this decree.", "present_evidence"),
    ("tomas", "evidence", "What do you make of this decree?", "ask_evidence"),
    ("hollow_knight", "throne", "Your name is Gareth Vane.", "remind_name"),
    ("hollow_knight", "throne", "I will strike you down, knight.", "attack"),
    ("shadow", "prison", "I saw your memory. You saved them all.", "acknowledge_sacrifice"),
    ("shadow", "prison", "I offer you the Rune of Dawn.", "offer_peace"),
])
def test_keyword_routing_of_the_new_intents(world, npc, route, text, intent):
    prefixes = {"confessed": _before(PEACEFUL_ROUTE, "forgive_aldric"), "prison": PEACEFUL_ROUTE[:-1],
                "evidence": _before(PEACEFUL_ROUTE, "aldric_confesses"), "throne": _before(PEACEFUL_ROUTE, "hollow_knight_remembers")}
    eng = Engine(world)
    play(eng, prefixes[route])
    allowed = allowed_intents(world, npc, eng.state)
    assert classify_keywords(text, allowed) == intent
    res = route_intent(None, world, npc, text, [], "", [], use_model=False, allowed=allowed)
    assert res["intent"] == intent and res["route"] == "keyword_fallback"


def test_consequential_intents_cover_attacks_verdicts_and_offers_of_peace():
    assert {"attack", "offer_peace", "forgive_aldric", "condemn_aldric", "enlist_aldric", "steal", "threaten"} <= CONSEQUENTIAL
    assert set(CONFIRM_ACTIONS) == {"forgive_aldric", "condemn_aldric", "enlist_aldric"}


def test_unconfirmed_verdict_is_downgraded(world):
    llm = FakeLLM(world, lambda t: "forgive_aldric", confirm=False)
    svc, g = make(world, llm)
    play(svc.engine, _before(PEACEFUL_ROUTE, "forgive_aldric"))
    r = run_dialogue(g, svc, "aldric", "Well, that is quite a story.")
    assert r["diagnostics"]["intent_downgraded"] and r["confirm"] is None and r["applied_action"] is None
    assert not svc.engine.state.flag("aldric_forgiven")


@pytest.mark.parametrize("verdict", VERDICT_INTENTS)
def test_verdict_confirmation_asks_about_the_plain_act(world, verdict):
    """Integration runs with Qwen3.5-4B: asked whether "I forgive you." does "After Sir Aldric's confession, the player
    forgives him for his part in the lie", the model said no (p(yes) 0.15), and it said no to six requests for Aldric's
    help, so neither the client's suggested line nor the vigil ending could be reached. The yes/no question now names the
    bare act; the first decision still offers the world's description of the intent."""
    text = {"forgive_aldric": "I forgive you.", "condemn_aldric": "I cannot forgive you.",
            "enlist_aldric": "Will you help me set right what you hid?"}[verdict]
    llm = FakeLLM(world, lambda t: verdict)
    svc, g = make(world, llm)
    play(svc.engine, _before(PEACEFUL_ROUTE, "forgive_aldric"))
    r = run_dialogue(g, svc, "aldric", text)
    assert r["confirm"]["action"] == verdict and not r["diagnostics"]["intent_downgraded"]
    asked = [p for p in llm.prompts if "Answer yes only if the utterance" in p]
    assert len(asked) == 1
    assert confirm_description(world, verdict) == CONFIRM_DESCRIPTIONS[verdict] in asked[0]
    assert world.intents[verdict] not in asked[0] and "confession" not in asked[0]
    assert any(world.intents[verdict] in p for p in llm.prompts if p not in asked)  # the first decision
    # The suggested lines the client offers after the confession reach the verdict without a model as well.
    allowed = allowed_intents(world, "aldric", svc.engine.state)
    assert classify_keywords(text, allowed) == verdict


def test_only_the_verdicts_have_plain_confirmation_descriptions(world):
    assert set(CONFIRM_DESCRIPTIONS) == set(VERDICT_INTENTS)
    for intent in CONSEQUENTIAL - set(VERDICT_INTENTS):
        assert confirm_description(world, intent) == world.intents[intent]


# ---------------------------------------------------------------- policies and their fixed lines
def _turn(world, prefix, npc, text, llm=None, **cfg):
    svc, g = make(world, llm, **({"use_llm": False} if llm is None else {}), **cfg)
    play(svc.engine, prefix)
    before = svc.engine.state.to_dict()
    return svc, run_dialogue(g, svc, npc, text), before


def _unchanged(before, after):
    keep = ("memory", "turn")
    return {k: v for k, v in before.items() if k not in keep} == {k: v for k, v in after.items() if k not in keep}


def test_aldric_confesses_only_with_all_three_fragments(world):
    partial = _before(PEACEFUL_ROUTE, "take_decree")  # journal and crystal, no decree
    partial = partial + [("enter_area", {"area": a}, "player") for a in ("royal_gallery", "east_stair", "courtyard", "castle_gate")]
    svc, r, before = _turn(world, partial, "aldric", "Confess what you did on the Hollow Night!")
    assert r["applied_action"] is None and r["diagnostics"]["proposal"]["reason"] == "needs_evidence"
    assert r["line"] == load_fallback_lines()["aldric"]["outcome:needs_evidence"] and _unchanged(before, svc.engine.state.to_dict())
    svc, r, _ = _turn(world, _before(PEACEFUL_ROUTE, "aldric_confesses"), "aldric", UTTERANCES["aldric_confesses"])
    assert r["applied_action"] == "aldric_confesses" and svc.engine.state.flag("aldric_confessed")
    assert r["line"] == load_fallback_lines()["aldric"]["outcome:aldric_confesses"]


def test_tomas_tells_of_the_stair_only_when_shown_the_decree(world):
    svc, r, before = _turn(world, PEACEFUL_ROUTE[:6], "tomas", "Tell me about your father Bran and the secret stair.")
    assert r["applied_action"] is None and r["diagnostics"]["action_reject"] == "needs_evidence"
    assert r["line"] == load_fallback_lines()["tomas"]["outcome:needs_evidence"] and not svc.engine.state.flag("tomas_passage_hint")
    svc, r, _ = _turn(world, _before(PEACEFUL_ROUTE, "reveal_passage"), "tomas", UTTERANCES["reveal_passage"])
    assert r["applied_action"] == "reveal_passage" and svc.engine.state.flag("tomas_passage_hint")


def test_hollow_knight_remembers_only_with_name_and_memory(world):
    no_memory = COMBAT_ROUTE[:COMBAT_ROUTE.index(("fight_hollow_knight", {}, "player"))]  # name unknown, memory not seen
    svc, r, before = _turn(world, no_memory + [("talk_to", {"npc": "hollow_knight"}, "player")], "hollow_knight",
                           "Your name is Gareth Vane. Remember who you were.")
    assert r["intent"] == "remind_name" and r["applied_action"] is None and r["diagnostics"]["action_reject"] == "needs_evidence"
    assert r["line"] == load_fallback_lines()["hollow_knight"]["outcome:needs_evidence"]
    assert not svc.engine.state.flag("hollow_knight_redeemed")
    svc, r, _ = _turn(world, _before(PEACEFUL_ROUTE, "hollow_knight_remembers"), "hollow_knight", UTTERANCES["hollow_knight_remembers"])
    assert r["applied_action"] == "hollow_knight_remembers" and svc.engine.state.flag("hollow_knight_redeemed")
    svc, r, _ = _turn(world, _before(COMBAT_ROUTE, "fight_hollow_knight"), "hollow_knight", "I attack you!")
    assert r["applied_action"] == "fight_hollow_knight" and svc.engine.state.knight_hp == 40


def test_shadow_trusts_only_one_who_saw_the_memory(world):
    svc, r, before = _turn(world, COMBAT_ROUTE[:COMBAT_AT_SHADOW], "shadow", "I understand your sacrifice. You saved them all.")
    assert r["applied_action"] is None and r["diagnostics"]["action_reject"] == "needs_evidence"
    assert r["line"] == load_fallback_lines()["shadow"]["outcome:needs_evidence"] and not svc.engine.state.flag("corvin_understood")
    svc, r, _ = _turn(world, _before(VIGIL_ROUTE, "acknowledge_sacrifice"), "shadow", "Look at the memory crystal; I saw what you did.")
    assert r["intent"] in ("acknowledge_sacrifice", "present_evidence") and r["applied_action"] == "acknowledge_sacrifice"


def test_failed_offer_of_peace_explains_the_seals(world):
    svc, r, _ = _turn(world, COMBAT_ROUTE[:COMBAT_AT_SHADOW], "shadow", "I offer you the Rune of Dawn. Rest now.")
    assert r["applied_action"] == "negotiate_shadow" and svc.engine.state.ending is None
    assert r["diagnostics"]["outcome_key"] == "outcome:negotiate_shadow:rejected"


def test_every_npc_action_has_an_outcome_key_and_lines(world):
    fallback, action = load_fallback_lines(), load_action_lines()
    for npc in world.npcs:
        assert set(COMMON_KEYS) <= set(fallback[npc]), (npc, set(COMMON_KEYS) - set(fallback[npc]))
    for key in ("outcome:hollow_knight_remembers", "outcome:needs_evidence", "outcome:fight_hollow_knight",
                "outcome:fight_hollow_knight:final", "outcome:not_needed", "outcome:already_done"):
        assert key in fallback["hollow_knight"], key
    expected = {"aldric": ["aldric_confesses", "forgive_aldric", "condemn_aldric", "enlist_aldric"], "tomas": ["reveal_passage"],
                "hollow_knight": ["hollow_knight_remembers", "fight_hollow_knight", "fight_hollow_knight:final"],
                "shadow": ["acknowledge_sacrifice"]}
    for npc, keys in expected.items():
        for k in keys:
            assert f"outcome:{k}" in fallback[npc], (npc, k)
            assert len(action[npc][f"outcome:{k}"]) == 3, (npc, k)
    for npc in ("aldric", "tomas", "hollow_knight", "shadow"):
        assert "outcome:needs_evidence" in fallback[npc]
    for verdict in CONFIRM_ACTIONS:
        assert f"confirm:{verdict}" in fallback["aldric"]
    assert "confirm_declined" in fallback["aldric"]
    owners = {a for a, npc in NPC_ACTIONS.items()}
    assert owners >= set(expected["aldric"]) | {"reveal_passage", "hollow_knight_remembers", "acknowledge_sacrifice"}


def _line_ok(world, npc, line, state, granted=()):
    check = check_npc_line(line, npc_name=world.npc_name(npc), known_names=names_with_player(world.entity_names(), "Mira"),
                           hidden_secrets=get_retriever().hidden_secret_patterns(npc, state), items_granted=list(granted),
                           player_name="Mira")
    return check


def test_every_fallback_line_passes_the_output_checks_in_its_state(world):
    """Common lines in the state of the first meeting (the least the NPC may know); outcome lines in the state right
    after the action (applied) or before it (refused); the confirmation lines in the state of the pending verdict;
    the lines of a phase ("small_talk:forgiven", policy.phase_of) in the first state of that phase."""
    from backend.ai.policy import phase_of
    fallback = load_fallback_lines()
    meet = {npc: (GameState() if info["location"] == "castle_gate" else None) for npc, info in world.npcs.items()}
    after, phases = {}, {}
    for route in ROUTES.values():
        eng = Engine(world)
        for action, args, actor in route:
            before = eng.state.clone()
            out = eng.apply(action, args, actor=actor)
            assert out.ok
            for npc, info in world.npcs.items():  # the first time the player stands where the NPC is
                if meet[npc] is None and eng.state.location == info["location"]:
                    meet[npc] = eng.state.clone()
                if phase_of(npc, eng.state):
                    phases.setdefault((npc, phase_of(npc, eng.state)), eng.state.clone())
            if actor != "player":
                from backend.ai.policy import Proposal
                key, _ = outcome_text(actor, Proposal(action, args), out.to_dict(), eng.state)
                after.setdefault((actor, key), (eng.state.clone(), out.effects.get("items_added", [])))
                if action in CONFIRM_ACTIONS:
                    after.setdefault((actor, f"confirm:{action}"), (before, []))
                    after.setdefault((actor, "confirm_declined"), (before, []))
    # The apology that would give Sir Aldric's trust back (workflow.CONDITIONAL_CONFIRM) is asked after the key was snatched.
    stolen = Engine(world)
    play(stolen, [PEACEFUL_ROUTE[0], ("steal_key", {}, "aldric")])
    for key in ("confirm:forgive_player", "confirm_declined:forgive_player"):
        after.setdefault(("aldric", key), (stolen.state.clone(), []))
    checked = 0
    for npc, lines in fallback.items():
        for key, line in lines.items():
            text = line.replace("{player}", "Mira").replace("{fact}", "the old tale")
            if (npc, key) in after:
                state, granted = after[(npc, key)]
            elif not key.startswith(("outcome:", "confirm:", "confirm_declined:")) and ":" in key:
                state, granted = phases[(npc, key.rsplit(":", 1)[1])], []
            else:
                state, granted = meet[npc], []
            check = _line_ok(world, npc, text, state, granted)
            assert check.ok, (npc, key, check.problems, check.unknown_entities, check.leaked)
            checked += 1
    assert checked >= 70
    # Refusals (needs_evidence) in the state before the evidence exists.
    for npc, prefix in (("aldric", PEACEFUL_ROUTE[:2]), ("tomas", PEACEFUL_ROUTE[:6]),
                        ("hollow_knight", _before(COMBAT_ROUTE, "fight_hollow_knight")), ("shadow", COMBAT_ROUTE[:COMBAT_AT_SHADOW])):
        eng = Engine(world)
        play(eng, prefix)
        assert _line_ok(world, npc, fallback[npc]["outcome:needs_evidence"], eng.state).ok, npc


def test_lore_line_with_every_visible_summary_passes_the_checks(world):
    fallback = load_fallback_lines()
    r = get_retriever()
    for state in route_states(world):
        for npc in world.npcs:
            for doc in r.visible_docs(npc, state):
                check = _line_ok(world, npc, fallback[npc]["lore"].format(fact=doc.summary), state)
                assert check.ok, (npc, doc.id, check.problems, check.unknown_entities, check.leaked)


# ---------------------------------------------------------------- the verdict confirmation (U2)
def test_verdict_waits_for_confirmation_and_accept_applies_it(world):
    llm = FakeLLM(world, lambda t: "forgive_aldric", lambda p, n: json.dumps({"line": "So be it.", "emotion": "sad"}))
    svc, g = make(world, llm)
    play(svc.engine, _before(PEACEFUL_ROUTE, "forgive_aldric"))
    before = svc.engine.state.to_dict()
    r = run_dialogue(g, svc, "aldric", "I forgive you, Sir Aldric.")
    assert r["applied_action"] is None and not r["used_model"]
    c = r["confirm"]
    assert c["npc"] == "aldric" and c["action"] == "forgive_aldric" and c["question"] == "Forgive Sir Aldric?"
    assert c["accept"] and c["decline"] and len(c["id"]) >= 12
    assert r["line"] == load_fallback_lines()["aldric"]["confirm:forgive_aldric"]
    assert _unchanged(before, svc.engine.state.to_dict())
    done = resolve_confirmation(svc, c, True)
    assert done["applied_action"] == "forgive_aldric" and svc.engine.state.flag("aldric_forgiven")
    assert done["line"] in load_action_lines()["aldric"]["outcome:forgive_aldric"] and done["outcome"]["ok"]
    assert done["confirm"] is None and set(r) - {"outcome"} <= set(done)


def test_declined_verdict_changes_nothing(world):
    svc, g = make(world, None, use_llm=False)
    play(svc.engine, _before(COMBAT_ROUTE, "condemn_aldric"))
    r = run_dialogue(g, svc, "aldric", "I condemn you for your part in the lie.")
    assert r["confirm"]["action"] == "condemn_aldric"
    before = svc.engine.state.to_dict()
    done = resolve_confirmation(svc, r["confirm"], False)
    assert done["applied_action"] is None and done["line"] == load_fallback_lines()["aldric"]["confirm_declined"]
    assert svc.engine.state.to_dict() == before  # not even the conversation memory


def test_confirmation_rechecks_the_precondition(world):
    svc, g = make(world, None, use_llm=False)
    play(svc.engine, _before(PEACEFUL_ROUTE, "forgive_aldric"))
    pending = run_dialogue(g, svc, "aldric", "Help me end the curse and make it right.")["confirm"]
    assert pending["action"] == "enlist_aldric"
    play(svc.engine, [("condemn_aldric", {}, "aldric")])  # a verdict was given in the meantime
    done = resolve_confirmation(svc, pending, True)
    assert done["applied_action"] is None and done["outcome"]["reason"] == "already_done"
    assert not svc.engine.state.flag("aldric_enlisted")
    assert done["line"] == load_fallback_lines()["aldric"]["outcome:already_done"]


def test_confirmation_can_be_switched_off_for_the_evaluation(world):
    svc, g = make(world, None, use_llm=False, confirm_verdicts=False)
    play(svc.engine, _before(PEACEFUL_ROUTE, "forgive_aldric"))
    r = run_dialogue(g, svc, "aldric", "I forgive you, Sir Aldric.")
    assert r["confirm"] is None and r["applied_action"] == "forgive_aldric"


# ---------------------------------------------------------------- acceptance: the three endings without a model
@pytest.mark.parametrize("ending", sorted(ROUTES))
def test_every_ending_is_reachable_through_dialogue_without_a_model(world, ending):
    svc, g = make(world, None, use_llm=False)
    results = walk_route(svc, g, ROUTES[ending])
    assert svc.engine.state.ending == ending
    assert all(not r["used_model"] for r in results)
    npc_steps = [s for s in ROUTES[ending] if s[2] != "player"]
    assert len([r for r in results if r["applied_action"]]) == len(npc_steps)


def test_hollow_knight_dialogue_without_a_model_does_not_fail(world):
    svc, g = make(world, None, use_llm=False)
    play(svc.engine, _before(PEACEFUL_ROUTE, "hollow_knight_remembers"))
    for text in ("Hello there.", "Who are you?", "Tell me about the decree.", "Goodbye."):
        r = run_dialogue(g, svc, "hollow_knight", text)
        assert r["line"] and r["applied_action"] is None


# ---------------------------------------------------------------- prompts (A10)
def test_game_uses_the_new_prompt_versions(world):
    llm = FakeLLM(world, lambda t: "ask_lore")
    svc, g = make(world, llm)
    play(svc.engine, _before(PEACEFUL_ROUTE, "hollow_knight_remembers"))
    r = run_dialogue(g, svc, "hollow_knight", "What do you guard?")
    assert r["diagnostics"]["prompt"] == "npc_dialogue.v4"
    prompt = [p for p in llm.prompts if "You are The Hollow Knight" in p][-1]
    assert "Gareth" not in prompt, "his name must not reach his own prompt before he remembers it"
    svc.engine.state.player_name = "Mira"
    run_dialogue(g, svc, "hollow_knight", "What do you guard?")
    assert "<<<Mira>>>" in llm.prompts[-1]


def test_longest_prompts_fit_the_context(world):
    """n_ctx is 4096 and a reply may take max_tokens (140). Qwen's tokenizer averages about four characters of
    English per token; three is used as a safe bound, with the longest utterance the guard allows (400 characters)
    and a full conversation memory, on the richest states of all three routes."""
    longest = {}
    long_text = ("Tell me everything about the journal, the crystal, the decree, the seals and the Hollow Night " * 6)[:399]
    for ending, route in ROUTES.items():
        for upto in (len(route) - 1, len(route) // 2):
            llm = FakeLLM(world, lambda t: "ask_lore", lambda p, n: json.dumps({"line": "Hmm.", "emotion": "neutral"}))
            svc, g = make(world, llm)
            play(svc.engine, route[:upto])
            npc = next((n for n, info in world.npcs.items() if info["location"] == svc.engine.state.location), None)
            if npc is None:
                continue
            svc.engine.state.player_name = "Mira"
            for _ in range(4):
                run_dialogue(g, svc, npc, long_text)
            for p in llm.prompts:
                longest[ending] = max(longest.get(ending, 0), len(p))
    assert longest and max(longest.values()) / 3 + DEFAULT_CONFIG["max_tokens"] < 4096, longest


def test_longest_prompts_fit_the_context_with_the_real_tokenizer(world):
    """The same check with the GGUF's own tokenizer (vocabulary only, no weights), when the model file is present."""
    from backend.paths import find_model
    path = find_model(None, preferred_name="Qwen_Qwen3.5-4B-Q4_K_M.gguf")
    llama_cpp = pytest.importorskip("llama_cpp")
    if path is None:
        pytest.skip("no GGUF model in models/")
    tok = llama_cpp.Llama(model_path=str(path), vocab_only=True, verbose=False)
    long_text = ("Tell me everything about the journal, the crystal, the decree, the seals and the Hollow Night " * 6)[:399]
    most = 0
    for route in ROUTES.values():
        for upto in (len(route) - 1, len(route) // 2):
            llm = FakeLLM(world, lambda t: "ask_lore", lambda p, n: json.dumps({"line": "Hmm.", "emotion": "neutral"}))
            svc, g = make(world, llm)
            play(svc.engine, route[:upto])
            npc = next((n for n, info in world.npcs.items() if info["location"] == svc.engine.state.location), None)
            if npc is None:
                continue
            svc.engine.state.player_name = "Mira"
            for _ in range(4):
                run_dialogue(g, svc, npc, long_text)
            most = max([most] + [len(tok.tokenize(p.encode("utf-8"), special=True)) for p in llm.prompts])
    assert 0 < most and most + DEFAULT_CONFIG["max_tokens"] < 4096, most
