
from game.state import new_game
from game.workflow import game_graph


# --------------------------------------------------
# Helper: Process one player action using LangGraph
# --------------------------------------------------

def run_turn(game, action, generate_image=False):
    return game_graph.invoke({
        "game": game,
        "action": action,
        "use_ai_narration": False,
        "generate_image": generate_image,
    })


# --------------------------------------------------
# Test 1: Valid action changes game state
# --------------------------------------------------

def test_valid_action():
    original = new_game()

    result = run_turn(original, "talk_knight")

    assert result["valid"] is True
    assert "iron_key" in result["game"]["inventory"]
    assert result["game"]["knight_trust"] is True
    assert result["game"]["turn"] == 1

    # Original game state must remain unchanged.
    assert original["inventory"] == []
    assert original["turn"] == 0


# --------------------------------------------------
# Test 2: Invalid action is rejected
# --------------------------------------------------

def test_invalid_action():
    original = new_game()

    result = run_turn(original, "enter_courtyard")

    assert result["valid"] is False
    assert result["game"] == original
    assert result["game"]["turn"] == 0

    # Narration should not run for invalid actions.
    assert "story" not in result


# --------------------------------------------------
# Test 3: Scripted narration returns the event
# --------------------------------------------------

def test_story_generation():
    result = run_turn(new_game(), "talk_knight")

    assert result["story"] == result["event"]


# --------------------------------------------------
# Test 4: Scene description is generated
# --------------------------------------------------

def test_scene_description():
    result = run_turn(new_game(), "talk_knight")

    description = result["scene_description"]

    assert "Castle Gate" in description
    assert "knight" in description.lower()
    assert "Environment:" in description


# --------------------------------------------------
# Test 5: Multiple turns preserve progress
# --------------------------------------------------

def test_multiple_turns():
    game = new_game()

    result = run_turn(game, "talk_knight")

    result = run_turn(
        result["game"],
        "enter_courtyard",
    )

    result = run_turn(
        result["game"],
        "search_courtyard",
    )

    updated = result["game"]

    assert updated["location"] == "courtyard"
    assert updated["turn"] == 3
    assert "iron_key" in updated["inventory"]
    assert "healing_potion" in updated["inventory"]
    assert "magical_rune" in updated["inventory"]


# --------------------------------------------------
# Test 6: Image generation runs when enabled
# --------------------------------------------------

def test_optional_image_branch(monkeypatch):
    import game.workflow as workflow

    calls = []

    # Replace the real image API with a fake generator.
    def fake_generate_image(scene_description, game):
        calls.append(scene_description)
        return b"fake-image-bytes"

    monkeypatch.setattr(
        workflow,
        "generate_scene_image",
        fake_generate_image,
    )

    result = run_turn(
        new_game(),
        "talk_knight",
        generate_image=True,
    )

    assert result["valid"] is True
    assert result["image_bytes"] == b"fake-image-bytes"
    assert result["image_error"] is None

    # Image generation must run exactly once.
    assert len(calls) == 1

    # The scene must match the current location.
    assert "Castle Gate" in calls[0]

    # Game state must remain correct.
    assert result["game"]["turn"] == 1
    assert "iron_key" in result["game"]["inventory"]


# --------------------------------------------------
# Test 7: Image generation is skipped when disabled
# --------------------------------------------------

def test_image_branch_skipped(monkeypatch):
    import game.workflow as workflow

    # This function must never be called.
    def should_not_run(scene_description, game):
        raise AssertionError(
            "Image generation should be disabled."
        )

    monkeypatch.setattr(
        workflow,
        "generate_scene_image",
        should_not_run,
    )

    result = run_turn(
        new_game(),
        "talk_knight",
        generate_image=False,
    )

    assert result["valid"] is True
    assert "image_bytes" not in result
    assert result["game"]["turn"] == 1


# --------------------------------------------------
# Test 8: AI narration works with LangGraph
# --------------------------------------------------

def test_ai_narration_with_mock(monkeypatch):
    import game.workflow as workflow

    # Simulate a successful AI narration response.
    def fake_narration(game, event):
        return (
            "The knight lowers his sword "
            "and offers you an iron key."
        )

    monkeypatch.setattr(
        workflow,
        "generate_narration",
        fake_narration,
    )

    result = game_graph.invoke({
        "game": new_game(),
        "action": "talk_knight",
        "use_ai_narration": True,
        "generate_image": False,
    })

    assert result["valid"] is True
    assert "lowers his sword" in result["story"]
    assert result["narration_error"] is None
    assert result["game"]["turn"] == 1
    assert "iron_key" in result["game"]["inventory"]


# --------------------------------------------------
# Test 9: AI narration failure uses scripted text
# --------------------------------------------------

def test_ai_narration_failure(monkeypatch):
    import game.workflow as workflow

    # Simulate an AI service failure.
    def failing_narration(game, event):
        raise RuntimeError("Simulated API failure")

    monkeypatch.setattr(
        workflow,
        "generate_narration",
        failing_narration,
    )

    result = game_graph.invoke({
        "game": new_game(),
        "action": "talk_knight",
        "use_ai_narration": True,
        "generate_image": False,
    })

    assert result["valid"] is True
    assert result["story"] == result["event"]
    assert result["narration_error"] is not None

    # Gameplay must continue despite AI failure.
    assert result["game"]["turn"] == 1
    assert "iron_key" in result["game"]["inventory"]


# --------------------------------------------------
# Test 10: Image generation failure uses fallback
# --------------------------------------------------

def test_image_failure_fallback(monkeypatch):
    import game.workflow as workflow

    # Simulate an image API failure.
    def failing_image(scene_description, game):
        raise RuntimeError("Simulated image failure")

    monkeypatch.setattr(
        workflow,
        "generate_scene_image",
        failing_image,
    )

    result = run_turn(
        new_game(),
        "talk_knight",
        generate_image=True,
    )

    assert result["valid"] is True
    assert result["image_bytes"] is None
    assert result["image_error"] is not None

    # Image failure must not interrupt gameplay.
    assert result["game"]["turn"] == 1
    assert result["game"]["health"] == 100
    assert "iron_key" in result["game"]["inventory"]


# --------------------------------------------------
# Test 11: Invalid actions never generate images
# --------------------------------------------------

def test_invalid_action_skips_image(monkeypatch):
    import game.workflow as workflow

    # Image generation must not run for invalid actions.
    def should_not_run(scene_description, game):
        raise AssertionError(
            "Image generation must not run."
        )

    monkeypatch.setattr(
        workflow,
        "generate_scene_image",
        should_not_run,
    )

    original = new_game()

    result = run_turn(
        original,
        "enter_courtyard",
        generate_image=True,
    )

    assert result["valid"] is False
    assert result["game"] == original
    assert result["game"]["turn"] == 0
    assert "image_bytes" not in result
    assert "story" not in result
