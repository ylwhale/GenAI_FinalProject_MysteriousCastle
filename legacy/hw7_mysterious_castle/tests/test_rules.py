
import pytest

from game.state import new_game
from game.rules import (
    apply_action,
    get_available_actions
)


def test_initial_actions():
    state = new_game()

    assert get_available_actions(state) == [
        "talk_knight",
        "steal_key"
    ]


def test_talk_knight():
    state = new_game()
    updated, _ = apply_action(state, "talk_knight")

    assert updated["knight_trust"] is True
    assert "iron_key" in updated["inventory"]
    assert state["inventory"] == []


def test_steal_key():
    state = new_game()
    updated, _ = apply_action(state, "steal_key")

    assert updated["health"] == 90
    assert updated["knight_trust"] is False
    assert "iron_key" in updated["inventory"]
    assert "talk_knight" not in get_available_actions(updated)


def test_courtyard_locked():
    state = new_game()

    with pytest.raises(ValueError):
        apply_action(state, "enter_courtyard")

    assert state["location"] == "castle_gate"
    assert state["turn"] == 0


def test_collect_items_once():
    state = new_game()

    state, _ = apply_action(state, "talk_knight")
    state, _ = apply_action(state, "enter_courtyard")
    state, _ = apply_action(state, "search_courtyard")

    assert "healing_potion" in state["inventory"]
    assert "magical_rune" in state["inventory"]

    assert "search_courtyard" not in get_available_actions(state)


def test_healing_potion():
    state = new_game()

    state, _ = apply_action(state, "steal_key")
    state, _ = apply_action(state, "enter_courtyard")
    state, _ = apply_action(state, "search_courtyard")
    state, _ = apply_action(state, "drink_potion")

    assert state["health"] == 100
    assert "healing_potion" not in state["inventory"]


def test_combat_victory():
    state = new_game()

    state, _ = apply_action(state, "talk_knight")
    state, _ = apply_action(state, "enter_courtyard")
    state, _ = apply_action(state, "enter_crypt")

    for _ in range(3):
        state, _ = apply_action(state, "fight_shadow")

    assert state["shadow_hp"] == 0
    assert state["health"] == 70
    assert state["ending"] == "combat_victory"
    assert get_available_actions(state) == []


def test_peaceful_victory():
    state = new_game()

    state, _ = apply_action(state, "talk_knight")
    state, _ = apply_action(state, "enter_courtyard")
    state, _ = apply_action(state, "search_courtyard")
    state, _ = apply_action(state, "enter_crypt")
    state, _ = apply_action(state, "negotiate_shadow")

    assert state["ending"] == "peaceful_victory"
    assert "magical_rune" not in state["inventory"]


def test_defeat():
    state = new_game()

    state, _ = apply_action(state, "steal_key")
    state, _ = apply_action(state, "enter_courtyard")
    state, _ = apply_action(state, "enter_crypt")

    for _ in range(6):
        state, _ = apply_action(state, "negotiate_shadow")

    assert state["health"] == 0
    assert state["ending"] == "defeat"
    assert get_available_actions(state) == []
