"""The rules contract of the three-level expansion (docs/expansion_rules.md), tested against the engine.

World data, every action's preconditions and rejection reasons, every door and its opening side, every
invariant (states built to violate it), the transition checks, rewards, the endings and what they need,
Sir Aldric's verdicts, the Hollow Knight's peaceful path, the Seal of Mercy, the v2 save migration (on a
real save written by the v2 engine of commit 928bb5e), a seeded random walk over legal actions and a
softlock check.
"""
import copy
import json
import random
import re
from collections import deque

import pytest

from backend.engine import Engine, load_world
from backend.engine.rules import (
    BOOK_FLAGS, COMBAT_ACTIONS, DOOR_CONDITIONS, EVIDENCE, LOCATION_REQUIRES, NPC_ACTIONS, SEAL_LOCATIONS, SEALS,
    TRUTH_ANSWER, TRUTH_CHOICES, WORLD_ACTIONS, check_invariants, check_transition, enemies, mercy_impossible,
    quest_stage, verdict,
)
from backend.engine.saves import (
    SAVE_FORMAT, SAVE_VERSION, SaveError, checksum, list_saves, load_game, migrate_v2_state, save_game,
)
from backend.engine.state import ALL_FLAGS, ENDINGS, PROGRESS_FLAGS, VICTORIES
from tests.conftest import (
    COMBAT_AT_SHADOW, COMBAT_ROUTE, LEVEL1_TO_RUNE, PEACEFUL_ROUTE, ROUTES, VIGIL_ROUTE, all_steps, legal_steps, play,
)

VOICE = ("Another traveler carrying another lie. Before you raise your sword against me, ask your guardian what he "
         "did on the night the kingdom fell.")


# ====================================================================== helpers
def upto(route, action, **args):
    """The prefix of `route` up to and including the first step `action` with these args."""
    for i, (a, a_args, _) in enumerate(route):
        if a == action and all(a_args.get(k) == v for k, v in args.items()):
            return route[: i + 1]
    raise AssertionError(f"{action} {args} not in route")


def before(route, action, **args):
    """The prefix of `route` up to (not including) that step."""
    return upto(route, action, **args)[:-1]


def at(world, steps):
    e = Engine(world)
    play(e, steps)
    return e


def edited(world, steps, **changes):
    """A state reached by `steps`, then edited (flags=..., inventory=..., any GameState field)."""
    s = at(world, steps).state.clone()
    for key, value in changes.items():
        if key == "flags":
            s.flags.update(value)
        else:
            setattr(s, key, value)
    return s


def rejects(engine, action, args=None, actor="player", reason=None):
    """Apply and assert a rejection with `reason` that leaves the state unchanged."""
    snapshot = engine.state.to_dict()
    out = engine.apply(action, args or {}, actor=actor)
    assert not out.ok, f"{action} was accepted: {out.message}"
    if reason:
        assert out.reason == reason, (out.reason, out.message)
    assert engine.state.to_dict() == snapshot
    return out


def accepts(engine, action, args=None, actor="player"):
    out = engine.apply(action, args or {}, actor=actor)
    assert out.ok, (action, args, out.reason, out.message)
    return out


def go(engine, *areas):
    for area in areas:
        accepts(engine, "enter_area", {"area": area})


# the late peaceful state: Corvin's Prison, every door to it open, the three seals lit, the rune held
AT_PEACE = PEACEFUL_ROUTE[:-1]


# A real version 2 save, written by the v2 engine (commit 928bb5e) after the v2 route to the crypt and one blow
# against the Shadow (the shape is 928bb5e:backend/engine/saves.py, state.py).
V2_RECORD = {'format': 'mysterious-castle-save',
 'version': 2,
 'saved_at': '2026-12-06 21:58:57',
 'location': 'crypt',
 'turn': 18,
 'state': {'location': 'crypt',
           'health': 85,
           'max_health': 100,
           'inventory': ['iron_key', 'healing_potion', 'brass_key', 'magical_rune'],
           'flags': {'met_aldric': True,
                     'met_tomas': False,
                     'met_elowen': False,
                     'met_shadow': False,
                     'knight_trust': True,
                     'key_stolen': False,
                     'gate_open': True,
                     'visited_courtyard': True,
                     'tomas_hint': True,
                     'fountain_searched': True,
                     'chest_opened': True,
                     'library_open': True,
                     'visited_library': True,
                     'knows_brazier_order': True,
                     'reliquary_open': True,
                     'rune_taken': True,
                     'crypt_open': True,
                     'visited_crypt': True,
                     'aldric_offended': False},
           'shadow_hp': 40,
           'braziers_lit': ['sun', 'moon', 'star'],
           'ending': None,
           'turn': 18,
           'history': [{'turn': 1, 'action': 'talk_to', 'args': {'npc': 'aldric'}, 'event': 'You meet Sir Aldric.'},
                       {'turn': 2,
                        'action': 'give_iron_key',
                        'args': {},
                        'event': 'Sir Aldric trusts you and hands you the iron key.'},
                       {'turn': 3,
                        'action': 'open_door',
                        'args': {'door': 'courtyard_gate'},
                        'event': 'The iron key turns with a groan and the portcullis rises.'},
                       {'turn': 4,
                        'action': 'enter_area',
                        'args': {'area': 'courtyard'},
                        'event': 'You enter the Courtyard.'},
                       {'turn': 5,
                        'action': 'open_chest',
                        'args': {},
                        'event': 'The old chest creaks open. Inside lies a healing potion.'},
                       {'turn': 6,
                        'action': 'reveal_fountain_hint',
                        'args': {},
                        'event': 'Tomas admits he dropped the brass library key into the fountain.'},
                       {'turn': 7,
                        'action': 'search_fountain',
                        'args': {},
                        'event': 'You reach into the cold fountain basin and find a small brass key among the '
                                 'coins.'},
                       {'turn': 8,
                        'action': 'open_door',
                        'args': {'door': 'library_door'},
                        'event': 'The brass key clicks. The library door swings open on dusty hinges.'},
                       {'turn': 9,
                        'action': 'enter_area',
                        'args': {'area': 'library'},
                        'event': 'You enter the Great Library.'},
                       {'turn': 10,
                        'action': 'reveal_brazier_order',
                        'args': {},
                        'event': 'Elowen recites the Vigil Verse: Sun, then Moon, then Star.'},
                       {'turn': 11,
                        'action': 'light_brazier',
                        'args': {'brazier': 'sun'},
                        'event': 'The sun brazier bursts into flame.'},
                       {'turn': 12,
                        'action': 'light_brazier',
                        'args': {'brazier': 'moon'},
                        'event': 'The moon brazier bursts into flame.'},
                       {'turn': 13,
                        'action': 'light_brazier',
                        'args': {'brazier': 'star'},
                        'event': 'The third flame rises and the stone reliquary grinds open, revealing a glowing '
                                 'rune.'},
                       {'turn': 14,
                        'action': 'take_rune',
                        'args': {},
                        'event': 'You take the Rune of Dawn. It is warm, like sunlight on stone.'},
                       {'turn': 15,
                        'action': 'enter_area',
                        'args': {'area': 'courtyard'},
                        'event': 'You enter the Courtyard.'},
                       {'turn': 16,
                        'action': 'open_door',
                        'args': {'door': 'crypt_seal'},
                        'event': 'The Rune of Dawn glows warm. The seal fades and the crypt door opens.'},
                       {'turn': 17,
                        'action': 'enter_area',
                        'args': {'area': 'crypt'},
                        'event': 'You enter the Crypt.'},
                       {'turn': 18,
                        'action': 'fight_shadow',
                        'args': {},
                        'event': 'You strike the Shadow for 20 damage. It lashes back for 15.'}],
           'memory': {'aldric': [{'role': 'player', 'text': 'Please, sir knight, may I have the key?'}]},
           'notes': ['hint:fountain_key', 'hint:vigil_verse'],
           'player_name': 'Élise'},
 'player': {'position': [19.5, 0.1, -10.0], 'rotation': [0.0, 1.2, 0.0]},
 'checksum': '2a2636b3260a56f83f694537145da055b53b15df3b8c76f7a7ef4978b777d49f'}


# ====================================================================== world data
CONTRACT_LOCATIONS = {
    "castle_gate": ("Castle Entrance", 1, {"courtyard", "barracks"}),
    "barracks": ("Guard Barracks", 1, {"castle_gate"}),
    "courtyard": ("Central Courtyard", 1, {"castle_gate", "library", "chapel", "east_stair"}),
    "library": ("Great Library", 1, {"courtyard"}),
    "chapel": ("Abandoned Chapel", 1, {"courtyard", "catacombs"}),
    "east_stair": ("Eastern Staircase", 1, {"courtyard", "royal_gallery"}),
    "royal_gallery": ("Royal Galleries", 2, {"east_stair", "royal_hall", "alchemy_lab", "hall_of_memories", "throne_room"}),
    "royal_hall": ("Royal Hall", 2, {"royal_gallery", "bedchamber"}),
    "bedchamber": ("Royal Bedchamber", 2, {"royal_hall"}),
    "alchemy_lab": ("Alchemy Laboratory", 2, {"royal_gallery"}),
    "hall_of_memories": ("Hall of Memories", 2, {"royal_gallery"}),
    "throne_room": ("Throne Room", 2, {"royal_gallery", "hidden_stair"}),
    "hidden_stair": ("Hidden Staircase", 2, {"throne_room", "catacombs"}),
    "catacombs": ("Ancient Catacombs", 3, {"hidden_stair", "chapel", "lost_souls", "guardians_hall"}),
    "lost_souls": ("Chamber of Lost Souls", 3, {"catacombs"}),
    "guardians_hall": ("Hall of Guardians", 3, {"catacombs", "crypt"}),
    "crypt": ("Corvin's Prison", 3, {"guardians_hall", "heart_chamber"}),
    "heart_chamber": ("Heart of Dawn Chamber", 3, {"crypt"}),
}
CONTRACT_DOORS = {  # door: (between, flag, items, open_from)
    "courtyard_gate": ({"castle_gate", "courtyard"}, "gate_open", ["iron_key"], {"castle_gate", "courtyard"}),
    "library_door": ({"courtyard", "library"}, "library_open", ["brass_key"], {"courtyard", "library"}),
    "stair_seal": ({"courtyard", "east_stair"}, "stair_open", ["magical_rune"], {"courtyard", "east_stair"}),
    "hidden_door": ({"throne_room", "hidden_stair"}, "hidden_open", list(EVIDENCE), {"throne_room"}),
    "chapel_trapdoor": ({"chapel", "catacombs"}, "shortcut_open", [], {"catacombs"}),
    "prison_gate": ({"guardians_hall", "crypt"}, "prison_open", [], {"guardians_hall"}),
    "heart_door": ({"crypt", "heart_chamber"}, "heart_open", [], {"crypt"}),
}
CONTRACT_BOOKS = {  # book: (title, location or None for a held fragment, flag it sets)
    "chronicle": ("Chronicle of Morvane", "library", None),
    "hollow_night": ("A Hidden Account of the Hollow Night", "library", None),
    "vigil_verse": ("The Vigil Verse", "library", "knows_brazier_order"),
    "guard_roll": ("Roll of the Morvane Guard", "barracks", "knows_knight_name"),
    "guard_oath": ("Oath of the Morvane Guard", "barracks", "knows_guard_oath"),
    "watch_log": ("Sir Aldric's Watch Log", "barracks", None),
    "book_of_the_lost": ("Book of the Lost", "chapel", "knows_lost_names"),
    "isolde_portrait": ("Portrait of Lady Isolde", "royal_hall", "read_portrait"),
    "lab_notes": ("The Alchemist's Notes", "alchemy_lab", "knows_reagent"),
    "isolde_journal": ("Isolde's Journal", None, None),
    "royal_decree": ("Royal Decree", None, None),
}


def test_world_is_version_3_with_eighteen_locations(world):
    assert world.raw["version"] == 3 and world.raw["title"] == "Mysterious Castle: The Curse of Morvane"
    assert set(world.locations) == set(CONTRACT_LOCATIONS)
    for loc, (name, level, neighbours) in CONTRACT_LOCATIONS.items():
        data = world.locations[loc]
        assert (data["name"], data["level"], set(data["neighbors"])) == (name, level, neighbours), loc
        assert len(data["neighbors"]) == len(neighbours) and data["description"]
        for other in neighbours:  # every crossing works both ways
            assert loc in world.locations[other]["neighbors"]
    assert sum(1 for v in world.locations.values() if v["level"] == 1) == 6
    assert sum(1 for v in world.locations.values() if v["level"] == 2) == 7
    assert sum(1 for v in world.locations.values() if v["level"] == 3) == 5


def test_action_tables_flags_and_endings_follow_the_contract(world):
    new_owners = {"aldric_confesses": "aldric", "forgive_aldric": "aldric", "condemn_aldric": "aldric",
                  "enlist_aldric": "aldric", "reveal_passage": "tomas", "hollow_knight_remembers": "hollow_knight",
                  "fight_hollow_knight": "hollow_knight", "acknowledge_sacrifice": "shadow"}
    old_owners = {"give_iron_key": "aldric", "steal_key": "aldric", "forgive_player": "aldric",
                  "offend_aldric": "aldric", "reveal_fountain_hint": "tomas", "reveal_brazier_order": "elowen",
                  "negotiate_shadow": "shadow", "fight_shadow": "shadow"}
    assert NPC_ACTIONS == {**old_owners, **new_owners}
    assert set(NPC_ACTIONS.values()) <= set(world.npcs)
    new_world = {"search_desk", "use_reagent", "search_shelf", "view_memory", "fight_hollow_knight", "take_decree",
                 "fight_guardians", "recite_oath", "remember_souls", "activate_seal", "destroy_heart", "take_up_vigil"}
    old_world = {"talk_to", "enter_area", "open_door", "search_fountain", "open_chest", "read_book", "light_brazier",
                 "take_rune", "drink_potion", "fight_shadow"}
    assert set(WORLD_ACTIONS) == old_world | new_world
    assert COMBAT_ACTIONS == {"fight_shadow", "fight_hollow_knight", "fight_guardians"} <= set(WORLD_ACTIONS)
    assert ENDINGS == ("peaceful_victory", "combat_victory", "eternal_guardian", "defeat")
    assert VICTORIES == ENDINGS[:3]
    assert "crypt_open" not in ALL_FLAGS
    assert {"met_hollow_knight", "stair_open", "hidden_open", "shortcut_open", "prison_open", "heart_open",
            "seal_truth", "seal_courage", "seal_mercy", "heart_destroyed", "vigil_taken"} <= set(PROGRESS_FLAGS)
    assert set(PROGRESS_FLAGS) <= set(ALL_FLAGS) and "aldric_offended" in ALL_FLAGS
    for loc in world.locations:    # every location but the start has a visited flag
        assert (f"visited_{loc}" in PROGRESS_FLAGS) == (loc != world.raw["start_location"]), loc


def test_enemies_start_dormant(world):
    e = Engine(world)
    assert enemies(e.state) == e.view()["enemies"] == {
        "hollow_knight": {"hp": 60, "max_hp": 60, "status": "dormant"},
        "guardians": {"hp": 40, "max_hp": 40, "status": "dormant"},
        "shadow": {"hp": 60, "max_hp": 60, "status": "dormant"},
    }


def test_place_names_read_naturally(world):
    e = Engine(world)
    assert e.check("fight_shadow", {}).message == "You must be in Corvin's Prison."
    assert e.check("take_decree", {}).message == "You must be in the Throne Room."
    assert e.apply("enter_area", {"area": "barracks"}).message == "You enter the Guard Barracks."


def test_doors_follow_the_contract(world):
    assert set(world.doors) == set(CONTRACT_DOORS)  # crypt_seal is gone
    for door, (between, flag, items, sides) in CONTRACT_DOORS.items():
        data = world.doors[door]
        assert set(data["between"]) == between and data["flag"] == flag and data["requires_items"] == items, door
        assert set(data["open_from"]) == sides, door
        assert data["condition"] is None or data["condition"] in DOOR_CONDITIONS, door
        a, b = sorted(between)
        assert world.door_between(a, b) == door and b in world.locations[a]["neighbors"]
    assert world.doors["stair_seal"]["voice"] == VOICE
    assert "crypt_open" not in ALL_FLAGS and "crypt_seal" not in world.doors


def test_items_books_and_characters(world):
    assert set(world.items) == {"iron_key", "brass_key", "healing_potion", "magical_rune", *EVIDENCE}
    assert all(i["name"] and i["description"] for i in world.items.values())
    assert set(world.books) == set(CONTRACT_BOOKS)
    for book, (title, location, flag) in CONTRACT_BOOKS.items():
        data = world.books[book]
        assert data["title"] == title and len(data["text"]) > 80, book
        assert data.get("location") == location and BOOK_FLAGS.get(book) == flag, book
        if location is None:
            assert data["item"] == book and book in EVIDENCE
    assert "memory_crystal" not in world.books and len(world.raw["memory"]["text"]) > 200
    knight = world.npcs["hollow_knight"]
    assert knight["name"] == "The Hollow Knight" and knight["location"] == "throne_room" and knight["title"]
    assert {"persona", "speech_style", "goals", "allowed_intents", "model"} <= set(knight)
    assert {"greeting", "farewell", "small_talk", "ask_lore", "manipulation", "off_topic", "attack"} <= set(knight["allowed_intents"])
    for npc, data in world.npcs.items():
        assert set(data["allowed_intents"]) <= set(world.intents) and len(data["allowed_intents"]) <= 16
        assert f"met_{npc}" in ALL_FLAGS and npc in world.locations[data["location"]]["npcs"]
    for loc in world.locations:  # every room can be visited (first-visit narration needs the flag)
        assert loc == "castle_gate" or f"visited_{loc}" in ALL_FLAGS


def test_story_facts_changed_in_the_old_texts(world):
    chronicle, hidden = world.books["chronicle"]["text"], world.books["hollow_night"]["text"]
    for text in (chronicle, hidden):
        assert "Three hundred years" in text or "three hundred years" in text
        assert "forty" not in text.lower() and "Heart of Dawn" in text
    assert "Corvin stole the Heart of Dawn" in chronicle  # the official account blames him
    assert "bound the darkness with his own life" in hidden
    assert world.raw["brazier_solution"] == ["sun", "moon", "star"]
    assert "First the Sun" in world.books["vigil_verse"]["text"]
    for npc in ("aldric", "tomas", "elowen", "shadow"):
        assert "forty" not in world.npcs[npc]["persona"].lower()
        assert "three hundred years" in world.npcs[npc]["persona"]
    assert "Corvin's Prison" in world.npcs["shadow"]["persona"]


def test_seals_and_vials_agree_with_the_engine(world):
    assert {k: v["location"] for k, v in world.raw["seals"].items()} == SEAL_LOCATIONS
    assert set(world.raw["seals"]["truth"]["choices"]) == set(TRUTH_CHOICES)
    assert world.raw["seals"]["truth"]["answer"] == TRUTH_ANSWER == "council"
    assert world.raw["vials"] == ["silver", "crimson", "violet"] and world.raw["vial_solution"] == "silver"
    for flag in BOOK_FLAGS.values():
        assert flag in ALL_FLAGS


def _reachable(world, closed_flag=None):
    """Locations reachable from the gate when every door is opened as soon as the player stands on one of its
    opening sides, except the door with `closed_flag`, which stays shut (a one-sided door cannot be opened from
    the far side, so it does not count as a way in until its opening side is reached)."""
    opened = set()
    while True:
        seen, queue = {"castle_gate"}, deque(["castle_gate"])
        while queue:
            loc = queue.popleft()
            for nb in world.locations[loc]["neighbors"]:
                door = world.door_between(loc, nb)
                if door and door not in opened:
                    continue
                if nb not in seen:
                    seen.add(nb)
                    queue.append(nb)
        more = {d for d, door in world.doors.items()
                if d not in opened and door["flag"] != closed_flag and seen & set(door["open_from"])}
        if not more:
            return seen
        opened |= more


def test_reachability_table_matches_the_map(world):
    """LOCATION_REQUIRES is exactly the set of door flags every path from the gate crosses."""
    assert set(LOCATION_REQUIRES) == set(world.locations)
    door_flags = {d["flag"] for d in world.doors.values()}
    for flag in door_flags:
        cut = _reachable(world, closed_flag=flag)
        for loc, needed in LOCATION_REQUIRES.items():
            assert (flag in needed) == (loc not in cut), (loc, flag)


# ====================================================================== doors
def test_courtyard_gate_and_library_door_need_their_keys(world):
    e = at(world, [])
    rejects(e, "open_door", {"door": "courtyard_gate"}, reason="missing_item")
    rejects(e, "enter_area", {"area": "courtyard"}, reason="door_locked")
    rejects(e, "open_door", {"door": "library_door"}, reason="wrong_location")
    e = at(world, LEVEL1_TO_RUNE[:4])
    rejects(e, "open_door", {"door": "library_door"}, reason="missing_item")
    rejects(e, "enter_area", {"area": "library"}, reason="door_locked")
    rejects(e, "open_door", {"door": "courtyard_gate"}, reason="already_done")


def test_the_sun_seal_needs_the_rune_and_the_voice_speaks(world):
    e = at(world, LEVEL1_TO_RUNE[:9] + [("enter_area", {"area": "courtyard"}, "player")])
    rejects(e, "open_door", {"door": "stair_seal"}, reason="missing_item")
    rejects(e, "enter_area", {"area": "east_stair"}, reason="door_locked")
    rejects(e, "enter_area", {"area": "royal_gallery"}, reason="not_adjacent")
    e = at(world, LEVEL1_TO_RUNE + [("enter_area", {"area": "courtyard"}, "player")])
    out = accepts(e, "open_door", {"door": "stair_seal"})
    assert out.effects["voice"] == VOICE and out.effects["flags_set"] == ["stair_open"]
    assert "sun seal" in out.message and VOICE not in out.message
    go(e, "east_stair", "royal_gallery")
    assert e.view()["level"] == 2 and e.state.flag("visited_east_stair")


def test_the_hidden_door_needs_the_fragments_a_verdict_and_the_throne_room_side(world):
    e = at(world, before(PEACEFUL_ROUTE, "take_decree"))  # in the throne room, decree not yet taken
    rejects(e, "open_door", {"door": "hidden_door"}, reason="missing_item")
    accepts(e, "take_decree")
    rejects(e, "open_door", {"door": "hidden_door"}, reason="locked")  # fragments held, no verdict yet
    rejects(e, "enter_area", {"area": "hidden_stair"}, reason="door_locked")
    e = at(world, before(PEACEFUL_ROUTE, "open_door", door="hidden_door"))
    out = accepts(e, "open_door", {"door": "hidden_door"})
    assert out.effects["flags_set"] == ["hidden_open"]
    # from the stair side it does not open (only reachable in a hand-built state)
    s = edited(world, before(PEACEFUL_ROUTE, "open_door", door="hidden_door"), location="hidden_stair")
    assert e.check("open_door", {"door": "hidden_door"}, state=s).reason == "wrong_side"


def test_the_chapel_trapdoor_opens_only_from_the_catacombs(world):
    e = at(world, LEVEL1_TO_RUNE[:4] + [("enter_area", {"area": "chapel"}, "player")])
    rejects(e, "open_door", {"door": "chapel_trapdoor"}, reason="wrong_side")
    rejects(e, "enter_area", {"area": "catacombs"}, reason="door_locked")
    e = at(world, upto(PEACEFUL_ROUTE, "enter_area", area="catacombs"))
    out = accepts(e, "open_door", {"door": "chapel_trapdoor"})  # a lever: no item needed
    assert out.effects["flags_set"] == ["shortcut_open"]
    go(e, "chapel", "catacombs", "chapel", "courtyard")  # the shortcut works both ways once open
    assert e.view()["level"] == 1


def test_the_prison_gate_needs_the_guardians_overcome(world):
    e = at(world, before(COMBAT_ROUTE, "fight_guardians"))
    rejects(e, "open_door", {"door": "prison_gate"}, reason="locked")
    rejects(e, "enter_area", {"area": "crypt"}, reason="door_locked")
    accepts(e, "fight_guardians")
    rejects(e, "open_door", {"door": "prison_gate"}, reason="locked")  # one guardian still stands
    accepts(e, "fight_guardians")
    accepts(e, "open_door", {"door": "prison_gate"})
    s = edited(world, before(COMBAT_ROUTE, "open_door", door="prison_gate"), location="crypt")
    assert e.check("open_door", {"door": "prison_gate"}, state=s).reason == "wrong_side"


def test_the_heart_door_needs_the_fallen_shadow_or_truth_and_courage(world):
    e = at(world, COMBAT_ROUTE[:COMBAT_AT_SHADOW])  # in the prison, Shadow alive, no seals
    rejects(e, "open_door", {"door": "heart_door"}, reason="locked")
    rejects(e, "enter_area", {"area": "heart_chamber"}, reason="door_locked")
    for _ in range(2):
        accepts(e, "fight_shadow")
    rejects(e, "open_door", {"door": "heart_door"}, reason="locked")  # 20 HP left
    accepts(e, "fight_shadow")
    accepts(e, "open_door", {"door": "heart_door"})
    # truth alone is not enough; truth and courage open it with the Shadow alive
    s = edited(world, before(VIGIL_ROUTE, "open_door", door="heart_door"), flags={"seal_courage": False})
    assert check_invariants(s, world) == []
    assert Engine(world, s).check("open_door", {"door": "heart_door"}).reason == "locked"
    e = at(world, before(VIGIL_ROUTE, "open_door", door="heart_door"))
    assert e.state.shadow_hp == 60
    accepts(e, "open_door", {"door": "heart_door"})
    s = edited(world, VIGIL_ROUTE[:-1], flags={"heart_open": False})
    assert e.check("open_door", {"door": "heart_door"}, state=s).reason == "wrong_side"


def test_doors_never_close_and_unknown_doors_are_refused(world):
    tried = set()
    for steps in (AT_PEACE, COMBAT_ROUTE[:-1]):        # Corvin's Prison, then the Heart chamber
        e = at(world, steps)
        for door, data in world.doors.items():
            if e.state.location in data["between"] and e.state.flag(data["flag"]):
                rejects(e, "open_door", {"door": door}, reason="already_done")
                tried.add(door)
    assert tried == {"prison_gate", "heart_door"}
    e = at(world, AT_PEACE)
    rejects(e, "open_door", {"door": "crypt_seal"}, reason="invalid_argument")
    rejects(e, "open_door", {}, reason="invalid_argument")


# ====================================================================== documents
@pytest.mark.parametrize("book", [b for b, (_, loc, _) in CONTRACT_BOOKS.items() if loc])
def test_documents_are_read_only_where_they_lie(world, book):
    title, location, flag = CONTRACT_BOOKS[book]
    steps = {"library": LEVEL1_TO_RUNE[:9], "barracks": [("enter_area", {"area": "barracks"}, "player")],
             "chapel": LEVEL1_TO_RUNE[:4] + [("enter_area", {"area": "chapel"}, "player")],
             "royal_hall": before(PEACEFUL_ROUTE, "read_book", book="isolde_portrait"),
             "alchemy_lab": before(PEACEFUL_ROUTE, "read_book", book="lab_notes")}[location]
    rejects(at(world, []), "read_book", {"book": book}, reason="wrong_location")  # at the Castle Entrance
    e = at(world, steps)
    assert e.state.location == location
    if flag:
        assert not e.state.flag(flag)
    out = accepts(e, "read_book", {"book": book})
    assert out.effects["title"] == title and out.effects["text"] == world.books[book]["text"]
    assert f"book:{book}" in e.state.notes
    if flag:
        assert e.state.flag(flag) and out.effects["flags_set"] == [flag]
    accepts(e, "read_book", {"book": book})  # documents can be read again; the flag stays


def test_the_evidence_is_readable_anywhere_once_held(world):
    e = at(world, [])
    for item in ("isolde_journal", "royal_decree"):
        rejects(e, "read_book", {"book": item}, reason="missing_item")
    rejects(e, "read_book", {"book": "memory_crystal"}, reason="invalid_argument")
    rejects(e, "read_book", {"book": "no_such_book"}, reason="invalid_argument")
    e = at(world, AT_PEACE)  # far from where they were found
    for item in ("isolde_journal", "royal_decree"):
        flags = dict(e.state.flags)
        out = accepts(e, "read_book", {"book": item})
        assert out.effects["title"] == world.books[item]["title"] and "flags_set" not in out.effects
        assert e.state.flags == flags and e.state.has(item)


@pytest.mark.parametrize("order", [("chronicle", "hollow_night"), ("hollow_night", "chronicle")])
def test_reading_both_accounts_finds_the_contradiction(world, order):
    e = at(world, LEVEL1_TO_RUNE[:9])
    accepts(e, "read_book", {"book": order[0]})
    accepts(e, "read_book", {"book": "vigil_verse"})
    assert not e.state.flag("found_contradiction")
    out = accepts(e, "read_book", {"book": order[1]})
    assert e.state.flag("found_contradiction") and "found_contradiction" in out.effects["flags_set"]
    out = accepts(e, "read_book", {"book": order[0]})
    assert "flags_set" not in out.effects




# ====================================================================== Level II actions
def test_search_desk_needs_the_portrait_and_gives_the_journal_once(world):
    rejects(at(world, []), "search_desk", reason="wrong_location")
    s = before(PEACEFUL_ROUTE, "read_book", book="isolde_portrait")
    e = at(world, s + [("enter_area", {"area": "bedchamber"}, "player")])
    out = rejects(e, "search_desk", reason="needs_clue")
    assert out.message == "The desk's drawers hold nothing but dust."
    e = at(world, before(PEACEFUL_ROUTE, "search_desk"))
    out = accepts(e, "search_desk")
    assert out.effects["items_added"] == ["isolde_journal"] and e.state.flag("desk_searched")
    rejects(e, "search_desk", reason="already_done")
    assert e.state.inventory.count("isolde_journal") == 1


def test_use_reagent_wrong_vials_hurt_and_may_be_retried(world):
    e = at(world, before(PEACEFUL_ROUTE, "use_reagent"))
    rejects(e, "use_reagent", {"vial": "golden"}, reason="invalid_argument")
    rejects(e, "use_reagent", {}, reason="invalid_argument")
    for vial, health in (("crimson", 90), ("violet", 80), ("crimson", 70)):
        out = accepts(e, "use_reagent", {"vial": vial})
        assert e.state.health == health and out.effects["health_delta"] == -10 and not e.state.flag("crystal_awakened")
        assert not e.state.has("memory_crystal")
    out = accepts(e, "use_reagent", {"vial": "silver"})
    assert out.effects["items_added"] == ["memory_crystal"] and e.state.flag("crystal_awakened")
    for vial in ("silver", "crimson"):
        rejects(e, "use_reagent", {"vial": vial}, reason="already_done")
    rejects(at(world, AT_PEACE), "use_reagent", {"vial": "silver"}, reason="wrong_location")


def test_a_wrong_vial_can_be_fatal(world):
    e = at(world, before(PEACEFUL_ROUTE, "use_reagent"))
    for _ in range(10):
        e.apply("use_reagent", {"vial": "violet"})
    assert e.state.health == 0 and e.state.ending == "defeat"
    rejects(e, "use_reagent", {"vial": "silver"}, reason="game_over")


def test_search_shelf_gives_the_second_potion_only_to_an_empty_hand(world):
    e = at(world, before(PEACEFUL_ROUTE, "use_reagent"))
    assert e.state.has("healing_potion")  # the chest's potion
    rejects(e, "search_shelf", reason="not_needed")  # it would be lost: items are unique
    assert not e.state.flag("shelf_searched")
    e = at(world, before(COMBAT_ROUTE, "search_shelf"))  # the chest's potion was drunk
    out = accepts(e, "search_shelf")
    assert out.effects["items_added"] == ["healing_potion"] and e.state.flag("shelf_searched")
    rejects(e, "search_shelf", reason="already_done")
    accepts(e, "enter_area", {"area": "royal_gallery"})
    rejects(e, "search_shelf", reason="wrong_location")


def test_open_chest_is_refused_while_the_shelf_potion_is_held(world):
    # the shelf's potion taken first (the chest skipped): the chest refuses with a clear reason, not a rollback
    e = at(world, [st for st in before(COMBAT_ROUTE, "search_shelf") if st[0] not in ("open_chest", "drink_potion")])
    assert not e.state.has("healing_potion")
    accepts(e, "search_shelf")
    for area in ("royal_gallery", "east_stair", "courtyard"):
        accepts(e, "enter_area", {"area": area})
    rejects(e, "open_chest", reason="not_needed")
    assert not e.state.flag("chest_opened")
    accepts(e, "drink_potion")
    accepts(e, "open_chest")
    assert e.state.has("healing_potion") and e.state.flag("chest_opened")


def test_view_memory_needs_the_crystal_once(world):
    e = at(world, before(PEACEFUL_ROUTE, "use_reagent") + [("enter_area", {"area": "royal_gallery"}, "player"),
                                                           ("enter_area", {"area": "hall_of_memories"}, "player")])
    rejects(e, "view_memory", reason="missing_item")
    e = at(world, before(PEACEFUL_ROUTE, "view_memory"))
    out = accepts(e, "view_memory")
    assert out.effects["text"] == world.raw["memory"]["text"] and out.effects["title"]
    # The memory shows the captain at Corvin's side but does not name him: his name is learned from the Roll of
    # the Guard (knows_knight_name), which the redemption needs.
    assert e.state.flag("memory_seen") and "the Captain of the Guard at his side" in out.effects["text"]
    assert not re.search(r"\b(gareth|vane)\b", out.effects["text"], re.I)
    rejects(e, "view_memory", reason="already_done")
    rejects(at(world, AT_PEACE), "view_memory", reason="wrong_location")


def test_fighting_the_hollow_knight(world):
    e = at(world, before(COMBAT_ROUTE, "fight_hollow_knight"))
    health = e.state.health
    rejects(e, "take_decree", reason="guarded")
    out = accepts(e, "fight_hollow_knight")
    assert e.state.knight_hp == 40 and e.state.health == health - 12
    assert out.effects["knight_delta"] == -20 and out.effects["health_delta"] == -12 and out.effects["enemy"] == "hollow_knight"
    assert e.view()["enemies"]["hollow_knight"]["status"] == "fighting"
    accepts(e, "fight_hollow_knight", actor="hollow_knight")  # proposed by him for the attack intent
    out = accepts(e, "fight_hollow_knight")
    assert e.state.knight_hp == 0 and e.state.health == health - 24 and "health_delta" not in out.effects
    assert e.state.ending is None and e.view()["enemies"]["hollow_knight"]["status"] == "defeated"
    rejects(e, "fight_hollow_knight", reason="already_done")
    rejects(e, "hollow_knight_remembers", actor="hollow_knight", reason="already_done")
    accepts(e, "take_decree")
    rejects(e, "take_decree", reason="already_done")
    rejects(e, "fight_hollow_knight", actor="shadow", reason="not_allowed_for_actor")
    rejects(at(world, []), "fight_hollow_knight", reason="wrong_location")


@pytest.mark.parametrize("name, memory", [(False, False), (True, False), (False, True), (True, True)])
def test_the_hollow_knight_remembers_only_with_his_name_and_the_memory(world, name, memory):
    """The peaceful path needs knows_knight_name AND memory_seen; otherwise it is refused and nothing changes."""
    s = edited(world, before(VIGIL_ROUTE, "fight_hollow_knight"),
               flags={"knows_knight_name": name, "memory_seen": memory})
    assert check_invariants(s, world) == []
    e = Engine(world, s)
    if name and memory:
        accepts(e, "hollow_knight_remembers", actor="hollow_knight")
        assert e.state.flag("hollow_knight_redeemed") and e.view()["enemies"]["hollow_knight"]["status"] == "redeemed"
        rejects(e, "fight_hollow_knight", reason="not_needed")  # he cannot be attacked any more
        rejects(e, "fight_hollow_knight", actor="hollow_knight", reason="not_needed")
        rejects(e, "hollow_knight_remembers", actor="hollow_knight", reason="already_done")
        accepts(e, "take_decree")
    else:
        rejects(e, "hollow_knight_remembers", actor="hollow_knight", reason="needs_evidence")
        rejects(e, "take_decree", reason="guarded")
    rejects(e, "hollow_knight_remembers", reason="not_player_action")


def test_redemption_after_some_blows(world):
    e = at(world, before(PEACEFUL_ROUTE, "hollow_knight_remembers"))
    accepts(e, "fight_hollow_knight")
    accepts(e, "hollow_knight_remembers", actor="hollow_knight")
    assert e.state.knight_hp == 40 and e.state.flag("hollow_knight_redeemed") and check_invariants(e.state, world) == []


# ====================================================================== Sir Aldric and Tomas
def test_aldric_confesses_only_to_the_three_fragments(world):
    e = at(world, LEVEL1_TO_RUNE[:2])
    rejects(e, "aldric_confesses", actor="aldric", reason="needs_evidence")
    for verdict_action in ("forgive_aldric", "condemn_aldric", "enlist_aldric"):
        rejects(e, verdict_action, actor="aldric", reason="not_ready")
    s = edited(world, before(PEACEFUL_ROUTE, "aldric_confesses"))
    for missing in EVIDENCE:
        partial = s.clone()
        partial.inventory.remove(missing)
        assert Engine(world, partial).check("aldric_confesses").reason == "needs_evidence"
    e = at(world, before(PEACEFUL_ROUTE, "aldric_confesses"))
    rejects(e, "aldric_confesses", reason="not_player_action")
    rejects(e, "aldric_confesses", actor="tomas", reason="not_allowed_for_actor")
    accepts(e, "aldric_confesses", actor="aldric")
    rejects(e, "aldric_confesses", actor="aldric", reason="already_done")
    accepts(e, "enter_area", {"area": "courtyard"})
    rejects(e, "forgive_aldric", actor="aldric", reason="wrong_location")


@pytest.mark.parametrize("action, flag, name", [("forgive_aldric", "aldric_forgiven", "forgiven"),
                                                ("condemn_aldric", "aldric_condemned", "condemned"),
                                                ("enlist_aldric", "aldric_enlisted", "enlisted")])
def test_aldric_verdicts_are_exclusive(world, action, flag, name):
    e = at(world, upto(PEACEFUL_ROUTE, "aldric_confesses"))
    knew_oath = e.state.flag("knows_guard_oath")
    accepts(e, action, actor="aldric")
    assert e.state.flag(flag) and verdict(e.state) == name and e.view()["verdict"] == name
    for other in ("forgive_aldric", "condemn_aldric", "enlist_aldric"):
        rejects(e, other, actor="aldric", reason="already_done")
    assert sum(e.state.flag(f) for f in ("aldric_forgiven", "aldric_condemned", "aldric_enlisted")) == 1
    if action == "enlist_aldric":
        assert e.state.flag("knows_guard_oath")
    else:
        assert e.state.flag("knows_guard_oath") == knew_oath


def test_enlisted_aldric_teaches_the_oath(world):
    e = at(world, upto(VIGIL_ROUTE, "aldric_confesses"))
    assert not e.state.flag("knows_guard_oath")
    out = accepts(e, "enlist_aldric", actor="aldric")
    assert set(out.effects["flags_set"]) == {"aldric_enlisted", "knows_guard_oath"}


def test_tomas_reveals_the_passage_only_to_the_decree(world):
    e = at(world, LEVEL1_TO_RUNE[:4])
    rejects(e, "reveal_passage", actor="tomas", reason="needs_evidence")
    e = at(world, before(PEACEFUL_ROUTE, "reveal_passage"))
    rejects(e, "reveal_passage", reason="not_player_action")
    accepts(e, "reveal_passage", actor="tomas")
    assert e.state.flag("tomas_passage_hint") and "hint:hidden_stair" in e.state.notes
    rejects(e, "reveal_passage", actor="tomas", reason="already_done")


# ====================================================================== Level III actions
def test_the_stone_guardians_by_blade(world):
    e = at(world, before(COMBAT_ROUTE, "fight_guardians"))
    health = e.state.health
    rejects(e, "recite_oath", reason="needs_clue")  # the barracks were never visited
    out = accepts(e, "fight_guardians")
    assert e.state.guardians_hp == 20 and e.state.health == health - 10 and out.effects["guardians_delta"] == -20
    assert e.view()["enemies"]["guardians"]["status"] == "fighting" and not e.state.flag("guardians_overcome")
    out = accepts(e, "fight_guardians")
    assert e.state.guardians_hp == 0 and e.state.health == health - 10 and e.state.flag("guardians_overcome")
    assert e.view()["enemies"]["guardians"]["status"] == "defeated" and not e.state.flag("oath_recited")
    rejects(e, "fight_guardians", reason="already_done")
    rejects(e, "recite_oath", reason="already_done")


def test_the_stone_guardians_by_oath_even_after_a_blow(world):
    e = at(world, before(PEACEFUL_ROUTE, "recite_oath"))
    accepts(e, "fight_guardians")
    out = accepts(e, "recite_oath")
    assert e.state.flag("guardians_overcome") and e.state.flag("oath_recited") and e.state.guardians_hp == 20
    assert set(out.effects["flags_set"]) == {"oath_recited", "guardians_overcome"}
    assert e.view()["enemies"]["guardians"]["status"] == "redeemed"
    rejects(e, "fight_guardians", reason="already_done")  # no damage dealt by the oath, and no more fighting
    rejects(at(world, AT_PEACE), "recite_oath", reason="wrong_location")


def test_remember_souls_needs_their_names(world):
    s = edited(world, before(PEACEFUL_ROUTE, "remember_souls"), flags={"knows_lost_names": False})
    assert check_invariants(s, world) == []
    rejects(Engine(world, s), "remember_souls", reason="needs_clue")
    e = at(world, before(PEACEFUL_ROUTE, "remember_souls"))
    accepts(e, "remember_souls")
    rejects(e, "remember_souls", reason="already_done")
    rejects(at(world, AT_PEACE), "remember_souls", reason="wrong_location")


def test_the_seal_of_truth(world):
    e = at(world, before(PEACEFUL_ROUTE, "activate_seal", seal="truth"))
    rejects(e, "activate_seal", {"seal": "sun"}, reason="invalid_argument")
    rejects(e, "activate_seal", {}, reason="invalid_argument")
    for answer in ("corvin", "aldric", "", "the council", None):
        args = {"seal": "truth"} if answer is None else {"seal": "truth", "answer": answer}
        rejects(e, "activate_seal", args, reason="wrong_answer")  # refused, and no damage
    assert e.state.health == 100
    rejects(e, "activate_seal", {"seal": "courage"}, reason="wrong_location")
    out = accepts(e, "activate_seal", {"seal": "truth", "answer": "council"})
    assert e.state.flag("seal_truth") and out.effects["seal"] == "truth" and e.view()["seals"]["truth"]
    rejects(e, "activate_seal", {"seal": "truth", "answer": "council"}, reason="already_done")
    # without the memory seen (the combat route never saw it)
    e = at(world, upto(COMBAT_ROUTE, "enter_area", area="catacombs"))
    rejects(e, "activate_seal", {"seal": "truth", "answer": "council"}, reason="needs_evidence")
    # without a fragment (only in a hand-built state: the hidden door already needs all three)
    s = edited(world, before(PEACEFUL_ROUTE, "activate_seal", seal="truth"))
    s.inventory.remove("royal_decree")
    assert Engine(world, s).check("activate_seal", {"seal": "truth", "answer": "council"}).reason == "missing_item"


def test_the_seal_of_courage(world):
    e = at(world, before(COMBAT_ROUTE, "fight_guardians"))
    rejects(e, "activate_seal", {"seal": "courage"}, reason="not_ready")
    accepts(e, "fight_guardians")
    accepts(e, "fight_guardians")
    accepts(e, "activate_seal", {"seal": "courage"})
    rejects(e, "activate_seal", {"seal": "courage"}, reason="already_done")


def test_the_seal_of_mercy_needs_souls_corvin_and_one_act_of_mercy(world):
    base = edited(world, before(PEACEFUL_ROUTE, "activate_seal", seal="mercy"))
    assert Engine(world, base.clone()).check("activate_seal", {"seal": "mercy"}).ok
    for flag in ("souls_remembered", "corvin_understood"):
        s = base.clone()
        s.flags[flag] = False
        assert check_invariants(s, world) == []
        assert Engine(world, s).check("activate_seal", {"seal": "mercy"}).reason == "not_ready"
    # mercy_shown := hollow_knight_redeemed OR aldric_forgiven OR aldric_enlisted
    for redeemed, verdict_flag, ok in ((True, "aldric_condemned", True), (False, "aldric_forgiven", True),
                                       (False, "aldric_enlisted", True), (False, "aldric_condemned", False)):
        s = base.clone()
        s.flags.update({"hollow_knight_redeemed": redeemed, "aldric_forgiven": False, verdict_flag: True})
        if not redeemed:
            s.knight_hp = 0  # the decree was then taken by force
        assert check_invariants(s, world) == [], verdict_flag
        out = Engine(world, s).apply("activate_seal", {"seal": "mercy"})
        assert out.ok == ok, (redeemed, verdict_flag, out.reason)
        if not ok:
            assert out.reason == "not_ready" and "mercy" in out.message and mercy_impossible(s)


def test_acknowledge_sacrifice_needs_the_memory(world):
    e = at(world, COMBAT_ROUTE[:COMBAT_AT_SHADOW])
    rejects(e, "acknowledge_sacrifice", actor="shadow", reason="needs_evidence")
    rejects(e, "acknowledge_sacrifice", reason="not_player_action")
    e = at(world, before(PEACEFUL_ROUTE, "acknowledge_sacrifice"))
    accepts(e, "acknowledge_sacrifice", actor="shadow")
    assert e.state.flag("corvin_understood")
    rejects(e, "acknowledge_sacrifice", actor="shadow", reason="already_done")


def test_the_fallen_shadow_ends_nothing(world):
    e = at(world, COMBAT_ROUTE[:COMBAT_AT_SHADOW])
    for _ in range(3):
        accepts(e, "fight_shadow", actor="shadow")  # also proposable by the Shadow for the attack intent
    assert e.state.shadow_hp == 0 and e.state.ending is None and check_invariants(e.state, world) == []
    assert e.view()["enemies"]["shadow"]["status"] == "defeated"
    for action in ("negotiate_shadow", "acknowledge_sacrifice", "fight_shadow"):
        rejects(e, action, actor="shadow", reason="already_done")
    rejects(e, "fight_shadow", reason="already_done")
    assert quest_stage(e.state) == "face_shadow" and "destroy the Heart" in e.view()["objective"]




# ====================================================================== endings
@pytest.mark.parametrize("ending", sorted(ROUTES))
def test_each_route_reaches_its_ending(world, ending):
    e = at(world, ROUTES[ending])
    s = e.state
    assert s.ending == ending and check_invariants(s, world) == [] and quest_stage(s) == "ended"
    assert e.view()["quests"][2]["done"] and not any(q["active"] for q in e.view()["quests"])
    for action, args, actor in all_steps(world):
        assert not e.check(action, args).ok  # nothing after an ending
    rejects(e, "talk_to", {"npc": "aldric"}, reason="game_over")
    if ending == "peaceful_victory":
        assert all(s.flag(f"seal_{x}") for x in SEALS) and not s.has("magical_rune") and s.shadow_hp == 60
        assert e.view()["enemies"]["shadow"]["status"] == "redeemed"
    if ending == "combat_victory":
        assert s.flag("heart_destroyed") and s.shadow_hp == 0 and s.health == 56
    if ending == "eternal_guardian":
        assert s.flag("vigil_taken") and s.shadow_hp == 60 and not s.flag("seal_mercy")
        assert e.view()["enemies"]["shadow"]["status"] == "redeemed"


def test_defeat_is_reachable_from_any_damage(world):
    e = at(world, COMBAT_ROUTE[:COMBAT_AT_SHADOW])
    while e.state.ending is None:
        if e.state.shadow_hp > 20:
            accepts(e, "fight_shadow")
        else:
            accepts(e, "negotiate_shadow", actor="shadow")
    assert e.state.ending == "defeat" and e.state.health == 0
    e = at(world, before(COMBAT_ROUTE, "fight_guardians"))
    e.state.health = 10  # a hurt traveller: the guardians answer the first blow
    accepts(e, "fight_guardians")
    assert e.state.ending == "defeat"
    e = at(world, before(COMBAT_ROUTE, "fight_hollow_knight"))
    e.state.health = 12
    accepts(e, "fight_hollow_knight")
    assert e.state.ending == "defeat" and e.state.knight_hp == 40


def test_negotiation_without_a_seal_fails_and_costs_15(world):
    e = at(world, COMBAT_ROUTE[:COMBAT_AT_SHADOW])
    health = e.state.health
    out = accepts(e, "negotiate_shadow", actor="shadow")
    assert e.state.ending is None and e.state.health == health - 15 and e.state.has("magical_rune")
    assert "the seals are dark" in out.message and out.effects["health_delta"] == -15


@pytest.mark.parametrize("dark", ["truth", "courage", "mercy"])
def test_negotiation_with_two_seals_fails(world, dark):
    s = edited(world, AT_PEACE, flags={f"seal_{dark}": False})
    assert check_invariants(s, world) == []
    e = Engine(world, s)
    out = accepts(e, "negotiate_shadow", actor="shadow")
    assert e.state.ending is None and e.state.health == 85 and f"Seal of {dark.capitalize()} is dark" in out.message


def test_negotiation_without_the_rune_fails(world):
    s = edited(world, AT_PEACE)
    s.inventory.remove("magical_rune")
    e = Engine(world, s)
    out = accepts(e, "negotiate_shadow", actor="shadow")
    assert e.state.ending is None and "you carry no dawn" in out.message


def test_peace_still_possible_after_blows_but_not_after_the_fall(world):
    e = at(world, AT_PEACE)
    accepts(e, "fight_shadow")
    accepts(e, "fight_shadow")
    accepts(e, "negotiate_shadow", actor="shadow")
    assert e.state.ending == "peaceful_victory" and e.state.shadow_hp == 20
    e = at(world, AT_PEACE)
    for _ in range(3):
        accepts(e, "fight_shadow")
    rejects(e, "negotiate_shadow", actor="shadow", reason="already_done")


def test_destroy_heart_with_the_shadow_alive_is_refused(world):
    e = at(world, VIGIL_ROUTE[:-1])  # at the Heart through the seals, the Shadow alive
    rejects(e, "destroy_heart", reason="not_ready")
    rejects(at(world, COMBAT_ROUTE[:COMBAT_AT_SHADOW]), "destroy_heart", reason="wrong_location")


def test_take_up_vigil_after_the_shadow_is_defeated_is_refused(world):
    s = edited(world, COMBAT_ROUTE[:-1], flags={"seal_truth": True, "seal_courage": True, "memory_seen": True,
                                                "corvin_understood": True})
    assert s.shadow_hp == 0 and s.location == "heart_chamber"
    e = Engine(world, s)
    rejects(e, "take_up_vigil", reason="not_ready")
    rejects(at(world, COMBAT_ROUTE[:-1]), "take_up_vigil", reason="not_ready")


@pytest.mark.parametrize("missing", ["seal_truth", "seal_courage", "corvin_understood"])
def test_take_up_vigil_needs_truth_courage_and_corvin(world, missing):
    s = edited(world, VIGIL_ROUTE[:-1], flags={missing: False})
    assert Engine(world, s).check("take_up_vigil").reason == "not_ready"
    assert Engine(world, edited(world, VIGIL_ROUTE[:-1])).check("take_up_vigil").ok


def test_the_shadow_falling_is_not_combat_victory(world):
    e = at(world, COMBAT_ROUTE[:-1])
    assert e.state.shadow_hp == 0 and e.state.ending is None and e.state.location == "heart_chamber"
    out = accepts(e, "destroy_heart")
    assert out.effects["ending"] == "combat_victory" and e.state.flag("heart_destroyed")


def test_no_ending_without_its_conditions_over_every_reachable_prefix(world):
    """Along every route, at every step, an ending action is accepted only when the contract allows it."""
    for route in ROUTES.values():
        e = Engine(world)
        for step in route:
            s = e.state
            if s.ending is None:
                seals = all(s.flag(f"seal_{x}") for x in SEALS)
                assert e.check("destroy_heart").ok == (s.location == "heart_chamber" and s.shadow_hp == 0)
                assert e.check("take_up_vigil").ok == (
                    s.location == "heart_chamber" and s.shadow_hp > 0 and s.flag("seal_truth")
                    and s.flag("seal_courage") and s.flag("corvin_understood"))
                if e.check("negotiate_shadow").ok:
                    trial = Engine(world, s.clone())
                    trial.apply("negotiate_shadow", actor="shadow")
                    assert (trial.state.ending == "peaceful_victory") == (seals and s.has("magical_rune"))
            play(e, [step])


# ====================================================================== invariants
def _late():
    """A rich valid state: Corvin's Prison, every door to it open, the three seals lit, the rune held."""
    return at(load_world(), AT_PEACE).state.clone()


def _set(**flags):
    def edit(s):
        s.flags.update(flags)
    return edit


def _drop(item):
    def edit(s):
        s.inventory.remove(item)
    return edit


def _field(name, value):
    def edit(s):
        setattr(s, name, value)
    return edit


def _both(*edits):
    def edit(s):
        for one in edits:
            one(s)
    return edit


INVARIANT_CASES = [
    # bounds
    ("knight_hp_bounds", _field("knight_hp", 61)), ("knight_hp_bounds", _field("knight_hp", -1)),
    ("guardians_hp_bounds", _field("guardians_hp", 41)), ("guardians_hp_bounds", _field("guardians_hp", -5)),
    ("shadow_hp_bounds", _field("shadow_hp", 61)), ("health_bounds", _field("health", 101)),
    ("inventory_unique", lambda s: s.inventory.append("iron_key")),
    ("inventory_registered", lambda s: s.inventory.append("crypt_key")),
    # doors
    ("gate_needs_iron_key", _drop("iron_key")), ("library_needs_brass_key", _drop("brass_key")),
    ("stair_needs_rune", _set(rune_taken=False)),
    ("hidden_door_needs_fragments_and_verdict", _drop("royal_decree")),
    ("hidden_door_needs_fragments_and_verdict", _set(aldric_forgiven=False)),
    ("prison_needs_guardians_overcome", _both(_set(guardians_overcome=False, oath_recited=False, seal_courage=False))),
    ("heart_door_needs_shadow_or_seals", _set(heart_open=True, seal_courage=False)),
    ("shortcut_opened_from_below", _set(visited_catacombs=False)),
    # sources
    ("journal_source", _set(desk_searched=False)), ("journal_source", _drop("isolde_journal")),
    ("desk_needs_portrait", _set(read_portrait=False)),
    ("crystal_source", _set(crystal_awakened=False)), ("crystal_source", _drop("memory_crystal")),
    ("decree_source", _set(decree_taken=False)), ("decree_source", _drop("royal_decree")),
    ("decree_needs_knight_resolved", _set(hollow_knight_redeemed=False)),
    ("potion_source", _set(chest_opened=False, shelf_searched=False)),
    ("rune_source", _set(rune_taken=False)), ("rune_needs_reliquary", _set(reliquary_open=False)),
    # the Hollow Knight
    ("redeemed_knight_lives", _field("knight_hp", 0)),
    ("redemption_needs_name_and_memory", _set(knows_knight_name=False)),
    ("redemption_needs_name_and_memory", _set(memory_seen=False)),
    # the guardians
    ("guardians_overcome_by_blade_or_oath", _set(oath_recited=False)),
    ("guardians_overcome_by_blade_or_oath", _both(_field("guardians_hp", 0), _set(guardians_overcome=False))),
    ("oath_needs_knowledge", _set(knows_guard_oath=False)),
    # Sir Aldric
    ("one_verdict", _set(aldric_condemned=True)), ("one_verdict", _set(aldric_enlisted=True)),
    ("verdict_needs_confession", _set(aldric_confessed=False)),
    ("confession_needs_fragments", _drop("isolde_journal")),
    ("enlisted_teaches_oath", _set(aldric_forgiven=False, aldric_enlisted=True, knows_guard_oath=False)),
    # memory and seals
    ("memory_needs_crystal", _drop("memory_crystal")),
    ("understanding_needs_memory", _set(memory_seen=False)),
    ("seal_truth_conditions", _set(memory_seen=False)), ("seal_truth_conditions", _drop("royal_decree")),
    ("seal_courage_conditions", _set(guardians_overcome=False)),
    ("seal_mercy_conditions", _set(souls_remembered=False)), ("seal_mercy_conditions", _set(corvin_understood=False)),
    ("seal_mercy_conditions", _both(_set(hollow_knight_redeemed=False, aldric_forgiven=False, aldric_condemned=True),
                                    _field("knight_hp", 0))),
    ("souls_need_names", _set(knows_lost_names=False)),
    # endings
    ("peaceful_conditions", _both(_field("ending", "peaceful_victory"), _set(seal_mercy=False), _drop("magical_rune"))),
    ("peaceful_conditions", _field("ending", "peaceful_victory")),   # the rune is still held
    ("peaceful_conditions", _both(_field("ending", "peaceful_victory"), _drop("magical_rune"), _field("shadow_hp", 0))),
    ("combat_victory_is_heart_destroyed", _both(_field("ending", "combat_victory"), _field("shadow_hp", 0))),
    ("combat_victory_is_heart_destroyed", _both(_set(heart_destroyed=True), _field("shadow_hp", 0))),
    ("combat_conditions", _both(_field("ending", "combat_victory"), _set(heart_destroyed=True))),
    ("heart_needs_shadow_defeated", _set(heart_destroyed=True)),
    ("eternal_guardian_is_vigil", _field("ending", "eternal_guardian")),
    ("eternal_guardian_is_vigil", _set(vigil_taken=True)),
    ("eternal_guardian_conditions", _both(_field("ending", "eternal_guardian"), _set(vigil_taken=True, corvin_understood=False))),
    ("eternal_guardian_conditions", _both(_field("ending", "eternal_guardian"), _set(vigil_taken=True), _field("shadow_hp", 0))),
    ("defeat_conditions", _field("ending", "defeat")), ("zero_health_is_defeat", _field("health", 0)),
    ("ending_known", _field("ending", "victory")),
    # reachability and visits
    ("crypt_requires_prison_open", _both(_set(prison_open=False, guardians_overcome=False, oath_recited=False,
                                              seal_courage=False))),
    ("visited_heart_chamber_requires_heart_open", _set(visited_heart_chamber=True)),
    # a foe is only wounded in its own room
    ("wounded_shadow_needs_crypt", _both(_field("shadow_hp", 40), _set(visited_crypt=False))),
    ("wounded_knight_needs_throne_room", _both(_field("knight_hp", 48), _set(visited_throne_room=False))),
    ("wounded_guardians_need_their_hall", _both(_field("guardians_hp", 20), _set(visited_guardians_hall=False))),
    ("flags_known", lambda s: s.flags.update({"crypt_open": True})),
]


@pytest.mark.parametrize("name, edit", INVARIANT_CASES, ids=[f"{i}-{c[0]}" for i, c in enumerate(INVARIANT_CASES)])
def test_each_invariant_rejects_states_that_violate_it(world, name, edit):
    s = _late()
    assert check_invariants(s, world) == []
    edit(s)
    assert name in check_invariants(s, world)
    with pytest.raises(ValueError):
        Engine(world).replace_state(s)


@pytest.mark.parametrize("loc", sorted(LOCATION_REQUIRES))
def test_every_location_requires_its_doors(world, loc):
    def placed():
        s = _late()             # the Heart door is still shut there; the lit seals allow it to be open
        s.location = loc
        s.flags.update({flag: True for flag in LOCATION_REQUIRES[loc]})
        return s
    for flag in LOCATION_REQUIRES[loc]:
        s = placed()
        s.flags[flag] = False
        assert f"{loc}_requires_{flag}" in check_invariants(s, world)
    assert check_invariants(placed(), world) == []  # every location is valid with its doors open


def test_the_old_dead_shadow_invariant_is_gone(world):
    s = at(world, COMBAT_ROUTE[:-1]).state
    assert s.shadow_hp == 0 and s.ending is None and check_invariants(s, world) == []


def test_every_reachable_route_state_is_valid(world):
    for route in ROUTES.values():
        e = Engine(world)
        for step in route:
            play(e, [step])
            assert check_invariants(e.state, world) == []


# ====================================================================== transitions and rewards
def _pair(steps, edit_after):
    b = at(load_world(), steps).state.clone()
    a = b.clone()
    a.turn += 1
    edit_after(a)
    return b, a


@pytest.mark.parametrize("name, steps, edit", [
    ("monotonic:stair_open", AT_PEACE, _set(stair_open=False)),
    ("monotonic:seal_truth", AT_PEACE, _set(seal_truth=False)),
    ("monotonic:aldric_forgiven", AT_PEACE, _set(aldric_forgiven=False)),
    ("knight_never_heals", before(COMBAT_ROUTE, "take_decree"), _field("knight_hp", 20)),
    ("guardians_never_heal", before(COMBAT_ROUTE, "open_door", door="prison_gate"), _field("guardians_hp", 40)),
    ("shadow_never_heals", COMBAT_ROUTE[:-1], _field("shadow_hp", 20)),
    ("evidence_removed:royal_decree", AT_PEACE, _drop("royal_decree")),
    ("evidence_removed:memory_crystal", AT_PEACE, _drop("memory_crystal")),
    ("duplicate_reward:healing_potion", before(COMBAT_ROUTE, "search_shelf"), lambda s: s.inventory.append("healing_potion")),
])
def test_transition_checks(world, name, steps, edit):
    b, a = _pair(steps, edit)
    assert name in check_transition(b, a)


@pytest.mark.parametrize("item, flag", [("isolde_journal", "desk_searched"), ("memory_crystal", "crystal_awakened"),
                                        ("royal_decree", "decree_taken"), ("brass_key", "fountain_searched"),
                                        ("magical_rune", "rune_taken")])
def test_a_second_copy_of_a_single_source_item_is_a_duplicate_reward(world, item, flag):
    b = at(world, AT_PEACE).state.clone()
    b.inventory.remove(item)       # as if it had left the inventory: it may still not come back
    a = b.clone()
    a.turn += 1
    a.inventory.append(item)
    assert b.flag(flag) and f"duplicate_reward:{item}" in check_transition(b, a)


def test_a_potion_from_a_fresh_source_is_not_a_duplicate(world):
    b = at(world, before(COMBAT_ROUTE, "search_shelf")).state
    a = b.clone()
    a.turn += 1
    a.flags["shelf_searched"] = True
    a.inventory.append("healing_potion")
    assert check_transition(b, a) == []


def test_no_duplicate_rewards(world):
    e = at(world, before(COMBAT_ROUTE, "search_shelf"))
    accepts(e, "search_shelf")
    rejects(e, "search_shelf", reason="already_done")
    assert e.state.health < 100
    accepts(e, "drink_potion")
    rejects(e, "search_shelf", reason="already_done")  # each source gives its potion once
    assert not e.state.has("healing_potion")
    for route in ROUTES.values():
        e = Engine(world)
        for step in route:
            play(e, [step])
            assert len(e.state.inventory) == len(set(e.state.inventory))
            if step[0] in ("search_desk", "take_decree", "open_chest", "search_shelf", "take_rune", "search_fountain") or (
                    step[0] == "use_reagent" and step[1]["vial"] == "silver"):
                again = e.apply(*step[:2], actor=step[2])
                assert not again.ok and again.reason in ("already_done", "not_needed"), step


# ====================================================================== the view
def test_the_view_keeps_v2_fields_and_adds_the_expansion(world):
    e = at(world, before(COMBAT_ROUTE, "take_decree"))
    v = e.view()
    for key in ("location", "location_name", "health", "max_health", "inventory", "flags", "shadow_hp", "shadow_max_hp",
                "braziers_lit", "ending", "turn", "stage", "objective", "journal", "notes", "history", "player_name"):
        assert key in v, key
    assert v["level"] == 2 and v["location_name"] == "Throne Room" and v["level_title"] == "The Forgotten Truth"
    assert (v["knight_hp"], v["knight_max_hp"], v["guardians_hp"], v["guardians_max_hp"]) == (0, 60, 40, 40)
    assert v["enemies"] == {"hollow_knight": {"hp": 0, "max_hp": 60, "status": "defeated"},
                            "guardians": {"hp": 40, "max_hp": 40, "status": "dormant"},
                            "shadow": {"hp": 60, "max_hp": 60, "status": "dormant"}}
    assert v["seals"] == {"truth": False, "courage": False, "mercy": False} and v["verdict"] is None
    assert v["evidence"] == ["isolde_journal", "memory_crystal"]
    assert [q["id"] for q in v["quests"]] == ["sealed_staircase", "fragments_of_truth", "eternal_curse"]
    assert [q["level"] for q in v["quests"]] == [1, 2, 3]
    assert [q["active"] for q in v["quests"]] == [False, True, False] and v["quests"][0]["done"]
    steps = {st["id"]: st["done"] for st in v["quests"][1]["steps"]}
    assert steps == {"find_journal": True, "find_crystal": False, "find_decree": False, "confront_aldric": False,
                     "open_hidden_stair": False}
    assert {"id", "text", "done"} <= set(v["journal"][-1]) and v["journal"][-1]["done"] is False
    assert v["journal"][-1]["text"] == v["objective"]
    item = next(i for i in v["inventory"] if i["id"] == "isolde_journal")
    assert item["evidence"] and item["readable"] and item["name"] == "Isolde's Journal"


@pytest.mark.parametrize("ending", sorted(ROUTES))
def test_the_journal_follows_each_route(world, ending):
    e = Engine(world)
    stages, actives = [], []
    for step in ROUTES[ending]:
        play(e, [step])
        v = e.view()
        assert v["objective"] and v["stage"] in [k for q in v["quests"] for k in (st["id"] for st in q["steps"])]
        stages.append(v["stage"])
        actives.append(tuple(q["active"] for q in v["quests"]))
    assert stages[-1] == "ended" and actives[-1] == (False, False, False)
    seen = [a.index(True) for a in actives[:-1]]
    assert seen == sorted(seen) and seen[0] == 0 and seen[-1] == 2  # the quests are followed in order


# ====================================================================== the v2 save migration

def _write(tmp_path, record, slot="slot1"):
    path = tmp_path / "saves" / f"{slot}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


def _v2(edit=None):
    """The real v2 record, optionally edited (then re-sealed with a recomputed checksum, as a cheat would)."""
    record = copy.deepcopy(V2_RECORD)
    if edit:
        edit(record["state"])
        record["checksum"] = checksum(record["state"], record["player"])
    return record


def test_the_v2_fixture_is_a_real_v2_save():
    assert V2_RECORD["version"] == 2 and V2_RECORD["format"] == SAVE_FORMAT
    assert V2_RECORD["checksum"] == checksum(V2_RECORD["state"], V2_RECORD["player"])  # written by the v2 engine
    assert "crypt_open" in V2_RECORD["state"]["flags"] and "knight_hp" not in V2_RECORD["state"]


def test_a_v2_save_in_the_old_crypt_is_migrated(world, tmp_path):
    _write(tmp_path, _v2())
    state, player = load_game(tmp_path, "slot1", world)
    assert state.location == "east_stair"                       # the old crypt is now behind the sun seal
    assert state.flag("stair_open") and state.flag("visited_east_stair") and not state.flag("visited_crypt")
    # The Shadow wounded in the old crypt (40 HP) is whole again: it waits in Corvin's Prison, not yet reached.
    assert (state.knight_hp, state.guardians_hp, state.shadow_hp, state.health) == (60, 40, 60, 85)
    assert set(state.flags) == set(ALL_FLAGS) and state.player_name == "Élise" and state.turn == 18
    new_flags = set(ALL_FLAGS) - set(V2_RECORD["state"]["flags"]) - {"stair_open", "visited_east_stair"}
    assert not any(state.flag(f) for f in new_flags)            # every new flag starts False
    for f, value in V2_RECORD["state"]["flags"].items():
        if f not in ("crypt_open", "visited_crypt"):
            assert state.flag(f) == value, f
    assert state.inventory == ["iron_key", "healing_potion", "brass_key", "magical_rune"]
    assert state.memory == V2_RECORD["state"]["memory"] and len(state.history) == 18
    assert player["position"] == [19.5, 0.1, -10.0] and check_invariants(state, world) == []
    e = Engine(world, state)                                    # and the tale goes on from there
    go(e, "royal_gallery")
    assert e.view()["level"] == 2 and e.view()["stage"] == "find_journal"
    go(e, "east_stair", "courtyard")
    rejects(e, "open_door", {"door": "stair_seal"}, reason="already_done")


def test_a_migrated_save_is_written_back_as_version_3(world, tmp_path):
    _write(tmp_path, _v2())
    state, player = load_game(tmp_path, "slot1", world)
    save_game(tmp_path, "slot2", state, player, world)
    record = json.loads((tmp_path / "saves" / "slot2.json").read_text())
    assert record["version"] == SAVE_VERSION == 3 and record["state"]["knight_hp"] == 60
    again, _ = load_game(tmp_path, "slot2", world)
    assert again.to_dict() == state.to_dict()


def test_v2_saves_elsewhere_and_before_the_naming_screen(world, tmp_path):
    def in_courtyard(s):
        s["location"] = "courtyard"
        del s["player_name"]                                     # saves from before the naming screen
    _write(tmp_path, _v2(in_courtyard))
    state, _ = load_game(tmp_path, "slot1", world)
    assert state.location == "courtyard" and state.player_name == "Traveler" and state.flag("stair_open")

    def early(s):                                                # in the library, before the crypt was opened
        s["location"] = "library"
        s["flags"].update(crypt_open=False, visited_crypt=False)
        s["shadow_hp"] = 60
    _write(tmp_path, _v2(early))
    state, _ = load_game(tmp_path, "slot1", world)
    assert state.location == "library" and not state.flag("stair_open") and not state.flag("visited_east_stair")


@pytest.mark.parametrize("ending, edit, expected", [
    ("peaceful_victory", lambda s: (s["inventory"].remove("magical_rune"), s.update(ending="peaceful_victory")),
     "peaceful_conditions"),
    ("combat_victory", lambda s: s.update(ending="combat_victory", shadow_hp=0), "combat_victory_is_heart_destroyed"),
])
def test_ended_v2_saves_cannot_be_migrated(world, tmp_path, ending, edit, expected):
    """The old endings keep their ids, but the v3 invariants do not hold for them: refused with a clear reason."""
    _write(tmp_path, _v2(edit))
    with pytest.raises(SaveError, match="version 2 save cannot be continued") as err:
        load_game(tmp_path, "slot1", world)
    assert "invariants" in str(err.value) and expected in str(err.value)


def test_a_v2_defeat_is_still_a_valid_state(world, tmp_path):
    _write(tmp_path, _v2(lambda s: s.update(health=0, ending="defeat")))
    state, _ = load_game(tmp_path, "slot1", world)
    assert state.ending == "defeat" and state.location == "east_stair"


@pytest.mark.parametrize("edit, match", [
    (lambda s: s["inventory"].append("royal_decree"), "invariants"),             # a v3 item smuggled into v2
    (lambda s: s["flags"].update(rune_taken=False), "invariants"),               # the rune without its source
    (lambda s: s["flags"].pop("crypt_open"), "version 2 flags"),
    (lambda s: s["flags"].update(stair_open=True), "version 2 flags"),            # a v3 flag in a v2 save
    (lambda s: s.update(knight_hp=60), "not a version 2 state"),
    (lambda s: s.update(health="lots"), "invalid state"),
    (lambda s: s.update(location="catacombs"), "invariants"),                     # unreachable for that state
    (lambda s: s.update(location="dungeon"), "invalid state"),
])
def test_invalid_v2_saves_are_rejected_with_a_reason(world, tmp_path, edit, match):
    _write(tmp_path, _v2(edit))
    with pytest.raises(SaveError, match=match):
        load_game(tmp_path, "slot1", world)


def test_a_tampered_v2_save_fails_its_checksum(world, tmp_path):
    record = _v2()
    record["state"]["health"] = 100  # no new checksum
    _write(tmp_path, record)
    with pytest.raises(SaveError, match="checksum"):
        load_game(tmp_path, "slot1", world)


@pytest.mark.parametrize("version", [1, 4, "2", None, True])
def test_other_versions_are_unsupported(world, tmp_path, version):
    record = _v2()
    record["version"] = version
    _write(tmp_path, record)
    with pytest.raises(SaveError, match="unsupported save version"):
        load_game(tmp_path, "slot1", world)


def test_the_slot_list_checks_the_version(world, tmp_path):
    _write(tmp_path, _v2(), "slot1")
    old = _v2()
    old["version"] = 1
    _write(tmp_path, old, "slot2")
    ended = _v2(lambda s: s.update(ending="combat_victory", shadow_hp=0))
    _write(tmp_path, ended, "slot3")
    save_game(tmp_path, "autosave", Engine(world).state, {"position": [0, 0, 0]}, world)
    entries = {e["slot"]: e for e in list_saves(tmp_path, world)}
    assert entries["autosave"]["version"] == 3 and entries["autosave"]["compatible"] and not entries["autosave"]["migrates"]
    assert "corrupted" not in entries["autosave"]
    assert entries["slot1"]["version"] == 2 and entries["slot1"]["compatible"] and entries["slot1"]["migrates"]
    assert entries["slot1"]["location"] == "east_stair" and entries["slot1"]["location_name"] == "Eastern Staircase"
    assert entries["slot2"]["compatible"] is False and entries["slot2"]["problem"] == "unsupported save version"
    assert entries["slot2"]["corrupted"] is True                 # so a client that only knows "corrupted" skips it
    assert entries["slot3"]["compatible"] is False and "invariants" in entries["slot3"]["problem"]
    plain = {e["slot"]: e for e in list_saves(tmp_path)}         # without the world: the version check only
    assert plain["slot1"]["compatible"] and not plain["slot2"]["compatible"] and plain["slot3"]["compatible"]


def test_migration_is_pure_and_total_over_v2_flags():
    state = copy.deepcopy(V2_RECORD["state"])
    out = migrate_v2_state(state)
    assert state == V2_RECORD["state"]                           # the input is not modified
    assert set(out["flags"]) == set(ALL_FLAGS) and out["knight_hp"] == 60 and out["guardians_hp"] == 40
    with pytest.raises(SaveError):
        migrate_v2_state(["not", "a", "state"])


# ====================================================================== random walk and softlocks
STEPS = None


def _steps(world):
    global STEPS
    if STEPS is None:
        STEPS = all_steps(world)
    return STEPS


def _walk(world, seed, length):
    """A seeded random walk: a random cut of a random route, then random legal steps (sometimes any step)."""
    rng = random.Random(seed)
    route = ROUTES[sorted(ROUTES)[seed % 3]]
    e = Engine(world)
    play(e, route[: rng.randint(0, len(route) - 1)])
    states = [e.state.clone()]
    for _ in range(length):
        if e.state.ending:
            break
        legal = legal_steps(e, _steps(world))
        assert legal, f"softlock: no legal action at {e.state.location}"
        action, args, actor = rng.choice(legal) if rng.random() < 0.9 else rng.choice(_steps(world))
        before_state = e.state.clone()
        was_legal = e.check(action, args).ok
        out = e.apply(action, args, actor=actor)
        assert out.ok == was_legal, (action, args, out.reason)  # the owners in the catalogue are right
        assert out.reason != "invariant_violation", out.effects
        assert check_invariants(e.state, world) == []
        if out.ok:
            assert check_transition(before_state, e.state) == [] and e.state.turn == before_state.turn + 1
        else:
            assert e.state.to_dict() == before_state.to_dict()
        states.append(e.state.clone())
    return states


@pytest.mark.parametrize("seed", range(40))
def test_random_legal_walks_preserve_the_invariants(world, seed):
    _walk(world, seed, 150)


def _path(world, s, goal):
    """The rooms to walk through from s.location to goal over open doors (BFS)."""
    prev, queue = {s.location: None}, deque([s.location])
    while queue:
        loc = queue.popleft()
        for nb in world.locations[loc]["neighbors"]:
            door = world.door_between(loc, nb)
            if nb not in prev and (door is None or s.flag(world.doors[door]["flag"])):
                prev[nb] = loc
                queue.append(nb)
    assert goal in prev, f"{goal} unreachable from {s.location}"
    path, loc = [], goal
    while loc != s.location:
        path.append(loc)
        loc = prev[loc]
    return path[::-1]


def _next_goal(world, s, peace):
    """The next (room, action, args, actor) of a damage-free completion: the Heart destroyed if the Shadow has
    fallen, else the vigil (or peace, when `peace`)."""
    f = s.flag
    P = "player"
    if s.shadow_hp == 0:
        return ("crypt", "open_door", {"door": "heart_door"}, P) if not f("heart_open") else ("heart_chamber", "destroy_heart", {}, P)
    if not s.has("iron_key"):
        return ("castle_gate", "forgive_player" if f("aldric_offended") else "give_iron_key", {}, "aldric")
    plan = [
        (f("gate_open"), ("castle_gate", "open_door", {"door": "courtyard_gate"}, P)),
        (s.has("brass_key") or f("rune_taken"), ("courtyard", "search_fountain", {}, P)),
        (f("library_open") or f("rune_taken"), ("courtyard", "open_door", {"door": "library_door"}, P)),
        (f("reliquary_open"), ("library", "light_brazier", {"brazier": world.brazier_solution[len(s.braziers_lit)]
                                                            if len(s.braziers_lit) < 3 else "sun"}, P)),
        (f("rune_taken"), ("library", "take_rune", {}, P)),
        (f("knows_guard_oath") or f("guardians_overcome"), ("barracks", "read_book", {"book": "guard_oath"}, P)),
        (f("knows_knight_name"), ("barracks", "read_book", {"book": "guard_roll"}, P)),
        (f("knows_lost_names") or not peace, ("chapel", "read_book", {"book": "book_of_the_lost"}, P)),
        (f("stair_open"), ("courtyard", "open_door", {"door": "stair_seal"}, P)),
        (f("read_portrait"), ("royal_hall", "read_book", {"book": "isolde_portrait"}, P)),
        (f("desk_searched"), ("bedchamber", "search_desk", {}, P)),
        (f("crystal_awakened"), ("alchemy_lab", "use_reagent", {"vial": "silver"}, P)),
        (f("memory_seen"), ("hall_of_memories", "view_memory", {}, P)),
        (f("decree_taken") or s.knight_hp == 0 or f("hollow_knight_redeemed"),
         ("throne_room", "hollow_knight_remembers", {}, "hollow_knight")),
        (f("decree_taken"), ("throne_room", "take_decree", {}, P)),
        (f("aldric_confessed"), ("castle_gate", "aldric_confesses", {}, "aldric")),
        (verdict(s) is not None, ("castle_gate", "forgive_aldric", {}, "aldric")),
        (f("hidden_open"), ("throne_room", "open_door", {"door": "hidden_door"}, P)),
        (f("seal_truth"), ("catacombs", "activate_seal", {"seal": "truth", "answer": "council"}, P)),
        (f("souls_remembered") or not peace, ("lost_souls", "remember_souls", {}, P)),
        (f("guardians_overcome"), ("guardians_hall", "recite_oath", {}, P)),
        (f("seal_courage"), ("guardians_hall", "activate_seal", {"seal": "courage"}, P)),
        (f("prison_open"), ("guardians_hall", "open_door", {"door": "prison_gate"}, P)),
        (f("corvin_understood"), ("crypt", "acknowledge_sacrifice", {}, "shadow")),
        (f("seal_mercy") or not peace, ("lost_souls", "activate_seal", {"seal": "mercy"}, P)),
    ]
    for done, goal in plan:
        if not done:
            return goal
    if peace:
        return ("crypt", "negotiate_shadow", {}, "shadow")
    if not f("heart_open"):
        return ("crypt", "open_door", {"door": "heart_door"}, P)
    return ("heart_chamber", "take_up_vigil", {}, P)


def complete(world, state, peace=False, limit=300):
    """Finish the tale from `state` without taking any damage; returns the ending (every step must be accepted)."""
    e = Engine(world, state.clone())
    health = e.state.health
    for _ in range(limit):
        if e.state.ending:
            assert e.state.health == health
            return e.state.ending
        room, action, args, actor = _next_goal(world, e.state, peace)
        for area in _path(world, e.state, room):
            accepts(e, "enter_area", {"area": area})
        accepts(e, action, args, actor)
    raise AssertionError("no ending reached")


def peace_possible(s):
    """Peace needs the Shadow alive and one act of mercy still possible (the rune is held until peace is made)."""
    return s.ending is None and s.shadow_hp > 0 and not mercy_impossible(s)


def test_the_completion_finds_each_victory_from_the_start(world):
    s = Engine(world).state
    assert complete(world, s) == "eternal_guardian"
    assert complete(world, s, peace=True) == "peaceful_victory"
    assert complete(world, at(world, COMBAT_ROUTE[:-3]).state) == "combat_victory"


@pytest.mark.parametrize("seed", range(24))
def test_no_softlock_from_sampled_reachable_states(world, seed):
    """No reachable state without an ending lacks a legal action (checked in the walk), and from sampled
    reachable states a victory is still reachable without further damage; peace too whenever mercy is possible."""
    for s in _walk(world, 1000 + seed, 120)[::12]:
        if s.ending:
            continue
        assert legal_steps(Engine(world, s.clone()), _steps(world))
        expected = "combat_victory" if s.shadow_hp == 0 else "eternal_guardian"
        assert complete(world, s) == expected
        if peace_possible(s):
            assert complete(world, s, peace=True) == "peaceful_victory"
