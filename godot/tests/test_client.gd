extends SceneTree
## Headless client tests (no backend, no model):
##   godot --headless --path godot -s tests/test_client.gd
## Covers world construction, region mapping, and the one-way state mirror
## (backend state -> door colliders, props, interactables, UI).

var passed := 0
var failed := 0


func _init() -> void:
	process_frame.connect(_run, CONNECT_ONE_SHOT)


func check(cond: bool, what: String) -> void:
	if cond:
		passed += 1
	else:
		failed += 1
		printerr("FAIL: ", what)


func base_state() -> Dictionary:
	return {"location": "castle_gate", "location_name": "Castle Gate", "health": 100, "max_health": 100,
		"inventory": [], "flags": {"gate_open": false, "library_open": false, "crypt_open": false},
		"shadow_hp": 60, "shadow_max_hp": 60, "braziers_lit": [], "ending": null, "turn": 0,
		"stage": "find_gate_key", "objective": "Speak with Sir Aldric.", "journal": [], "notes": [], "history": []}


func _run() -> void:
	var game = load("res://scripts/game.gd").new()
	game.test_mode = true
	root.add_child(game)
	await process_frame
	var refs: Dictionary = game.refs

	# World construction
	check(refs["regions"].size() == 4, "four regions")
	var ids := {}
	for it in refs["interactables"]:
		ids[it.id] = true
	for want in ["npc_aldric", "npc_tomas", "npc_elowen", "npc_shadow", "door_courtyard_gate", "door_library_door",
			"door_crypt_seal", "chest", "fountain", "reliquary", "book_chronicle", "book_hollow_night",
			"book_vigil_verse", "brazier_sun", "brazier_moon", "brazier_star"]:
		check(ids.has(want), "interactable " + want)
	for npc in ["aldric", "tomas", "elowen", "shadow"]:
		check(refs.has("npc_" + npc) and refs["npc_" + npc].visual.anim != null, "npc model+animations " + npc)

	# Region mapping: every spawn point lies in its own region; doorways are neutral.
	for loc in game.SPAWNS:
		check(game.region_at(game.SPAWNS[loc]) == loc, "spawn inside " + loc)
	check(game.region_at(Vector3(0, 0, 8)) == "", "portcullis threshold is neutral")
	check(game.region_at(Vector3(-16, 0, -10)) == "", "library threshold is neutral")
	check(game.region_at(Vector3(100, 0, 100)) == "", "outside the castle")

	# Closed doors block, the mirror opens them only from state.
	var s := base_state()
	game.apply_state(s, false)
	for d in ["courtyard_gate", "library_door", "crypt_seal"]:
		check(refs["door_" + d]["blocker"].collision_layer == 1, "door blocks while closed: " + d)
	check(refs["fountain_key"].visible, "fountain key visible before search")
	check(not refs["rune"].visible, "rune hidden in closed reliquary")
	for b in refs["braziers"]:
		check(not refs["braziers"][b]["flame"].visible, "brazier unlit: " + b)

	s["flags"]["gate_open"] = true
	s["flags"]["fountain_searched"] = true
	s["flags"]["chest_opened"] = true
	s["braziers_lit"] = ["sun", "moon"]
	game.apply_state(s, false)
	check(refs["door_courtyard_gate"]["blocker"].collision_layer == 0, "gate collider removed when state says open")
	check(refs["door_library_door"]["blocker"].collision_layer == 1, "library still blocks")
	check(is_equal_approx(refs["door_courtyard_gate"]["visual"].position.y, 2.6), "portcullis raised")
	check(not refs["fountain_key"].visible, "fountain key gone after search")
	check(refs["braziers"]["sun"]["flame"].visible and refs["braziers"]["moon"]["flame"].visible, "lit braziers burn")
	check(not refs["braziers"]["star"]["flame"].visible, "unlit brazier stays dark")
	var by_id := {}
	for it in refs["interactables"]:
		by_id[it.id] = it
	check(not by_id["door_courtyard_gate"].enabled, "open gate no longer interactable")
	check(not by_id["chest"].enabled and not by_id["fountain"].enabled, "used props disabled")
	check(not by_id["brazier_sun"].enabled and by_id["brazier_star"].enabled, "brazier interactables follow state")
	check(by_id["reliquary"].prompt.begins_with("Examine"), "reliquary prompt while closed")

	s["flags"]["reliquary_open"] = true
	s["braziers_lit"] = []  # engine keeps flames via reliquary_open
	game.apply_state(s, false)
	check(refs["rune"].visible, "rune shown when reliquary opens")
	check(refs["braziers"]["star"]["flame"].visible, "all flames burn once solved")
	check(by_id["reliquary"].prompt.begins_with("Take"), "reliquary prompt when open")
	s["flags"]["rune_taken"] = true
	game.apply_state(s, false)
	check(not refs["rune"].visible and not by_id["reliquary"].enabled, "rune gone after taking")

	# A later state that closes a door again (e.g. loading an older save) restores the blocker.
	s["flags"]["gate_open"] = false
	game.apply_state(s, false)
	check(refs["door_courtyard_gate"]["blocker"].collision_layer == 1, "door re-blocks when state says closed")

	# Shadow cannot be talked to once defeated.
	s["shadow_hp"] = 0
	game._refresh_interactables(s)
	check(not by_id["npc_shadow"].enabled, "defeated shadow not interactable")

	# Session mirror and HUD
	s["inventory"] = [{"id": "iron_key", "name": "Iron Key", "description": "Opens the gate."}]
	game.apply_state(s, false)
	var session: Node = root.get_node("Session")
	check(session.has_item("iron_key") and not session.has_item("magical_rune"), "session mirror inventory")
	check(game.hud.location_label.text == "Castle Gate", "HUD location")
	game.inventory_ui.show_items(s["inventory"])
	check(game.inventory_ui.visible and game.inventory_ui.content.get_child_count() == 1, "inventory panel lists items")
	check(game._ui_open(), "open panel counts as UI open")
	game.inventory_ui.close()
	s["journal"] = [{"id": "a", "text": "Done thing", "done": true}, {"id": "b", "text": "Current thing", "done": false}]
	game.journal_ui.show_journal(s)
	check(game.journal_ui.content.get_child_count() >= 3, "journal lists entries")
	game.journal_ui.close()
	check(not game._ui_open(), "no UI open after closing")

	# Save record shape matches the backend validator.
	var rec: Dictionary = game.player_record()
	check(rec["position"].size() == 3 and rec["rotation"].size() == 3, "player record shape")

	print("client tests: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)
