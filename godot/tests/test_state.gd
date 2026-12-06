extends SceneTree


func _initialize() -> void:
    var state = load("res://scripts/game_state.gd").new()
    assert(state.quest_stage == "talk_to_knight")
    assert(not state.has_item("iron_key"))
    assert(state.meet_knight())
    assert(state.has_item("iron_key"))
    assert(state.quest_stage == "investigate_crypt")
    assert(not state.meet_knight())
    assert(state.unlock_crypt())
    assert(not state.unlock_crypt())
    assert(state.collect_rune())
    assert(state.has_item("magical_rune"))
    assert(not state.collect_rune())
    assert(state.inventory.size() == 2)
    print("PASS: knight encounter, item idempotence, and quest transition")
    quit()
