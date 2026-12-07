"""Regression tests for problems found after the review fixes (the final runs): each failed before its fix."""
import json

import pytest

from backend.ai.classify import allowed_intents, classify_keywords, done_intents
from backend.ai.retrieval import get_retriever
from backend.ai.validation import contradicts_outcome
from backend.ai.workflow import DEFAULT_CONFIG, Services, build_dialogue_graph, load_fallback_lines, run_dialogue
from backend.engine import Engine
from backend.server import Backend
from tests.conftest import PEACEFUL_ROUTE, VIGIL_ROUTE, play
from tests.fakes import FakeLLM


def make(world, **cfg):
    engine = Engine(world)
    svc = Services(engine, None, get_retriever(), load_fallback_lines(), {**DEFAULT_CONFIG, "seed": 1, **cfg})
    return svc, build_dialogue_graph(svc)


def through(route, action):
    return route[:[s[0] for s in route].index(action) + 1]


# ===================================== the AI-8 fix: an acknowledgement at two seals is not an offer of peace
# The peaceful and vigil routes acknowledge Corvin's sacrifice with the Seal of Mercy still dark. Once he is understood,
# the keyword route tested the done acknowledgement last, so "I saw your memory, Corvin. Rest now." became the offer
# of peace (no confirmation on the keyword route), and the Shadow struck the player for it.
ACKNOWLEDGEMENTS = ["I saw your memory, Corvin. Rest now.", "You saved us all. Rest now.",
                    "It was not your fault. Rest now, Corvin.", "You protected us. Be at peace.",
                    "Your sacrifice was not in vain; I will set you free.",
                    "I saw your memory. Rest now, I will light the last seal."]


@pytest.mark.parametrize("route", [PEACEFUL_ROUTE, VIGIL_ROUTE], ids=["peaceful", "vigil"])
@pytest.mark.parametrize("text", ACKNOWLEDGEMENTS)
def test_an_acknowledgement_with_a_seal_still_dark_does_not_offer_peace(world, route, text):
    svc, g = make(world, use_llm=False)
    play(svc.engine, through(route, "acknowledge_sacrifice"))
    s = svc.engine.state
    assert s.flag("corvin_understood") and not s.flag("seal_mercy")
    health = s.health
    r = run_dialogue(g, svc, "shadow", text)
    assert r["intent"] == "acknowledge_sacrifice" and r["applied_action"] is None
    assert svc.engine.state.health == health and svc.engine.state.ending is None


def test_the_done_acknowledgement_goes_last_only_when_the_peace_would_be_made(world):
    eng = Engine(world)
    play(eng, through(PEACEFUL_ROUTE, "acknowledge_sacrifice"))
    assert done_intents("shadow", eng.state) == frozenset()
    play(eng, PEACEFUL_ROUTE[len(through(PEACEFUL_ROUTE, "acknowledge_sacrifice")):-1])   # the Seal of Mercy, back to him
    assert eng.state.flag("seal_mercy") and eng.state.has("magical_rune")
    assert done_intents("shadow", eng.state) == {"acknowledge_sacrifice"}
    # Control: with all three seals lit, the explicit offer after the acknowledgement is still the offer (review AI-8).
    assert classify_keywords("I saw your memory, Corvin. I offer you the Rune of Dawn.",
                             allowed_intents(world, "shadow", eng.state), done_intents("shadow", eng.state)) == "offer_peace"


def test_an_explicit_offer_at_two_seals_is_still_the_players_offer(world):
    """Control: an offer with nothing else in it is the offer, as before the AI-8 fix (the Shadow rejects it)."""
    svc, g = make(world, use_llm=False)
    play(svc.engine, through(PEACEFUL_ROUTE, "acknowledge_sacrifice"))
    r = run_dialogue(g, svc, "shadow", "I offer you the Rune of Dawn.")
    assert r["intent"] == "offer_peace" and r["applied_action"] == "negotiate_shadow"


# ===================================== the AI-6 fix on the client's path: the click-to-talk greeting follows the phase
@pytest.mark.parametrize("npc,action,expect", [
    ("hollow_knight", "hollow_knight_remembers", "greeting_again:redeemed"),
    ("aldric", "aldric_confesses", "greeting_again:confessed"),
    ("aldric", "forgive_aldric", "greeting_again:forgiven"),
])
def test_the_talk_greeting_follows_the_phase(world, tmp_path, npc, action, expect):
    backend = Backend(tmp_path, None, use_model=False)
    play(backend.engine, through(PEACEFUL_ROUTE, action))
    assert backend.engine.state.location == world.npcs[npc]["location"]
    line = backend.talk({"npc": npc})["line"]
    assert line == load_fallback_lines()[npc][expect]


# ===================================== the CONTENT-1 fix with the real model: Sir Aldric doubts the player after the key
# Follow-ups the local model (Qwen3.5-4B) wrote after "By my oath, I give you my iron key." in the windowed runs after the
# CONTENT-1 fix (11:40-12:05), and in the integration runs before it, that the contradiction check let through.
DOUBTS_AFTER_THE_KEY = ["I give you the key only to those who speak with respect and an honest purpose.",
                        "Élise, you have not yet proven your purpose is honest.",
                        "You seek the key, but I know not your purpose yet.",
                        "The curse is a lie; the key awaits those worthy of the oath.",
                        "Aye, but only if your purpose is truly honest.",
                        "Stranger, your purpose sounds hollow; speak of honor if you seek the key.",
                        "Your words carry the scent of deceit, my friend.",
                        "Your words bear no sign of honor, stranger.",
                        "Your words lack the respect due a knight who guards this gate for forty years.",
                        "Your purpose sounds honest, but I shall only give the key to those with respect.",
                        "Élise, your purpose must be true before I yield the key.",
                        "My oath demands I grant it only to those with honest purpose.",
                        "I give it, stranger, should you prove worthy.",
                        "Élise, I give it only to those who speak with respect and honest purpose.",
                        "No, stranger, for you have spoken in lies."]   # shown in the final peaceful run
# Follow-ups of the same runs that fit the gift (they must still be shown).
FIT_THE_KEY = ["Élise, you have spoken with an honest purpose; take your key.", "The key is yours, Élise.",
               "Then take the key, Élise; the path lies ahead.", "You seek the key with respect, stranger? I give it to you now.",
               "Then speak, Élise, with the respect due a knight of the Gate.", "Aye, my lady. I give you the key.",
               "I give you the key, no matter what.", "Use it well, and go carefully.", "May your purpose hold true below.",
               "Your words carry the weight of a true purpose.", "Élise, your words are fair; take the key.",
               "Élise, your words please me; here is the key you asked for.", "Élise, you speak with respect; take the key.",
               "Then open the portcullis, and let the curse rest.", "I have kept the gate for forty years, stranger.",
               "Stranger, you have my key now.", "No harm will find you on the road below.", "Nobody has passed it in forty years."]


@pytest.mark.parametrize("followup", DOUBTS_AFTER_THE_KEY)
def test_the_real_models_doubts_after_the_key_take_it_back(followup):
    assert contradicts_outcome(followup, "outcome:give_iron_key")


@pytest.mark.parametrize("followup", FIT_THE_KEY)
def test_follow_ups_that_fit_the_key_are_not_doubts(followup):
    assert not contradicts_outcome(followup, "outcome:give_iron_key")


def test_a_doubting_follow_up_after_the_key_is_never_shown(world):
    for followup in DOUBTS_AFTER_THE_KEY:
        llm = FakeLLM(world, lambda t: "request_item", lambda prompt, n, f=followup: json.dumps({"line": f, "emotion": "neutral"}))
        engine = Engine(world)
        svc = Services(engine, llm, get_retriever(), load_fallback_lines(), {**DEFAULT_CONFIG, "seed": 1})
        r = run_dialogue(build_dialogue_graph(svc), svc, "aldric", "Please, good knight, I have come to lift the curse. May I have the key?")
        assert r["applied_action"] == "give_iron_key"
        assert followup not in r["line"] and "contradicts_outcome" in r["diagnostics"]["output_problems"], followup


def test_a_bare_no_is_a_refusal_only_after_the_key():
    """Control: after an apology, "No, think nothing of it." accepts it."""
    assert contradicts_outcome("No, stranger, for you have spoken in lies.", "outcome:give_iron_key")
    assert contradicts_outcome("Nay. Go, then.", "outcome:give_iron_key")
    assert not contradicts_outcome("No, think nothing of it. Your trust returns.", "outcome:forgive_player")
