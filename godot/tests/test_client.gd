extends SceneTree
## Headless client tests (no backend, no model):
##   godot --headless --path godot -s tests/test_client.gd
## Covers world construction, region mapping, the one-way state mirror (backend state -> door
## colliders, props, interactables, UI), and the controls: movement physics and collision, mouse
## selection of characters, click-to-walk on the navigation mesh, the dialogue panel and the
## player's name. Movement keys are pressed through the input map, as a keyboard would.

var passed := 0
var failed := 0


func _init() -> void:
	process_frame.connect(_run, CONNECT_ONE_SHOT)


func check(cond: bool, what: String) -> void:
	if OS.get_environment("CLIENT_TEST_VERBOSE") != "":
		print("  ", "ok   " if cond else "FAIL ", what)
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
	await frames(2)
	for d in ["courtyard_gate", "library_door", "crypt_seal"]:
		check(door_blocks(game, d), "door blocks while closed: " + d)
	check(refs["fountain_key"].visible, "fountain key visible before search")
	check(not refs["rune"].visible, "rune hidden in closed reliquary")
	for b in refs["braziers"]:
		check(not refs["braziers"][b]["flame"].visible, "brazier unlit: " + b)

	s["flags"]["gate_open"] = true
	s["flags"]["fountain_searched"] = true
	s["flags"]["chest_opened"] = true
	s["braziers_lit"] = ["sun", "moon"]
	game.apply_state(s, false)
	await frames(2)
	check(not door_blocks(game, "courtyard_gate"), "gate leaves the way free when state says open")
	check(door_blocks(game, "library_door"), "library still blocks")
	check(is_equal_approx(refs["door_courtyard_gate"].pivot.position.y, 2.6), "portcullis raised")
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
	await frames(2)
	check(door_blocks(game, "courtyard_gate"), "door re-blocks when state says closed")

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

	await movement_selection_dialogue_tests(game)

	print("client tests: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


## A player-sized capsule swept through the doorway (3 m, from one side of the wall to the other) is stopped by
## the door's leaf. Only the leaf can stop it: the jambs, lintel and arch lie outside the capsule's path.
func door_blocks(game, door_id: String) -> bool:
	var door = game.refs["door_" + door_id]
	var q := PhysicsShapeQueryParameters3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.4
	cap.height = 1.8
	q.shape = cap
	var basis: Basis = door.global_transform.basis
	q.transform = Transform3D(Basis(), door.global_position + Vector3(0, 1.0, 0) + basis.z * 1.5)
	q.motion = -basis.z * 3.0
	q.collision_mask = 1
	var space = game.get_world_3d().direct_space_state
	var fractions: PackedFloat32Array = space.cast_motion(q)
	if fractions[0] >= 1.0:
		return false
	q.transform.origin += q.motion * fractions[1]
	q.motion = Vector3.ZERO
	for hit in space.intersect_shape(q, 8):
		if hit["collider"] == door.leaf_body:
			return true
	return false


# ------------------------------------------------------------ controls tests
func frames(n: int) -> void:
	for i in n:
		await physics_frame


func wait_for(cond: Callable, max_frames: int) -> bool:
	for i in max_frames:
		if cond.call():
			return true
		await physics_frame
	return cond.call()


func teleport(game, pos: Vector3, region: String, look_at: Variant = null) -> void:
	game.current_region = region
	game.player.global_position = pos
	game.player.velocity = Vector3.ZERO
	game.last_safe_position = pos
	if look_at != null:
		game.face_camera_to(look_at)
	else:
		game.player.face_direction(0.0)
	await frames(8)


func key(code: int, pressed: bool) -> void:
	var ev := InputEventKey.new()
	ev.physical_keycode = code
	ev.keycode = code
	ev.pressed = pressed
	Input.parse_input_event(ev)
	Input.flush_buffered_events()


func movement_selection_dialogue_tests(game) -> void:
	var refs: Dictionary = game.refs
	var p = game.player
	var aldric = refs["npc_aldric"]
	var tomas = refs["npc_tomas"]
	var elowen = refs["npc_elowen"]

	# The player's name in the HUD, inventory, journal and ending.
	var s := base_state()
	s["player_name"] = "Élise"
	game.apply_state(s, false)
	check(game.hud.name_label.text == "Élise", "HUD shows the player's name")
	game.inventory_ui.show_items([])
	check(game.inventory_ui.title.text.contains("Élise"), "inventory title shows the name")
	game.inventory_ui.close()
	game.journal_ui.show_journal(s)
	check(game.journal_ui.title.text.contains("Élise"), "journal title shows the name")
	game.journal_ui.close()
	game.ending_ui.show_ending("peaceful_victory", "Turns taken: 3", "Élise")
	check(game.ending_ui.hero.text == "The Tale of Élise", "ending names the player")
	game.ending_ui.visible = false

	check(not InputMap.action_get_events("attack").any(func(e: InputEvent) -> bool: return e is InputEventMouseButton),
		"left mouse button selects; it is not bound to attack")

	game.current_region = "castle_gate"
	game.started = true
	game._update_controls()
	check(not p.controls_locked, "controls free during play")
	await frames(game.NAV_SYNC_FRAMES + 5)

	# --- Movement: camera-relative, walk and run speeds, smooth turning, jump.
	await teleport(game, Vector3(0, 0.1, 20), "castle_gate")
	Input.action_press("move_forward")
	await frames(60)
	var walk_speed: float = p.last_move_speed
	Input.action_release("move_forward")
	await frames(10)
	check(p.global_position.z < 16.6 and absf(p.global_position.x) < 0.3, "W walks forward, away from the camera (z=%.2f)" % p.global_position.z)
	check(absf(walk_speed - p.WALK_SPEED) < 0.3, "walking speed %.2f" % walk_speed)
	await teleport(game, Vector3(0, 0.1, 20), "castle_gate")
	Input.action_press("move_forward")
	Input.action_press("sprint")
	await frames(45)
	var run_speed: float = p.last_move_speed
	Input.action_release("move_forward")
	Input.action_release("sprint")
	await frames(10)
	check(absf(run_speed - p.SPRINT_SPEED) < 0.3, "running speed with Shift %.2f" % run_speed)
	await teleport(game, Vector3(4, 0.1, 16), "castle_gate")
	p.camera_yaw.rotation.y = PI / 2.0  # camera turned: forward is now -X
	var before: Vector3 = p.global_position
	key(KEY_UP, true)  # arrow keys are bound like WASD
	await frames(40)
	key(KEY_UP, false)
	await frames(10)
	check(p.global_position.x < before.x - 2.0 and absf(p.global_position.z - before.z) < 0.3, "Up arrow walks along the turned camera direction")
	check(absf(angle_difference(p.visual.rotation.y, -PI / 2.0)) < 0.15, "character turned smoothly to face the way it walks")
	await teleport(game, Vector3(0, 0.1, 18), "castle_gate")
	var floor_y: float = p.global_position.y
	Input.action_press("jump")
	await frames(1)
	Input.action_release("jump")
	var top: float = floor_y
	for i in 40:
		await physics_frame
		top = maxf(top, p.global_position.y)
	await frames(30)
	check(top - floor_y > 0.6, "Space jumps (%.2f m)" % (top - floor_y))
	check(p.is_on_floor() and absf(p.global_position.y - floor_y) < 0.1, "lands back on the floor")

	# --- Collision: walls and the closed portcullis stop the player, even when jumping.
	await teleport(game, Vector3(-8, 0.1, 14), "castle_gate")
	p.camera_yaw.rotation.y = PI / 2.0
	Input.action_press("move_forward")
	await frames(120)
	Input.action_release("move_forward")
	check(p.global_position.x > -11.6, "the west wall stops the player (x=%.2f)" % p.global_position.x)
	await teleport(game, Vector3(0, 0.1, 11), "castle_gate")
	Input.action_press("move_forward")
	for i in 6:
		Input.action_press("jump")
		await frames(1)
		Input.action_release("jump")
		await frames(25)
	Input.action_release("move_forward")
	await frames(20)
	check(p.global_position.z > 8.3 and game.region_at(p.global_position) != "courtyard",
		"the closed portcullis blocks walking and jumping (z=%.2f)" % p.global_position.z)

	# --- Mouse selection: the ray picks a character; walls block it; hover highlights.
	await teleport(game, Vector3(0.2, 0.1, 16.5), "castle_gate", aldric.global_position)
	var sp: Vector2 = p.camera.unproject_position(aldric.global_position + Vector3(0, 1.0, 0))
	check(game.pick_npc_at(sp) == aldric, "the mouse ray picks Sir Aldric")
	check(game.pick_npc_at(Vector2(4, 4)) == null, "nothing is picked off the character")
	game.test_pointer = sp
	await frames(2)
	check(game.hovered_npc == aldric and aldric.highlighted and aldric.tag.text.contains("Sir Aldric"), "hover highlights the character and its name")
	check(game.hud.prompt_label.text.contains("Walk to Sir Aldric"), "hover prompt offers to walk and talk")
	game.test_pointer = Vector2(4, 4)
	await frames(2)
	check(game.hovered_npc == null and not aldric.highlighted, "highlight clears when the cursor leaves")
	game.test_pointer = null

	await teleport(game, Vector3(-12, 0.1, -6), "courtyard", elowen.global_position)
	var sp_el: Vector2 = p.camera.unproject_position(elowen.global_position + Vector3(0, 1.0, 0))
	check(game.pick_npc_at(sp_el) == null, "no selecting Elowen through the library wall")
	check(not game.has_line_of_sight(elowen) and not game.npc_in_talk_range(elowen), "no line of sight through the wall")
	check(game.path_to_npc(elowen).is_empty(), "no path to Elowen while the library door is closed")
	check(game.click_npc(elowen) == "unreachable", "a click on an unreachable character says so")

	# --- Click-to-walk: walk along the navigation mesh, then talk on arrival.
	await teleport(game, Vector3(0.2, 0.1, 16.5), "castle_gate", aldric.global_position)
	check(not game.npc_in_talk_range(aldric), "Sir Aldric starts out of reach")
	game.last_talk_request = ""
	check(game.click_npc(aldric) == "walk" and p.is_following_path(), "a click on a distant character starts a walk")
	await frames(2)
	check(game.hud.prompt_label.text.begins_with("Walking to Sir Aldric"), "walking prompt")
	var arrived: bool = await wait_for(func() -> bool: return game.walk_target == null, 400)
	check(arrived and game.last_walk_result == "arrived" and game.last_talk_request == "aldric", "walked to Sir Aldric and asked to talk")
	check(game.npc_in_talk_range(aldric), "stopped within talking range")
	game.last_talk_request = ""
	check(game.click_npc(aldric) == "talk" and game.last_talk_request == "aldric", "a click in range talks at once")
	await frames(2)
	check(game.nearest != null and game.nearest.id == "npc_aldric", "[E] targets the character in reach")
	game.last_talk_request = ""
	game._on_interact()
	check(game.last_talk_request == "aldric", "[E] still starts a conversation")

	await teleport(game, Vector3(0.2, 0.1, 17.0), "castle_gate", aldric.global_position)
	game.last_talk_request = ""
	check(game.click_npc(aldric) == "walk", "second walk")
	await frames(12)
	Input.action_press("move_back")
	await frames(3)
	Input.action_release("move_back")
	check(not p.is_following_path() and game.walk_target == null and game.last_walk_result == "cancelled", "a movement key cancels the walk")
	await frames(30)
	check(game.last_talk_request == "", "no conversation after a cancelled walk")

	# Doors: no path through the closed portcullis; the path appears once the state opens it.
	await teleport(game, Vector3(1.0, 0.1, 13.0), "castle_gate", tomas.global_position)
	check(game.click_npc(tomas) == "unreachable", "Old Tomas cannot be reached through the closed portcullis")
	s["flags"]["gate_open"] = true
	game.apply_state(s, false)
	check(game.click_npc(tomas) == "queued", "a click waits while the navigation mesh is rebuilt")
	# The mesh is baked, pushed to the navigation server again a few steps later, then trusted (game.nav_synced).
	await wait_for(func() -> bool: return game.last_click == "walk", game.NAV_SYNC_FRAMES + 30)
	check(game.last_click == "walk" and game.walk_target == tomas, "after the gate opens the walk goes through it")
	p.stop_path("cancelled")
	s["flags"]["gate_open"] = false
	game.apply_state(s, false)
	await wait_for(func() -> bool: return game.nav_synced(), game.NAV_SYNC_FRAMES + 30)
	check(game.path_to_npc(tomas).is_empty(), "closing the door again removes the path")

	# Review fix: pausing mid-walk ends the walk; after Resume the player does not walk on alone.
	await teleport(game, Vector3(0.2, 0.1, 16.5), "castle_gate", aldric.global_position)
	game.last_talk_request = ""
	check(game.click_npc(aldric) == "walk", "walk before pausing")
	await frames(6)
	game._open_pause()
	await frames(3)
	check(not p.is_following_path() and game.walk_target == null, "pausing cancels the walk to a character")
	var paused_at: Vector3 = p.global_position
	game.pause_menu.close()
	await frames(40)
	# (Before the fix the player walked on about 2.8 m by itself; now it only slows to a stop.)
	check(p.global_position.distance_to(paused_at) < 1.0 and Vector2(p.velocity.x, p.velocity.z).length() < 0.05 and game.last_talk_request == "",
		"after Resume the player comes to rest (moved %.2f m, following=%s, paused=%s, talk='%s')" % [p.global_position.distance_to(paused_at), p.is_following_path(), game.get_tree().paused, game.last_talk_request])

	# Review fix: from the top of a table the walk steps down to the floor and goes on to the character.
	s["flags"]["library_open"] = true
	game.apply_state(s, false)
	await frames(game.NAV_SYNC_FRAMES + 4)
	await teleport(game, Vector3(-29.5, 1.1, -4.5), "library", elowen.global_position)
	await frames(10)
	check(p.global_position.y > 0.8 and p.is_on_floor(), "standing on the library table")
	game.last_talk_request = ""
	var from_table: String = game.click_npc(elowen)
	check(from_table == "walk", "a click from the table top walks to Elowen (%s)" % from_table)
	var down: bool = await wait_for(func() -> bool: return game.walk_target == null, 500)
	check(down and game.last_walk_result == "arrived" and game.last_talk_request == "elowen", "stepped down and reached Elowen")
	s["flags"]["library_open"] = false
	game.apply_state(s, false)
	await frames(game.NAV_SYNC_FRAMES + 4)
	await teleport(game, Vector3(1.0, 0.1, 13.0), "castle_gate", tomas.global_position)
	check(game.path_to_npc(tomas).is_empty(), "the step-down rule gives no path through the closed portcullis")

	# --- Dialogue panel: portrait, name, suggestions, send, close restores the controls.
	await teleport(game, Vector3(1.6, 0.1, 12.6), "castle_gate", aldric.global_position)
	game.open_dialogue("aldric", {"npc_name": "Sir Aldric", "npc_title": "Last Knight of Morvane", "line": "Halt, stranger.", "history": []})
	await frames(2)
	var dl = game.dialogue
	check(dl.visible and p.controls_locked, "dialogue locks movement")
	check(dl.portrait_frame.visible and dl.portrait_npc == aldric and dl.portrait_name.text == "Sir Aldric", "dialogue shows the speaker's portrait and name")
	check(dl.portrait_view.render_target_update_mode == SubViewport.UPDATE_ALWAYS and dl.portrait_cam.current, "portrait camera renders while open")
	check(dl.send_button.text == "Send" and dl.close_button.text == "Close", "Send and Close buttons")
	check(game.click_npc(aldric) == "busy", "no new click actions while talking")
	game.test_pointer = sp
	await frames(2)
	check(game.hovered_npc == null, "no hover while a panel is open")
	game.test_pointer = null
	var sent: Array = []
	dl.send_requested.connect(func(t: String) -> void: sent.append(t))
	(dl.suggestions.get_child(0) as Button).pressed.emit()
	check(dl.input.text == game.NPC_QUICK["aldric"][0] and sent.is_empty(), "a suggestion fills the text box without sending")
	dl.input.text = "Hello, I am new here."
	dl.send_button.pressed.emit()
	await frames(2)
	check(sent == ["Hello, I am new here."], "Send submits the typed text")
	check(dl.log_view.get_parsed_text().contains("Élise: Hello, I am new here."), "the log names the player")
	dl.close_button.pressed.emit()
	await frames(2)
	check(not dl.visible and not p.controls_locked, "Close restores the controls")
	check(dl.portrait_view.render_target_update_mode == SubViewport.UPDATE_DISABLED, "portrait stops rendering when closed")
	game.open_dialogue("aldric", {"npc_name": "Sir Aldric", "line": "Again?", "history": []})
	await frames(1)
	key(KEY_ESCAPE, true)
	await frames(2)
	key(KEY_ESCAPE, false)
	check(not dl.visible and not p.controls_locked, "Esc closes the dialogue and restores the controls")
	var start: Vector3 = p.global_position
	Input.action_press("move_forward")
	await frames(30)
	Input.action_release("move_forward")
	check(p.global_position.distance_to(start) > 1.0, "the player can walk again after the dialogue")

	# Review fix: a reply from a conversation that was closed is not shown in the next one.
	game.open_dialogue("aldric", {"npc_name": "Sir Aldric", "line": "Speak.", "history": []})
	var old_conversation: int = game.dialogue_seq
	game._end_talk()
	game.open_dialogue("aldric", {"npc_name": "Sir Aldric", "line": "You again.", "history": []})
	dl.waiting = true
	game._on_dialogue_reply(true, {"line": "A STALE ANSWER", "state": s}, old_conversation)
	check(not dl.log_view.get_parsed_text().contains("A STALE ANSWER") and dl.waiting, "a stale reply is not shown and does not unlock the input")
	game._on_dialogue_reply(true, {"line": "The current answer.", "state": s}, game.dialogue_seq)
	check(dl.log_view.get_parsed_text().contains("The current answer.") and not dl.waiting, "the current reply is shown")
	game._end_talk()
	await frames(2)

	# Review fix: the portrait camera skips the player's meshes, so a close player cannot hide the face.
	var meshes: Array = p.visual.find_children("*", "VisualInstance3D", true, false)
	check(meshes.size() > 0 and meshes.all(func(m) -> bool: return m.layers == 2), "the player's meshes are on render layer 2")
	check(not dl.portrait_cam.get_cull_mask_value(2) and p.camera.get_cull_mask_value(2), "the portrait camera skips layer 2; the game camera does not")

	# Review fix: a 24-character name stays on screen in the HUD.
	var screen_w: float = game.get_viewport().get_visible_rect().size.x
	for long_name in ["MAXIMILIAN VON HOHENBERG", "山田太郎山田太郎山田太郎山田太郎山田太郎山田太郎"]:
		s["player_name"] = long_name
		game.apply_state(s, false)
		await frames(3)
		var col: Control = game.hud.name_label.get_parent()
		check(col.get_global_rect().end.x <= screen_w + 0.5, "a long name stays on screen (right edge %.0f of %.0f)" % [col.get_global_rect().end.x, screen_w])
	s["player_name"] = "Élise"
	game.apply_state(s, false)

	# The ending screen hides the area narration and the fallen Shadow's name tag (final combat run).
	game.hud.narrate("You step past the sealed door into the Crypt.", 30.0)
	game._on_ending("combat_victory")
	var shown: bool = await wait_for(func() -> bool: return game.ending_ui.visible, 400)
	check(shown and not game.hud.narration_label.visible and not refs["npc_shadow"].tag.visible,
		"the ending screen hides the narration and the Shadow's name tag")
