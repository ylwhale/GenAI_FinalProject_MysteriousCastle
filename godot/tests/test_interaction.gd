extends SceneTree
## Headless interaction tests (no backend, no model), run from the repository root:
##   godot --headless --fixed-fps 60 --path godot -s tests/test_interaction.gd
## (--fixed-fps only makes it faster; game time then advances 1/60 s per frame.)
##
## Regression tests for the final improvements:
##  - input-event propagation: clicks and keys are pushed through Input as the OS would deliver them, so
##    the GUI gets them first; clicks on the chat field, Send, the history and Close never reach the world;
##    gameplay keys typed into the chat do not move, jump, talk or attack; Enter sends; the click that
##    closes a panel does not go through; a click while the camera is being turned is ignored;
##  - interaction priorities: friendly characters are talked to and never attacked, the Shadow asks
##    (Talk/Attack menu) until a fight begins and is attacked afterwards, objects are used;
##  - combat versus chat: an approach or a swing that has not landed is cancelled by a conversation or a
##    panel; one request per swing; cooldown; no blows through walls or from another room; [E] still talks;
##  - the shared door builder: hinged leaves never enter the wall while swinging and the colliders move with
##    the leaves; open doors can be walked through and closed ones cannot;
##  - ceilings over every hall and the camera never ending up behind a wall, ceiling, beam or arch.

var passed := 0
var failed := 0
var game
var sim := {"hp": 60, "health": 100, "swings": []}   # the stand-in backend for fight_shadow
var Cur   # cursors.gd (static members)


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


# ------------------------------------------------------------------ helpers
func frames(n: int) -> void:
	for i in n:
		await physics_frame


func wait_for(cond: Callable, max_frames: int) -> bool:
	for i in max_frames:
		if cond.call():
			return true
		await physics_frame
	return cond.call()


func teleport(pos: Vector3, region: String, look_at: Variant = null) -> void:
	game.current_region = region
	game.player.global_position = pos
	game.player.velocity = Vector3.ZERO
	game.last_safe_position = pos
	if look_at != null:
		game.face_camera_to(look_at)
	else:
		game.player.face_direction(0.0)
	game.player.camera_pitch.rotation.x = deg_to_rad(-16)
	await frames(8)


func _send(ev: InputEvent) -> void:
	Input.parse_input_event(ev)
	Input.flush_buffered_events()


func key(code: int, pressed: bool, unicode: int = 0) -> void:
	var ev := InputEventKey.new()
	ev.keycode = code
	ev.physical_keycode = code
	ev.unicode = unicode if pressed else 0
	ev.pressed = pressed
	_send(ev)


func tap(code: int, unicode: int = 0) -> void:
	key(code, true, unicode)
	await process_frame
	key(code, false)
	await process_frame


func mouse(button: int, pressed: bool, at: Vector2) -> void:
	var ev := InputEventMouseButton.new()
	ev.button_index = button
	ev.pressed = pressed
	ev.position = root.get_final_transform() * at
	ev.global_position = ev.position
	_send(ev)


func motion(at: Vector2, relative: Vector2) -> void:
	var ev := InputEventMouseMotion.new()
	ev.position = root.get_final_transform() * at
	ev.global_position = ev.position
	ev.relative = relative
	_send(ev)


## A left click: press, one frame, release (like a quick real click).
func click(at: Vector2) -> void:
	mouse(MOUSE_BUTTON_LEFT, true, at)
	await process_frame
	mouse(MOUSE_BUTTON_LEFT, false, at)


func centre(c: Control) -> Vector2:
	return c.get_global_rect().get_center()


func screen_of(npc) -> Vector2:
	return game.player.camera.unproject_position(npc.global_position + Vector3(0, npc.head_height * 0.6, 0))


func on_screen(p: Vector2) -> bool:
	return root.get_visible_rect().has_point(p)


func state(location: String, doors_open: bool) -> Dictionary:
	return {"location": location, "location_name": location.capitalize(), "health": sim["health"], "max_health": 100,
		"inventory": [{"id": "magical_rune", "name": "Rune of Dawn", "description": ""}],
		"flags": {"gate_open": doors_open, "library_open": doors_open, "crypt_open": doors_open, "knight_trust": true},
		"shadow_hp": sim["hp"], "shadow_max_hp": 60, "braziers_lit": [], "ending": null, "turn": 5,
		"stage": "face_shadow", "objective": "Face the Shadow.", "journal": [], "notes": [], "history": [], "player_name": "Élise"}


## Stands in for the backend: fight_shadow deals 20 and the Shadow strikes back 15 while it lives; a swing number
## at or below the last one is refused (as backend/server.py does).
func respond(action: String, args: Dictionary) -> Array:
	if action != "fight_shadow":
		return [true, {"state": state(game.current_region, true), "effects": {}, "message": ""}]
	var swing_id := int(args.get("swing", 0))
	if not sim["swings"].is_empty() and swing_id <= int(sim["swings"][-1]):
		return [false, {"reason": "duplicate_swing", "state": state("crypt", true)}]
	sim["swings"].append(swing_id)
	sim["hp"] = maxi(0, int(sim["hp"]) - 20)
	var hurt := 15 if int(sim["hp"]) > 0 else 0
	sim["health"] = int(sim["health"]) - hurt
	return [true, {"state": state("crypt", true), "message": "You strike the Shadow.",
		"effects": {"shadow_delta": -20, "health_delta": -hurt}}]


func fights() -> int:
	var n := 0
	for a in game.test_actions:
		if a["action"] == "fight_shadow":
			n += 1
	return n


# --------------------------------------------------------------------- run
func _run() -> void:
	Cur = load("res://scripts/ui/cursors.gd")
	game = load("res://scripts/game.gd").new()
	game.test_mode = true
	root.add_child(game)
	await process_frame
	game.test_responder = respond
	game.test_pointer = Vector2(2, 2)   # hover follows test_pointer, not the pushed mouse events
	game.apply_state(state("crypt", true), false)
	game.player.global_position = Vector3(22.5, 0.1, -10)   # in the crypt, so no area change is requested
	game.last_safe_position = game.player.global_position
	game.current_region = "crypt"
	game.started = true
	game._update_controls()
	await frames(game.NAV_SYNC_FRAMES + 5)

	await navigation_tests()
	await shadow_choice_tests()
	await chat_versus_world_tests()
	await combat_tests()
	await walls_and_friends_tests()
	await review_fix_tests()
	await camera_input_tests()
	await object_tests()
	await door_tests()
	await ceiling_and_camera_tests()
	await arcade_and_menu_camera_tests()
	await defeat_test()
	await new_game_instance()
	await ending_closes_menu_test()
	await new_game_instance()
	await fatal_counter_attack_test()

	print("interaction tests: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


# ------------------------------------------- the Shadow before any fight: ask
func shadow_choice_tests() -> void:
	var p = game.player
	var shadow = game.refs["npc_shadow"]
	var router = game.input_router
	var menu = game.choice_menu
	await teleport(Vector3(22.5, 0.1, -10), "crypt", shadow.global_position)
	check(game.npc_disposition(shadow) == "dual" and router.action_for(shadow) == "choose", "before any fight the Shadow can be talked to or fought")
	check(not game.npc_in_attack_range(shadow), "the Shadow starts out of sword reach")
	var sp := screen_of(shadow)
	check(on_screen(sp), "the Shadow is on screen")
	game.test_pointer = sp
	await frames(2)
	check(game.hover_action == "choose" and Cur.current == "choose" and shadow.highlighted, "hovering the Shadow shows the Talk-or-fight cursor and glow")
	check(game.hud.prompt_label.text.contains("Talk to The Shadow or fight"), "the prompt offers both (%s)" % game.hud.prompt_label.text)
	game.test_pointer = Vector2(2, 2)
	await frames(2)
	check(Cur.current == "arrow" and not shadow.highlighted, "the cursor and glow clear off the Shadow")

	# A real click opens the menu; nothing is attacked and nothing starts.
	await click(sp)
	await frames(1)
	check(menu.visible and router.last_world_click == "choose", "a click on the Shadow opens the Talk/Attack menu (%s)" % router.last_world_click)
	check(menu.talk_button.has_focus(), "Talk has the focus, so Enter or Space never starts a fight")
	check(not game.combat_engaged and game.swing.is_empty() and fights() == 0 and not p.is_following_path(), "opening the menu attacks nothing and starts no walk")
	check(p.controls_locked and game.hovered_npc == null, "the menu blocks movement and hover")

	# A click elsewhere (on the menu's backdrop) cancels, and does not go through to the world.
	router.last_world_click = ""
	await click(Vector2(30, 30))
	check(not menu.visible and router.last_world_click == "" and not game.combat_engaged and game.last_talk_request == "",
		"a click beside the menu cancels it and does not reach the world")
	await click(sp)
	check(router.last_world_click == "ignored:ui_just_closed" and not menu.visible, "a click right after a panel closes is ignored (%s)" % router.last_world_click)
	await frames(4)
	check(not p.controls_locked, "the controls are back after the menu closes")

	# Esc cancels.
	await click(sp)
	await frames(1)
	check(menu.visible, "the menu opens again")
	await tap(KEY_ESCAPE)
	check(not menu.visible and not game.combat_engaged and not game.pause_menu.visible, "Esc cancels the menu (and does not open the pause menu)")
	await frames(4)

	# Enter on the focused Talk button talks (in reach: at once; the test client records the request).
	await click(sp)
	await frames(1)
	await tap(KEY_ENTER)
	await frames(1)
	check(not menu.visible and not game.combat_engaged and fights() == 0, "Enter picks Talk, never Attack")
	check(game.last_talk_request == "shadow" or game.walk_intent == "talk", "Talk starts the conversation (or the walk to it)")
	game.cancel_pending_actions("test")
	game.last_talk_request = ""
	await frames(4)

	# A real click on Talk.
	await click(sp)
	await frames(1)
	await click(centre(menu.talk_button))
	await frames(1)
	check(not menu.visible and not game.combat_engaged and (game.last_talk_request == "shadow" or game.walk_intent == "talk"),
		"clicking Talk talks to the Shadow, peacefully")
	game.cancel_pending_actions("test")
	game.last_talk_request = ""
	await frames(4)


# ---------------------------------------------------- chat versus the world
func chat_versus_world_tests() -> void:
	var p = game.player
	var shadow = game.refs["npc_shadow"]
	var router = game.input_router
	var dl = game.dialogue
	await teleport(Vector3(24.6, 0.1, -10), "crypt", shadow.global_position)
	check(game.npc_in_attack_range(shadow), "now within sword reach of the Shadow")
	game.open_dialogue("shadow", {"npc_name": "The Shadow", "line": "Who disturbs the crypt?", "history": []})
	await frames(2)
	check(dl.visible and p.controls_locked and dl.input.has_focus(), "the conversation is open, the text box has the focus")
	var sent: Array = []
	dl.send_requested.connect(func(t: String) -> void: sent.append(t))
	var start: Vector3 = p.global_position
	var yaw: float = p.camera_yaw.rotation.y

	# Gameplay keys typed into the chat: letters go into the text box, nothing moves, jumps, talks or attacks.
	key(KEY_W, true, "w".unicode_at(0))
	var w_down: bool = Input.is_action_pressed("move_forward")
	await frames(20)
	key(KEY_W, false)
	for c in "asd":
		await tap(OS.find_keycode_from_string(c.to_upper()), c.unicode_at(0))
	await tap(KEY_SPACE, 32)
	await tap(KEY_E, "e".unicode_at(0))
	await tap(KEY_F, "f".unicode_at(0))
	await tap(KEY_I, "i".unicode_at(0))
	await tap(KEY_J, "j".unicode_at(0))
	await frames(10)
	check(w_down, "the held W does reach the input map (so the lock below is what stops it)")
	check(dl.input.text == "wasd efij", "typed gameplay keys go into the text box (%s)" % dl.input.text)
	check(p.global_position.distance_to(start) < 0.05 and absf(p.camera_yaw.rotation.y - yaw) < 0.001, "typing W, A, S, D and Space moves or turns nothing")
	check(game.swing.is_empty() and fights() == 0 and not game.combat_engaged, "typing F attacks nothing")
	check(not game.inventory_ui.visible and not game.journal_ui.visible and dl.visible, "typing I or J opens no panel; the chat stays open")
	check(game.last_talk_request == "", "typing E starts nothing")

	# Enter sends.
	await tap(KEY_ENTER)
	await frames(2)
	check(sent == ["wasd efij"] and dl.visible and dl.input.text == "", "Enter sends the line and keeps the chat open (%s)" % str(sent))

	# Clicks on the text box, Send and the history stay in the panel; one on the world above it is ignored.
	router.last_world_click = ""
	await click(centre(dl.input))
	await click(centre(dl.log_view))
	dl.input.text = "Peace, spirit."
	await click(centre(dl.send_button))
	await frames(2)
	check(sent.size() == 2 and sent[1] == "Peace, spirit.", "a click on Send sends")
	check(router.last_world_click == "", "clicks on the text box, the history and Send never reach the world (%s)" % router.last_world_click)
	var above := Vector2(root.get_visible_rect().size.x / 2.0, 60.0)
	await click(above)
	check(router.last_world_click in ["", "ignored:ui"], "a click on the world while talking does nothing (%s)" % router.last_world_click)
	await click(screen_of(shadow))
	check(game.swing.is_empty() and fights() == 0 and not game.combat_engaged and not game.choice_menu.visible,
		"clicking the Shadow during the conversation neither attacks nor opens the menu")
	check(p.global_position.distance_to(start) < 0.05 and not p.is_following_path(), "and nothing walks")

	# Close: the click closes the panel and goes no further; controls come back only then.
	router.last_world_click = ""
	await click(centre(dl.close_button))
	check(not dl.visible and router.last_world_click == "", "Close closes the conversation without the click reaching the world")
	await click(screen_of(shadow))
	check(router.last_world_click == "ignored:ui_just_closed" and fights() == 0 and game.swing.is_empty(),
		"the next click straight after closing is swallowed (%s)" % router.last_world_click)
	await frames(4)
	check(not p.controls_locked, "controls are restored after the conversation closes")
	Input.action_press("move_back")
	await frames(20)
	Input.action_release("move_back")
	await frames(5)
	check(p.global_position.distance_to(start) > 0.5, "the player walks again after the conversation")


# --------------------------------------------------------------- combat
func combat_tests() -> void:
	var p = game.player
	var shadow = game.refs["npc_shadow"]
	var router = game.input_router
	var menu = game.choice_menu
	await teleport(Vector3(21.5, 0.1, -10), "crypt", shadow.global_position)
	game.test_actions.clear()

	# Choose Attack out of reach: the player walks into reach, then swings once.
	await click(screen_of(shadow))
	await frames(1)
	check(menu.visible, "the menu opens for the attack")
	await click(centre(menu.attack_button))
	await frames(1)
	check(game.combat_engaged and game.last_attack == "approach" and p.is_following_path() and game.walk_intent == "attack",
		"Attack out of reach walks towards the Shadow (%s)" % game.last_attack)
	var swung: bool = await wait_for(func() -> bool: return not game.swing.is_empty(), 400)
	check(swung and game.npc_in_attack_range(shadow), "on arrival in reach the swing starts")
	check(game.SWINGS.has(p.visual.current), "the player plays an attack animation (%s)" % p.visual.current)
	check(fights() == 0, "no damage request before the blade lands")
	var landed: bool = await wait_for(func() -> bool: return fights() == 1, 120)
	check(landed and game.test_actions[-1]["args"].get("swing") == 1, "the blow is requested once the blade lands, numbered 1")
	check(int(sim["hp"]) == 40 and int(game.hud.shadow_bar.max_value) == 60, "the backend stand-in applied 20 damage")
	await frames(2)
	check(shadow.find_children("DamageNumber", "Label3D", true, false).size() == 1, "a damage number rises over the Shadow")
	check(shadow.visual.current in ["Hit_A", "Hit_B"], "the Shadow plays a hit reaction (%s)" % shadow.visual.current)
	var countered: bool = await wait_for(func() -> bool: return p.visual.current == "Hit_A", 60)
	check(countered, "the Shadow's counter-attack hits the player (hit reaction)")
	await frames(40)
	check(is_equal_approx(game.hud.shadow_bar.value, 40.0) and is_equal_approx(game.hud.health_bar.value, 85.0),
		"the Shadow's and the player's health bars follow the state (%.0f, %.0f)" % [game.hud.shadow_bar.value, game.hud.health_bar.value])
	check(game.npc_disposition(shadow) == "hostile" and router.action_for(shadow) == "attack", "once a blow has landed, a click on the Shadow attacks")
	game.test_pointer = screen_of(shadow)
	await frames(2)
	check(game.hover_action == "attack" and Cur.current == "attack" and shadow.highlight_color == shadow.HOVER_ATTACK, "attack cursor and red glow on the hostile Shadow")
	var prompt: String = game.hud.prompt_label.text
	check(prompt.begins_with("[Click]") and prompt.contains("Attack The Shadow") and prompt.contains("[E]"), "the prompt says a click attacks and [E] talks (%s)" % prompt)
	game.test_pointer = Vector2(2, 2)

	# Many clicks during one swing and its cooldown: one blow.
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty() and not game.action_in_flight, 200)
	var before := fights()
	var results: Array = []
	for i in 6:
		await click(screen_of(shadow))
		results.append(game.last_attack)
	check(results[0] == "attack" and results.slice(1).all(func(r) -> bool: return r == "cooldown"), "rapid clicks: the first swings, the rest wait for the cooldown (%s)" % str(results))
	await frames(90)
	check(fights() == before + 1 and int(game.test_actions[-1]["args"]["swing"]) == 2, "six rapid clicks deal one blow (requests %d)" % (fights() - before))
	check(sim["swings"] == [1, 2] and game.attack_requests == 2, "swing numbers increase, one request per swing")

	# A swing that has not landed is cancelled by a conversation.
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 200)
	before = fights()
	await click(screen_of(shadow))
	check(not game.swing.is_empty(), "a click in reach swings at once")
	game.open_dialogue("shadow", {"npc_name": "The Shadow", "line": "Enough.", "history": []})
	check(game.swing.is_empty() and game.last_attack == "cancelled", "opening a conversation cancels the swing in the air")
	await frames(60)
	check(fights() == before, "a cancelled swing deals no damage")
	game._end_talk()
	await frames(4)

	# An approach is cancelled by moving by hand, by a conversation and by a panel.
	for how in ["keys", "conversation", "panel"]:
		await teleport(Vector3(19.5, 0.1, -10), "crypt", shadow.global_position)
		await wait_for(func() -> bool: return game.attack_cooldown <= 0.0, 120)
		before = fights()
		await click(screen_of(shadow))
		check(game.last_attack == "approach" and p.is_following_path(), "a click out of reach approaches (%s)" % how)
		await frames(5)
		match how:
			"keys":
				Input.action_press("move_back")
				await frames(6)
				Input.action_release("move_back")
			"conversation":
				game.open_dialogue("shadow", {"npc_name": "The Shadow", "line": "Stay back.", "history": []})
			"panel":
				await tap(KEY_I)
		await frames(2)
		check(not p.is_following_path() and game.walk_intent == "" and game.swing.is_empty(), "the approach ends when %s" % {"keys": "the player moves by hand", "conversation": "a conversation opens", "panel": "the inventory opens"}[how])
		if how == "conversation":
			game._end_talk()
		elif how == "panel":
			game.inventory_ui.close()
		await frames(70)
		check(fights() == before and game.swing.is_empty(), "no blow after a cancelled approach (%s)" % how)

	# [E] still talks to the Shadow after the fight began (peace stays possible), and F attacks in reach.
	await teleport(Vector3(24.6, 0.1, -10), "crypt", shadow.global_position)
	await frames(3)
	check(game.nearest != null and game.nearest.id == "npc_shadow", "[E] targets the Shadow in reach")
	game.last_talk_request = ""
	await tap(KEY_E)
	check(game.last_talk_request == "shadow", "[E] talks to the Shadow even after blows were exchanged")
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	before = fights()
	await tap(KEY_F)
	check(game.last_attack == "attack" and not game.swing.is_empty(), "F attacks the Shadow in reach")
	await frames(40)
	check(fights() == before + 1, "F's swing is one blow")

	# Swing 3 was cancelled by the conversation, so it never reached the backend: blows 1, 2 and 4 landed.
	check(int(sim["hp"]) == 0 and sim["swings"] == [1, 2, 4], "three blows in all, one per landed swing %s (Shadow at %d)" % [str(sim["swings"]), sim["hp"]])
	# The Shadow back at 40 for the next tests (the fight goes on).
	sim["hp"] = 40
	game.apply_state(state("crypt", true), false)
	await frames(3)


# ------------------------------------------ walls, other rooms, friendly characters
func walls_and_friends_tests() -> void:
	var p = game.player
	var shadow = game.refs["npc_shadow"]
	var aldric = game.refs["npc_aldric"]
	var router = game.input_router
	var space = game.get_world_3d().direct_space_state

	# A wall between the player and the Shadow: no target, no blow, even within reach.
	await teleport(Vector3(25.0, 0.1, -10), "crypt", shadow.global_position)
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	check(game.npc_available(shadow) and game.npc_in_attack_range(shadow), "in reach with nothing between")
	check(router.target_at(screen_of(shadow)).get("action") == "attack", "with nothing between, the mouse finds the Shadow")
	var wall := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(0.3, 3.0, 3.0)
	cs.shape = bs
	wall.add_child(cs)
	game.add_child(wall)
	wall.global_position = Vector3(26.0, 1.5, -10)
	await frames(2)
	var before := fights()
	check(not game.npc_in_attack_range(shadow), "a wall in between puts the Shadow out of reach")
	await click(screen_of(shadow))
	await frames(40)
	check(router.last_world_click == "nothing" and fights() == before and game.swing.is_empty(), "a click on the Shadow behind a wall hits the wall (%s)" % router.last_world_click)
	await tap(KEY_F)
	await frames(40)
	check(fights() == before, "F does not strike through a wall")
	wall.queue_free()
	await frames(2)

	# The closed crypt seal: from the courtyard the Shadow is neither a target nor reachable.
	game.apply_state(state("courtyard", false), false)
	await frames(3)
	await teleport(Vector3(13.0, 0.1, -10), "courtyard", shadow.global_position)
	await wait_for(func() -> bool: return game.nav_synced(), 120)
	var t: Dictionary = router.target_at(screen_of(shadow))
	check(t.get("kind") != "npc", "the closed seal hides the Shadow from the mouse (%s)" % str(t.get("kind", "nothing")))
	check(game.npc_available(shadow) and game.attack_npc(shadow) == "unreachable" and game.swing.is_empty(), "no attack through the closed seal (%s)" % game.last_attack)
	await tap(KEY_F)
	await frames(30)
	check(fights() == before, "F does nothing through the seal")
	game.apply_state(state("crypt", true), false)
	await frames(3)

	# Friendly characters are never attacked, whatever happened before.
	check(game.combat_engaged and router.action_for(aldric) == "talk" and game.attack_npc(aldric) == "not_hostile", "Sir Aldric is never a target for the sword")
	await teleport(Vector3(1.6, 0.1, 12.6), "castle_gate", aldric.global_position)
	game.test_pointer = screen_of(aldric)
	await frames(2)
	check(game.hover_action == "talk" and Cur.current == "talk" and aldric.highlight_color == aldric.HOVER_TALK, "talk cursor and gold glow on Sir Aldric")
	game.test_pointer = Vector2(2, 2)
	game.last_talk_request = ""
	before = fights()
	await click(screen_of(aldric))
	check(router.last_world_click == "talk" and game.last_talk_request == "aldric", "a click on Sir Aldric in reach talks (%s)" % router.last_world_click)
	await tap(KEY_F)
	await frames(30)
	check(fights() == before and game.swing.is_empty(), "F near Sir Aldric is a swing at the air, no request")
	await frames(60)


# ------------------------------------------------------- camera controls
func camera_input_tests() -> void:
	var p = game.player
	var aldric = game.refs["npc_aldric"]
	var router = game.input_router
	await teleport(Vector3(1.6, 0.1, 14.0), "castle_gate", aldric.global_position)
	var sp := screen_of(aldric)
	var yaw: float = p.camera_yaw.rotation.y
	mouse(MOUSE_BUTTON_RIGHT, true, sp)
	await process_frame
	check(p.camera_dragging, "holding the right button turns the camera")
	game.last_talk_request = ""
	await click(sp)
	check(router.last_world_click == "ignored:camera" and game.last_talk_request == "" and not p.is_following_path(),
		"a left click while turning the camera does nothing (%s)" % router.last_world_click)
	motion(sp + Vector2(80, 0), Vector2(80, 0))
	await process_frame
	mouse(MOUSE_BUTTON_RIGHT, false, sp)
	await process_frame
	check(not p.camera_dragging and absf(p.camera_yaw.rotation.y - yaw) > 0.05, "dragging turned the camera and the release ends it")
	check(game.last_talk_request == "" and not p.is_following_path() and not game.choice_menu.visible, "camera turning triggers no action")
	var zoom: float = p.spring.spring_length
	mouse(MOUSE_BUTTON_WHEEL_UP, true, sp)
	mouse(MOUSE_BUTTON_WHEEL_UP, false, sp)
	await process_frame
	check(p.spring.spring_length < zoom and game.last_talk_request == "", "the wheel zooms and triggers nothing")
	p.spring.spring_length = zoom
	# The wheel over the chat history scrolls the history, not the camera.
	game.open_dialogue("aldric", {"npc_name": "Sir Aldric", "line": "Halt.", "history": []})
	await frames(2)
	mouse(MOUSE_BUTTON_WHEEL_UP, true, centre(game.dialogue.log_view))
	mouse(MOUSE_BUTTON_WHEEL_UP, false, centre(game.dialogue.log_view))
	await process_frame
	check(is_equal_approx(p.spring.spring_length, zoom), "the wheel over the conversation does not zoom")
	game._end_talk()
	await frames(4)


# ------------------------------------------------------------- objects
func object_tests() -> void:
	var p = game.player
	var chest = game.interactable("chest")
	var s := state("courtyard", true)
	s["flags"]["chest_opened"] = false
	game.apply_state(s, false)
	await frames(3)
	await teleport(Vector3(-5.5, 0.1, 6.0), "courtyard", chest.global_position)   # clear of the arcade pillar at (-8, 2)
	check(chest.enabled and not game.object_in_reach(chest), "the chest is out of reach")
	var sp: Vector2 = p.camera.unproject_position(chest.global_position)
	game.test_pointer = sp
	await frames(2)
	check(game.hover_action == "use" and Cur.current == "use" and game.hovered_object == chest, "the use cursor over the chest")
	game.test_pointer = Vector2(2, 2)
	await frames(1)
	game.test_actions.clear()
	await click(sp)
	check(game.input_router.last_world_click == "walk" and game.walk_intent == "use", "a click on the distant chest walks to it (%s)" % game.input_router.last_world_click)
	var used: bool = await wait_for(func() -> bool: return game.test_actions.any(func(a) -> bool: return a["action"] == "open_chest"), 500)
	check(used, "on arrival the chest is opened (the request goes to the backend)")
	game.apply_state(state("crypt", true), false)
	await frames(3)


# --------------------------------------------------------------- doors
func door_tests() -> void:
	var p = game.player
	var lib = game.refs["door_library_door"]
	var inv: Transform3D = lib.global_transform.affine_inverse()
	var verts: Array = []
	for m in lib.pivot.find_children("*", "MeshInstance3D", true, false):
		var mesh: Mesh = m.mesh
		for si in mesh.get_surface_count():
			for v in mesh.surface_get_arrays(si)[Mesh.ARRAY_VERTEX]:
				verts.append([m, v])
	check(verts.size() > 100, "the library door has its leaf mesh (%d vertices)" % verts.size())

	# Closed: the leaf covers the opening exactly, on the library face of the wall.
	lib.set_open(false, false)
	var box := AABB()
	var first := true
	for mv in verts:
		var q: Vector3 = inv * (mv[0].global_transform * mv[1])
		if first:
			box = AABB(q, Vector3.ZERO)
			first = false
		else:
			box = box.expand(q)
	check(absf(box.position.x + 1.0) < 0.02 and absf(box.end.x - 1.0) < 0.02, "closed leaf spans the opening x %.3f..%.3f" % [box.position.x, box.end.x])
	check(absf(box.position.y) < 0.02 and absf(box.end.y - 2.75) < 0.03, "closed leaf height %.3f..%.3f" % [box.position.y, box.end.y])
	check(box.end.z <= -0.2 and box.position.z >= -1.0, "closed leaf hangs on the wall face, z %.3f..%.3f" % [box.position.z, box.end.z])

	# Swinging: no vertex ever inside the wall (the jambs, or above the arch), the hinge stays put.
	var arch := [Vector2(1.0, 2.10), Vector2(0.95, 2.35), Vector2(0.8, 2.55), Vector2(0.6, 2.70), Vector2(0.35, 2.75), Vector2(0.0, 2.75)]
	var inside := 0
	var worst := 0.0
	for angle in range(0, 91, 5):
		lib.pivot.rotation_degrees.y = angle
		for mv in verts:
			var q: Vector3 = inv * (mv[0].global_transform * mv[1])
			if q.z <= -0.5 + 0.005 or q.z >= 0.5:
				continue
			var ax := absf(q.x)
			var top := 0.0
			if ax > 1.0 + 0.005:
				top = -1.0
			else:
				for i in arch.size() - 1:
					var a: Vector2 = arch[i]
					var b: Vector2 = arch[i + 1]
					if ax <= a.x and ax >= b.x:
						top = lerpf(a.y, b.y, (a.x - ax) / maxf(a.x - b.x, 0.001))
			if top < 0.0 or q.y > top + 0.01:
				inside += 1
				worst = maxf(worst, q.z + 0.5)
	check(inside == 0, "no part of the leaf enters the wall at any angle 0-90 (%d vertex positions inside, %.3f m deep)" % [inside, worst])
	lib.pivot.rotation_degrees.y = 0.0
	var hinge: Vector3 = inv * lib.pivot.global_position
	check(hinge.distance_to(Vector3(-1.0, 0.0, -0.5)) < 0.01, "the hinge is the jamb's edge on the wall face (%s)" % str(hinge))

	# Mid-animation the collider is where the leaf is drawn.
	for door_id in ["library_door", "courtyard_gate", "crypt_seal"]:
		var d = game.refs["door_" + door_id]
		d.set_open(false, false)
		await frames(2)
		d.set_open(true, true)
		await frames(int(d.SECONDS[d.style] * 60.0 * 0.5))
		var prog: float = d.progress()
		var body_xf: Transform3D = PhysicsServer3D.body_get_state(d.leaf_body.get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM)
		check(prog > 0.15 and prog < 0.85 and d.moving, "%s is half-way (%.2f)" % [door_id, prog])
		check(body_xf.is_equal_approx(d.leaf_body.global_transform), "%s: the physics body's whole transform follows the leaf mid-animation" % door_id)
		# A point inside the leaf where it is now (and not where it was closed) is inside its collider; a point
		# of the closed leaf that the moving leaf has left is not (review: a hinge-axis origin cannot show this).
		var now_pt: Vector3
		var closed_pt: Vector3
		var rest: Transform3D = d.global_transform * Transform3D(Basis(), Vector3(d.pivot.position.x, 0.0, d.pivot.position.z))  # the closed pivot
		if d.style == "hinged":
			now_pt = d.pivot.global_transform * Vector3(1.85, 1.4, -0.1)
			closed_pt = rest * Vector3(1.85, 1.4, -0.1)
		elif d.style == "portcullis":
			now_pt = d.pivot.global_transform * Vector3(0.0, 2.6, 0.0)    # above the closed leaf's top (2.75 - lift / 2)
			closed_pt = rest * Vector3(0.0, 0.4, 0.0)
		else:
			now_pt = d.pivot.global_transform * Vector3(0.0, 0.3, 0.0)    # below the floor, where only the sunk slab is
			closed_pt = rest * Vector3(0.0, 2.4, 0.0)
		check(_leaf_at(d, now_pt) and not _leaf_at(d, closed_pt), "%s: the collider is where the leaf is drawn, not where it was" % door_id)
		# The same state again while it moves (every backend reply repeats it) does not restart the animation.
		var before_prog: float = d.progress()
		game._set_door(door_id, true, true)
		await frames(3)
		check(d.progress() > before_prog + 0.01, "%s keeps moving when the same state arrives again (%.3f -> %.3f)" % [door_id, before_prog, d.progress()])
		var settled_in: int = 0
		while d.moving and settled_in < 300:
			await physics_frame
			settled_in += 1
		var total := settled_in + int(d.SECONDS[d.style] * 60.0 * 0.5) + 3
		check(absf(d.progress() - 1.0) < 0.001 and total <= int(d.SECONDS[d.style] * 60.0) + 6,
			"%s finished opening on time (%d frames for a %.1f s animation)" % [door_id, total, d.SECONDS[d.style]])

	# Walking: through the open library door and the open crypt seal; stopped by them when closed.
	game.region_request = "test"   # no /action enter_area requests (there is no backend here)
	for door_id in ["library_door", "crypt_seal"]:
		var d = game.refs["door_" + door_id]
		var x0 := -13.0 if door_id == "library_door" else 13.0
		var dir := -1.0 if door_id == "library_door" else 1.0
		for open in [true, false]:
			d.set_open(open, false)
			await frames(3)
			await teleport(Vector3(x0, 0.1, -10), "courtyard")
			p.face_direction(PI / 2.0 if dir < 0.0 else -PI / 2.0)
			Input.action_press("move_forward")
			for i in 4:
				Input.action_press("jump")
				await frames(1)
				Input.action_release("jump")
				await frames(29)
			Input.action_release("move_forward")
			await frames(10)
			var crossed: bool = (p.global_position.x < -17.0) if dir < 0.0 else (p.global_position.x > 17.0)
			if open:
				check(crossed, "%s open: the player walks through (x=%.2f)" % [door_id, p.global_position.x])
			else:
				# The library leaf hangs on the library face of the wall (x = -16.5), the seal stands in the middle (+-0.2).
				var face := 16.5 if door_id == "library_door" else 15.8
				check(not crossed and absf(p.global_position.x) < face, "%s closed: walking and jumping are stopped at the leaf (x=%.2f)" % [door_id, p.global_position.x])
		d.set_open(true, false)
	game.region_request = ""
	await frames(3)


func _leaf_at(d, point: Vector3) -> bool:
	var q := PhysicsPointQueryParameters3D.new()
	q.position = point
	q.collision_mask = 1
	for hit in game.get_world_3d().direct_space_state.intersect_point(q, 16):
		if hit["collider"] == d.leaf_body:
			return true
	return false


# ------------------------------------------------------ ceilings and camera
func ceiling_and_camera_tests() -> void:
	var p = game.player
	var space = game.get_world_3d().direct_space_state
	var ceiling_layer: int = game.builder.CEILING_LAYER
	var mask := 1 | ceiling_layer
	check(p.collision_mask & ceiling_layer != 0 and p.spring.collision_mask & ceiling_layer != 0, "the player and the camera collide with ceilings")

	# Every hall is covered: rays straight up and at 45 degrees always hit the roof (or a wall) below 8.6 m.
	var misses := 0
	var high := 0
	var rays := 0
	for r in game.builder.regions:
		var rect: Rect2 = game.builder.regions[r].grow(-0.7)
		var x := rect.position.x
		while x <= rect.end.x + 0.01:
			var z := rect.position.y
			while z <= rect.end.y + 0.01:
				var from := Vector3(x, 1.6, z)
				for d in [Vector3.UP, Vector3(1, 1, 0).normalized(), Vector3(-1, 1, 0).normalized(), Vector3(0, 1, 1).normalized(), Vector3(0, 1, -1).normalized()]:
					rays += 1
					var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + d * 60.0, mask))
					if hit.is_empty():
						misses += 1
					elif hit["position"].y > 8.6:
						high += 1
				z += 1.5
			x += 1.5
	check(misses == 0 and high == 0, "ceilings close every hall: %d rays, %d see the sky, %d hit above 8.6 m" % [rays, misses, high])

	# Ceiling collision: a jump from a high ledge stops under the roof.
	await teleport(Vector3(0, 6.4, -14), "courtyard")
	p.velocity = Vector3(0, 12.0, 0)
	var top := 0.0
	for i in 40:
		await physics_frame
		top = maxf(top, p.global_position.y)
	var cap: CapsuleShape3D = null
	for c in p.find_children("*", "CollisionShape3D", true, false):
		if c.shape is CapsuleShape3D:
			cap = c.shape
	var head := top + (cap.height if cap else 1.8)
	check(head <= 8.06, "the player's head stops at the ceiling (%.2f m)" % head)

	# The camera never ends up behind a wall, the ceiling, a beam, an arch or a pillar.
	p.spring.spring_length = p.ZOOM_MAX
	var probe := SphereShape3D.new()
	probe.radius = 0.1
	var bad := 0
	var poses := 0
	var skipped := 0
	var examples: Array = []
	var capq := PhysicsShapeQueryParameters3D.new()
	var c2 := CapsuleShape3D.new()
	c2.radius = 0.45
	c2.height = 1.9
	capq.shape = c2
	capq.collision_mask = 1
	capq.exclude = [p.get_rid()]
	for r in game.builder.regions:
		var rect: Rect2 = game.builder.regions[r].grow(-1.2)
		var spots := [rect.position, Vector2(rect.end.x, rect.position.y), rect.end, Vector2(rect.position.x, rect.end.y),
			rect.get_center(), Vector2(rect.get_center().x, rect.position.y), Vector2(rect.get_center().x, rect.end.y),
			Vector2(rect.position.x, rect.get_center().y), Vector2(rect.end.x, rect.get_center().y)]
		for s in spots:
			var at := Vector3(s.x, 0.15, s.y)
			capq.transform = Transform3D(Basis(), at + Vector3(0, 1.0, 0))
			if not space.intersect_shape(capq, 1).is_empty():
				var toward: Vector2 = (rect.get_center() - s).normalized() * 1.5
				at += Vector3(toward.x, 0, toward.y)
				capq.transform = Transform3D(Basis(), at + Vector3(0, 1.0, 0))
				if not space.intersect_shape(capq, 1).is_empty():
					skipped += 1
					continue
			await teleport(at, r)
			for yaw_deg in range(0, 360, 45):
				for pitch_deg in [-60, -35, -10, 25]:
					p.camera_yaw.rotation.y = deg_to_rad(yaw_deg)
					p.camera_pitch.rotation.x = deg_to_rad(pitch_deg)
					await frames(2)
					poses += 1
					var cam: Vector3 = p.camera.global_position
					var pivot: Vector3 = p.spring.global_position
					var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(pivot, cam, mask, [p.get_rid()]))
					var q := PhysicsShapeQueryParameters3D.new()
					q.shape = probe
					q.transform = Transform3D(Basis(), cam)
					q.collision_mask = mask
					q.exclude = [p.get_rid()]
					var overlaps: Array = space.intersect_shape(q, 1)
					if not hit.is_empty() or not overlaps.is_empty() or cam.y > 7.9:
						bad += 1
						if examples.size() < 4:
							examples.append("%s %s yaw %d pitch %d cam %s" % [r, str(at), yaw_deg, pitch_deg, str(cam)])
	check(poses >= 200 and bad == 0, "camera sweep: %d camera poses at full zoom, %d behind or inside geometry (%d spots skipped) %s" % [poses, bad, skipped, str(examples)])
	p.spring.spring_length = 4.6


# ------------------------------------------------- the last blow (runs last)
func defeat_test() -> void:
	var p = game.player
	var shadow = game.refs["npc_shadow"]
	var router = game.input_router
	sim["hp"] = 20
	game.apply_state(state("crypt", true), false)
	await teleport(Vector3(24.6, 0.1, -10), "crypt", shadow.global_position)
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	var before := fights()
	var ending := func(action: String, args: Dictionary) -> Array:
		var r: Array = respond(action, args)
		if action == "fight_shadow" and int(sim["hp"]) == 0:
			r[1]["state"]["ending"] = "combat_victory"
		return r
	game.test_responder = ending
	await click(screen_of(shadow))
	var over: bool = await wait_for(func() -> bool: return game.ending_shown, 120)
	check(over and fights() == before + 1 and int(sim["hp"]) == 0, "the last blow ends the fight (the backend's ending)")
	await frames(10)
	check(shadow.visual.current.begins_with("Death"), "the Shadow plays its defeat animation (%s)" % shadow.visual.current)
	check(router.blocked_reason() == "ending" and not game.npc_available(shadow), "after the ending the world takes no clicks")
	await click(screen_of(shadow))
	await frames(60)
	check(fights() == before + 1 and router.last_world_click == "ignored:ending", "a click on the fallen Shadow does nothing (%s)" % router.last_world_click)


# ------------------------------------------------- navigation (review fixes)
func map_path_ends_at(from: Vector3, to: Vector3) -> bool:
	var path := NavigationServer3D.map_get_path(game.get_world_3d().navigation_map, from, to, true)
	return not path.is_empty() and Vector2(path[-1].x, path[-1].z).distance_to(Vector2(to.x, to.z)) < 0.6


func navigation_tests() -> void:
	# The state with every door open arrived right after the scene was built; the map must have taken the rebake.
	await wait_for(func() -> bool: return game.nav_synced(), 200)
	check(game.nav_synced() and map_path_ends_at(Vector3(0, 0.1, 12), Vector3(0, 0.1, 4)), "after start-up the navigation map has the open portcullis")
	check(map_path_ends_at(Vector3(10, 0.1, -10), Vector3(22, 0.1, -10)), "and the open crypt seal")
	# Two bakes one physics step apart: the second must not be lost (found in review).
	game.apply_state(state("crypt", false), false)
	await wait_for(func() -> bool: return game.nav_synced(), 200)
	check(not map_path_ends_at(Vector3(0, 0.1, 12), Vector3(0, 0.1, 4)), "doors closed: no path through the portcullis")
	game.bake_navigation()
	await frames(1)
	game.apply_state(state("crypt", true), false)
	var synced: bool = await wait_for(func() -> bool: return game.nav_synced(), 200)
	check(synced and map_path_ends_at(Vector3(0, 0.1, 12), Vector3(0, 0.1, 4)) and map_path_ends_at(Vector3(-12, 0.1, -10), Vector3(-22, 0.1, -10)),
		"doors opened one step after a bake: the map still gets the open doors")


# ------------------------------------------ further review fixes (combat, input)
func review_fix_tests() -> void:
	var p = game.player
	var shadow = game.refs["npc_shadow"]
	game.region_request = "test"   # no enter_area requests while walks cross a border (no backend here)

	# F works while the right button turns the camera.
	await teleport(Vector3(24.6, 0.1, -10), "crypt", shadow.global_position)
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	var before := fights()
	mouse(MOUSE_BUTTON_RIGHT, true, Vector2(800, 450))
	await process_frame
	await tap(KEY_F)
	check(p.camera_dragging and game.last_attack == "attack" and not game.swing.is_empty(), "F attacks while the right button turns the camera")
	mouse(MOUSE_BUTTON_RIGHT, false, Vector2(800, 450))
	await frames(40)
	check(fights() == before + 1, "that swing is one blow")

	# F during a click-started approach does not cancel the swing on arrival.
	await teleport(Vector3(20.0, 0.1, -10), "crypt", shadow.global_position)
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	before = fights()
	await click(screen_of(shadow))
	check(game.last_attack == "approach", "a click out of reach approaches")
	await frames(2)
	await tap(KEY_F)
	check(game.attack_cooldown <= 0.0 and game.walk_intent == "attack", "F during the approach does not start an air swing")
	var hit: bool = await wait_for(func() -> bool: return fights() == before + 1, 300)
	check(hit, "the approach still swings on arrival")

	# A click waiting for the navigation mesh is dropped when the player moves by hand.
	sim["hp"] = 40   # the two blows above brought the Shadow down to 0
	game.apply_state(state("crypt", true), false)
	await teleport(Vector3(19.5, 0.1, -10), "crypt", shadow.global_position)
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty() and game.nav_synced(), 200)
	before = fights()
	game._nav_dirty = true
	var queued: String = game.attack_npc(shadow)
	check(queued == "queued", "a click while the map is rebuilt waits (%s, synced %s, cooldown %.2f, busy %s)" % [queued, game.nav_synced(), game.attack_cooldown, game._busy()])
	Input.action_press("move_back")
	await frames(6)
	Input.action_release("move_back")
	await wait_for(func() -> bool: return game.nav_synced(), 200)
	await frames(30)
	check(game._queued_click.is_empty() and not p.is_following_path() and game.walk_intent == "" and fights() == before,
		"moving by hand drops the waiting click: no walk starts on its own")

	# A refused Attack does not start the fight; an approach crosses into the crypt through the open seal.
	sim["hp"] = 60
	game.combat_engaged = false
	game.apply_state(state("courtyard", false), false)
	await teleport(Vector3(10.0, 0.1, -10), "courtyard", shadow.global_position)
	await wait_for(func() -> bool: return game.nav_synced(), 200)
	check(game.attack_npc(shadow) == "unreachable" and not game.combat_engaged and game.npc_disposition(shadow) == "dual",
		"Attack through the closed seal is refused and does not turn the Shadow hostile")
	game.apply_state(state("courtyard", true), false)
	await wait_for(func() -> bool: return game.nav_synced(), 300)
	check(game.attack_npc(shadow) == "approach" and game.combat_engaged and p.is_following_path(), "with the seal open, Attack walks into the crypt (%s)" % game.last_attack)
	game.cancel_pending_actions("test")
	sim["hp"] = 40
	game.apply_state(state("crypt", true), false)
	await teleport(Vector3(22.5, 0.1, -10), "crypt", shadow.global_position)
	game.region_request = ""


# --------------------------------------- arcades and the title-screen camera
func arcade_and_menu_camera_tests() -> void:
	# Rays beside every arcade pillar, between its base and its capital, must meet the pillar or the arch: the
	# visual meshes are given trimesh colliders on a layer of their own for this (the gameplay colliders are boxes).
	var layer := 1 << 12
	var shapes := {}
	var holder := Node3D.new()
	game.add_child(holder)
	for mi in game.find_children("*", "MeshInstance3D", true, false):
		if mi.mesh == null or not mi.is_visible_in_tree() or mi.get_parent() is CPUParticles3D:
			continue
		var aabb: AABB = mi.global_transform * mi.get_aabb()
		if aabb.end.y < 3.0 or aabb.size.length() > 60.0:
			continue
		if not shapes.has(mi.mesh):
			shapes[mi.mesh] = mi.mesh.create_trimesh_shape()
		if shapes[mi.mesh] == null:
			continue
		var body := StaticBody3D.new()
		body.collision_layer = layer
		body.collision_mask = 0
		var cs := CollisionShape3D.new()
		cs.shape = shapes[mi.mesh]
		body.add_child(cs)
		holder.add_child(body)
		body.global_transform = mi.global_transform
	await frames(2)
	var space = game.get_world_3d().direct_space_state
	var lines := [[Vector3(-12, 0, 16), Vector3(12, 0, 16), [-6.0, 6.0]],
		[Vector3(-8, 0, -20), Vector3(-8, 0, 8), [-14.0, -6.0, 2.0]], [Vector3(8, 0, -20), Vector3(8, 0, 8), [-14.0, -6.0, 2.0]],
		[Vector3(16, 0, -4), Vector3(32, 0, -4), [21.0, 27.0]], [Vector3(16, 0, -16), Vector3(32, 0, -16), [21.0, 27.0]],
		[Vector3(21, 0, -20), Vector3(21, 0, 0), [-16.0, -4.0]], [Vector3(27, 0, -20), Vector3(27, 0, 0), [-16.0, -4.0]]]
	var rays := 0
	var through := 0
	var examples: Array = []
	for ln in lines:
		var a: Vector3 = ln[0]
		var b: Vector3 = ln[1]
		var along_x := absf(b.x - a.x) > absf(b.z - a.z)
		for pc in ln[2]:
			# Beside the shaft (+-0.55) but inside the base and capital (+-0.75), above the arch's soffit there (5.6 m at
			# most) and below the capital (7.25 m): where the slit was.
			for off in [-0.68, -0.6, 0.6, 0.68]:
				for y in [6.0, 6.5, 7.0]:
					var c := Vector3(float(pc) + off, y, a.z) if along_x else Vector3(a.x, y, float(pc) + off)
					var n := Vector3(0, 0, 1) if along_x else Vector3(1, 0, 0)
					rays += 1
					var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(c - n * 3.0, c + n * 3.0, layer))
					var ok: bool = not hit.is_empty() and absf((hit["position"] - c).dot(n)) < 0.7
					if not ok:
						through += 1
						if examples.size() < 3:
							examples.append(str(c))
	check(rays >= 150 and through == 0, "no slit beside the arcade pillars: %d rays beside %d pillar sides, %d pass through %s" % [rays, 32, through, str(examples)])
	holder.queue_free()

	# The title screen's camera path stays clear of the halls' pillars, arches and walls over a whole cycle.
	var menu = load("res://scripts/ui/main_menu.gd")
	var inside := 0
	var short := 0
	var probe := SphereShape3D.new()
	probe.radius = 0.25
	var t := 0.0
	while t < 130.0:
		var cam: Vector3 = menu.camera_at(t)
		var q := PhysicsShapeQueryParameters3D.new()
		q.shape = probe
		q.transform = Transform3D(Basis(), cam)
		q.collision_mask = 1 | game.builder.CEILING_LAYER
		if not space.intersect_shape(q, 1).is_empty():
			inside += 1
		var look: Vector3 = menu.MENU_LOOK_AT
		var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(cam, cam + (look - cam).normalized() * 40.0, 1 | game.builder.CEILING_LAYER))
		if not hit.is_empty() and hit["position"].distance_to(cam) < 6.0:
			short += 1
		t += 0.5
	check(inside == 0 and short == 0, "title-screen camera: never inside the castle's geometry, nothing within 6 m in front of it (%d inside, %d blocked)" % [inside, short])


# ------------------------------------------------------- endings (fresh games)
func new_game_instance() -> void:
	if game != null:
		game.queue_free()
		await process_frame
	sim = {"hp": 60, "health": 100, "swings": []}
	game = load("res://scripts/game.gd").new()
	game.test_mode = true
	root.add_child(game)
	await process_frame
	game.test_responder = respond
	game.test_pointer = Vector2(2, 2)
	game.apply_state(state("crypt", true), false)
	game.player.global_position = Vector3(22.5, 0.1, -10)
	game.last_safe_position = game.player.global_position
	game.current_region = "crypt"
	game.started = true
	game._update_controls()
	await frames(game.NAV_SYNC_FRAMES + 8)


func ending_closes_menu_test() -> void:
	var shadow = game.refs["npc_shadow"]
	var menu = game.choice_menu
	await teleport(Vector3(22.5, 0.1, -10), "crypt", shadow.global_position)
	await click(screen_of(shadow))
	await frames(1)
	check(menu.visible and menu.talk_button.has_focus(), "the Talk/Attack menu is open")
	# A late reply to an earlier conversation ends the game (a peace offer answered after Esc).
	var s := state("crypt", true)
	s["ending"] = "peaceful_victory"
	game._on_dialogue_reply(true, {"line": "", "state": s}, game.dialogue_seq - 1)
	await frames(2)
	check(game.ending_shown and not menu.visible and game.choice_npc == null and not menu.talk_button.has_focus(), "the ending closes the menu")


func fatal_counter_attack_test() -> void:
	var p = game.player
	var shadow = game.refs["npc_shadow"]
	sim["health"] = 15
	sim["hp"] = 40
	game.apply_state(state("crypt", true), false)
	await teleport(Vector3(24.6, 0.1, -10), "crypt", shadow.global_position)
	game.test_responder = func(action: String, args: Dictionary) -> Array:
		var r: Array = respond(action, args)
		if action == "fight_shadow" and int(sim["health"]) <= 0:
			r[1]["state"]["health"] = 0
			r[1]["state"]["ending"] = "defeat"
		return r
	await click(screen_of(shadow))
	var over: bool = await wait_for(func() -> bool: return game.ending_shown, 120)
	await frames(150)
	check(over and p.dead and p.visual.current == "Death_A", "a fatal counter-attack leaves the player lying dead (%s)" % p.visual.current)
