"""Week 7 deterministic tests. No network calls, API key, or GGUF required."""
from game.state import new_game
from game.workflow import game_graph
from ai.decision_model import (
    build_decision_request,
    interpret_decision_result,
)


def test_decision_options_include_only_legal_actions():
    request = build_decision_request(new_game(), "Can the knight help me?")
    assert {o["id"] for o in request["options"]} == {
        "talk_knight", "steal_key", "unsupported"
    }


def test_semif_output_parses_scores_by_option_id():
    row = {
        "option_ids": ["steal_key", "unsupported", "talk_knight"],
        "probabilities": [0.1, 0.05, 0.85],
    }
    result = interpret_decision_result(row, ["talk_knight", "steal_key"])
    assert result["action"] == "talk_knight"
    assert "not calibrated" in result["decision_metadata"]["note"]


def test_reject_unlisted_action():
    import pytest
    with pytest.raises(ValueError):
        interpret_decision_result(
            {"option_ids": ["enter_crypt", "unsupported"],
             "probabilities": [0.9, 0.1]},
            ["talk_knight", "steal_key"],
        )


def test_original_button_action_bypasses_semif(monkeypatch):
    import game.workflow as workflow

    def fail_if_called(*args, **kwargs):
        raise AssertionError("SemIf must not run for button actions")

    monkeypatch.setattr(workflow, "decide_player_action", fail_if_called)
    result = game_graph.invoke({
        "game": new_game(), "action": "talk_knight",
        "use_semif": True, "use_ai_narration": False, "generate_image": False,
    })
    assert result["valid"] is True
    assert result["game"]["turn"] == 1


def test_semif_interprets_command_into_legal_action(monkeypatch):
    import game.workflow as workflow

    def mock_decision(game, command):
        assert "knight" in command
        return {"action": "talk_knight", "decision_metadata": {
            "engine": "SemIf", "selected_option": "talk_knight"
        }}

    monkeypatch.setattr(workflow, "decide_player_action", mock_decision)
    result = game_graph.invoke({
        "game": new_game(), "command": "Ask the knight for help",
        "use_semif": True, "use_ai_narration": False, "generate_image": False,
    })
    assert result["valid"] is True
    assert result["action"] == "talk_knight"
    assert "iron_key" in result["game"]["inventory"]


def test_semif_rejection_does_not_advance_game(monkeypatch):
    import game.workflow as workflow

    monkeypatch.setattr(workflow, "decide_player_action", lambda *args: {
        "action": None, "decision_metadata": {"selected_option": "unsupported"}
    })
    before = new_game()
    result = game_graph.invoke({
        "game": before, "command": "Fly away on a dragon",
        "use_semif": True, "use_ai_narration": False, "generate_image": False,
    })
    assert result["valid"] is False
    assert result["game"] == before
    assert result["game"]["turn"] == 0
    assert "story" not in result


def test_openrouter_used_inside_langgraph(monkeypatch):
    import game.workflow as workflow
    calls = []

    def mock_router(game, event):
        calls.append(event)
        return "Routed narration", {"selected_model": "test/router-model"}

    monkeypatch.setattr(workflow, "generate_narration_via_router", mock_router)
    result = game_graph.invoke({
        "game": new_game(), "action": "talk_knight",
        "use_ai_narration": True, "use_router": True,
        "generate_image": False,
    })
    assert len(calls) == 1
    assert result["story"] == "Routed narration"
    assert result["router_metadata"]["selected_model"] == "test/router-model"
    assert result["game"]["turn"] == 1
