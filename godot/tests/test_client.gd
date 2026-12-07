extends SceneTree
## Headless client tests (no backend, no model):
##   godot --headless --path godot -s tests/test_client.gd
## Covers world construction, region mapping, the one-way state mirror (backend state -> door
## colliders, props, interactables, UI), and the controls: movement physics and collision, mouse
## selection of characters, click-to-walk on the navigation mesh, the dialogue panel and the
## player's name. Movement keys are pressed through the input map, as a keyboard would.
## v3 (the three storeys): every interactable's backend action, the menus (vials, the Seal of Truth, the Heart and
## the vigil's second confirmation), the dialogue confirmation (U2, POST /confirm), refused requests (HTTP 200 with
## ok false change nothing), the foes' dispositions, the state's visuals, the journal's quest sections, the HUD's
## level and boss bar, the inventory's icons and Read, and the four ending scenes; the epilogue's late or refused answer
## (review RC-5).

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


## Every door closed (the flags of game.DOOR_FLAGS).
func closed_doors() -> Dictionary:
	var f := {}
	for d in load("res://scripts/game.gd").DOOR_FLAGS.values():
		f[d] = false
	return f


func base_state() -> Dictionary:
	return {"location": "castle_gate", "location_name": "Castle Gate", "health": 100, "max_health": 100,
		"inventory": [], "flags": closed_doors(),
		"shadow_hp": 60, "shadow_max_hp": 60, "braziers_lit": [], "ending": null, "turn": 0,
		"stage": "find_gate_key", "objective": "Speak with Sir Aldric.", "journal": [], "notes": [], "history": []}


func _run() -> void:
	var game = load("res://scripts/game.gd").new()
	game.test_mode = true
	root.add_child(game)
	await process_frame
	var refs: Dictionary = game.refs

	# World construction: the eighteen locations on three storeys (LEVEL_DESIGN.md), their objects and characters.
	check(refs["regions"].size() == 18, "eighteen regions (%d)" % refs["regions"].size())
	var per_level := {1: 0, 2: 0, 3: 0}
	for r in refs["regions"]:
		per_level[int(refs["regions"][r]["level"])] += 1
	check(per_level == {1: 6, 2: 7, 3: 5}, "six, seven and five locations on Levels I, II and III %s" % str(per_level))
	var ids := {}
	for it in refs["interactables"]:
		ids[it.id] = true
	for want in ["npc_aldric", "npc_tomas", "npc_elowen", "npc_hollow_knight", "npc_shadow", "npc_guardians",
			"door_courtyard_gate", "door_library_door", "door_stair_seal", "door_hidden_door", "door_chapel_trapdoor",
			"door_prison_gate", "door_heart_door", "chest", "fountain", "reliquary", "book_chronicle", "book_hollow_night",
			"book_vigil_verse", "book_guard_roll", "book_guard_oath", "book_watch_log", "book_book_of_the_lost",
			"book_isolde_portrait", "book_lab_notes", "brazier_sun", "brazier_moon", "brazier_star", "desk", "vial_silver",
			"vial_crimson", "vial_violet", "potion_shelf", "memory_pedestal", "decree_lectern", "seal_truth", "seal_courage",
			"seal_mercy", "trapdoor_lever", "remembrance_altar", "oath_stone", "heart"]:
		check(ids.has(want), "interactable " + want)
	check(ids.size() == refs["interactables"].size(), "interactable ids are unique")
	for npc in ["aldric", "tomas", "elowen", "hollow_knight", "shadow", "guardians"]:
		check(refs.has("npc_" + npc) and refs["npc_" + npc].visual.anim != null, "npc model+animations " + npc)
	check(refs["guardians"].size() == 2 and refs["guardians"].all(func(g) -> bool: return g.npc_id == "guardians"),
		"two stone guardians, one target id")

	# Region mapping: every spawn point lies in its own region; doorways are neutral.
	check(game.SPAWNS.size() == 18, "a spawn point for every location")
	for loc in game.SPAWNS:
		check(game.region_at(game.SPAWNS[loc]) == loc, "spawn inside " + loc)
	check(game.region_at(Vector3(0, 0, 8)) == "", "portcullis threshold is neutral")
	check(game.region_at(Vector3(-16, 0, -10)) == "", "library threshold is neutral")
	check(game.region_at(Vector3(14, 0, 8)) == "" and game.region_at(Vector3(6, -9, -4)) == "" and game.region_at(Vector3(0, -9, 12)) == ""
		and game.region_at(Vector3(12, 9, -34)) == "", "sun seal, prison gate, heart door and hidden door thresholds are neutral")
	check(game.region_at(Vector3(100, 0, 100)) == "", "outside the castle")

	# Closed doors block, the mirror opens them only from state.
	var s := base_state()
	game.apply_state(s, false)
	await frames(2)
	for d in game.DOOR_FLAGS:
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
	game.queue_free()
	await process_frame
	await v3_tests()
	await ending_scene_tests()
	await epilogue_reply_tests()

	print("client tests: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


## A player-sized capsule swept through the doorway (3 m, from one side of the wall to the other) is stopped by
## the door's leaf. Only the leaf can stop it: the jambs, lintel and arch lie outside the capsule's path. A trapdoor
## is probed by a ball rising from the stair under it through the hatch.
func door_blocks(game, door_id: String) -> bool:
	var door = game.refs["door_" + door_id]
	var q := PhysicsShapeQueryParameters3D.new()
	var basis: Basis = door.global_transform.basis
	if door.style == "trapdoor":
		var ball := SphereShape3D.new()
		ball.radius = 0.3
		q.shape = ball
		q.transform = Transform3D(Basis(), door.global_position + Vector3(0, -0.62, 0.5))
		q.motion = Vector3(0, 2.0, 0)
	else:
		var cap := CapsuleShape3D.new()
		cap.radius = 0.4
		cap.height = 1.8
		q.shape = cap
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

	# --- Collision: walls and the closed portcullis stop the player, even when jumping. (The west wall's archway into
	# the barracks is at z 12..16, so the walk runs at z = 10.5.)
	await teleport(game, Vector3(-8, 0.1, 10.5), "castle_gate")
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
	game._on_dialogue_reply(true, {"ok": true, "line": "A STALE ANSWER", "state": s}, old_conversation)
	check(not dl.log_view.get_parsed_text().contains("A STALE ANSWER") and dl.waiting, "a stale reply is not shown and does not unlock the input")
	game._on_dialogue_reply(true, {"ok": true, "line": "The current answer.", "state": s}, game.dialogue_seq)
	check(dl.log_view.get_parsed_text().contains("The current answer.") and not dl.waiting, "the current reply is shown")
	game._end_talk()
	await frames(2)

	# Review fix: the portrait camera skips the player's meshes, so a close player cannot hide the face.
	var meshes: Array = p.visual.find_children("*", "VisualInstance3D", true, false)
	check(meshes.size() > 0 and meshes.all(func(m) -> bool: return m.layers == 2), "the player's meshes are on render layer 2")
	check(not dl.portrait_cam.get_cull_mask_value(2) and p.camera.get_cull_mask_value(2), "the portrait camera skips layer 2; the game camera does not")

	# Integration run: a long objective stays left of the toasts instead of running under them.
	s["objective"] = "Find Isolde's Journal in the royal chambers - the inscription on Lady Isolde's portrait in the Royal Hall may help"
	game.apply_state(s, false)
	game.hud.toast("Welcome to Castle Morvane.")
	await frames(3)
	var toast_rect: Rect2 = game.hud.toast_box.get_child(game.hud.toast_box.get_child_count() - 1).get_global_rect()
	var objective_rect: Rect2 = game.hud.objective_label.get_global_rect()
	check(objective_rect.end.x < toast_rect.position.x and not objective_rect.intersects(toast_rect),
		"a long objective ends left of the toasts (%.0f < %.0f)" % [objective_rect.end.x, toast_rect.position.x])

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

	# An area's introduction that arrives after the player has left the area is not shown (integration run: the
	# library's shelves were described in the barracks); the introduction of the area the player is in is.
	var region_before: String = game.current_region
	game.current_region = "barracks"
	game.hud.narration_label.text = ""
	game._on_area_narration("library", true, {"text": "Tall shelves of mouldering books."})
	check(game.hud.narration_label.text == "", "a late introduction of the library is not shown in the barracks")
	game._on_area_narration("barracks", true, {"text": "Rows of cold bunks under the arrow slits."})
	check(game.hud.narration_label.text == "Rows of cold bunks under the arrow slits.", "the introduction of the area the player is in is shown")
	game._on_enter_reply("castle_gate", true, {"ok": true, "message": "", "state": s})
	check(game.hud._narration_t <= 0.0 and game.narration_area == "", "walking on into the next area ends the barracks' introduction")
	game._voice("Another traveler carrying another lie.", "shadow")
	game._on_enter_reply("courtyard", true, {"ok": true, "message": "", "state": s})
	check(game.hud._narration_t > 0.0, "a voice's subtitle is not ended by the next area")
	game.current_region = region_before

	# The ending screen hides the area narration and the fallen Shadow's name tag (final combat run).
	game.hud.narrate("You step past the sealed door into the Crypt.", 30.0)
	game._on_ending("combat_victory")
	var shown: bool = await wait_for(func() -> bool: return game.ending_ui.visible, 400)
	check(shown and not game.hud.narration_label.visible and not refs["npc_shadow"].tag.visible,
		"the ending screen hides the narration and the Shadow's name tag")


# ----------------------------------------------------------------- v3 tests
func fresh_game():
	var g = load("res://scripts/game.gd").new()
	g.test_mode = true
	root.add_child(g)
	await process_frame
	return g


## A v3 view (backend/engine/rules.py view()): levels, the foes, the seals, the evidence and the quests.
func v3_state(location: String = "castle_gate") -> Dictionary:
	var s := base_state()
	s["location"] = location
	s["location_name"] = location.capitalize()
	s["player_name"] = "Élise"
	s["level"] = 1
	s["level_name"] = "Ground Floor"
	s["level_title"] = "The Silent Kingdom"
	s["knight_hp"] = 60
	s["knight_max_hp"] = 60
	s["guardians_hp"] = 40
	s["guardians_max_hp"] = 40
	s["enemies"] = {"hollow_knight": {"hp": 60, "max_hp": 60, "status": "dormant"}, "guardians": {"hp": 40, "max_hp": 40, "status": "dormant"},
		"shadow": {"hp": 60, "max_hp": 60, "status": "dormant"}}
	s["seals"] = {"truth": false, "courage": false, "mercy": false}
	s["verdict"] = null
	s["evidence"] = []
	s["quests"] = [
		{"id": "sealed_staircase", "title": "The Sealed Staircase", "level": 1, "done": true, "active": false,
			"steps": [{"id": "speak_with_knight", "text": "Speak with Sir Aldric at the Castle Entrance", "done": true},
				{"id": "open_stair", "text": "Open the sun seal of the Eastern Staircase with the Rune of Dawn", "done": true}]},
		{"id": "fragments_of_truth", "title": "The Three Fragments of Truth", "level": 2, "done": false, "active": true,
			"steps": [{"id": "find_journal", "text": "Find Isolde's Journal in the royal chambers", "done": true},
				{"id": "find_crystal", "text": "Wake the Memory Crystal and view its memory in the Hall of Memories", "done": false},
				{"id": "find_decree", "text": "Recover the Royal Decree from the Throne Room", "done": false}]},
		{"id": "eternal_curse", "title": "Breaking the Eternal Curse", "level": 3, "done": false, "active": false,
			"steps": [{"id": "seal_truth", "text": "Light the Seal of Truth in the Ancient Catacombs", "done": false}]},
	]
	s["stage"] = "find_crystal"
	return s


func texts_of(c: Node) -> String:
	var out := PackedStringArray()
	for l in c.find_children("*", "Label", true, false):
		out.append((l as Label).text)
	return "\n".join(out)


func toasts(game) -> String:
	return texts_of(game.hud.toast_box)


## The WORLD_ACTIONS of the rules engine (backend/engine/rules.py), read from its source: every action the client
## sends must be one the backend accepts from the world.
func backend_world_actions() -> PackedStringArray:
	var out := PackedStringArray()
	var f := FileAccess.open(ProjectSettings.globalize_path("res://").path_join("../backend/engine/rules.py"), FileAccess.READ)
	if f == null:
		return out
	var src := f.get_as_text()
	var start := src.find("WORLD_ACTIONS: frozenset[str] = frozenset({")
	var end := src.find("})", start)
	if start < 0 or end < 0:
		return out
	var rx := RegEx.new()
	rx.compile("\"([a-z_]+)\"")
	for m in rx.search_all(src.substr(start, end - start)):
		out.append(m.get_string(1))
	return out


func v3_tests() -> void:
	var game = await fresh_game()
	var refs: Dictionary = game.refs
	var s := v3_state()
	game.apply_state(s, false)
	game.current_region = "castle_gate"
	game.started = true
	game._update_controls()
	await frames(2)

	# --- Every interactable maps to a backend action (or a menu, a conversation, or the guardians' hint).
	var expected := {"chest": "open_chest", "fountain": "search_fountain", "reliquary": "take_rune", "desk": "search_desk",
		"potion_shelf": "search_shelf", "memory_pedestal": "view_memory", "decree_lectern": "take_decree", "oath_stone": "recite_oath",
		"remembrance_altar": "remember_souls", "seal_courage": "activate_seal", "seal_mercy": "activate_seal", "trapdoor_lever": "open_door"}
	var menus := {"vial_silver": "vials", "vial_crimson": "vials", "vial_violet": "vials", "seal_truth": "seal_truth", "heart": "heart"}
	var world_actions := backend_world_actions()
	check(world_actions.size() >= 20 and "fight_guardians" in world_actions, "the backend's world actions were read (%d)" % world_actions.size())
	var unmapped: Array = []
	var unknown: Array = []
	var wrong: Array = []
	for it in refs["interactables"]:
		var what: Dictionary = game.interactable_action(it)
		if what.is_empty():
			unmapped.append(it.id)
			continue
		if what.has("action") and not (str(what["action"]) in world_actions):
			unknown.append("%s:%s" % [it.id, what["action"]])
		match it.kind:
			"door":
				if what.get("action") != "open_door" or what["args"].get("door") != it.data["door"]:
					wrong.append(it.id)
			"book":
				if what.get("action") != "read_book" or what["args"].get("book") != it.data["book"]:
					wrong.append(it.id)
			"brazier":
				if what.get("action") != "light_brazier" or what["args"].get("brazier") != it.data["brazier"]:
					wrong.append(it.id)
			"npc":
				var npc_id: String = it.data["npc"]
				if npc_id == "guardians":
					if not what.has("hint"):
						wrong.append(it.id)
				elif what.get("talk") != npc_id:
					wrong.append(it.id)
		if expected.has(it.id) and what.get("action") != expected[it.id]:
			wrong.append(it.id)
		if menus.has(it.id) and what.get("menu") != menus[it.id]:
			wrong.append(it.id)
	check(unmapped.is_empty(), "every interactable does something %s" % str(unmapped))
	check(unknown.is_empty(), "every action sent is one of the backend's world actions %s" % str(unknown))
	check(wrong.is_empty(), "every interactable asks for its own action %s" % str(wrong))
	var seal_args: Dictionary = game.interactable_action(game.interactable("seal_mercy"))["args"]
	check(seal_args == {"seal": "mercy"} and game.interactable_action(game.interactable("trapdoor_lever"))["args"] == {"door": "chapel_trapdoor"},
		"the seals send their id; the lever opens the chapel trapdoor")
	var fight_actions: Array = []
	for id in game.ENEMIES:
		fight_actions.append(game.ENEMIES[id]["action"])
	fight_actions.sort()
	check(fight_actions == ["fight_guardians", "fight_hollow_knight", "fight_shadow"] and fight_actions.all(func(a) -> bool: return a in world_actions),
		"one fight action per foe, each a backend action %s" % str(fight_actions))
	check(game.enemy_of_action("fight_hollow_knight") == "hollow_knight" and game.enemy_of_action("fight_guardians") == "guardians"
		and game.enemy_of_action("open_door") == "", "fight actions map back to their foe")

	# Using objects sends their action (test mode records it).
	game.test_actions.clear()
	for id in ["desk", "potion_shelf", "memory_pedestal", "decree_lectern", "oath_stone", "remembrance_altar", "seal_courage", "door_hidden_door", "trapdoor_lever", "book_isolde_portrait"]:
		game._use(game.interactable(id))
	var sent: Array = game.test_actions.map(func(a) -> String: return a["action"])
	check(sent == ["search_desk", "search_shelf", "view_memory", "take_decree", "recite_oath", "remember_souls", "activate_seal", "open_door", "open_door", "read_book"],
		"[E] on the Level II and III objects sends their actions %s" % str(sent))
	check(game.test_actions[7]["args"] == {"door": "hidden_door"} and game.test_actions[9]["args"] == {"book": "isolde_portrait"}, "with their arguments")
	game.test_actions.clear()
	game.last_talk_request = ""
	game._use(game.interactable("npc_guardians"))
	check(game.test_actions.is_empty() and game.last_talk_request == "" and toasts(game).contains("Oath Stone"),
		"[E] on the guardians talks to no one and points to the Oath Stone")
	game._use(game.interactable("npc_hollow_knight"))
	check(game.last_talk_request == "hollow_knight", "[E] on the Hollow Knight talks to him")

	# --- Menus: the vials.
	var menu = game.choice_menu
	game.test_actions.clear()
	game._use(game.interactable("vial_crimson"))
	await frames(1)
	check(menu.visible and menu.mode == "options" and menu.option_buttons.keys() == ["silver", "crimson", "violet", "cancel"],
		"a vial opens the choice of the three reagents %s" % str(menu.option_buttons.keys()))
	check(menu.option_buttons["cancel"].has_focus() and game.test_actions.is_empty() and game._ui_open() and game.player.controls_locked,
		"Step away has the focus; nothing is poured yet; the menu blocks the world")
	menu.option_buttons["silver"].pressed.emit()
	await frames(1)
	check(not menu.visible and game.test_actions.size() == 1 and game.test_actions[0] == {"action": "use_reagent", "args": {"vial": "silver"}},
		"choosing the silver vial sends use_reagent {vial: silver}")
	game.test_actions.clear()
	game._use(game.interactable("vial_violet"))
	await frames(1)
	key(KEY_ESCAPE, true)
	await frames(1)
	key(KEY_ESCAPE, false)
	await frames(1)
	check(not menu.visible and game.test_actions.is_empty() and not game.pause_menu.visible, "Esc steps away: nothing poured, no pause menu")

	# The Seal of Truth: who brought the night upon Morvane?
	game._use(game.interactable("seal_truth"))
	await frames(1)
	check(menu.visible and menu.text.text == "Who brought the night upon Morvane?" and menu.option_buttons.keys() == ["corvin", "council", "aldric", "cancel"],
		"the Seal of Truth asks its question %s" % str(menu.option_buttons.keys()))
	check(menu.option_buttons["corvin"].text == "Warden Corvin" and menu.option_buttons["council"].text == "The royal council"
		and menu.option_buttons["aldric"].text == "Sir Aldric", "with the three answers")
	menu.option_buttons["council"].pressed.emit()
	await frames(1)
	check(game.test_actions.size() == 1 and game.test_actions[0] == {"action": "activate_seal", "args": {"seal": "truth", "answer": "council"}},
		"the answer is sent as activate_seal {seal: truth, answer: council}")

	# The Heart of Dawn: no option but Step away while the Shadow stands bound and the vigil is not possible.
	game.test_actions.clear()
	game._use(game.interactable("heart"))
	await frames(1)
	check(menu.visible and menu.option_buttons.keys() == ["cancel"] and menu.text.text.contains("neither broken nor taken up"),
		"the Heart: only Step away while nothing can be done %s" % str(menu.option_buttons.keys()))
	menu.option_buttons["cancel"].pressed.emit()
	await frames(1)
	var sh := v3_state("heart_chamber")
	sh["shadow_hp"] = 0
	sh["enemies"]["shadow"] = {"hp": 0, "max_hp": 60, "status": "defeated"}
	game.apply_state(sh, false)
	game._use(game.interactable("heart"))
	await frames(1)
	check(menu.option_buttons.keys() == ["destroy", "cancel"] and menu.option_buttons["cancel"].has_focus(), "the Shadow fallen: Destroy the Heart, or Step away")
	menu.option_buttons["cancel"].pressed.emit()
	await frames(1)
	check(game.test_actions.is_empty(), "Step away sends nothing")
	var sv := v3_state("heart_chamber")
	sv["flags"]["seal_truth"] = true
	sv["flags"]["seal_courage"] = true
	sv["flags"]["corvin_understood"] = true
	sv["seals"] = {"truth": true, "courage": true, "mercy": false}
	game.apply_state(sv, false)
	game._use(game.interactable("heart"))
	await frames(1)
	check(menu.option_buttons.keys() == ["vigil", "cancel"], "with Truth, Courage and Corvin's trust (the Shadow standing): Take up the vigil %s" % str(menu.option_buttons.keys()))
	menu.option_buttons["vigil"].pressed.emit()
	await frames(1)
	check(menu.visible and str(game.choice_context.get("kind")) == "vigil_confirm" and menu.text.text.contains("cannot be undone")
		and menu.option_buttons["cancel"].has_focus() and game.test_actions.is_empty(), "the vigil asks a second time: it cannot be undone")
	menu.option_buttons["cancel"].pressed.emit()
	await frames(1)
	check(game.test_actions.is_empty(), "declining the second question takes up nothing")
	game._use(game.interactable("heart"))
	await frames(1)
	menu.option_buttons["vigil"].pressed.emit()
	await frames(1)
	menu.option_buttons["accept"].pressed.emit()
	await frames(1)
	check(game.test_actions.size() == 1 and game.test_actions[0]["action"] == "take_up_vigil", "only the explicit second Yes sends take_up_vigil")
	game.apply_state(s, false)

	# --- Refused requests (HTTP 200, ok false): the message is shown and nothing changes.
	var door_open := v3_state()
	door_open["flags"]["gate_open"] = true
	game._on_action_result("open_door", true, {"ok": false, "reason": "missing_item", "message": "The portcullis is locked.", "state": door_open})
	await frames(2)
	check(door_blocks(game, "courtyard_gate") and game.interactable("door_courtyard_gate").enabled and game.last_refusal == "missing_item",
		"a refused open_door leaves the portcullis shut (the refusal's state is not applied)")
	check(toasts(game).contains("The portcullis is locked."), "and says why")
	game._on_action_result("read_book", true, {"ok": false, "reason": "wrong_location", "message": "That is not here.",
		"effects": {"title": "X", "text": "Y"}, "state": s})
	check(not game.book_ui.visible, "a refused read opens no book")
	game._on_action_result("read_book", true, {"ok": true, "message": "You read.", "effects": {"book": "guard_roll", "title": "Roll of the Morvane Guard", "text": "Sir Gareth Vane."}, "state": s})
	check(game.book_ui.visible and game.book_ui.title.text == "Roll of the Morvane Guard", "an accepted read opens the book")
	game.book_ui.close()
	game._on_talk_reply("aldric", true, {"ok": false, "reason": "npc_not_present", "message": "They are not here."})
	check(not game.dialogue.visible and toasts(game).contains("They are not here.") and not game.action_in_flight, "a refused /talk opens no conversation")
	game.current_region = "castle_gate"
	var safe: Vector3 = game.player.global_position
	game.last_safe_position = safe
	game.player.global_position = safe + Vector3(0, 0, -3)
	game.region_request = "courtyard"
	var moved := v3_state("courtyard")
	game._on_enter_reply("courtyard", true, {"ok": false, "reason": "locked", "message": "The portcullis bars the way.", "state": moved})
	check(game.current_region == "castle_gate" and game.hud.location_label.text == "Castle Gate" and game.player.global_position.is_equal_approx(safe)
		and game.region_request == "", "a refused move puts the player back and changes no area")
	game._on_enter_reply("castle_gate", true, {"ok": false, "reason": "already_done", "message": "", "state": s})
	check(game.current_region == "castle_gate", "already being there counts as arriving")
	game._on_save_reply("slot1", false, true, {"ok": false, "reason": "save_failed", "message": "disk full"})
	check(toasts(game).contains("Save failed: disk full") and not toasts(game).contains("Game saved"), "a refused save says so (not 'saved')")
	game._on_save_reply("slot1", false, true, {"ok": true, "slot": "slot1"})
	check(toasts(game).contains("Game saved (Slot 1)."), "an accepted save says saved")
	game.test_requests.clear()
	game._on_loaded(true, {"ok": false, "reason": "load_failed", "message": "That save is damaged.", "state": moved})
	check(game.hud.location_label.text == "Castle Gate" and game.test_requests.size() == 1 and game.test_requests[0]["path"] == "/new_game",
		"a refused load applies nothing and starts a new game")
	game.open_dialogue("aldric", {"npc_name": "Sir Aldric", "line": "Speak.", "history": []})
	var dl = game.dialogue
	dl.waiting = true
	game._on_dialogue_reply(true, {"ok": false, "reason": "game_over", "message": "The tale has ended.", "line": "NOT SHOWN", "state": moved}, game.dialogue_seq)
	check(dl.log_view.get_parsed_text().contains("The tale has ended.") and not dl.log_view.get_parsed_text().contains("NOT SHOWN")
		and not dl.waiting and game.hud.location_label.text == "Castle Gate", "a refused dialogue turn shows its message and applies nothing")
	game._end_talk()
	await frames(2)

	# --- The dialogue confirmation (U2): the line, then Accept / Decline; the answer goes to POST /confirm.
	game.open_dialogue("aldric", {"npc_name": "Sir Aldric", "line": "You know, then.", "history": []})
	dl.waiting = true
	var confirm := {"id": "c-123", "npc": "aldric", "action": "forgive_aldric", "args": {}, "question": "Forgive Sir Aldric?",
		"accept": "Forgive him", "decline": "Not yet"}
	var s2 := v3_state()
	s2["verdict"] = "forgiven"
	s2["flags"]["aldric_forgiven"] = true
	game.test_requests.clear()
	game.test_responder = func(what: String, body: Dictionary) -> Array:
		if what == "confirm" and body.get("accept") == true:
			return [true, {"ok": true, "line": "Then I am forgiven. I will not forget it.", "event": "Sir Aldric is forgiven.", "state": s2, "confirm": null}]
		return [true, {"ok": true, "line": "As you wish. Think on it.", "state": s, "confirm": null}]
	game._on_dialogue_reply(true, {"ok": true, "line": "I barred the stair on the council's order.", "state": s, "confirm": confirm}, game.dialogue_seq)
	await frames(1)
	check(dl.visible and dl.log_view.get_parsed_text().contains("I barred the stair") and not dl.waiting, "the character's line is shown first")
	check(menu.visible and menu.title.text == "Sir Aldric" and menu.text.text == "Forgive Sir Aldric?" and menu.option_buttons["accept"].text == "Forgive him"
		and menu.option_buttons["decline"].text == "Not yet" and menu.option_buttons["decline"].has_focus(), "then the question, with Accept and Decline (Decline focused)")
	check(game.test_requests.is_empty() and dl.choosing and not dl.input.editable and dl.send_button.disabled, "nothing is sent yet; the text box is locked")
	var typed: Array = []
	dl.send_requested.connect(func(t: String) -> void: typed.append(t))
	dl.input.text = "Wait!"
	dl._submit()
	check(typed.is_empty(), "no new line can be sent while the question is open")
	menu.option_buttons["accept"].pressed.emit()
	await frames(1)
	check(game.test_requests.size() == 1 and game.test_requests[0] == {"path": "/confirm", "body": {"id": "c-123", "accept": true}},
		"Accept posts /confirm {id, accept: true} %s" % str(game.test_requests))
	check(not menu.visible and dl.visible and dl.log_view.get_parsed_text().contains("Then I am forgiven.") and not dl.choosing and dl.input.editable,
		"the conversation stays open with the answer; the text box is free again")
	check(str(root.get_node("Session").state.get("verdict")) == "forgiven", "the confirmed outcome's state is applied")
	# Decline with Esc: the menu takes Esc (the conversation stays open) and declines.
	game._on_dialogue_reply(true, {"ok": true, "line": "Will you?", "state": s, "confirm": confirm}, game.dialogue_seq)
	await frames(1)
	check(menu.visible, "a second question")
	key(KEY_ESCAPE, true)
	await frames(1)
	key(KEY_ESCAPE, false)
	await frames(1)
	check(game.test_requests.size() == 2 and game.test_requests[1]["body"] == {"id": "c-123", "accept": false} and dl.visible and not menu.visible,
		"Esc declines (POST /confirm accept: false) and the conversation stays open")
	# A question that is no longer open (the backend forgot it): its answer says so.
	game.test_responder = func(_what: String, _body: Dictionary) -> Array:
		return [true, {"ok": false, "reason": "no_pending", "message": "", "state": s}]
	game._on_dialogue_reply(true, {"ok": true, "line": "Well?", "state": s, "confirm": confirm}, game.dialogue_seq)
	await frames(1)
	menu.option_buttons["decline"].pressed.emit()
	await frames(1)
	check(dl.log_view.get_parsed_text().contains("The question is no longer open.") and not dl.waiting, "an answer to a question no longer open says so")
	# Closing the conversation drops the question with it.
	game._on_dialogue_reply(true, {"ok": true, "line": "Well?", "state": s, "confirm": confirm}, game.dialogue_seq)
	await frames(1)
	var sent_before: int = game.test_requests.size()
	game._end_talk()
	await frames(1)
	check(not menu.visible and game.test_requests.size() == sent_before and game.pending_confirm.is_empty() and not game._ui_open(),
		"closing the conversation closes its question; nothing is sent")
	game.test_responder = Callable()

	# --- Dispositions (G21).
	var knight = refs["npc_hollow_knight"]
	var shadow = refs["npc_shadow"]
	var g1 = refs["guardians"][0]
	var aldric = refs["npc_aldric"]
	game.combat_engaged = false
	game.apply_state(v3_state(), false)
	check(game.npc_disposition(shadow) == "dual" and game.npc_disposition(knight) == "dual" and game.npc_disposition(g1) == "hostile"
		and game.npc_disposition(aldric) == "friendly", "dormant: the Shadow and the Hollow Knight dual, the guardians hostile, Sir Aldric friendly")
	game._engaged["hollow_knight"] = true
	check(game.npc_disposition(knight) == "hostile" and game.npc_disposition(shadow) == "dual", "choosing to fight one foe turns only that one hostile")
	game.combat_engaged = false
	var sd := v3_state()
	sd["enemies"]["hollow_knight"]["status"] = "fighting"
	sd["enemies"]["hollow_knight"]["hp"] = 40
	sd["enemies"]["shadow"]["status"] = "defeated"
	sd["enemies"]["shadow"]["hp"] = 0
	sd["shadow_hp"] = 0
	sd["enemies"]["guardians"]["status"] = "redeemed"
	sd["flags"]["oath_recited"] = true
	sd["flags"]["guardians_overcome"] = true
	game.apply_state(sd, false)
	check(game.npc_disposition(knight) == "hostile" and game.npc_disposition(shadow) == "friendly" and game.npc_disposition(g1) == "friendly",
		"fighting: hostile; defeated or redeemed: never attacked")
	check(game.interactable("npc_hollow_knight").enabled and not game.interactable("npc_shadow").enabled and not game.interactable("npc_guardians").enabled,
		"a defeated foe and the overcome guardians cannot be met; a foe in a fight can still be talked to")
	check(game.attack_npc(shadow) == "not_hostile" and game.attack_npc(g1) == "not_hostile" and game.attack_npc(aldric) == "not_hostile",
		"attacks on the defeated, the redeemed and the friendly are refused")
	check(game.enemy_status("hollow_knight", {"knight_hp": 0, "knight_max_hp": 60}) == "defeated"
		and game.enemy_status("guardians", {"flags": {"oath_recited": true}}) == "redeemed"
		and game.enemy_status("shadow", {"shadow_hp": 40, "shadow_max_hp": 60}) == "fighting", "without an enemies table the status comes from the older fields")
	await frames(30)

	# --- State visuals.
	check(not g1.visible and g1.body.collision_layer == 0 and not refs["shadow_chains"].visible and shadow.visual.current.begins_with("Death"),
		"the overcome guardians are gone, the fallen Shadow lies in its death pose without its chains")
	var sw := v3_state()
	for f in ["desk_searched", "shelf_searched", "decree_taken", "crystal_awakened", "memory_seen", "souls_remembered", "oath_recited", "shortcut_open", "hollow_knight_redeemed"]:
		sw["flags"][f] = true
	sw["seals"] = {"truth": true, "courage": false, "mercy": true}
	sw["enemies"]["hollow_knight"]["status"] = "redeemed"
	check(not refs["ghosts_memory"].any(func(g) -> bool: return g.visible), "the memory's figures are hidden before the memory is seen")
	var drawer_z: float = refs["desk_drawer"].position.z
	game.apply_state(sw, false)
	await frames(2)
	check(refs["seals"]["truth"]["glow"].visible and refs["seals"]["truth"]["light"].visible and not refs["seals"]["courage"]["glow"].visible
		and refs["seals"]["mercy"]["glow"].visible, "lit seals glow, a dark one stays dark")
	check(not game.interactable("seal_truth").enabled and game.interactable("seal_courage").enabled, "a lit seal cannot be touched again")
	check(refs["ghosts_memory"].all(func(g) -> bool: return g.visible), "the memory's ghostly figures appear once it is seen")
	check(not refs["crystal"].visible and refs["crystal_light"].light_color.b > 0.9, "the awakened crystal was lifted from the apparatus (its blue light remains)")
	check(refs["altar_flames"].all(func(f) -> bool: return f.visible) and refs["altar_light"].visible, "the altar's candles burn for the remembered souls")
	check(refs["oath_lines"].all(func(l) -> bool: return l.material_override == refs["oath_glow_material"]), "the spoken oath glows on the stone")
	check(refs["desk_drawer"].position.z > drawer_z + 0.2 and not refs["shelf_potion"].visible and not refs["decree_scroll"].visible,
		"the drawer is open, the shelf's potion and the decree are taken")
	check(is_equal_approx(refs["trapdoor_lever_handle"].rotation_degrees.x, -35.0), "the lever is pulled once the trapdoor is open")
	check(knight.visual.current == "PickUp" and game.interactable("npc_hollow_knight").enabled, "the redeemed Hollow Knight kneels and can be talked to")
	check(not game.interactable("desk").enabled and not game.interactable("vial_silver").enabled and not game.interactable("memory_pedestal").enabled
		and not game.interactable("decree_lectern").enabled and not game.interactable("potion_shelf").enabled and not game.interactable("oath_stone").enabled
		and not game.interactable("remembrance_altar").enabled and not game.interactable("trapdoor_lever").enabled, "used objects can no longer be used")
	var crystal_holder := v3_state()
	crystal_holder["inventory"] = [{"id": "memory_crystal", "name": "Memory Crystal", "description": "", "evidence": true, "readable": false}]
	game.apply_state(crystal_holder, false)
	check(game.interactable("memory_pedestal").prompt.contains("Memory Crystal"), "the pedestal's prompt follows the crystal in the pack")

	# The sun seal's voice from below.
	var voice := "Another traveler carrying another lie."
	game._on_action_result("open_door", true, {"ok": true, "message": "The seal opens.", "effects": {"flags_set": ["stair_open"], "voice": voice, "voice_speaker": "shadow"}, "state": s})
	check(game.last_voice == voice and game.hud.narration_label.text.contains(voice), "the Shadow's voice is shown as a subtitle when the seal opens")

	# --- The HUD: the storey and the foe of the location.
	var hl := v3_state("throne_room")
	hl["level"] = 2
	hl["level_title"] = "The Forgotten Truth"
	hl["location_name"] = "Throne Room"
	game.apply_state(hl, false)
	check(game.hud.level_label.visible and game.hud.level_label.text == "Level II — The Forgotten Truth" and game.hud.location_label.text == "Throne Room",
		"the HUD shows the level and the location (%s)" % game.hud.level_label.text)
	check(game.hud.shadow_box.visible and game.hud.boss_label.text == "The Hollow Knight", "the boss bar of the Throne Room is the Hollow Knight's")
	game.apply_state(v3_state("castle_gate"), false)
	check(game.hud.level_label.text == "Level I — The Silent Kingdom" and not game.hud.shadow_box.visible, "Level I; no boss bar at the gate")
	var hg := v3_state("guardians_hall")
	hg["level"] = 3
	hg["level_title"] = "The Heart of Darkness"
	hg["guardians_hp"] = 20
	hg["enemies"]["guardians"] = {"hp": 20, "max_hp": 40, "status": "fighting"}
	game.apply_state(hg, false)
	await frames(30)
	check(game.hud.level_label.text == "Level III — The Heart of Darkness" and game.hud.boss_label.text == "The Stone Guardians"
		and int(game.hud.shadow_bar.max_value) == 40 and is_equal_approx(game.hud.shadow_bar.value, 20.0), "the guardians' bar: 20 of 40")

	# --- The inventory: icons, descriptions, Use only for the potion, Read for the readable fragments.
	var items := [{"id": "isolde_journal", "name": "Isolde's Journal", "description": "Her journal.", "evidence": true, "readable": true},
		{"id": "memory_crystal", "name": "Memory Crystal", "description": "It hums.", "evidence": true, "readable": false},
		{"id": "royal_decree", "name": "Royal Decree", "description": "A decree.", "evidence": true, "readable": true},
		{"id": "healing_potion", "name": "Healing Potion", "description": "A red draught.", "evidence": false, "readable": false}]
	game.inventory_ui.show_items(items)
	var rows: Array = game.inventory_ui.content.get_children()
	check(rows.size() == 4, "four rows")
	var icons_ok := true
	for i in 3:
		var icon: TextureRect = rows[i].get_child(0)
		icons_ok = icons_ok and icon.texture != null and icon.texture.resource_path == "res://assets/icons/%s.png" % items[i]["id"]
	check(icons_ok, "the three fragments have their own icons")
	check(rows[0].find_child("Read", true, false) != null and rows[2].find_child("Read", true, false) != null and rows[1].find_child("Read", true, false) == null
		and rows[1].find_child("Use", true, false) == null and rows[3].find_child("Use", true, false) != null, "Read for the journal and the decree; Use only for the potion")
	check(texts_of(rows[0]).contains("(evidence)") and texts_of(rows[1]).contains("It hums."), "evidence is marked; descriptions shown")
	game.test_actions.clear()
	(rows[0].find_child("Read", true, false) as Button).pressed.emit()
	check(not game.inventory_ui.visible and game.test_actions.size() == 1 and game.test_actions[0] == {"action": "read_book", "args": {"book": "isolde_journal"}},
		"Read closes the pack and asks to read the journal (read_book)")
	game.test_actions.clear()
	game._on_inventory_use("royal_decree")
	game._on_inventory_use("isolde_journal")
	check(game.test_actions.is_empty(), "Use does nothing for an item that is not the potion")
	game.inventory_ui.show_items(items)
	(game.inventory_ui.content.get_child(3).find_child("Use", true, false) as Button).pressed.emit()
	check(game.test_actions.size() == 1 and game.test_actions[0]["action"] == "drink_potion", "the potion's Use drinks it")

	# --- The journal: the three quests as sections with their steps, the evidence, the notes.
	var sj := v3_state()
	sj["evidence"] = ["isolde_journal"]
	sj["notes"] = ["book:guard_roll", "memory:hollow_night"]
	game.journal_ui.show_journal(sj)
	var jt := texts_of(game.journal_ui.content)
	check(game.journal_ui.sections == ["sealed_staircase", "fragments_of_truth", "eternal_curse"], "one section per quest %s" % str(game.journal_ui.sections))
	check(jt.contains("Level I: The Sealed Staircase  (complete)") and jt.contains("Level II: The Three Fragments of Truth") and jt.contains("Level III: Breaking the Eternal Curse"),
		"sections are titled by level")
	check(jt.contains("[done]  Find Isolde's Journal") and jt.contains(">  Wake the Memory Crystal") and jt.contains("-  Recover the Royal Decree"),
		"steps: done, the current one (the stage), and the rest")
	check(jt.contains("Fragments of the truth (1 / 3)") and jt.contains("[held]  Isolde's Journal") and jt.contains("Royal Decree  (not found)"), "the evidence held")
	check(jt.contains("Sir Gareth Vane") and jt.contains("Memory of the Hollow Night"), "the notes")
	check(game.journal_ui.title.text.contains("Élise"), "the journal is the player's")
	game.journal_ui.close()

	# --- Suggested lines follow the story.
	check(game.quick_lines("hollow_knight") == game.NPC_QUICK["hollow_knight"] and game.quick_lines("aldric") == game.NPC_QUICK["aldric"],
		"the opening suggestions, including the Hollow Knight's")
	var se := v3_state()
	se["evidence"] = ["isolde_journal", "memory_crystal", "royal_decree"]
	se["flags"]["knows_knight_name"] = true
	se["flags"]["memory_seen"] = true
	game.apply_state(se, false)
	var verdicts := ["I forgive you.", "I cannot forgive you.", "Will you help me set right what you hid?"]
	check("I have found Isolde's journal, the crystal and the decree." in game.quick_lines("aldric") and verdicts.all(func(l: String) -> bool: return not l in game.quick_lines("aldric")),
		"with the three fragments: confront Sir Aldric (no verdict before his confession) %s" % str(game.quick_lines("aldric")))
	se["flags"]["aldric_confessed"] = true
	game.apply_state(se, false)
	check(game.quick_lines("aldric") == verdicts, "after the confession: the three verdicts %s" % str(game.quick_lines("aldric")))
	check(game.quick_lines("hollow_knight")[0].contains("Gareth") and game.quick_lines("shadow")[0].contains("memory"), "the knight's name; the Shadow's memory")
	se["flags"]["aldric_confessed"] = false
	se["evidence"] = ["royal_decree"]
	game.apply_state(se, false)
	check(game.quick_lines("aldric")[0] == "I have found the royal decree.", "one fragment: show it to Sir Aldric")
	await quick_line_phase_tests(game)
	game.queue_free()
	await process_frame
	await quick_line_panel_tests()


## A state of v3_state() changed by `edit` (flags, inventory ids, the verdict, ...), applied to the game.
func apply_phase(game, edit: Dictionary, location: String = "castle_gate") -> void:
	var s := v3_state(location)
	for k in edit:
		if k == "flags":
			for f in edit["flags"]:
				s["flags"][f] = edit["flags"][f]
		elif k == "items":
			s["inventory"] = (edit["items"] as Array).map(func(id: String) -> Dictionary: return {"id": id, "name": id.capitalize()})
		else:
			s[k] = edit[k]
	game.apply_state(s, false)


## Every phase offers suggestions that fit it (polish of the final runs: "Can you open the gate for me?" was still
## offered with the key in hand, and the Shadow's lines stayed after the peace). Nothing that would only hurt: an offer
## of peace while a seal is dark costs 15 health (engine negotiate_shadow).
func quick_line_phase_tests(game) -> void:
	var q := func(npc: String) -> Array: return game.quick_lines(npc)
	var gate := "Can you open the gate for me?"
	var offers := func() -> bool: return (q.call("shadow") as Array).any(func(l: String) -> bool: return l.contains("offer") or l.contains("peace"))
	apply_phase(game, {"items": ["iron_key"], "flags": {"knight_trust": true, "met_aldric": true}})
	check(not gate in q.call("aldric") and q.call("aldric") != game.NPC_QUICK["aldric"], "the key given: no request for it %s" % str(q.call("aldric")))
	apply_phase(game, {"items": ["iron_key"], "flags": {"knight_trust": true, "gate_open": true}})
	check(not gate in q.call("aldric"), "the gate open: no request for the key")
	apply_phase(game, {"items": ["iron_key"], "flags": {"key_stolen": true, "aldric_offended": true}})
	check(q.call("aldric")[0] == "I am sorry, Sir Aldric." and not gate in q.call("aldric"), "the key stolen: an apology first, no request")
	apply_phase(game, {"flags": {"aldric_offended": true}})
	check(q.call("aldric")[0] == "I am sorry, Sir Aldric." and not gate in q.call("aldric"), "offended: he helps no one before an apology")
	apply_phase(game, {"verdict": "forgiven", "flags": {"aldric_confessed": true, "aldric_forgiven": true}})
	var after_forgiven: Array = q.call("aldric")
	apply_phase(game, {"verdict": "condemned", "flags": {"aldric_confessed": true, "aldric_condemned": true}})
	var after_condemned: Array = q.call("aldric")
	apply_phase(game, {"verdict": "enlisted", "flags": {"aldric_confessed": true, "aldric_enlisted": true}})
	check("Thank you, Sir Aldric." in after_forgiven and "Thank you, Sir Aldric." in q.call("aldric") and not "Thank you, Sir Aldric." in after_condemned
		and not "I forgive you." in after_forgiven + after_condemned + q.call("aldric"), "after the verdict: no verdict again; no thanks to the condemned")
	apply_phase(game, {"items": ["royal_decree"], "evidence": ["royal_decree"], "flags": {"decree_taken": true, "fountain_searched": true}})
	check("Where does the council's stair run?" in q.call("tomas"), "the decree in hand: ask Tomas about the council's stair")
	apply_phase(game, {"items": ["royal_decree"], "evidence": ["royal_decree"], "flags": {"fountain_searched": true, "tomas_passage_hint": true}})
	check(not "Where does the council's stair run?" in q.call("tomas"), "told about the stair: not again")
	apply_phase(game, {"flags": {"reliquary_open": true}})
	check(not "What are the braziers for?" in q.call("elowen"), "the braziers lit: not asked about again")
	# What a character has already told is not asked for again (the engine refuses it: already_done).
	apply_phase(game, {"flags": {"tomas_hint": false, "fountain_searched": false, "knows_brazier_order": false}})
	check("Have you seen a key anywhere?" in q.call("tomas") and "What are the braziers for?" in q.call("elowen"), "before the hints: the openers ask for them")
	apply_phase(game, {"flags": {"tomas_hint": true, "fountain_searched": false}})
	check(not "Have you seen a key anywhere?" in q.call("tomas") and not q.call("tomas").is_empty(), "Tomas has told where the key is: not asked again %s" % str(q.call("tomas")))
	apply_phase(game, {"flags": {"knows_brazier_order": true, "reliquary_open": false}})
	check(not "What are the braziers for?" in q.call("elowen") and not q.call("elowen").is_empty(), "Elowen has recited the verse: not asked again %s" % str(q.call("elowen")))
	apply_phase(game, {"flags": {"knows_knight_name": true}})
	check(not (q.call("hollow_knight") as Array).any(func(l: String) -> bool: return l.contains("Gareth")), "the name without the memory means nothing to him: not offered yet")
	var redeemed := v3_state("throne_room")
	redeemed["flags"]["knows_knight_name"] = true
	redeemed["flags"]["memory_seen"] = true
	redeemed["flags"]["hollow_knight_redeemed"] = true
	redeemed["enemies"]["hollow_knight"]["status"] = "redeemed"
	game.apply_state(redeemed, false)
	check(q.call("hollow_knight")[0] == "Thank you, Sir Gareth." and not "Do you remember your name?" in q.call("hollow_knight"), "the knight redeemed: no reminder again")
	apply_phase(game, {}, "crypt")
	check(not offers.call(), "the Shadow met, the seals dark: no offer of peace %s" % str(q.call("shadow")))
	apply_phase(game, {"items": ["magical_rune"], "flags": {"rune_taken": true}}, "crypt")
	check(not offers.call(), "the rune held, the seals dark: no offer of peace %s" % str(q.call("shadow")))
	apply_phase(game, {"items": ["magical_rune"], "flags": {"rune_taken": true, "memory_seen": true, "seal_truth": true, "seal_courage": true}}, "crypt")
	check(q.call("shadow")[0] == "I saw your memory. I know your sacrifice." and not offers.call(), "the memory seen: the acknowledgement, no offer yet")
	apply_phase(game, {"items": ["magical_rune"], "flags": {"rune_taken": true, "memory_seen": true, "corvin_understood": true,
		"seal_truth": true, "seal_courage": true}}, "crypt")
	check(not offers.call() and not (q.call("shadow") as Array).any(func(l: String) -> bool: return l.contains("sacrifice")), "Corvin understood, a seal dark: neither again")
	apply_phase(game, {"items": ["magical_rune"], "flags": {"rune_taken": true, "memory_seen": true, "corvin_understood": true,
		"seal_truth": true, "seal_courage": true, "seal_mercy": true}}, "crypt")
	check(q.call("shadow").slice(0, 2) == ["I offer you the Rune of Dawn.", "I offer you peace."], "the three seals lit and the rune held: the offer of peace")
	var ended := v3_state("crypt")
	ended["ending"] = "peaceful_victory"
	root.get_node("Session").set_state(ended)   # (apply_state would play the ending)
	check(["aldric", "tomas", "elowen", "hollow_knight", "shadow"].all(func(n: String) -> bool: return q.call(n).is_empty()), "the tale over: no suggestions")
	game.apply_state(v3_state(), false)


## The texts of the conversation panel's suggestion buttons.
func buttons_of(dl) -> Array:
	return dl.suggestions.get_children().map(func(b: Node) -> String: return (b as Button).text)


## The open panel's buttons follow the state: the key given in the conversation takes the request for it away, the
## confession brings the verdicts, and the peace leaves the Shadow's panel (open a moment longer) without any.
func quick_line_panel_tests() -> void:
	var game = await fresh_game()
	game.apply_state(v3_state(), false)
	var dl = game.dialogue
	game.open_dialogue("aldric", {"npc_name": "Sir Aldric", "line": "Halt, stranger.", "history": []})
	check(buttons_of(dl) == game.NPC_QUICK["aldric"], "the opening suggestions on the buttons")
	var sk := v3_state()
	sk["inventory"] = [{"id": "iron_key", "name": "Iron Key"}]
	sk["flags"]["knight_trust"] = true
	dl.waiting = true
	game._on_dialogue_reply(true, {"ok": true, "line": "Take my key.", "event": "Sir Aldric trusts you and hands you the iron key.", "state": sk}, game.dialogue_seq)
	await frames(1)
	check(not "Can you open the gate for me?" in buttons_of(dl) and buttons_of(dl) == game.quick_lines("aldric")
		and dl.suggestions.get_children().all(func(b: Button) -> bool: return not b.disabled), "the key given: the buttons change, and can be used %s" % str(buttons_of(dl)))
	var sc := v3_state()
	sc["evidence"] = ["isolde_journal", "memory_crystal", "royal_decree"]
	sc["flags"]["aldric_confessed"] = true
	game._on_dialogue_reply(true, {"ok": true, "line": "I barred the stair.", "state": sc}, game.dialogue_seq)
	await frames(1)
	check(buttons_of(dl) == ["I forgive you.", "I cannot forgive you.", "Will you help me set right what you hid?"], "the confession: the verdicts on the buttons")
	var confirm := {"id": "c-1", "npc": "aldric", "action": "forgive_aldric", "args": {}, "question": "Forgive Sir Aldric?", "accept": "Forgive him", "decline": "Not yet"}
	game._on_dialogue_reply(true, {"ok": true, "line": "You would forgive me?", "state": sc, "confirm": confirm}, game.dialogue_seq)
	await frames(1)
	var sv: Dictionary = sc.duplicate(true)
	sv["verdict"] = "forgiven"
	sv["flags"]["aldric_forgiven"] = true
	game._on_dialogue_reply(true, {"ok": true, "line": "Your grace humbles me.", "state": sv}, game.dialogue_seq)
	check(buttons_of(dl) == game.quick_lines("aldric") and dl.suggestions.get_children().all(func(b: Button) -> bool: return b.disabled),
		"new buttons that arrive while a question is open are locked with the text box")
	game._end_talk()
	game.choice_menu.visible = false
	await frames(1)
	var sp := v3_state("crypt")
	sp["inventory"] = [{"id": "magical_rune", "name": "Rune of Dawn"}]
	for f in ["rune_taken", "memory_seen", "corvin_understood", "seal_truth", "seal_courage", "seal_mercy"]:
		sp["flags"][f] = true
	game.apply_state(sp, false)
	game.open_dialogue("shadow", {"npc_name": "The Shadow", "line": "You return.", "history": []})
	check("I offer you peace." in buttons_of(dl), "the Shadow, ready for the peace: the offer on the buttons")
	var peace: Dictionary = sp.duplicate(true)
	peace["ending"] = "peaceful_victory"
	peace["inventory"] = []
	peace["enemies"]["shadow"]["status"] = "redeemed"
	dl.waiting = true
	game._on_dialogue_reply(true, {"ok": true, "line": "Corvin... that was my name.", "state": peace}, game.dialogue_seq)
	await frames(1)
	check(dl.visible and buttons_of(dl).is_empty(), "the peace made: the panel stays a moment, without suggestions")
	check(game.hud.location_label.is_visible_in_tree(), "the HUD stays while that last line can be read")
	check(await wait_for(func() -> bool: return game.ending_scene != "", 400) and not game.hud.location_label.is_visible_in_tree() and not dl.visible,
		"then the scene, without the panel or the HUD's location")
	check(await wait_for(func() -> bool: return game.ending_ui.visible, 900), "then the ending screen")
	game.queue_free()
	await process_frame


## The four endings: each scene plays without error, then the ending screen with its title and colour.
func ending_scene_tests() -> void:
	var titles := {"peaceful_victory": "The Dawn of Redemption", "combat_victory": "Victory at a Cost", "eternal_guardian": "The Eternal Guardian", "defeat": "Defeat"}
	var colours := {}
	for ending in titles:
		var game = await fresh_game()
		var s := v3_state("heart_chamber")
		game.apply_state(s, false)
		game.current_region = "heart_chamber"
		game.player.global_position = Vector3(0, -8.9, 15.0)
		game.started = true
		game._update_controls()
		await frames(2)
		game._on_ending(ending)
		await frames(2)
		check(not game.hud.location_label.is_visible_in_tree() and not game.hud.objective_label.is_visible_in_tree() and not game.hud.health_bar.is_visible_in_tree()
			and game.hud.toast_box.is_visible_in_tree(), "%s: the scene is shown without the HUD's location, objective and health (its toasts stay)" % ending)
		var shown: bool = await wait_for(func() -> bool: return game.ending_ui.visible, 600)
		check(shown and game.ending_scene == ending and game.ending_ui.title.text == titles[ending], "%s: its scene, then '%s' (%s)" % [ending, titles[ending], game.ending_ui.title.text])
		colours[ending] = game.ending_ui.title.get_theme_color("font_color")
		match ending:
			"peaceful_victory":
				check(not game.refs["npc_shadow"].visible and game.refs["heart_light"].light_color.g > 0.75 and game.ending_camera != null and game.ending_camera.current,
					"A: the Shadow is gone in golden light; the Heart chamber floods with gold")
			"combat_victory":
				var env: Environment = game.refs["environment"]
				check(not game.refs["heart"].visible and env.adjustment_enabled and env.adjustment_saturation < 0.5 and not game.refs["npc_shadow"].tag.visible,
					"B: the Heart has shattered and the colour has drained away")
			"eternal_guardian":
				var t: Node3D = game.find_child("NewTraveller", false, false)
				check(t != null and t.position.z < 22.0 and game.ending_camera.global_position.z > 10.0 and game.find_child("VigilChains", false, false) != null,
					"C: chains of light bind the player to the Heart; at the gate a new traveller walks in")
				check(not game.hud.location_label.is_visible_in_tree(), "C: the gate's shot is not labelled '%s' (final vigil run)" % game.hud.location_label.text)
			"defeat":
				check(game.player.dead, "defeat: the player has fallen")
		# Integration run: the retelling of a whole peaceful run (about 2,000 characters) pushed the title and the
		# buttons off the screen; the epilogue now scrolls between them, and a short one still shows whole.
		var ui: EndingUI = game.ending_ui
		var screen: Rect2 = ui.get_viewport_rect()
		# Long enough to overflow the headless test window as well (1600 x 1600; the game's is 1600 x 900).
		var long_text := " ".join(PackedStringArray(range(90).map(func(i: int) -> String:
			return "In the Hall of Guardians you spoke the Oath of the Morvane Guard (%d)." % i)))
		for text in [long_text, "The castle sleeps."]:
			ui.set_epilogue(text, true)
			await frames(3)
			var on_screen: bool = screen.encloses(ui.title.get_global_rect()) and screen.encloses(ui.buttons.get_global_rect())
			var whole: bool = ui.body_scroll.get_v_scroll_bar().max_value <= ui.body_scroll.size.y + 1.0
			check(on_screen and (whole == (text != long_text)),
				"%s: title and buttons on screen with a %d-character epilogue (scrolls: %s)" % [ending, text.length(), not whole])
		game.queue_free()
		await process_frame
	var distinct := {}
	for c in colours.values():
		distinct[(c as Color).to_html()] = true
	check(colours.size() == 4 and distinct.size() == 4, "each ending has its own colour %s" % str(distinct.keys()))


## Stands in for the backend's HTTP server on 127.0.0.1 (no backend, no model): it reads each request and answers it
## with `body` (HTTP 200) once `hold` is false.
class StandIn:
	var server := TCPServer.new()
	var peers: Array = []   # {peer, data, answered}
	var requests := 0       # requests read in full (their headers)
	var hold := true
	var body := ""

	func start() -> int:
		for i in 40:
			var port := 49000 + randi() % 6000
			if server.listen(port, "127.0.0.1") == OK:
				return port
		return -1

	func poll() -> void:
		while server.is_connection_available():
			peers.append({"peer": server.take_connection(), "data": PackedByteArray(), "answered": false, "counted": false})
		for p in peers:
			var peer: StreamPeerTCP = p["peer"]
			peer.poll()
			if peer.get_status() != StreamPeerTCP.STATUS_CONNECTED:
				continue
			var n := peer.get_available_bytes()
			if n > 0:   # (a packed array taken out of a dictionary is a copy: put it back)
				var data: PackedByteArray = p["data"]
				data.append_array(peer.get_data(n)[1])
				p["data"] = data
			if not p["counted"] and (p["data"] as PackedByteArray).get_string_from_utf8().contains("\r\n\r\n"):
				p["counted"] = true
				requests += 1
			if p["counted"] and not p["answered"] and not hold:
				p["answered"] = true
				var payload := body.to_utf8_buffer()
				var head := "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % payload.size()
				peer.put_data(head.to_utf8_buffer() + payload)

	func stop() -> void:
		for p in peers:
			(p["peer"] as StreamPeerTCP).disconnect_from_host()
		server.stop()


## Records the errors the engine and the scripts report (a script error does not stop the tests by itself).
class ErrorLog extends Logger:
	var errors: Array = []
	var _lock := Mutex.new()

	func _log_error(function: String, _file: String, _line: int, code: String, rationale: String, _editor_notify: bool,
			_error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		errors.append("%s: %s %s" % [function, code, rationale])
		_lock.unlock()

	func _log_message(_message: String, _error: bool) -> void:
		pass

	func about_freed_callbacks() -> Array:
		_lock.lock()
		var out := errors.filter(func(e: String) -> bool: return e.contains("null instance") or e.contains("invalid instance"))
		_lock.unlock()
		return out


## Polls the stand-in for up to `seconds` of real time (the HTTP requests run on threads) until `cond` holds.
func serve_until(stand_in: StandIn, cond: Callable, seconds: float) -> bool:
	var until := Time.get_ticks_msec() + int(seconds * 1000.0)
	while Time.get_ticks_msec() < until:
		stand_in.poll()
		if cond.call():
			return true
		await process_frame
	return cond.call()


## The epilogue is asked for when the ending screen opens and may take seconds with the model (review RC-5):
##  - the player can leave for the main menu first; the answer then reaches a freed game, and its callback must not
##    be called (it was: "Attempt to call function '<anonymous lambda>' on a null instance");
##  - an answer the backend refused (HTTP 200, ok false) is not shown as an empty epilogue;
##  - the ending screen's Main Menu (change_scene_to_file): a lambda of the game it frees can still report
##    Callable.is_valid() true, and the answer was still called on the freed game (final runs).
func epilogue_reply_tests() -> void:
	var backend: Node = root.get_node("Backend")
	var stand_in := StandIn.new()
	var port := stand_in.start()
	check(port > 0, "a stand-in for the backend listens on 127.0.0.1")
	if port <= 0:
		return
	var saved_url: String = backend.base_url
	backend.base_url = "http://127.0.0.1:%d" % port
	var log := ErrorLog.new()
	OS.add_logger(log)
	var cases := [["left", '{"ok": true, "text": "The castle sleeps.", "used_model": false}'],
		["refused", '{"ok": false, "reason": "not_ended"}'], ["told", '{"ok": true, "text": "The castle sleeps.", "used_model": false}'],
		["menu", '{"ok": true, "text": "The castle sleeps.", "used_model": false}']]
	for c in cases:
		stand_in.hold = true
		stand_in.body = c[1]
		var game = await fresh_game()
		game.apply_state(v3_state("heart_chamber"), false)
		game.current_region = "heart_chamber"
		game.started = true
		game._update_controls()
		var before: int = stand_in.requests
		game._on_ending("defeat")
		var asked: bool = await serve_until(stand_in, func() -> bool: return game.ending_ui.visible and stand_in.requests > before, 20.0)
		check(asked and game.ending_ui.body.text.begins_with("The chronicler"), "%s: the ending screen asks for the epilogue and waits for it" % c[0])
		match c[0]:
			"left":   # Main Menu while the chronicler writes: change_scene_to_file frees the game
				game.queue_free()
				await process_frame
				stand_in.hold = false
				await serve_until(stand_in, func() -> bool: return false, 1.5)
				var freed: Array = log.about_freed_callbacks()
				check(freed.is_empty(), "an epilogue that arrives after the player left calls nothing on the freed game %s" % str(freed))
				continue
			"menu":   # the player's own way out: the game is the current scene, and the menu replaces it
				var errors_before: int = log.about_freed_callbacks().size()
				var saved_token: String = backend.token
				OS.set_environment("MC_BACKEND_URL", backend.base_url)   # the menu starts the backend: the stand-in here
				current_scene = game
				game._go_to_menu()
				for i in 3:
					await process_frame
				var left: bool = not is_instance_valid(game) and current_scene != null and current_scene.scene_file_path == "res://scenes/main_menu.tscn"
				stand_in.hold = false
				await serve_until(stand_in, func() -> bool: return false, 1.5)
				var freed: Array = log.about_freed_callbacks().slice(errors_before)
				check(left and freed.is_empty(), "an epilogue that arrives after the Main Menu calls nothing on the freed game %s" % str(freed))
				backend.shutdown()
				OS.unset_environment("MC_BACKEND_URL")
				backend.token = saved_token
				if current_scene != null:
					current_scene.queue_free()
					await process_frame
				continue
			"refused":
				stand_in.hold = false
				var answered: bool = await serve_until(stand_in, func() -> bool: return not game.ending_ui.body.text.begins_with("The chronicler"), 5.0)
				check(answered and game.ending_ui.body.text == "The tale is told." and game.ending_ui.source.text == "The epilogue could not be loaded.",
					"a refused epilogue (ok false) is not shown as an empty one ('%s' / '%s')" % [game.ending_ui.body.text, game.ending_ui.source.text])
			"told":
				stand_in.hold = false
				var answered: bool = await serve_until(stand_in, func() -> bool: return not game.ending_ui.body.text.begins_with("The chronicler"), 5.0)
				check(answered and game.ending_ui.body.text == "The castle sleeps." and game.ending_ui.source.text.contains("retold"),
					"an accepted epilogue is shown ('%s')" % game.ending_ui.body.text)
		game.queue_free()
		await process_frame
	OS.remove_logger(log)
	backend.base_url = saved_url
	stand_in.stop()
