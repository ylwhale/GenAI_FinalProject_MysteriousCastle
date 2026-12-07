"""Deterministic engine tests: rules, preconditions, invariants, rollback."""
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from backend.engine import Engine, load_world
from backend.engine.rules import ALL_ACTIONS, SEALS, check_invariants, quest_stage
from backend.engine.state import PROGRESS_FLAGS
from tests.conftest import COMBAT_AT_SHADOW, COMBAT_ROUTE, PEACEFUL_ROUTE, ROUTES, all_steps, play


def test_new_game_is_valid(engine, world):
    assert check_invariants(engine.state, world) == []
    assert quest_stage(engine.state) == "speak_with_knight"
    assert engine.state.health == 100 and engine.state.shadow_hp == 60
    assert engine.state.knight_hp == 60 and engine.state.guardians_hp == 40
    assert engine.state.location == "castle_gate" and engine.view()["level"] == 1


def test_full_peaceful_playthrough(engine):
    s = play(engine, PEACEFUL_ROUTE)
    assert s.ending == "peaceful_victory"
    assert "magical_rune" not in s.inventory  # rune consumed (HW7 rule)
    assert quest_stage(s) == "ended"
    assert all(s.flag(f"seal_{x}") for x in SEALS) and s.shadow_hp == 60 and s.health == 100


def test_combat_victory(engine):
    route = [r for r in PEACEFUL_ROUTE if r[0] != "negotiate_shadow"]
    play(engine, route)
    for _ in range(3):
        out = engine.apply("fight_shadow")
        assert out.ok
    s = engine.state
    assert s.shadow_hp == 0 and s.ending is None  # v3: the Shadow's fall opens the way to the Heart, it ends nothing
    assert s.health == 100 - 2 * 15  # HW7: 20 dealt, 15 taken while the shadow survives
    play(engine, [("open_door", {"door": "heart_door"}, "player"), ("enter_area", {"area": "heart_chamber"}, "player"),
                  ("destroy_heart", {}, "player")])
    assert engine.state.ending == "combat_victory" and engine.state.flag("heart_destroyed")


def test_stolen_key_route_still_reaches_peace(engine):
    """v3: peace needs the three seals and the rune, not the gate-knight's trust; stealing still costs 10."""
    route = [("talk_to", {"npc": "aldric"}, "player"), ("steal_key", {}, "aldric")] + PEACEFUL_ROUTE[2:]
    play(engine, route)
    assert engine.state.health == 90  # HW7: stealing costs 10
    assert engine.state.ending == "peaceful_victory" and not engine.state.flag("knight_trust")


def test_failed_negotiation_without_seals_and_defeat(engine):
    play(engine, COMBAT_ROUTE[:COMBAT_AT_SHADOW])  # in Corvin's Prison with the rune but no seal lit
    health = engine.state.health
    out = engine.apply("negotiate_shadow", actor="shadow")
    assert out.ok and engine.state.health == health - 15 and engine.state.ending is None
    assert "the seals are dark" in out.message
    while engine.state.ending is None:
        engine.apply("negotiate_shadow", actor="shadow")
    assert engine.state.ending == "defeat" and engine.state.health == 0


def test_apology_restores_trust_after_theft(engine):
    play(engine, [("steal_key", {}, "aldric"), ("forgive_player", {}, "aldric")])
    assert engine.state.flag("knight_trust") and not engine.state.flag("aldric_offended")


def test_offended_knight_refuses_key_until_apology(engine):
    play(engine, [("offend_aldric", {}, "aldric")])
    out = engine.apply("give_iron_key", actor="aldric")
    assert not out.ok and out.reason == "offended"
    play(engine, [("forgive_player", {}, "aldric"), ("give_iron_key", {}, "aldric")])
    assert engine.state.has("iron_key") and engine.state.flag("knight_trust")


@pytest.mark.parametrize("action,args,reason", [
    ("open_door", {"door": "courtyard_gate"}, "missing_item"),
    ("enter_area", {"area": "courtyard"}, "door_locked"),
    ("enter_area", {"area": "crypt"}, "not_adjacent"),
    ("search_fountain", {}, "wrong_location"),
    ("drink_potion", {}, "missing_item"),
    ("open_door", {"door": "nonexistent"}, "invalid_argument"),
    ("teleport", {}, "unknown_action"),
    ("give_iron_key", {}, "not_player_action"),  # player cannot self-award NPC rewards
])
def test_preconditions_reject(engine, action, args, reason):
    before = engine.state.to_dict()
    out = engine.apply(action, args)
    assert not out.ok and out.reason == reason
    assert engine.state.to_dict() == before  # no partial effects


def test_npc_action_allowlist(engine):
    out = engine.apply("give_iron_key", actor="tomas")  # wrong NPC
    assert not out.ok and out.reason == "not_allowed_for_actor"
    out = engine.apply("reveal_brazier_order", actor="aldric")
    assert not out.ok and out.reason == "not_allowed_for_actor"


def test_duplicate_rewards_rejected(engine):
    play(engine, PEACEFUL_ROUTE[:5])  # chest opened
    assert engine.state.inventory.count("healing_potion") == 1
    out = engine.apply("open_chest")
    assert not out.ok and out.reason == "already_done"
    out = engine.apply("give_iron_key", actor="aldric")
    assert not out.ok  # wrong location and already has key


def test_wrong_brazier_order_resets(engine):
    play(engine, PEACEFUL_ROUTE[:9])
    assert engine.apply("light_brazier", {"brazier": "sun"}).ok
    out = engine.apply("light_brazier", {"brazier": "star"})
    assert out.ok and out.effects["puzzle"] == "reset"
    assert engine.state.braziers_lit == [] and not engine.state.flag("reliquary_open")
    assert not engine.apply("take_rune").ok


def test_no_actions_after_ending(engine):
    play(engine, PEACEFUL_ROUTE)
    out = engine.apply("fight_shadow")
    assert not out.ok and out.reason == "game_over"


def test_potion_heal_is_capped(engine):
    route = [r for r in PEACEFUL_ROUTE if r[0] != "negotiate_shadow"]
    play(engine, route)  # still carries the chest's potion
    engine.apply("fight_shadow")  # 100 -> 85
    out = engine.apply("drink_potion")
    assert out.ok and engine.state.health == 100 and out.effects["health_delta"] == 15


def test_invariant_violation_rolls_back(engine, monkeypatch):
    def corrupt(s, args):
        s.inventory.append("dragon_egg")  # unregistered item
        return "corrupted", {}
    monkeypatch.setattr(engine, "_do_open_chest", corrupt)
    play(engine, PEACEFUL_ROUTE[:4])
    before = engine.state.to_dict()
    out = engine.apply("open_chest")
    assert not out.ok and out.reason == "invariant_violation"
    assert "inventory_registered" in out.effects["violations"]
    assert engine.state.to_dict() == before


_WORLD = load_world()
# Every action with every valid argument (world.json ids), each tried by every actor below.
ACTION_CHOICES = list({(a, tuple(sorted(args.items()))): (a, args) for a, args, _ in all_steps(_WORLD)}.values())
ACTORS = ["player", *_WORLD.npcs]


@settings(max_examples=400, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(st.lists(st.tuples(st.sampled_from(ACTION_CHOICES), st.sampled_from(ACTORS)), max_size=60))
def test_random_sequences_preserve_invariants(world, seq):
    engine = Engine(world)
    for (action, args), actor in seq:
        before = engine.state.clone()
        out = engine.apply(action, args, actor=actor)
        after = engine.state
        assert check_invariants(after, world) == []
        assert out.reason != "invariant_violation", out.effects
        for flag in PROGRESS_FLAGS:
            assert not (before.flag(flag) and not after.flag(flag))
        if not out.ok:
            assert after.to_dict() == before.to_dict()
        else:
            assert after.turn == before.turn + 1
        for item in after.inventory:
            assert after.inventory.count(item) == 1
        if before.ending is not None:
            assert not out.ok


def test_all_actions_have_pre_and_do(engine):
    for action in ALL_ACTIONS:
        assert hasattr(engine, f"_pre_{action}") and hasattr(engine, f"_do_{action}")


@settings(max_examples=400, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(st.sampled_from(sorted(ROUTES)), st.floats(min_value=0, max_value=1, exclude_max=True),
       st.lists(st.tuples(st.sampled_from(ACTION_CHOICES), st.sampled_from(ACTORS)), max_size=40))
def test_random_sequences_from_mid_game(world, ending, cut, seq):
    """Start from a random point of one of the three routes so deep states (all levels, endings) are explored."""
    engine = Engine(world)
    route = ROUTES[ending]
    play(engine, route[: int(cut * len(route))])
    reached_endings = set()
    for (action, args), actor in seq:
        before = engine.state.clone()
        out = engine.apply(action, args, actor=actor)
        assert check_invariants(engine.state, world) == []
        assert out.reason != "invariant_violation", out.effects
        for flag in PROGRESS_FLAGS:
            assert not (before.flag(flag) and not engine.state.flag(flag))
        if engine.state.ending:
            reached_endings.add(engine.state.ending)
        if engine.state.ending == "peaceful_victory":
            assert all(engine.state.flag(f"seal_{x}") for x in SEALS) and not engine.state.has("magical_rune")
        if engine.state.ending == "combat_victory":
            assert engine.state.flag("heart_destroyed") and engine.state.shadow_hp == 0
        if engine.state.ending == "eternal_guardian":
            assert engine.state.flag("vigil_taken") and engine.state.shadow_hp > 0


def test_peace_still_possible_after_striking_the_shadow(engine):
    """Left-click combat must not close the peaceful ending: a blow or two, then the rune offer, still ends in peace."""
    route = [r for r in PEACEFUL_ROUTE if r[0] != "negotiate_shadow"]
    play(engine, route)
    for expected_hp in (40, 20):
        out = engine.apply("fight_shadow")
        assert out.ok and engine.state.shadow_hp == expected_hp and engine.state.ending is None
    out = engine.apply("negotiate_shadow", actor="shadow")
    assert out.ok and engine.state.ending == "peaceful_victory"
