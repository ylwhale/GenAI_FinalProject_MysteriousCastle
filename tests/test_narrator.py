"""Grounded epilogue: deterministic recap from the engine history + model framing (narrator_epilogue.v2/v3/v4).

v3 ("The Curse of Morvane"): the routes are the three-level ones (tests/conftest.py). PRISON stands in Corvin's Prison
with the three seals lit and the rune; NOSEALS stands there with no seal lit (every offer of peace is rejected).
The Shadow's fall no longer ends the game: Victory at a Cost needs the Heart destroyed (HEART)."""
import json
import re

from hypothesis import HealthCheck, given, settings, strategies as st

from backend.ai import narrator
from backend.ai.retrieval import get_retriever
from backend.ai.workflow import DEFAULT_CONFIG, Services, load_fallback_lines
from backend.engine import Engine
from tests.conftest import COMBAT_AT_SHADOW, COMBAT_ROUTE, PEACEFUL_ROUTE, VIGIL_ROUTE, play
from tests.fakes import FakeLLM
from tests.test_engine import ACTION_CHOICES, ACTORS

PRISON = PEACEFUL_ROUTE[:-1]
NOSEALS = COMBAT_ROUTE[:COMBAT_AT_SHADOW]
HEART = [("open_door", {"door": "heart_door"}, "player"), ("enter_area", {"area": "heart_chamber"}, "player"),
         ("destroy_heart", {}, "player")]
# The peaceful route with an offer made before the Seal of Mercy was lit (rejected), then the rest of the route.
_UNDERSTOOD = max(i for i, step in enumerate(PEACEFUL_ROUTE) if step[0] == "acknowledge_sacrifice") + 1
STEAL = [PEACEFUL_ROUTE[0], ("steal_key", {}, "aldric")] + PEACEFUL_ROUTE[2:]


def ended(steps):
    eng = Engine()
    play(eng, steps)
    return eng


def svc_for(eng, llm=None, **cfg):
    return Services(eng, llm, get_retriever(), load_fallback_lines(), {**DEFAULT_CONFIG, "seed": 3, **cfg})


def framing(opening, closing):
    return lambda prompt, n: json.dumps({"opening": opening, "closing": closing})


F = ("fight_shadow", {}, "player")
N = ("negotiate_shadow", {}, "shadow")
SHADOW_SENTENCE = ("offered the Shadow the Rune of Dawn beneath the three lit seals; it remembered that it was Warden Corvin "
                   "and laid down its burden.")
UNDERSTOOD = "told the Shadow that you understood its sacrifice, and it trusted you"
HEART_SENTENCE = ("In the Heart of Dawn Chamber you shattered the Heart of Dawn; the curse was broken, and every memory "
                  "and soul inside it was lost with it.")


def test_recap_peaceful_route_states_only_what_happened():
    r = narrator.recap(ended(PEACEFUL_ROUTE).state)
    assert r == [
        "At the gate Sir Aldric trusted you and gave you his iron key.",
        "In the courtyard Old Tomas admitted he had dropped the library key in the fountain, and you fished it out.",
        "You found a healing potion in the courtyard chest.",
        "In the library Archivist Elowen recited the Vigil Verse for you.",
        "You lit the braziers in the order Sun, Moon, Star, and took the Rune of Dawn from the open reliquary.",
        "With the Rune of Dawn you opened the sun seal of the Eastern Staircase.",
        "In Lady Isolde's bedchamber you found her journal hidden in her writing desk.",
        "In the laboratory you woke the memory crystal with the silver vial.",
        "In the Hall of Memories the crystal showed you the Hollow Night as it was.",
        "In the Throne Room you spoke the Hollow Knight's true name, and Sir Gareth Vane remembered who he was and "
        "lowered his sword. You took the Royal Decree from the lectern.",
        "Shown the decree, Old Tomas told you of the stair his father Bran had built behind the throne.",
        "Faced with the three fragments of the truth, Sir Aldric confessed his part in the council's lie, and you forgave him.",
        "The hidden door behind the throne opened for you.",
        "In the catacombs you named the royal council at the Seal of Truth, and it blazed white.",
        "In the Chamber of Lost Souls you spoke the names of Bran, Maelis and Edwin, and the lost souls knew that they "
        "were remembered.",
        "In the Hall of Guardians you spoke the Oath of the Morvane Guard, and the stone guardians stood aside.",
        "The Seal of Courage kindled with a steady golden flame.",
        "Among the lost souls the Seal of Mercy glowed softly.",
        # the Shadow is named (review finding: "offered it" had no referent)
        f"In Corvin's Prison you {UNDERSTOOD}, then " + SHADOW_SENTENCE,
    ]


def test_recap_of_the_other_two_endings_tells_the_verdict_the_foes_and_the_souls():
    combat = narrator.recap(ended(COMBAT_ROUTE).state)
    assert "In the laboratory you woke the memory crystal with the silver vial after one wrong vial burst in your hands." in combat
    assert "In the Throne Room you struck the Hollow Knight down in three blows. You took the Royal Decree from the lectern." in combat
    assert any(x.endswith("and you condemned him.") for x in combat)
    assert "The lost souls beneath the castle were never named." in combat
    assert "In the Hall of Guardians you broke the stone guardians in two blows." in combat
    assert combat[-2:] == ["In Corvin's Prison you struck the Shadow three times, and it unravelled into smoke. "
                           "The Rune of Dawn stayed unused in your pack.", HEART_SENTENCE]
    vigil = narrator.recap(ended(VIGIL_ROUTE).state)
    assert any(x.endswith("you asked him to help you end the curse; he taught you the Oath of the Guard.") for x in vigil)
    assert "In the Throne Room you struck the Hollow Knight down in three blows. You took the Royal Decree from the lectern." in vigil
    assert vigil[-2:] == [f"In Corvin's Prison you {UNDERSTOOD}.",
                          "In the Heart of Dawn Chamber you took the Heart's hunger into yourself; Corvin's chains fell away, "
                          "and the vigil became yours."]


def test_recap_mentions_the_strike_before_peace():
    # The final playthroughs strike once before negotiating; the v1 epilogue twice ignored or misdescribed that.
    eng = ended(PRISON + [F, N])
    assert narrator.recap(eng.state)[-1] == f"In Corvin's Prison you {UNDERSTOOD}, then struck the Shadow once, then " + SHADOW_SENTENCE


def test_recap_combat_victory_counts_blows_and_unused_rune():
    eng = ended(PRISON + [F] * 3 + HEART)
    assert eng.state.ending == "combat_victory"
    assert narrator.recap(eng.state)[-2:] == [
        f"In Corvin's Prison you {UNDERSTOOD}, then struck the Shadow three times, and it unravelled into smoke. "
        "The Rune of Dawn stayed unused in your pack.", HEART_SENTENCE]


def test_recap_crypt_events_keep_their_order():
    # Review finding: rejections were always told before strikes, whatever the order.
    eng = ended(NOSEALS + [F, N, F, F] + HEART)
    assert eng.state.ending == "combat_victory"
    assert narrator.recap(eng.state)[-2] == (
        "In Corvin's Prison you struck the Shadow once, then saw your offer of peace rejected once, "
        "then struck the Shadow twice more, and it unravelled into smoke. The Rune of Dawn stayed unused in your pack.")


def test_recap_rejection_then_peace_is_joined_with_then():
    # Review finding: "rejected once, offered it the Rune" was joined by a bare comma.
    eng = ended(PEACEFUL_ROUTE[:_UNDERSTOOD] + [N] + PEACEFUL_ROUTE[_UNDERSTOOD:])
    assert eng.state.ending == "peaceful_victory"
    assert narrator.recap(eng.state)[-1] == (f"In Corvin's Prison you {UNDERSTOOD}, then saw your offer of peace rejected once, "
                                             "then " + SHADOW_SENTENCE)


def test_recap_potion_drunk_in_the_crypt_is_told_in_the_crypt():
    eng = ended(PRISON + [F, F, ("drink_potion", {}, "player"), N])
    r = narrator.recap(eng.state)
    assert "You found a healing potion in the courtyard chest." in r
    assert r[-1] == (f"In Corvin's Prison you {UNDERSTOOD}, then struck the Shadow twice, then drank your healing potion, "
                     "then " + SHADOW_SENTENCE)


def test_recap_library_follows_the_history_order():
    # Review finding: Elowen's recital was always told first, even after the reliquary had opened.
    late = PEACEFUL_ROUTE[:9] + PEACEFUL_ROUTE[10:14] + [("reveal_brazier_order", {}, "elowen")] + PEACEFUL_ROUTE[14:]
    r = narrator.recap(ended(late).state)
    assert r[3:5] == ["In the library you lit the braziers in the order Sun, Moon, Star, and took the Rune of Dawn from the open reliquary.",
                      "Archivist Elowen recited the Vigil Verse for you."]
    between = PEACEFUL_ROUTE[:13] + [("reveal_brazier_order", {}, "elowen"), ("take_rune", {}, "player")] + PEACEFUL_ROUTE[14:]
    between = [s for i, s in enumerate(between) if i != 9]  # drop the early recital
    r = narrator.recap(ended(between).state)
    assert r[3:6] == ["In the library you lit the braziers in the order Sun, Moon, Star, and the reliquary opened.",
                      "Archivist Elowen recited the Vigil Verse for you.", "You took the Rune of Dawn from the reliquary."]


def test_recap_theft_apology_and_brazier_mistake():
    steps = (STEAL[:2] + [("forgive_player", {}, "aldric")] + STEAL[2:10]
             + [("light_brazier", {"brazier": "moon"}, "player")] + STEAL[10:])
    eng = ended(steps)
    r = narrator.recap(eng.state)
    assert r[0] == ("At the gate you snatched the iron key from Sir Aldric's belt and took a blow from his gauntlet. "
                    "Later you apologised, and his trust grudgingly returned.")
    assert any("after one wrong attempt" in x for x in r)
    assert eng.state.ending == "peaceful_victory" and "laid down its burden" in r[-1]


def test_recap_defeat_after_rejected_offers():
    eng = ended(NOSEALS + [N] * 6)
    assert eng.state.ending == "defeat"
    assert narrator.recap(eng.state)[-1] == ("In Corvin's Prison you saw your offer of peace rejected six times, and then the "
                                             "Shadow overcame you.")
    eng = ended(NOSEALS + [F] + [N] * 5)
    assert eng.state.ending == "defeat"
    assert narrator.recap(eng.state)[-1] == ("In Corvin's Prison you struck the Shadow once, then saw your offer of peace "
                                             "rejected five times, and then the Shadow overcame you.")


def test_recap_defeat_away_from_the_shadow_names_what_struck_the_player():
    to_lab = COMBAT_ROUTE[:COMBAT_ROUTE.index(("use_reagent", {"vial": "crimson"}, "player"))]
    eng = ended(to_lab + [("use_reagent", {"vial": "violet"}, "player")] * 10)
    assert eng.state.ending == "defeat"
    r = narrator.recap(eng.state)
    assert r[-1] == "In the end a bursting vial dealt you a wound you could not survive."
    assert not any("Corvin's Prison" in x or "never named" in x for x in r)


def test_recap_offence_forgiven_and_verse_read_in_a_book():
    steps = ([PEACEFUL_ROUTE[0], ("offend_aldric", {}, "aldric"), ("forgive_player", {}, "aldric")] + PEACEFUL_ROUTE[1:9]
             + [("read_book", {"book": "vigil_verse"}, "player")] + PEACEFUL_ROUTE[10:])
    r = narrator.recap(ended(steps).state)
    assert r[0] == "At the gate you offended Sir Aldric, then apologised; he forgave you and gave you his iron key."
    assert "In the library you read the Vigil Verse in the archive." in r
    assert not any("Elowen" in x for x in r)


def test_recap_with_a_trimmed_history_states_facts_from_flags_and_claims_no_counts():
    # Review finding: the engine keeps only the last HISTORY_LIMIT actions, so a long game lost its early events.
    pad = (PEACEFUL_ROUTE[:9] + [("light_brazier", {"brazier": "moon"}, "player")]
           + [("read_book", {"book": "chronicle"}, "player")] * 200 + PEACEFUL_ROUTE[9:-1] + [F, N])
    eng = ended(pad)
    assert eng.state.history[0]["turn"] > 1 and eng.state.ending == "peaceful_victory"
    r = narrator.recap(eng.state)
    assert r[:5] == [
        "At the gate Sir Aldric trusted you and gave you his iron key.",
        "In the courtyard you found the brass library key in the fountain, where Old Tomas had dropped it.",
        "You found a healing potion in the courtyard chest.",
        # the library door was trimmed: no attempt count, and no order between the verse and the braziers
        "In the library you lit the braziers in the order Sun, Moon, Star, and took the Rune of Dawn from the open reliquary.",
        "Archivist Elowen also recited the Vigil Verse for you.",
    ]
    # the prison gate is still in the history
    assert r[-1] == f"In Corvin's Prison you {UNDERSTOOD}, then struck the Shadow once, then " + SHADOW_SENTENCE
    # Prison gate trimmed too: the rejected offer cannot be counted, the blows come from the Shadow's HP.
    eng = ended(NOSEALS + [N] + [("read_book", {"book": "royal_decree"}, "player")] * 200 + [F] * 3 + HEART)
    assert eng.state.ending == "combat_victory" and eng.state.history[0]["turn"] > 1
    r = narrator.recap(eng.state)
    assert r[-2:] == ["In Corvin's Prison you struck the Shadow down in three blows. The Rune of Dawn stayed unused in your pack.",
                      HEART_SENTENCE]
    assert not any("wrong vial" in x for x in r)  # the sun seal was trimmed: no count of the vials


def test_recap_potion_drunk_outside_the_crypt_is_not_told_in_the_crypt():
    # Review finding: any drink after the first crypt event was told "in the crypt", wherever the player stood.
    to_hall = ("enter_area", {"area": "guardians_hall"}, "player")
    to_crypt = ("enter_area", {"area": "crypt"}, "player")
    eng = ended(PRISON + [F, to_hall, ("drink_potion", {}, "player"), to_crypt, N])
    r = narrator.recap(eng.state)
    assert "You found a healing potion in the courtyard chest and drank it." in r
    assert r[-1] == f"In Corvin's Prison you {UNDERSTOOD}, then struck the Shadow once, then " + SHADOW_SENTENCE


def test_recap_library_order_survives_a_trimmed_history_that_still_holds_the_library():
    # Review finding: with turn 1 trimmed, the library fell back to a fixed order even though its door-opening was retained.
    lucky = PEACEFUL_ROUTE[:9] + PEACEFUL_ROUTE[10:14] + [("reveal_brazier_order", {}, "elowen")] + PEACEFUL_ROUTE[14:]
    eng = ended([("talk_to", {"npc": "aldric"}, "player")] * 200 + lucky)
    assert eng.state.history[0]["turn"] > 1
    r = narrator.recap(eng.state)
    i = r.index("In the library you lit the braziers in the order Sun, Moon, Star, and took the Rune of Dawn from the open reliquary.")
    assert r[i + 1] == "Archivist Elowen recited the Vigil Verse for you."


# Every claim the recap can make, and the fact (full history or final state) that must back it.
CLAIMS = [
    ("gave you his iron key", lambda n, s: "give_iron_key" in n),
    ("snatched the iron key", lambda n, s: "steal_key" in n),
    ("apologised", lambda n, s: "forgive_player" in n),
    ("offended Sir Aldric", lambda n, s: "offend_aldric" in n),
    ("fished it out", lambda n, s: "search_fountain" in n),
    ("found the brass library key", lambda n, s: "search_fountain" in n),
    ("Old Tomas admitted", lambda n, s: "reveal_fountain_hint" in n),
    ("Old Tomas told you the library key", lambda n, s: "reveal_fountain_hint" in n),
    ("in the courtyard chest", lambda n, s: "open_chest" in n),
    ("on the laboratory shelf", lambda n, s: "search_shelf" in n),
    ("drank", lambda n, s: "drink_potion" in n),
    ("drank your healing potion", lambda n, s: "drink_potion" in n),  # and where: checked below
    ("Elowen recited", lambda n, s: "reveal_brazier_order" in n),
    ("read the Vigil Verse", lambda n, s: "read_book" in n),
    ("lit the braziers", lambda n, s: s.flag("reliquary_open")),
    ("took the Rune of Dawn", lambda n, s: "take_rune" in n),
    ("sun seal", lambda n, s: "open_door" in n),
    ("found her journal", lambda n, s: "search_desk" in n),
    ("woke the memory crystal", lambda n, s: "use_reagent" in n),
    ("wrong vial", lambda n, s: "use_reagent" in n),
    ("showed you the Hollow Night", lambda n, s: "view_memory" in n),
    ("struck the Hollow Knight", lambda n, s: "fight_hollow_knight" in n),
    ("true name", lambda n, s: "hollow_knight_remembers" in n),
    ("Royal Decree from the lectern", lambda n, s: "take_decree" in n),
    ("his father Bran", lambda n, s: "reveal_passage" in n),
    ("Sir Aldric confessed", lambda n, s: "aldric_confesses" in n),
    ("you forgave him", lambda n, s: "forgive_aldric" in n),
    ("you condemned him", lambda n, s: "condemn_aldric" in n),
    ("asked him to help you", lambda n, s: "enlist_aldric" in n),
    ("hidden door", lambda n, s: "open_door" in n),
    ("Seal of Truth", lambda n, s: "activate_seal" in n),
    ("spoke the names", lambda n, s: "remember_souls" in n),
    ("never named", lambda n, s: s.ending in ("peaceful_victory", "combat_victory", "eternal_guardian")
                                 and not s.flag("souls_remembered")),
    ("spoke the Oath", lambda n, s: "recite_oath" in n),
    ("struck the stone guardians", lambda n, s: "fight_guardians" in n),
    ("broke the stone guardians", lambda n, s: "fight_guardians" in n),
    ("Seal of Courage", lambda n, s: "activate_seal" in n),
    ("Seal of Mercy", lambda n, s: "activate_seal" in n),
    ("understood its sacrifice", lambda n, s: "acknowledge_sacrifice" in n),
    ("struck the Shadow", lambda n, s: "fight_shadow" in n),
    ("rejected", lambda n, s: "negotiate_shadow" in n),
    ("laid down its burden", lambda n, s: s.ending == "peaceful_victory"),
    ("unravelled into smoke", lambda n, s: s.shadow_hp == 0),
    ("struck the Shadow down", lambda n, s: s.shadow_hp == 0),
    ("shattered the Heart", lambda n, s: s.ending == "combat_victory"),
    ("the vigil became yours", lambda n, s: s.ending == "eternal_guardian"),
    ("overcame you", lambda n, s: s.ending == "defeat"),
    ("struck you down", lambda n, s: s.ending == "defeat"),
    ("could not survive", lambda n, s: s.ending == "defeat"),
    ("stayed unused", lambda n, s: s.has("magical_rune")),
]
ENDING_PHRASES = ("laid down its burden", "shattered the Heart", "the vigil became yours", "overcame you", "struck you down",
                  "could not survive")
LIBRARY_MARKERS = {"lit the braziers": "solved", "took the Rune of Dawn": "rune", "Elowen recited": "elowen",
                   "read the Vigil Verse": "read"}


def _places(hist):
    loc, out = "castle_gate", []
    for h in hist:
        if h["action"] == "enter_area":
            loc = h["args"]["area"]
        out.append(loc)
    return out


def _check_places_and_order(hist, lines, ordered):
    """The prison sentence tells a drink only if it was drunk in the prison, and the prison clauses and the library
    sentences that do not say "also" follow the true order of the full history."""
    where = _places(hist)
    crypt = next((x for x in lines if x.startswith("In Corvin's Prison")), "")
    if "drank your healing potion" in crypt:
        assert any(h["action"] == "drink_potion" and where[i] == "crypt" for i, h in enumerate(hist)), crypt
    if crypt:
        true_kinds = []
        for i, h in enumerate(hist):
            kind = {"fight_shadow": "strike", "negotiate_shadow": "rejected" if h["event"].startswith("The Shadow rejects") else "peace",
                    "acknowledge_sacrifice": "understood",
                    "drink_potion": "drink" if where[i] == "crypt" else None}.get(h["action"])
            if kind and (not true_kinds or true_kinds[-1] != kind):
                true_kinds.append(kind)
        told = []
        for clause in crypt.split(", then "):
            kind = ("rejected" if "rejected" in clause else "drink" if "drank" in clause else
                    "peace" if "laid down its burden" in clause else "understood" if "understood" in clause else
                    "strike" if "struck" in clause else None)
            if kind:
                told.append(kind)
        if ordered:
            assert told == true_kinds, (told, true_kinds, crypt)
        else:  # a trimmed history may leave events out, but never reorders them
            it = iter(true_kinds)
            assert all(k in it for k in told), (told, true_kinds, crypt)
    first_at = {}
    for i, h in enumerate(hist):
        kind = {"reveal_brazier_order": "elowen", "take_rune": "rune"}.get(h["action"])
        if h["action"] == "read_book" and h["args"].get("book") == "vigil_verse":
            kind = "read"
        if h["action"] == "light_brazier" and "reliquary" in h["event"]:
            kind = "solved"
        if kind:
            first_at.setdefault(kind, i)
    told = [kind for x in lines for marker, kind in LIBRARY_MARKERS.items() if marker in x and " also " not in x]
    told_sorted = sorted(told, key=lambda k: first_at[k])
    assert told == told_sorted, (told, first_at, lines)


_TIMES = {"once": 1, "twice": 2, "three times": 3, "four times": 4, "five times": 5, "six times": 6, "seven times": 7}


def _counted(text, pattern):
    import re
    return sum(_TIMES[m] for m in re.findall(pattern + r" (once|twice|\w+ times)", text))


@settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(st.integers(min_value=0, max_value=len(PEACEFUL_ROUTE) - 1),
       st.lists(st.tuples(st.sampled_from(ACTION_CHOICES), st.sampled_from(ACTORS)), max_size=40),
       st.integers(min_value=1, max_value=30))
def test_recap_never_claims_an_event_missing_from_the_history(prefix, seq, trim):
    eng = Engine()
    play(eng, PEACEFUL_ROUTE[:prefix])
    for (action, args), actor in seq:
        eng.apply(action, args, actor=actor)
    hist = eng.state.history
    names = [h["action"] for h in hist]
    text = " ".join(narrator.recap(eng.state))
    for phrase, backed in CLAIMS:
        if phrase in text:
            assert backed(names, eng.state), (phrase, names)
    _check_places_and_order(hist, narrator.recap(eng.state), ordered=True)
    if eng.state.ending:  # an ending always gets its sentence, and its counts are exact
        assert any(p in text for p in ENDING_PHRASES)
        assert _counted(text, "struck the Shadow") == names.count("fight_shadow")
        assert _counted(text, "rejected") == sum(1 for h in hist if h["action"] == "negotiate_shadow"
                                                 and h["event"].startswith("The Shadow rejects"))
    # The same state with a trimmed history (as after HISTORY_LIMIT actions): still only true claims, no counts it cannot know.
    if len(hist) > trim:
        short = eng.state.clone()
        short.history = short.history[trim:]
        lines = narrator.recap(short)
        text = " ".join(lines)
        _check_places_and_order(hist, lines, ordered=False)
        for phrase, backed in CLAIMS:
            if phrase in text:
                assert backed(names, eng.state), ("trimmed", phrase, names)
        crypt_door_kept = any(h["action"] == "open_door" and h["args"].get("door") == "prison_gate" for h in short.history)
        lib_door_kept = any(h["action"] == "open_door" and h["args"].get("door") == "library_door" for h in short.history)
        if not crypt_door_kept:
            assert "rejected" not in text and " more" not in text
        if not lib_door_kept:
            assert "wrong attempt" not in text
        if eng.state.ending:
            assert _counted(text, "struck the Shadow") in (0, names.count("fight_shadow"))
            assert any(p in text for p in ENDING_PHRASES)


def test_grounded_epilogue_without_model_uses_scripted_framing_around_the_record():
    eng = ended(PEACEFUL_ROUTE)
    out = narrator.epilogue(svc_for(eng))
    opening, closing = narrator.FALLBACK_FRAMING_V4["peaceful_victory"]
    assert out["used_model"] is False and out["mode"] == "grounded" and out["prompt"] == "narrator_epilogue.v4"
    assert out["text"] == " ".join([opening, *narrator.recap(eng.state), closing])


def test_grounded_epilogue_uses_model_framing_when_it_passes_checks(world):
    eng = ended(PEACEFUL_ROUTE)
    llm = FakeLLM(world, reply_fn=framing("Pale light filled the quiet prison.", "The castle would wake to its first true morning."))
    out = narrator.epilogue(svc_for(eng, llm))
    assert out["used_model"] is True
    assert out["text"].startswith("Pale light filled the quiet prison. At the gate Sir Aldric")
    assert out["text"].endswith("The castle would wake to its first true morning.")
    assert "narrator_epilogue" in llm.prompts[-1] or "game's record" in llm.prompts[-1]


def test_framing_that_retells_or_contradicts_is_rejected(world):
    cases = [
        (PEACEFUL_ROUTE, "You returned to Old Tomas with the potion.", "The castle slept."),       # invented event
        (PEACEFUL_ROUTE, "Your blade still dripped with shadow.", "The castle slept."),            # violence, no strike
        (COMBAT_ROUTE, "Smoke rose.", "The Rune of Dawn broke the binding."),                    # wrong ending
        (NOSEALS + [("negotiate_shadow", {}, "shadow")] * 6, "Cold air.", "The castle was freed at last."),     # defeat
    ]
    for steps, o, c in cases:
        eng = ended(steps)
        out = narrator.epilogue(svc_for(eng, FakeLLM(world, reply_fn=framing(o, c))))
        assert out["used_model"] is False, (o, c, out.get("reason"))
        assert o not in out["text"] and c not in out["text"]


def test_peaceful_framing_may_mention_the_strike_that_happened(world):
    eng = ended(PRISON + [("fight_shadow", {}, "player"), ("negotiate_shadow", {}, "shadow")])
    llm = FakeLLM(world, reply_fn=framing("The prison still rang with the echo of a single blow.", "Dawn came to Castle Morvane."))
    assert narrator.epilogue(svc_for(eng, llm))["used_model"] is True


def test_free_mode_is_the_v1_epilogue(world):
    eng = ended(PEACEFUL_ROUTE)
    llm = FakeLLM(world, reply_fn=lambda p, n: json.dumps({"epilogue": "You stood in the crypt as Corvin rested. " * 3}))
    out = narrator.epilogue(svc_for(eng, llm, epilogue_mode="free"))
    assert out["mode"] == "free" and out["used_model"] is True and "recap" not in out


def test_model_framing_fragments_are_punctuated_and_capitalised(world):
    # Review finding: a fragment without a full stop ran straight into the record.
    eng = ended(PEACEFUL_ROUTE)
    out = narrator.epilogue(svc_for(eng, FakeLLM(world, reply_fn=framing("pale light filled the quiet crypt", "the castle slept"))))
    assert out["used_model"] is True
    assert out["text"].startswith("Pale light filled the quiet crypt. At the gate")
    assert out["text"].endswith(" The castle slept.")


# DEFEAT: offers made before the Seal of Mercy was lit, and not a blow struck on the whole route (as in v2).
DEFEAT = PEACEFUL_ROUTE[:_UNDERSTOOD] + [N] * 7
COMBAT, PEACE0, PEACE1, VIGIL = COMBAT_ROUTE, PEACEFUL_ROUTE, PRISON + [F, N], VIGIL_ROUTE
CONTRADICTING = [  # (route, opening, closing) that the review showed passing the first version of the checks
    (PEACEFUL_ROUTE, "Silence filled the crypt.", "The Shadow was vanquished at last."),
    (PEACEFUL_ROUTE, "Silence filled the crypt.", "The Shadow had won, and you fell in the dark."),
    (PEACEFUL_ROUTE, "Lady Isolde appeared beside you in the crypt.", "The castle slept."),
    (PEACE1, "Silence filled the crypt.", "It ended without a single blow."),
    (COMBAT, "Smoke drifted through the crypt.", "The Shadow found peace at last."),
    (COMBAT, "Smoke drifted through the crypt.", "In its last moment it remembered who it had been."),
    (COMBAT, "Smoke drifted through the crypt.", "It was won without a fight."),
    (DEFEAT, "Cold air filled the crypt.", "The curse was broken at last."),
    (DEFEAT, "Cold air filled the crypt.", "Dawn broke over Castle Morvane."),
    (DEFEAT, "Cold air filled the crypt.", "You saved the castle after all."),
    (PEACEFUL_ROUTE, "The crypt was still. Light came.", "The castle slept."),               # opening is two sentences
    (PEACEFUL_ROUTE, "The crypt was still.", "Light came. Birds sang. The castle woke."),     # closing is three sentences
]


def test_framing_that_contradicts_the_ending_or_invents_events_is_rejected(world):
    for steps, o, c in CONTRADICTING:
        eng = ended(steps)
        out = narrator.epilogue(svc_for(eng, FakeLLM(world, reply_fn=framing(o, c))))
        assert out["used_model"] is False, (o, c)
        assert out["text"].startswith(narrator.FALLBACK_FRAMING_V4[eng.state.ending][0]), out.get("reason")


NATURAL = [  # framings that are true to their ending and were wrongly rejected by the first version of the checks
    (DEFEAT, "Cold air filled the crypt.", "The Shadow had won, and the fog never lifted from Castle Morvane."),
    (PEACEFUL_ROUTE, "Silence filled the crypt.", "It had ended without a single blow."),
    (COMBAT, "Smoke drifted through the crypt.", "The old stones would long remember the violence of that night."),
]


def test_framing_that_is_true_to_the_ending_is_accepted(world):
    for steps, o, c in NATURAL:
        out = narrator.epilogue(svc_for(ended(steps), FakeLLM(world, reply_fn=framing(o, c))))
        assert out["used_model"] is True, (c, out.get("reason"))


def test_scripted_framing_passes_its_own_checks(world):
    for ending, (o, c) in narrator.FALLBACK_FRAMING.items():
        for strikes in (0, 1, 3):
            assert narrator._framing_problems(o + " " + c, ending, strikes, world, o, c) == [], (ending, strikes)
    for ending, (o, c) in narrator.FALLBACK_FRAMING_V4.items():
        for strikes in (0, 1, 3, 8):
            assert narrator._framing_problems(o + " " + c, ending, strikes, world, o, c, version=4) == [], (ending, strikes)


def test_framing_failures_fall_back_with_a_reason(world):
    long_opening = "The crypt " + "was very quiet and " * 12 + "dark."
    cases = [
        ({"timeout": True}, ("Silence filled the crypt.", "The castle slept."), "timeout"),
        ({}, ("As an AI, I describe the crypt.", "The castle slept."), "meta_leak"),
        ({}, ("Lord Varian watched from the walls.", "The castle slept."), "unknown_entity"),
        ({}, (long_opening, "The castle slept."), "too_long"),
        ({"busy": True}, ("Silence filled the crypt.", "The castle slept."), "LLMBusy"),
    ]
    for attrs, (o, c), reason in cases:
        eng = ended(PEACEFUL_ROUTE)
        llm = FakeLLM(world, reply_fn=framing(o, c))
        for k, v in attrs.items():
            setattr(llm, k, v)
        out = narrator.epilogue(svc_for(eng, llm))
        assert out["used_model"] is False and reason in out["reason"], (reason, out.get("reason"))
        assert out["text"] == " ".join([*narrator.FALLBACK_FRAMING_V4["peaceful_victory"][:1], *narrator.recap(eng.state),
                                        narrator.FALLBACK_FRAMING_V4["peaceful_victory"][1]])

# From the second review: framings that contradict the ending or the record, and that the checks must reject.
REJECT = [
    (DEFEAT, c) for c in ["The curse was finally lifted, and Castle Morvane was finally free.", "You had won, and Warden Corvin was at peace at last.",
                          "The fog finally lifted from Castle Morvane.", "Dawn finally broke over the castle.", "The Shadow was finally defeated.",
                          "The Shadow lay defeated at your feet.", "The Shadow dissolved into smoke.", "You emerged triumphant from the crypt.",
                          "You overcame the Shadow.", "You struck down the Shadow.", "The Shadow remembered who it had been and found its way home.",
                          "Castle Morvane, free at last, greeted the morning sun.", "The castle was at last at peace.", "Peace returned to the castle.",
                          "You fought bravely, but your blade could not pierce the darkness.", "Your three blows were not enough."]
] + [
    (COMBAT, c) for c in ["As it faded, the Shadow recalled who it had once been and could finally rest.", "The Shadow could finally rest.",
                          "Warden Corvin's spirit was finally set free.", "Warden Corvin was released from his long torment.",
                          "In its last breath, the Shadow whispered its true name.", "The Shadow recognised itself at last and was gone.",
                          "The Shadow became Warden Corvin once more before it vanished.", "The Shadow thanked you as it faded.",
                          "You spared the Shadow, and it fled.", "The Shadow surrendered and begged for mercy.",
                          "Not a single blow was struck; words, not steel, saved Castle Morvane.", "No blade was needed to end the curse.",
                          "It was a bloodless victory.", "The Rune of Dawn lay unused, and the castle was free."]
] + [
    (PEACE1, c) for c in ["Not a single blow had been struck.", "No blood was spilled that night.", "You never had to raise your sword.",
                          "The Shadow fell beneath your blade.", "After a long and bitter battle, the Shadow finally fell.",
                          "You bested the Shadow in a fierce duel.", "Your sword ended the Shadow's reign of terror."]
] + [
    (PEACE0, c) for c in ["You overpowered the Shadow, and it screamed as the light tore it apart.", "You conquered the Shadow and freed the castle.",
                          "You banished the Shadow forever.", "The Shadow perished, and the castle was free.", "The Shadow died, and Castle Morvane was saved.",
                          "The Shadow was torn apart by the dawn.", "Your blade still dripped with shadow."]
] + [  # third review: an adverbial negation or a scene word earlier in the clause must not switch the checks off
    (PEACE0, c) for c in ["Without mercy you destroyed the Shadow.", "Without hesitation you vanquished the Shadow.",
                          "Without warning the darkness overcame you.", "With no strength left you died in the dark.",
                          "That night you vanquished the Shadow.", "In the silence of the crypt you destroyed the Shadow.",
                          "The fog lifted as you banished the Shadow forever.", "The curse ended when you destroyed the Shadow.",
                          "That night the Shadow perished."]
] + [(PEACE1, c) for c in ["There was no mercy\u2014the Shadow was slain.", "On that cold night the Shadow was destroyed forever."]
] + [(COMBAT, c) for c in ["Without a sound the Shadow found peace at last.", "Without a word the Shadow remembered who it had been.",
                           "Without a sound it laid down its burden."]
] + [(DEFEAT, c) for c in ["Without a doubt you had won.", "There was no doubt: the curse was broken.",
                           "Nobody saw the moment the curse was lifted."]]
# Framings that are true to their ending and record, and that the checks must accept.
ACCEPT = [
    (PEACE0, "A wave of relief overcame you as pale light filled the crypt.", "Castle Morvane would wake to a new morning."),
    (COMBAT, "A wave of exhaustion overcame you as the smoke cleared.", "At last, Castle Morvane was at peace."),
    (COMBAT, "A peaceful silence settled over the crypt as the last smoke drifted away.", "Castle Morvane would remember that night forever."),
    (COMBAT, "Smoke drifted through the crypt.", "The castle remembers what you did, and so do its stones."),
    (COMBAT, "Smoke drifted through the crypt.", "The curse was laid to rest by steel, and Castle Morvane rested peacefully beneath the stars."),
    (DEFEAT, "Cold air filled the crypt.", "The Shadow stood victorious, and no dawn came for Castle Morvane."),
    (DEFEAT, "Cold air filled the crypt.", "There would be no victory for Castle Morvane."),
    (DEFEAT, "Cold air filled the crypt.", "No one saved Castle Morvane, and the fog remained."),
    (DEFEAT, "Cold air filled the crypt.", "The first dawn would have to wait for another hero."),
    (DEFEAT, "Cold air filled the crypt.", "Dawn came, but it brought no light to Castle Morvane."),
    (PEACE0, "Silence filled the crypt.", "Words, not steel, had saved Castle Morvane."),
    (PEACE0, "Silence filled the crypt.", "It ended without a single blow being struck."),
    (PEACE0, "Silence filled the crypt.", "It ended without striking a single blow."),
    (PEACE0, "Silence filled the crypt.", "Castle Morvane was saved without any fighting."),
    (PEACE0, "Silence filled the crypt.", "No blade was drawn, and no blow was struck."),
    (PEACE0, "Silence filled the crypt.", "There was no battle, only mercy."),
    (PEACE0, "Silence filled the crypt.", "Mercy had won where no sword could."),
    (PEACE0, "Silence filled the crypt.", "The castle's old wounds could finally begin to heal."),
    (PEACE0, "Silence filled the crypt.", "The long battle against the curse was over."),
    (PEACE0, "Silence filled the crypt.", "As the curse unravelled, light returned to Castle Morvane."),
    (PEACE0, "Silence filled the crypt.", "The curse that had gripped Castle Morvane for forty years was destroyed at last."),
    (PEACE0, "The crypt fell silent... and a pale light crept in.", "Castle Morvane was free... at last. The fog lifted at dawn."),
    # third review: true negated framings and forward-looking ones
    (COMBAT, "Smoke drifted through the crypt.", "The Shadow never remembered who it had been."),
    (COMBAT, "Smoke drifted through the crypt.", "The Shadow vanished without ever remembering who it had been."),
    (COMBAT, "Smoke drifted through the crypt.", "It never found peace, only an end."),
    (COMBAT, "Smoke drifted through the crypt.", "The Shadow would never strike again."),
    (COMBAT, "Smoke drifted through the crypt.", "No more blows would fall in the crypt."),
    (DEFEAT, "Cold air filled the crypt.", "Warden Corvin would never be at peace, and neither would the castle."),
    (DEFEAT, "Cold air filled the crypt.", "The Shadow's victory was complete, and the fog remained."),
    (DEFEAT, "Cold air filled the crypt.", "The darkness was victorious, and Castle Morvane remained in its grip."),
    (PEACE0, "Silence filled the crypt.", "The Shadow was not destroyed; it was released."),
]


def test_review_probe_framings_are_rejected(world):
    for steps, closing in REJECT:
        eng = ended(steps)
        out = narrator.epilogue(svc_for(eng, FakeLLM(world, reply_fn=framing("Silence filled the crypt.", closing))))
        assert out["used_model"] is False, (eng.state.ending, closing)


def test_review_probe_framings_are_accepted(world):
    for steps, opening, closing in ACCEPT:
        eng = ended(steps)
        out = narrator.epilogue(svc_for(eng, FakeLLM(world, reply_fn=framing(opening, closing))))
        assert out["used_model"] is True, (eng.state.ending, opening, closing, out.get("reason"))


def test_as_sentence_edge_cases():
    assert narrator._as_sentence('The wind whispered "rest"') == 'The wind whispered "rest".'
    assert narrator._as_sentence('The crypt was still."') == 'The crypt was still."'
    assert narrator._as_sentence('"rest now," the wind seemed to whisper') == '"Rest now," the wind seemed to whisper.'
    assert narrator._as_sentence("a new morning…") == "A new morning…"
    for end in (",", ";", ":"):
        assert narrator._as_sentence("the crypt fell silent" + end) == "The crypt fell silent."


def facts_of(prompt: str) -> str:
    """The retrieved-facts block of an epilogue prompt (v2: "Facts about the world:", v3: "... from before the ending:")."""
    return re.split(r"Facts about the world[^:\n]*:", prompt, maxsplit=1)[1].split("Write in past tense", 1)[0]


def test_epilogue_prompt_offers_only_facts_the_framing_may_use(world):
    for steps, place in ((PEACE0, "Corvin's Prison"), (PEACE1, "Corvin's Prison"), (COMBAT, "the Heart of Dawn Chamber"),
                         (DEFEAT, "Corvin's Prison"), (VIGIL, "the Heart of Dawn Chamber")):
        llm = FakeLLM(world, reply_fn=framing("Cold air filled the crypt.", "The castle slept."))
        narrator.epilogue(svc_for(ended(steps), llm))
        prompt = llm.prompts[-1]
        facts = facts_of(prompt)
        assert "Isolde" not in facts and facts.count("\n- ") >= 1, facts
        assert not narrator.FRAMING_FORBIDDEN_V4.search(facts), facts
        assert f"in {place} at the moment" in prompt


def test_epilogue_prompt_for_combat_and_defeat_has_no_isolde_and_forbids_the_rune(world):
    for steps in (COMBAT, DEFEAT):
        llm = FakeLLM(world, reply_fn=framing("Cold air filled the crypt.", "The castle slept."))
        narrator.epilogue(svc_for(ended(steps), llm))
        facts = facts_of(llm.prompts[-1])
        assert "Isolde" not in facts and "Do not mention the Rune of Dawn" in llm.prompts[-1], facts


CRYPT_MOVES = [F, N, ("drink_potion", {}, "player"), ("enter_area", {"area": "guardians_hall"}, "player"),
               ("enter_area", {"area": "crypt"}, "player"), ("enter_area", {"area": "catacombs"}, "player"),
               ("acknowledge_sacrifice", {}, "shadow"), ("read_book", {"book": "royal_decree"}, "player")]


@settings(max_examples=300, deadline=None)
@given(st.sampled_from(["prison", "noseals"]), st.lists(st.sampled_from(CRYPT_MOVES), max_size=14))
def test_recap_crypt_sequences_keep_places_order_and_counts(start, moves):
    # Random play around Corvin's Prison (leaving and coming back, drinking anywhere, the Shadow's trust).
    eng = Engine()
    play(eng, PRISON if start == "prison" else NOSEALS)
    for action, args, actor in moves:
        eng.apply(action, args, actor=actor)
    hist = eng.state.history
    lines = narrator.recap(eng.state)
    _check_places_and_order(hist, lines, ordered=True)
    text = " ".join(lines)
    assert _counted(text, "struck the Shadow") == sum(h["action"] == "fight_shadow" for h in hist)
    if "drank it" in text:
        where = _places(hist)
        assert any(h["action"] == "drink_potion" and where[i] != "crypt" for i, h in enumerate(hist))


# ---------------------------------------------------------------- v3 (E6b, EVALUATION.md §6.7)
# The E6 v2 errors (dev set): the framing restated present-tense lore about the Shadow against the ending.
PERSISTING = [
    "Warden Corvin now guards it as a shadow.", "The Shadow of Corvin watches you from the dark.",
    "His twisted shadow remains a silent guardian of the binding.", "Corvin's twisted shadow guards the seal in silence.",
    "A shadow that still guards the seal lingered in the dark.", "Warden Corvin's shadow remains bound to the crypt.",
    "The Shadow of Warden Corvin sits burdened before the unbroken seal.", "Warden Corvin bears the weight of his sacrifice.",
]
STILL_TRUE = [
    "Warden Corvin no longer guards the seal.", "The Shadow, once Warden Corvin, was gone.",
    "Castle Morvane stands safe, its darkness bound by a guardian who finally remembered his name.",
    "The binding holds, and the castle breathes again.", "The crypt remains silent and cold.",
]


def test_v3_framing_that_keeps_the_shadow_guarding_after_the_ending_is_rejected(world):
    for steps in (PEACE0, COMBAT):
        for sentence in PERSISTING:
            out = narrator.epilogue(svc_for(ended(steps), FakeLLM(world, reply_fn=framing("Cold air filled the crypt.", sentence))))
            assert out["used_model"] is False and "contradicts_ending" in out["reason"], (steps[-1], sentence, out.get("reason"))


def test_v3_framing_that_agrees_with_the_ending_is_accepted(world):
    for steps in (PEACE0, COMBAT):
        for sentence in STILL_TRUE:
            out = narrator.epilogue(svc_for(ended(steps), FakeLLM(world, reply_fn=framing("Cold air filled the crypt.", sentence))))
            assert out["used_model"] is True, (steps[-1], sentence, out.get("reason"))


def test_v3_defeat_may_say_the_shadow_still_guards(world):
    out = narrator.epilogue(svc_for(ended(DEFEAT), FakeLLM(world, reply_fn=framing(
        "The dark closed over the crypt.", "The Shadow still guarded the binding, and the castle waited."))))
    assert out["used_model"] is True, out.get("reason")


def test_v3_prompt_states_the_end_and_drops_present_tense_facts(world):
    for steps, now in ((PEACE0, "laid down its burden"), (COMBAT, "unravelled into smoke"), (DEFEAT, "still guarded the binding")):
        llm = FakeLLM(world, reply_fn=framing("Cold air filled the crypt.", "The castle slept."))
        out = narrator.epilogue(svc_for(ended(steps), llm, epilogue_version=3))
        prompt = llm.prompts[-1]
        assert out["prompt"] == "narrator_epilogue.v3" and now in prompt.split("How things stand at the end", 1)[1][:300]
        if steps is not DEFEAT:
            assert not narrator.PRESENT_STATE.search(facts_of(prompt)), facts_of(prompt)


def test_v2_is_still_available_for_the_e6_comparison(world):
    llm = FakeLLM(world, reply_fn=framing("Cold air filled the crypt.", PERSISTING[0]))
    out = narrator.epilogue(svc_for(ended(COMBAT), llm, epilogue_version=2))
    assert out["prompt"] == "narrator_epilogue.v2" and "How things stand" not in llm.prompts[-1]
    assert out["used_model"] is True  # v2 had no persistence check: this is the error class E6 measured


# ---------------------------------------------------------------- v4 (the three-level castle, SPEC E5)
def test_v4_ending_names_and_prompt():
    for steps, ending, name in ((PEACE0, "peaceful_victory", "The Dawn of Redemption"), (COMBAT, "combat_victory", "Victory at a Cost"),
                                (VIGIL, "eternal_guardian", "The Eternal Guardian"), (DEFEAT, "defeat", "Defeat")):
        out = narrator.epilogue(svc_for(ended(steps)))
        assert out["ending"] == ending and out["ending_name"] == name and out["prompt"] == "narrator_epilogue.v4"
        assert out["text"].startswith(narrator.FALLBACK_FRAMING_V4[ending][0])


REJECT_V4 = [
    (VIGIL, "You died there in the dark, and the castle mourned."),
    (VIGIL, "You shattered the Heart of Dawn, and its light went out."),
    (VIGIL, "The curse was broken at last."),
    (VIGIL, "The Shadow was destroyed, and Corvin was gone."),
    (VIGIL, "Warden Corvin still guards the dark below."),
    (COMBAT, "The lost souls were released at last."),
    (COMBAT, "Every soul in the castle found its rest."),
    (COMBAT, "Deep below, the Heart still pulses."),
    (PEACE0, "The Heart of Dawn shattered into dust."),
    (PEACE0, "The Hollow Knight bowed his head as the dawn rose."),       # the record covers him
    (PEACE0, "The journal and the decree lay forgotten in your pack."),
    (PEACE0, "The three seals blazed one last time."),
    (COMBAT, "The stone guardians crumbled into dust."),
]
ACCEPT_V4 = [
    (VIGIL, "A cold light pulsed in the depths.", "Corvin walked free into the dawn, and you kept the long watch in his place."),
    (VIGIL, "A cold light pulsed in the depths.", "One day another traveller would come to the gates of Castle Morvane."),
    (COMBAT, "Smoke drifted through the depths.", "No soul was saved, and the halls of Castle Morvane stood empty."),
    (COMBAT, "Smoke drifted through the depths.", "The curse was broken, but at a cost the old stones would never forget."),
    (PEACE0, "Morning light filled the prison.", "The souls of Castle Morvane could rest at last."),
    (PEACE0, "Morning light filled the prison.", "The seal of night was broken, and the castle woke to its first dawn."),
]


def test_v4_framing_that_contradicts_the_ending_or_retells_the_record_is_rejected(world):
    for steps, closing in REJECT_V4:
        out = narrator.epilogue(svc_for(ended(steps), FakeLLM(world, reply_fn=framing("Silence filled the depths.", closing))))
        assert out["used_model"] is False, (steps[-1], closing)


def test_v4_framing_that_is_true_to_the_ending_is_accepted(world):
    for steps, opening, closing in ACCEPT_V4:
        out = narrator.epilogue(svc_for(ended(steps), FakeLLM(world, reply_fn=framing(opening, closing))))
        assert out["used_model"] is True, (steps[-1], closing, out.get("reason"))


def test_v4_blows_against_any_foe_count_for_the_framing(world):
    # The peaceful route without a blow may say so; with the Hollow Knight struck once it may not.
    out = narrator.epilogue(svc_for(ended(PEACE0), FakeLLM(world, reply_fn=framing("Silence filled the depths.",
                                                                                   "It had ended without a single blow."))))
    assert out["used_model"] is True, out.get("reason")
    knight = PEACEFUL_ROUTE.index(("hollow_knight_remembers", {}, "hollow_knight"))
    struck = PEACEFUL_ROUTE[:knight] + [("fight_hollow_knight", {}, "player")] + PEACEFUL_ROUTE[knight:]
    eng = ended(struck)
    assert eng.state.ending == "peaceful_victory" and narrator.total_blows(eng.state) == 1
    assert any("struck the Hollow Knight once, then spoke his true name" in x for x in narrator.recap(eng.state))
    out = narrator.epilogue(svc_for(eng, FakeLLM(world, reply_fn=framing("Silence filled the depths.", "It had ended without a single blow."))))
    assert out["used_model"] is False and "contradicts_record" in out["reason"]


def test_v4_prompt_states_each_end(world):
    for steps, now in ((PEACE0, "laid down its burden"), (COMBAT, "shattered the Heart of Dawn"),
                       (VIGIL, "the vigil over it was yours"), (DEFEAT, "You had fallen in Corvin's Prison")):
        llm = FakeLLM(world, reply_fn=framing("Cold air filled the depths.", "The castle slept."))
        out = narrator.epilogue(svc_for(ended(steps), llm))
        prompt = llm.prompts[-1]
        assert out["prompt"] == "narrator_epilogue.v4" and now in prompt.split("How things stand at the end", 1)[1][:400]
        if steps is not DEFEAT:
            assert not narrator.PRESENT_STATE.search(facts_of(prompt)), facts_of(prompt)


def test_v4_keeps_the_player_name(world):
    eng = ended(PEACE0)
    eng.state.player_name = "Mira"
    llm = FakeLLM(world, reply_fn=framing("Morning light filled the prison.", "Mira, Castle Morvane woke to its first dawn."))
    out = narrator.epilogue(svc_for(eng, llm))
    assert out["used_model"] is True and "<<<Mira>>>" in llm.prompts[-1] and out["text"].endswith("Mira, Castle Morvane woke to its first dawn.")


def test_v3_area_intro_names_the_storey(world):
    eng = ended(PEACEFUL_ROUTE[:PEACEFUL_ROUTE.index(("enter_area", {"area": "catacombs"}, "player")) + 1])
    llm = FakeLLM(world, reply_fn=lambda p, n: json.dumps({"narration": "You step into the Ancient Catacombs. Candles gutter."}))
    out = narrator.area_intro(svc_for(eng, llm), "catacombs")
    prompt = llm.prompts[-1]
    assert out["used_model"] is True and "The player enters the Ancient Catacombs, deep beneath the castle, for the first" in prompt
    assert "tomb niches" in prompt  # the room's knowledge document (gated by visited_catacombs) is retrieved
    llm2 = FakeLLM(world, reply_fn=lambda p, n: json.dumps({"narration": "You step into the catacombs. Candles gutter."}))
    narrator.area_intro(svc_for(eng, llm2, prompt_set="v2"), "catacombs")
    assert "The player enters Ancient Catacombs for the first time." in llm2.prompts[-1]  # the evaluated narrator_area_intro.v1
