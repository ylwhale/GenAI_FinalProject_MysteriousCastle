import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from backend.engine import Engine, load_world  # noqa: E402
from backend.engine.rules import NPC_ACTIONS, SEALS, TRUTH_CHOICES, WORLD_ACTIONS  # noqa: E402


@pytest.fixture
def world():
    return load_world()


@pytest.fixture
def engine(world):
    return Engine(world)


def play(engine, steps):
    """Apply (action, args, actor) steps and assert each succeeds."""
    for step in steps:
        action, args, actor = (list(step) + [{}, "player"])[:3] if len(step) < 3 else step
        out = engine.apply(action, args, actor=actor)
        assert out.ok, f"{action} {args} by {actor} failed: {out.reason} {out.message}"
    return engine.state


def _step(action, args=None, actor="player"):
    return (action, args or {}, actor)


def _go(*areas):
    return [_step("enter_area", {"area": a}) for a in areas]


# Level I up to the Rune of Dawn. The first 14 steps are the v2 route unchanged, so the short
# prefixes other suites use keep their meaning: [:1] Aldric met, [:2] iron key, [:3] gate open,
# [:4] in the courtyard, [:5] chest opened, [:8] library open, [:9] in the library, [:14] rune taken.
LEVEL1_TO_RUNE = [
    _step("talk_to", {"npc": "aldric"}),
    _step("give_iron_key", actor="aldric"),
    _step("open_door", {"door": "courtyard_gate"}),
    _step("enter_area", {"area": "courtyard"}),
    _step("open_chest"),
    _step("reveal_fountain_hint", actor="tomas"),
    _step("search_fountain"),
    _step("open_door", {"door": "library_door"}),
    _step("enter_area", {"area": "library"}),
    _step("reveal_brazier_order", actor="elowen"),
    _step("light_brazier", {"brazier": "sun"}),
    _step("light_brazier", {"brazier": "moon"}),
    _step("light_brazier", {"brazier": "star"}),
    _step("take_rune"),
]

# A complete legal peaceful run through the three levels (ending peaceful_victory, no damage taken).
# PEACEFUL_ROUTE[:-1] stands in Corvin's Prison with the three seals lit, the Rune of Dawn held and the
# Shadow at full strength; the last step is the offer of peace.
PEACEFUL_ROUTE = LEVEL1_TO_RUNE + [
    _step("read_book", {"book": "chronicle"}),
    _step("read_book", {"book": "hollow_night"}),          # found_contradiction
    *_go("courtyard", "chapel"),
    _step("read_book", {"book": "book_of_the_lost"}),
    *_go("courtyard", "castle_gate", "barracks"),
    _step("read_book", {"book": "guard_roll"}),
    _step("read_book", {"book": "guard_oath"}),
    _step("read_book", {"book": "watch_log"}),
    *_go("castle_gate", "courtyard"),
    _step("open_door", {"door": "stair_seal"}),             # the voice speaks
    *_go("east_stair", "royal_gallery", "royal_hall"),
    _step("read_book", {"book": "isolde_portrait"}),
    *_go("bedchamber"),
    _step("search_desk"),
    _step("read_book", {"book": "isolde_journal"}),
    *_go("royal_hall", "royal_gallery", "alchemy_lab"),
    _step("read_book", {"book": "lab_notes"}),
    _step("use_reagent", {"vial": "silver"}),
    *_go("royal_gallery", "hall_of_memories"),
    _step("view_memory"),
    *_go("royal_gallery", "throne_room"),
    _step("talk_to", {"npc": "hollow_knight"}),
    _step("hollow_knight_remembers", actor="hollow_knight"),
    _step("take_decree"),
    _step("read_book", {"book": "royal_decree"}),
    *_go("royal_gallery", "east_stair", "courtyard"),
    _step("reveal_passage", actor="tomas"),
    *_go("castle_gate"),
    _step("aldric_confesses", actor="aldric"),
    _step("forgive_aldric", actor="aldric"),
    *_go("courtyard", "east_stair", "royal_gallery", "throne_room"),
    _step("open_door", {"door": "hidden_door"}),
    *_go("hidden_stair", "catacombs"),
    _step("activate_seal", {"seal": "truth", "answer": "council"}),
    _step("open_door", {"door": "chapel_trapdoor"}),
    *_go("lost_souls"),
    _step("remember_souls"),
    *_go("catacombs", "guardians_hall"),
    _step("recite_oath"),
    _step("activate_seal", {"seal": "courage"}),
    _step("open_door", {"door": "prison_gate"}),
    *_go("crypt"),
    _step("talk_to", {"npc": "shadow"}),
    _step("acknowledge_sacrifice", actor="shadow"),
    *_go("guardians_hall", "catacombs", "lost_souls"),
    _step("activate_seal", {"seal": "mercy"}),
    *_go("catacombs", "guardians_hall", "crypt"),
    _step("negotiate_shadow", actor="shadow"),
]

# Victory at a cost: a wrong vial, the Hollow Knight and the guardians fought, Aldric condemned, the Shadow
# struck down, then the Heart destroyed. COMBAT_ROUTE[:COMBAT_AT_SHADOW] stands in Corvin's Prison with the
# Shadow at full strength and no seal lit.
COMBAT_ROUTE = LEVEL1_TO_RUNE + [
    *_go("courtyard"),
    _step("open_door", {"door": "stair_seal"}),
    *_go("east_stair", "royal_gallery", "royal_hall"),
    _step("read_book", {"book": "isolde_portrait"}),
    *_go("bedchamber"),
    _step("search_desk"),
    *_go("royal_hall", "royal_gallery", "alchemy_lab"),
    _step("use_reagent", {"vial": "crimson"}),             # -10 health, may retry
    _step("use_reagent", {"vial": "silver"}),
    *_go("royal_gallery", "throne_room"),
    _step("fight_hollow_knight"),
    _step("fight_hollow_knight"),
    _step("fight_hollow_knight"),
    _step("take_decree"),
    _step("drink_potion"),
    *_go("royal_gallery", "alchemy_lab"),
    _step("search_shelf"),                                  # the second potion
    *_go("royal_gallery", "east_stair", "courtyard", "castle_gate"),
    _step("aldric_confesses", actor="aldric"),
    _step("condemn_aldric", actor="aldric"),
    *_go("courtyard", "east_stair", "royal_gallery", "throne_room"),
    _step("open_door", {"door": "hidden_door"}),
    *_go("hidden_stair", "catacombs", "guardians_hall"),
    _step("fight_guardians"),
    _step("fight_guardians"),
    _step("open_door", {"door": "prison_gate"}),
    *_go("crypt"),
    _step("fight_shadow"),
    _step("fight_shadow"),
    _step("fight_shadow"),
    _step("open_door", {"door": "heart_door"}),
    *_go("heart_chamber"),
    _step("destroy_heart"),
]
COMBAT_AT_SHADOW = len(COMBAT_ROUTE) - 6

# The Eternal Guardian: the Hollow Knight fought (he attacks first), Aldric enlisted (he teaches the oath),
# the Seals of Truth and Courage, Corvin understood, then the vigil taken at the Heart.
VIGIL_ROUTE = LEVEL1_TO_RUNE + [
    *_go("courtyard"),
    _step("open_door", {"door": "stair_seal"}),
    *_go("east_stair", "royal_gallery", "royal_hall"),
    _step("read_book", {"book": "isolde_portrait"}),
    *_go("bedchamber"),
    _step("search_desk"),
    *_go("royal_hall", "royal_gallery", "alchemy_lab"),
    _step("use_reagent", {"vial": "silver"}),
    *_go("royal_gallery", "hall_of_memories"),
    _step("view_memory"),
    *_go("royal_gallery", "throne_room"),
    _step("fight_hollow_knight", actor="hollow_knight"),   # proposed by the Knight for the attack intent
    _step("fight_hollow_knight"),
    _step("fight_hollow_knight"),
    _step("take_decree"),
    *_go("royal_gallery", "east_stair", "courtyard", "castle_gate"),
    _step("aldric_confesses", actor="aldric"),
    _step("enlist_aldric", actor="aldric"),
    *_go("courtyard", "east_stair", "royal_gallery", "throne_room"),
    _step("open_door", {"door": "hidden_door"}),
    *_go("hidden_stair", "catacombs"),
    _step("activate_seal", {"seal": "truth", "answer": "council"}),
    *_go("guardians_hall"),
    _step("recite_oath"),
    _step("activate_seal", {"seal": "courage"}),
    _step("open_door", {"door": "prison_gate"}),
    *_go("crypt"),
    _step("acknowledge_sacrifice", actor="shadow"),
    _step("open_door", {"door": "heart_door"}),
    *_go("heart_chamber"),
    _step("take_up_vigil"),
]

ROUTES = {"peaceful_victory": PEACEFUL_ROUTE, "combat_victory": COMBAT_ROUTE, "eternal_guardian": VIGIL_ROUTE}


def all_steps(world):
    """Every (action, args, actor) the game knows, with valid ids only: each world action by the player and
    each NPC action by its owner, every argument value from world.json (and every truth-seal answer)."""
    args_of = {
        "talk_to": [{"npc": n} for n in world.npcs],
        "enter_area": [{"area": a} for a in world.locations],
        "open_door": [{"door": d} for d in world.doors],
        "read_book": [{"book": b} for b in world.books],
        "light_brazier": [{"brazier": b} for b in world.braziers],
        "use_reagent": [{"vial": v} for v in world.raw["vials"]],
        "activate_seal": [{"seal": "truth", "answer": a} for a in TRUTH_CHOICES]
                         + [{"seal": x} for x in SEALS if x != "truth"],
    }
    steps = []
    for action in sorted(WORLD_ACTIONS):
        steps += [(action, args, "player") for args in args_of.get(action, [{}])]
    for action, owner in sorted(NPC_ACTIONS.items()):
        steps += [(action, args, owner) for args in args_of.get(action, [{}])]
    return steps


def legal_steps(engine, steps):
    """The steps of `steps` that the engine would accept now (preconditions only; owners are already right)."""
    return [st for st in steps if engine.check(st[0], st[1]).ok]
