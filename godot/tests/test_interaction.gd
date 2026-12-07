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
##  - ceilings over every hall and the camera never ending up behind a wall, ceiling, beam or arch;
##  - v3 combat (G21): the Hollow Knight (dual until fought) and the stone guardians (always hostile) are fought
##    with their own engine actions and the shared swing numbers; health bars per foe; the fallen Shadow opens
##    the way to the Heart, and destroying it ends the game;
##  - review fixes: the Heart seen trembling before it shatters (RC-2), a fatal vial leaves the player dead (RC-3), a
##    double click on "Take up the vigil" does not answer its confirmation (RC-1), a click walks to every object and
##    uses it, the fountain from all sides (RC-4, GEO-2), no door's [E] through a wall (GEO-5), and the camera never
##    through a ceiling the head touches (GEO-1).

var passed := 0
var failed := 0
var game
var sim := {"hp": 60, "health": 100, "swings": [], "knight": 60, "guardians": 40}   # the stand-in backend for the fights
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


## The second click of a double click: the press carries the double-click flag, as the OS marks it.
func second_click(at: Vector2) -> void:
	var ev := InputEventMouseButton.new()
	ev.button_index = MOUSE_BUTTON_LEFT
	ev.pressed = true
	ev.double_click = true
	ev.position = root.get_final_transform() * at
	ev.global_position = ev.position
	_send(ev)
	await process_frame
	mouse(MOUSE_BUTTON_LEFT, false, at)


func centre(c: Control) -> Vector2:
	return c.get_global_rect().get_center()


func screen_of(npc) -> Vector2:
	return game.player.camera.unproject_position(npc.global_position + Vector3(0, npc.head_height * 0.6, 0))


## A point on the floor of Corvin's Prison (Level III) `d` metres in front of the Shadow, on the side of the prison gate.
func near_shadow(d: float) -> Vector3:
	var at: Vector3 = game.builder.NPC_TABLE.filter(func(r) -> bool: return r[0] == "shadow")[0][4]
	return Vector3(at.x, -8.9, at.z - d)


func on_screen(p: Vector2) -> bool:
	return root.get_visible_rect().has_point(p)


func state(location: String, doors_open: bool) -> Dictionary:
	var flags := door_flags(doors_open)
	if int(sim.get("guardians", 40)) <= 0:
		flags["guardians_overcome"] = true
	return {"location": location, "location_name": location.capitalize(), "health": sim["health"], "max_health": 100,
		"inventory": [{"id": "magical_rune", "name": "Rune of Dawn", "description": ""}],
		"flags": flags,
		"shadow_hp": sim["hp"], "shadow_max_hp": 60, "knight_hp": sim.get("knight", 60), "knight_max_hp": 60,
		"guardians_hp": sim.get("guardians", 40), "guardians_max_hp": 40,
		"enemies": {"shadow": enemy(int(sim["hp"]), 60), "hollow_knight": enemy(int(sim.get("knight", 60)), 60),
			"guardians": enemy(int(sim.get("guardians", 40)), 40)},
		"braziers_lit": [], "ending": null, "turn": 5,
		"stage": "face_shadow", "objective": "Face the Shadow.", "journal": [], "notes": [], "history": [], "player_name": "Élise"}


## An enemies entry as the engine's view gives it (backend/engine/rules.py enemies()).
func enemy(hp: int, max_hp: int) -> Dictionary:
	return {"hp": hp, "max_hp": max_hp, "status": "defeated" if hp <= 0 else ("fighting" if hp < max_hp else "dormant")}


## Every door's flag (game.DOOR_FLAGS) set to `open`.
func door_flags(open: bool) -> Dictionary:
	var f := {"knight_trust": true}
	for d in load("res://scripts/game.gd").DOOR_FLAGS.values():
		f[d] = open
	return f


## Stands in for the backend (HTTP 200 and the body's "ok", as backend/server.py answers): each fight deals 20, and
## the foe strikes back while it stands (the Shadow 15, the Hollow Knight 12, the guardians 10); a swing number at or
## below the last one is refused (duplicate_swing). The numbers are shared by all three fights.
func respond(action: String, args: Dictionary) -> Array:
	var pools := {"fight_shadow": ["hp", 15, "shadow", "crypt", "shadow_delta"],
		"fight_hollow_knight": ["knight", 12, "hollow_knight", "throne_room", "knight_delta"],
		"fight_guardians": ["guardians", 10, "guardians", "guardians_hall", "guardians_delta"]}
	if not pools.has(action):
		return [true, {"ok": true, "state": state(game.current_region, true), "effects": {}, "message": ""}]
	var pool: Array = pools[action]
	var swing_id := int(args.get("swing", 0))
	if not sim["swings"].is_empty() and swing_id <= int(sim["swings"][-1]):
		return [true, {"ok": false, "reason": "duplicate_swing", "message": "", "state": state(pool[3], true)}]
	sim["swings"].append(swing_id)
	sim[pool[0]] = maxi(0, int(sim[pool[0]]) - 20)
	var hurt: int = pool[1] if int(sim[pool[0]]) > 0 else 0
	sim["health"] = int(sim["health"]) - hurt
	var effects := {pool[4]: -20, "health_delta": -hurt, "enemy": pool[2], "enemy_delta": -20}
	if int(sim[pool[0]]) == 0:
		effects["defeated"] = pool[2]
	return [true, {"ok": true, "state": state(pool[3], true), "message": "You strike.", "effects": effects}]


func fights(action: String = "fight_shadow") -> int:
	var n := 0
	for a in game.test_actions:
		if a["action"] == action:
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
	game.player.global_position = near_shadow(4.5)   # in the crypt, so no area change is requested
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
	await v3_combat_tests()
	await defeat_test()
	await new_game_instance()
	await ending_closes_menu_test()
	await new_game_instance()
	await fatal_counter_attack_test()
	await new_game_instance()
	await wrong_vial_defeat_test()
	await new_game_instance()
	await vigil_double_click_test()
	await new_game_instance()
	await click_reach_tests()
	await door_prompt_tests()
	await head_against_ceiling_camera_tests()

	print("interaction tests: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


# ------------------------------------------- the Shadow before any fight: ask
func shadow_choice_tests() -> void:
	var p = game.player
	var shadow = game.refs["npc_shadow"]
	var router = game.input_router
	var menu = game.choice_menu
	await teleport(near_shadow(4.5), "crypt", shadow.global_position)
	check(game.npc_disposition(shadow) == "dual" and router.action_for(shadow) == "choose", "before any fight the Shadow can be talked to or fought")
	check(not game.npc_in_attack_range(shadow), "the Shadow starts out of sword reach")
	var sp := screen_of(shadow)
	check(on_screen(sp), "the Shadow is on screen")
	game.test_pointer = sp
	await frames(2)
	check(game.hover_action == "choose" and Cur.current == "choose" and shadow.highlighted, "hovering the Shadow shows the Talk-or-fight cursor and glow")
	check(game.hud.prompt_label.text.contains("Talk to the Shadow or fight"), "the prompt offers both (%s)" % game.hud.prompt_label.text)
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
	await teleport(near_shadow(2.3), "crypt", shadow.global_position)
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
	await teleport(near_shadow(5.5), "crypt", shadow.global_position)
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
	check(prompt.begins_with("[Click]") and prompt.contains("Attack the Shadow") and prompt.contains("[E]"), "the prompt says a click attacks and [E] talks (%s)" % prompt)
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
		await teleport(near_shadow(7.5), "crypt", shadow.global_position)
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
	await teleport(near_shadow(2.3), "crypt", shadow.global_position)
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
	await teleport(near_shadow(2.0), "crypt", shadow.global_position)
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	check(game.npc_available(shadow) and game.npc_in_attack_range(shadow), "in reach with nothing between")
	check(router.target_at(screen_of(shadow)).get("action") == "attack", "with nothing between, the mouse finds the Shadow")
	var wall := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(3.0, 3.0, 0.3)
	cs.shape = bs
	wall.add_child(cs)
	game.add_child(wall)
	wall.global_position = near_shadow(1.0) + Vector3(0, 1.4, 0)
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

	# The closed prison gate: from the Hall of Guardians the Shadow is neither a target nor reachable.
	game.apply_state(state("guardians_hall", false), false)
	await frames(3)
	await teleport(Vector3(6.0, -8.9, -7.5), "guardians_hall", shadow.global_position)
	await wait_for(func() -> bool: return game.nav_synced(), 120)
	var t: Dictionary = router.target_at(screen_of(shadow))
	check(t.get("kind") != "npc", "the closed prison gate hides the Shadow from the mouse (%s)" % str(t.get("kind", "nothing")))
	check(game.npc_available(shadow) and game.attack_npc(shadow) == "unreachable" and game.swing.is_empty(), "no attack through the closed prison gate (%s)" % game.last_attack)
	await tap(KEY_F)
	await frames(30)
	check(fights() == before, "F does nothing through the prison gate")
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

	# Mid-animation the collider is where the leaf is drawn (all seven doors of the three storeys).
	for door_id in game.DOOR_FLAGS:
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
		elif d.style == "trapdoor":
			now_pt = d.pivot.global_transform * Vector3(0.0, -0.1, 2.6)   # the hatch's far half, swung up
			closed_pt = rest * Vector3(0.0, -0.1, 2.6)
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

	# Walking: through every open door (on all three storeys); stopped by every closed one, even when jumping. The
	# walk starts 3 m in front of the door on the side it is approached from and runs straight through it.
	game.region_request = "test"   # no /action enter_area requests (there is no backend here)
	var approach := {"courtyard_gate": 1.0, "library_door": 1.0, "stair_seal": -1.0, "hidden_door": 1.0, "prison_gate": -1.0, "heart_door": -1.0}
	for door_id in approach:
		var d = game.refs["door_" + door_id]
		var side: float = approach[door_id]
		var normal: Vector3 = d.global_transform.basis.z * side   # from the door towards the start
		var start: Vector3 = d.global_position + normal * 3.0 + Vector3(0, 0.1, 0)
		for open in [true, false]:
			d.set_open(open, false)
			await frames(3)
			await teleport(start, game.region_at(start))
			p.face_direction(atan2(normal.x, normal.z))   # facing through the door (yaw 0 looks along -Z)
			Input.action_press("move_forward")
			for i in 4:
				Input.action_press("jump")
				await frames(1)
				Input.action_release("jump")
				await frames(29)
			Input.action_release("move_forward")
			await frames(10)
			var past: float = -(p.global_position - d.global_position).dot(normal)   # metres beyond the door's centre line
			if open:
				check(past > 1.2, "%s open: the player walks through (%.2f m past the door)" % [door_id, past])
			else:
				# A hinged leaf hangs on the far face of the wall (0.5 m), the portcullis and the seals stand in it.
				check(past < 0.4, "%s closed: walking and jumping are stopped at the leaf (%.2f m past the door)" % [door_id, past])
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
## True where the courtyard is open to the sky: its centre between the arcades (x -7.5..7.5; the roofs of the
## cloister walks and the galleries reach 0.5 m past the arcade lines at x = +-8).
func _over_open_courtyard(p: Vector3) -> bool:
	return absf(p.x) < 7.4 and p.z > -19.5 and p.z < 7.5


func ceiling_and_camera_tests() -> void:
	var p = game.player
	var space = game.get_world_3d().direct_space_state
	var ceiling_layer: int = game.builder.CEILING_LAYER
	var mask := 1 | ceiling_layer
	check(p.collision_mask & ceiling_layer != 0 and p.spring.collision_mask & ceiling_layer != 0, "the player and the camera collide with ceilings")

	# Every room on every storey is covered: from 1.6 m above its floor, rays straight up and at 45 degrees hit the
	# roof (or a wall) inside the room's storey: below floor + 8.6 m on Level II and in the stair towers (17.6 m), below
	# the next storey's floor (floor + 9.1 m) on Levels I and III, whose roofs lie under the floor slab above (the
	# catacombs' rays may meet the chapel's floor through the stairwell). Only the courtyard's centre sees the sky
	# (M5): there the ray straight up must escape; in the cloister walks and on the galleries the rays towards the open
	# centre are not counted (they may look out through the arcades).
	var misses := 0
	var high := 0
	var rays := 0
	var open_sky := 0
	var open_points := 0
	var examples: Array = []
	var pq := PhysicsPointQueryParameters3D.new()
	pq.collision_mask = 1
	for r in game.builder.regions:
		var reg: Dictionary = game.builder.regions[r]
		var floor_y: float = reg["floor"]
		var top: float = floor_y + float(reg["height"]) + (0.1 if int(reg["level"]) != 2 and float(reg["height"]) <= 9.0 else -0.4)
		for rect0: Rect2 in reg["rects"]:
			var rect := rect0.grow(-0.7)
			var x := rect.position.x
			while x <= rect.end.x + 0.01:
				var z := rect.position.y
				while z <= rect.end.y + 0.01:
					var from := Vector3(x, floor_y + 1.6, z)
					pq.position = from
					if not space.intersect_point(pq, 1).is_empty():   # inside a stair, a tomb, a pillar
						z += 1.5
						continue
					if r == "courtyard" and _over_open_courtyard(from):
						open_points += 1   # (from 2.6 m: over the fountain's basin and the characters' heads)
						if space.intersect_ray(PhysicsRayQueryParameters3D.create(from + Vector3.UP, from + Vector3.UP * 60.0, mask)).is_empty():
							open_sky += 1
						z += 1.5
						continue
					var dirs := [Vector3.UP, Vector3(0, 1, 1).normalized(), Vector3(0, 1, -1).normalized()]
					if not (r in ["courtyard", "royal_gallery"]):
						dirs.append_array([Vector3(1, 1, 0).normalized(), Vector3(-1, 1, 0).normalized()])
					for d in dirs:
						rays += 1
						var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + d * 60.0, mask))
						if hit.is_empty():
							misses += 1
						elif hit["position"].y > top:
							high += 1
						if (hit.is_empty() or hit["position"].y > top) and examples.size() < 4:
							examples.append("%s %s %s" % [r, str(from), str(d)])
					z += 1.5
				x += 1.5
	check(rays > 3000 and misses == 0 and high == 0, "ceilings close every room on the three storeys: %d rays, %d see the sky, %d hit above the room %s" % [rays, misses, high, str(examples)])
	check(open_points > 20 and open_sky == open_points, "the courtyard's centre is open to the sky (%d of %d points)" % [open_sky, open_points])

	# Ceiling collision: a jump from a high ledge stops under the roof, on every storey.
	var cap: CapsuleShape3D = null
	for c in p.find_children("*", "CollisionShape3D", true, false):
		if c.shape is CapsuleShape3D:
			cap = c.shape
	for spot in [[Vector3(-12, 6.4, -14), "courtyard", 8.06], [Vector3(0, 15.4, 12), "royal_hall", 17.06], [Vector3(-3, -2.6, -1), "crypt", -0.94]]:
		await teleport(spot[0], spot[1])
		p.velocity = Vector3(0, 12.0, 0)
		var top_y := -100.0
		for i in 40:
			await physics_frame
			top_y = maxf(top_y, p.global_position.y)
		var head := top_y + (cap.height if cap else 1.8)
		check(head <= float(spot[2]), "the player's head stops at the ceiling in %s (%.2f m)" % [spot[1], head])

	# The camera never ends up behind a wall, a floor, a ceiling, a beam, an arch or a pillar, on any storey and on
	# the stairs (M7).
	p.spring.spring_length = p.ZOOM_MAX
	var probe := SphereShape3D.new()
	probe.radius = 0.1
	var bad := 0
	var poses := 0
	var skipped := 0
	var cams: Array = []
	var capq := PhysicsShapeQueryParameters3D.new()
	var c2 := CapsuleShape3D.new()
	c2.radius = 0.45
	c2.height = 1.9
	capq.shape = c2
	capq.collision_mask = 1
	capq.exclude = [p.get_rid()]
	var places: Array = []   # [point on a floor, region]
	for r in game.builder.regions:
		var reg: Dictionary = game.builder.regions[r]
		for rect0: Rect2 in reg["rects"]:
			var rect := rect0.grow(-1.2)
			for s in [rect.position, Vector2(rect.end.x, rect.position.y), rect.end, Vector2(rect.position.x, rect.end.y),
					rect.get_center(), Vector2(rect.get_center().x, rect.position.y), Vector2(rect.get_center().x, rect.end.y),
					Vector2(rect.position.x, rect.get_center().y), Vector2(rect.end.x, rect.get_center().y)]:
				places.append([Vector3(s.x, float(reg["floor"]) + 0.15, s.y), r, rect])
	for ramp in game.builder.ramps:
		var mid: Vector3 = (ramp["bottom"] + ramp["top"]) / 2.0 + Vector3(0, 0.15, 0)
		places.append([mid, game.region_at(mid), null])
	for pl in places:
		var at: Vector3 = pl[0]
		var r: String = pl[1]
		capq.transform = Transform3D(Basis(), at + Vector3(0, 1.0, 0))
		if not space.intersect_shape(capq, 1).is_empty():
			if pl[2] == null:
				skipped += 1
				continue
			var toward: Vector2 = ((pl[2] as Rect2).get_center() - Vector2(at.x, at.z)).normalized() * 1.5
			at += Vector3(toward.x, 0, toward.y)
			capq.transform = Transform3D(Basis(), at + Vector3(0, 1.0, 0))
			if not space.intersect_shape(capq, 1).is_empty():
				skipped += 1
				continue
		var reg: Dictionary = game.builder.regions[r]
		# The camera stays under the roof: 7.9 m above a storey's floor; over the stairwells (on the stairs, in the
		# catacombs and the chapel round the trapdoor) up to the floor of the storey above.
		var stairwell: bool = pl[2] == null or r in ["catacombs", "chapel"]
		var cam_top: float = float(reg["floor"]) + float(reg["height"]) + (0.1 if stairwell else -1.1)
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
				var too_high: bool = cam.y > cam_top and not _over_open_courtyard(cam)
				if not hit.is_empty() or not overlaps.is_empty() or too_high:
					bad += 1
					if cams.size() < 4:
						cams.append("%s %s yaw %d pitch %d cam %s" % [r, str(at), yaw_deg, pitch_deg, str(cam)])
	check(poses >= 1000 and bad == 0, "camera sweep on three storeys and the stairs: %d camera poses at full zoom, %d behind or inside geometry (%d spots skipped) %s" % [poses, bad, skipped, str(cams)])
	p.spring.spring_length = 4.6


# ------------------------------------------- v3: the Hollow Knight and the guardians
## G21 for the two new foes: their own engine actions, the swing numbers shared with the Shadow's fight, health
## bars per foe, hit reactions, the fall and the redemption; the guardians are always hostile (no Talk/Attack menu,
## [E] does not talk to them) and crumble when overcome.
func v3_combat_tests() -> void:
	var p = game.player
	var router = game.input_router
	var hud = game.hud
	var menu = game.choice_menu
	var knight = game.refs["npc_hollow_knight"]
	game.test_responder = respond
	game.region_request = "test"   # no enter_area requests while an approach crosses a border (no backend here)
	sim["knight"] = 60
	sim["guardians"] = 40
	game.combat_engaged = false
	var shadow_fights := fights("fight_shadow")

	# --- The Hollow Knight in the Throne Room: Talk or Attack until a fight begins.
	game.apply_state(state("throne_room", true), false)
	await teleport(Vector3(0, 9.1, -24.0), "throne_room", knight.global_position)
	await wait_for(func() -> bool: return game.nav_synced() and game.attack_cooldown <= 0.0 and game.swing.is_empty(), 300)
	check(game.npc_disposition(knight) == "dual" and router.action_for(knight) == "choose", "before any fight the Hollow Knight can be talked to or fought")
	check(hud.shadow_box.visible and hud.boss_id == "hollow_knight" and hud.boss_label.text == "The Hollow Knight" and int(hud.shadow_bar.max_value) == 60,
		"the boss bar names the Hollow Knight in the Throne Room (%s)" % hud.boss_label.text)
	var sp := screen_of(knight)
	check(on_screen(sp), "the Hollow Knight is on screen")
	await click(sp)
	await frames(1)
	check(menu.visible and menu.mode == "npc" and menu.title.text == "The Hollow Knight" and menu.talk_button.has_focus(),
		"a click on him opens the Talk/Attack menu, Talk focused (%s)" % router.last_world_click)
	var last_swing: int = int(sim["swings"][-1]) if not sim["swings"].is_empty() else 0
	await click(centre(menu.attack_button))
	await frames(1)
	check(game.combat_engaged and game.last_attack in ["approach", "attack"], "Attack starts the fight (%s)" % game.last_attack)
	var landed: bool = await wait_for(func() -> bool: return fights("fight_hollow_knight") == 1, 500)
	check(landed and fights("fight_shadow") == shadow_fights and game.last_fight_action == "fight_hollow_knight",
		"the blow asks for fight_hollow_knight, not fight_shadow")
	var sw: int = int(game.test_actions[-1]["args"].get("swing", 0))
	check(sw > last_swing and sw == game.swing_seq and int(sim["knight"]) == 40, "the swing numbers go on from the Shadow's fight (%d after %d)" % [sw, last_swing])
	await frames(2)
	check(knight.find_children("DamageNumber", "Label3D", true, false).size() == 1 and knight.visual.current in ["Hit_A", "Hit_B"],
		"a damage number and a hit reaction on the Hollow Knight (%s)" % knight.visual.current)
	var struck_back: bool = await wait_for(func() -> bool: return knight.visual.current == "1H_Melee_Attack_Chop", 60)
	check(struck_back, "he strikes back with his blade")
	await frames(40)
	check(is_equal_approx(hud.shadow_bar.value, 40.0) and is_equal_approx(hud.health_bar.value, float(sim["health"])),
		"his bar and the player's follow the state (%.0f, %.0f)" % [hud.shadow_bar.value, hud.health_bar.value])
	check(game.npc_disposition(knight) == "hostile" and router.action_for(knight) == "attack", "once fought, a click on him attacks")
	game.test_pointer = screen_of(knight)
	await frames(2)
	var prompt: String = hud.prompt_label.text
	check(game.hover_action == "attack" and prompt.contains("Attack the Hollow Knight") and prompt.contains("[E]"), "red hover and a prompt to attack or talk (%s)" % prompt)
	game.test_pointer = Vector2(2, 2)
	# [E] still talks to him (peace stays possible); F strikes him in reach.
	await frames(3)
	if not game.npc_in_attack_range(knight):
		await teleport(knight.global_position + Vector3(0, 0.1, 2.0), "throne_room", knight.global_position)
	check(game.nearest != null and game.nearest.id == "npc_hollow_knight", "[E] targets the Hollow Knight in reach")
	game.last_talk_request = ""
	await tap(KEY_E)
	check(game.last_talk_request == "hollow_knight", "[E] talks to him even after blows were exchanged")
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	await tap(KEY_F)
	await frames(40)
	check(fights("fight_hollow_knight") == 2 and int(sim["knight"]) == 20, "F strikes the Hollow Knight (%d left)" % sim["knight"])
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	await click(screen_of(knight))
	await frames(40)
	check(fights("fight_hollow_knight") == 3 and int(sim["knight"]) == 0, "the third blow brings him down")
	await frames(10)
	check(knight.visual.current.begins_with("Death") and not knight.tag.visible and not game.npc_available(knight)
		and game.npc_disposition(knight) == "friendly", "the fallen Hollow Knight lies still and can be neither fought nor talked to (%s)" % knight.visual.current)
	check(hud.boss_label.text.contains("defeated") and hud.shadow_bar.value < 1.0, "his bar is empty and says so (%s)" % hud.boss_label.text)
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	await tap(KEY_F)
	await frames(40)
	check(fights("fight_hollow_knight") == 3, "F does not strike the fallen knight")

	# Redeemed (Sir Gareth remembered his name): he kneels, is talked to, and is never a target again.
	var st := state("throne_room", true)
	st["flags"]["hollow_knight_redeemed"] = true
	st["enemies"]["hollow_knight"] = {"hp": 20, "max_hp": 60, "status": "redeemed"}
	st["knight_hp"] = 20
	game.apply_state(st, false)
	await frames(2)
	check(knight.visual.current == "PickUp" and knight.tag.visible and game.npc_available(knight), "the redeemed Hollow Knight kneels (%s)" % knight.visual.current)
	check(game.npc_disposition(knight) == "friendly" and router.action_for(knight) == "talk" and game.attack_npc(knight) == "not_hostile",
		"a redeemed foe is talked to and never attacked")
	check(not hud.shadow_box.visible, "no boss bar for a redeemed foe")
	game.combat_engaged = false

	# --- The stone guardians in the Hall of Guardians: always hostile.
	var guardians: Array = game.refs["guardians"]
	var g1 = guardians[0]
	var g2 = guardians[1]
	game.apply_state(state("guardians_hall", true), false)
	await teleport(Vector3(4.3, -8.9, -8.0), "guardians_hall", g1.global_position)
	await wait_for(func() -> bool: return game.nav_synced() and game.attack_cooldown <= 0.0 and game.swing.is_empty(), 300)
	check(game.npc_disposition(g1) == "hostile" and router.action_for(g1) == "attack", "the stone guardians are hostile from the start (no Talk/Attack menu)")
	check(hud.shadow_box.visible and hud.boss_label.text == "The Stone Guardians" and int(hud.shadow_bar.max_value) == 40, "their bar: The Stone Guardians, 40 (%s)" % hud.boss_label.text)
	check(game.nearest != null and game.nearest.id == "npc_guardians", "[E] targets the guardians in reach")
	game.last_talk_request = ""
	await tap(KEY_E)
	check(game.last_talk_request == "" and not game.dialogue.visible and fights("fight_guardians") == 0, "[E] does not talk to them (they do not speak) and strikes nothing")
	game.test_pointer = screen_of(g2)
	await frames(2)
	check(game.hover_action == "attack" and g1.highlighted and g2.highlighted, "hovering one guardian marks both, in red")
	check(hud.prompt_label.text.contains("Attack the Stone Guardians") and not hud.prompt_label.text.contains("Talk"), "the prompt offers only the attack (%s)" % hud.prompt_label.text)
	game.test_pointer = Vector2(2, 2)
	await frames(2)
	last_swing = game.swing_seq
	await click(screen_of(g2))
	check(game.last_attack in ["attack", "approach"] and not menu.visible, "a click on a guardian attacks at once (%s)" % game.last_attack)
	landed = await wait_for(func() -> bool: return fights("fight_guardians") == 1, 400)
	check(landed and int(game.test_actions[-1]["args"]["swing"]) == last_swing + 1 and int(sim["guardians"]) == 20,
		"the blow asks for fight_guardians with the next swing number")
	await frames(2)
	check(g1.visual.current in ["Hit_A", "Hit_B"] and g2.visual.current in ["Hit_A", "Hit_B"], "the guardians stir and reel (%s, %s)" % [g1.visual.current, g2.visual.current])
	await frames(40)
	check(is_equal_approx(hud.shadow_bar.value, 20.0), "their bar follows the state (%.0f)" % hud.shadow_bar.value)
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	await tap(KEY_F)
	await frames(30)
	check(fights("fight_guardians") == 2 and int(sim["guardians"]) == 0, "F deals the second blow; the guardians are overcome")
	var crumbled: bool = await wait_for(func() -> bool: return not g1.visible and not g2.visible, 200)
	check(crumbled and g1.body.collision_layer == 0 and g2.body.collision_layer == 0, "they crumble away, colliders and all")
	check(not game.interactable("npc_guardians").enabled and not game.interactable("oath_stone").enabled, "no guardians to face and no oath left to speak")
	await wait_for(func() -> bool: return game.nav_synced(), 200)
	check(game.path_to(Vector3(4.3, -8.9, -5.8), 0.6).size() > 0, "the floor where a guardian stood can be walked on")

	# The peaceful way: the Oath Stone asks for recite_oath; the oath's words glow and the guardians stand aside.
	sim["guardians"] = 40
	game.apply_state(state("guardians_hall", true), false)
	await frames(2)
	check(g1.visible and g1.body.collision_layer == 1 and game.interactable("oath_stone").enabled, "(a later state brings the guardians back)")
	game._use(game.interactable("oath_stone"))
	check(game.test_actions[-1]["action"] == "recite_oath", "[E] at the Oath Stone asks for recite_oath")
	st = state("guardians_hall", true)
	st["flags"]["oath_recited"] = true
	st["flags"]["guardians_overcome"] = true
	st["enemies"]["guardians"] = {"hp": 40, "max_hp": 40, "status": "redeemed"}
	game.apply_state(st, true)
	crumbled = await wait_for(func() -> bool: return not g1.visible and not g2.visible, 200)
	check(crumbled and game.npc_disposition(g1) == "friendly" and not hud.shadow_box.visible, "after the oath they stand aside; no boss bar")
	check(game.refs["oath_lines"].all(func(l) -> bool: return l.material_override == game.refs["oath_glow_material"]), "the oath's words glow on the stone")

	# Back to the Shadow's fight for the last test.
	sim["guardians"] = 40
	sim["knight"] = 60
	game.combat_engaged = false
	game.region_request = ""
	game.apply_state(state("crypt", true), false)
	await frames(3)


# ------------------------------------------------- the last blow (runs last)
## v3: the Shadow's fall ends nothing by itself (engine rule fight_shadow): it lies defeated, cannot be struck or
## talked to, and the way to the Heart is open; destroying the Heart (its menu) is what ends the game.
func defeat_test() -> void:
	var p = game.player
	var shadow = game.refs["npc_shadow"]
	var router = game.input_router
	sim["hp"] = 20
	game.apply_state(state("crypt", true), false)
	await teleport(near_shadow(2.3), "crypt", shadow.global_position)
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	var before := fights()
	game.test_responder = func(action: String, args: Dictionary) -> Array:
		var r: Array = respond(action, args)
		if action == "destroy_heart":
			var st: Dictionary = state("heart_chamber", true)
			st["flags"]["heart_destroyed"] = true
			st["ending"] = "combat_victory"
			r = [true, {"ok": true, "state": st, "message": "The Heart shatters.", "effects": {"ending": "combat_victory"}}]
		return r
	await click(screen_of(shadow))
	var fell: bool = await wait_for(func() -> bool: return int(sim["hp"]) == 0 and not game.action_in_flight, 120)
	check(fell and fights() == before + 1 and not game.ending_shown and root.get_node("Session").state.get("ending") == null,
		"the last blow defeats the Shadow and does not end the game (v3)")
	await frames(10)
	check(shadow.visual.current.begins_with("Death") and not shadow.tag.visible, "the Shadow plays its defeat animation (%s)" % shadow.visual.current)
	check(game.enemy_status("shadow") == "defeated" and not game.npc_available(shadow) and game.npc_disposition(shadow) == "friendly"
		and not game.interactable("npc_shadow").enabled, "the defeated Shadow can be neither fought nor talked to")
	check(not game.refs["shadow_chains"].visible, "its chains of light are gone")
	await wait_for(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty(), 120)
	await click(screen_of(shadow))
	await frames(60)
	check(fights() == before + 1 and router.last_world_click in ["nothing", ""] and game.swing.is_empty(),
		"a click on the fallen Shadow does nothing (%s)" % router.last_world_click)
	await tap(KEY_F)
	await frames(40)
	check(fights() == before + 1, "F does not strike the fallen Shadow")
	check(not game.hud.shadow_box.visible or game.hud.boss_label.text.contains("defeated"), "the boss bar shows the Shadow defeated")

	# The Heart of Dawn: its menu offers to destroy it now; choosing that ends the game (the backend's ending).
	var heart = game.interactable("heart")
	await teleport(Vector3(0, -8.9, 15.0), "heart_chamber", heart.global_position)
	game._use(heart)
	await frames(1)
	var menu = game.choice_menu
	check(menu.visible and menu.option_buttons.has("destroy") and not menu.option_buttons.has("vigil") and menu.option_buttons["cancel"].has_focus(),
		"the Heart's menu offers Destroy (not the vigil); Step away has the focus %s" % str(menu.option_buttons.keys()))
	menu.option_buttons["destroy"].pressed.emit()
	# Review RC-2: the reply's heart_destroyed hid the Heart at once, so its scene shook an invisible mesh.
	check(game.ending_scene == "combat_victory" and game.refs["heart"].visible, "the Heart is still there when its scene begins")
	await frames(12)
	check(game.refs["heart"].visible, "the Heart trembles before it shatters (0.2 s into the scene)")
	var over: bool = await wait_for(func() -> bool: return game.ending_shown, 60)
	check(over and game.test_actions[-1]["action"] == "destroy_heart" and game.ending_scene == "combat_victory",
		"Destroy the Heart asks the backend, and its ending plays (%s)" % game.ending_scene)
	check(router.blocked_reason() == "ending", "after the ending the world takes no clicks")
	await click(screen_of(shadow))
	await frames(30)
	check(router.last_world_click == "ignored:ending", "a click after the ending does nothing (%s)" % router.last_world_click)
	var shown: bool = await wait_for(func() -> bool: return game.ending_ui.visible, 400)
	check(shown and game.ending_ui.title.text == "Victory at a Cost" and not game.refs["heart"].visible,
		"the Heart is gone and the ending screen says Victory at a Cost (%s)" % game.ending_ui.title.text)


# ------------------------------------------------- navigation (review fixes)
func map_path_ends_at(from: Vector3, to: Vector3) -> bool:
	var path := NavigationServer3D.map_get_path(game.get_world_3d().navigation_map, from, to, true)
	return not path.is_empty() and Vector2(path[-1].x, path[-1].z).distance_to(Vector2(to.x, to.z)) < 0.6


func navigation_tests() -> void:
	# The state with every door open arrived right after the scene was built; the map must have taken the rebake.
	await wait_for(func() -> bool: return game.nav_synced(), 200)
	check(game.nav_synced() and map_path_ends_at(Vector3(0, 0.1, 12), Vector3(0, 0.1, 4)), "after start-up the navigation map has the open portcullis")
	check(map_path_ends_at(Vector3(14, 0.1, 4), Vector3(14, 0.1, 10.5)) and map_path_ends_at(Vector3(6, -8.9, -10), Vector3(2, -8.9, 0)),
		"and the open sun seal and prison gate")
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
	await teleport(near_shadow(2.3), "crypt", shadow.global_position)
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
	await teleport(near_shadow(7.0), "crypt", shadow.global_position)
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
	await teleport(near_shadow(7.5), "crypt", shadow.global_position)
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

	# A refused Attack does not start the fight; an approach crosses into the crypt through the open prison gate.
	sim["hp"] = 60
	game.combat_engaged = false
	game.apply_state(state("guardians_hall", false), false)
	await teleport(Vector3(10.0, -8.9, -10), "guardians_hall", shadow.global_position)
	await wait_for(func() -> bool: return game.nav_synced(), 200)
	check(game.attack_npc(shadow) == "unreachable" and not game.combat_engaged and game.npc_disposition(shadow) == "dual",
		"Attack through the closed prison gate is refused and does not turn the Shadow hostile")
	game.apply_state(state("guardians_hall", true), false)
	await wait_for(func() -> bool: return game.nav_synced(), 300)
	check(game.attack_npc(shadow) == "approach" and game.combat_engaged and p.is_following_path(), "with the gate open, Attack walks into the crypt (%s)" % game.last_attack)
	game.cancel_pending_actions("test")
	sim["hp"] = 40
	game.apply_state(state("crypt", true), false)
	await teleport(near_shadow(4.5), "crypt", shadow.global_position)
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
	# The arcades: across the gate hall and along the cloister walks (Level I), along the galleries (Level II).
	var lines := [[Vector3(-12, 0, 16), Vector3(12, 0, 16), [-6.0, 6.0]],
		[Vector3(-8, 0, -20), Vector3(-8, 0, 8), [-14.0, -6.0, 2.0]], [Vector3(8, 0, -20), Vector3(8, 0, 8), [-14.0, -6.0, 2.0]],
		[Vector3(-8, 9, -20), Vector3(-8, 9, 8), [-14.0, -6.0, 2.0]], [Vector3(8, 9, -20), Vector3(8, 9, 8), [-14.0, -6.0, 2.0]]]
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
				for y in [a.y + 6.0, a.y + 6.5, a.y + 7.0]:
					var c := Vector3(float(pc) + off, y, a.z) if along_x else Vector3(a.x, y, float(pc) + off)
					var n := Vector3(0, 0, 1) if along_x else Vector3(1, 0, 0)
					rays += 1
					var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(c - n * 3.0, c + n * 3.0, layer))
					var ok: bool = not hit.is_empty() and absf((hit["position"] - c).dot(n)) < 0.7
					if not ok:
						through += 1
						if examples.size() < 3:
							examples.append(str(c))
	check(rays >= 150 and through == 0, "no slit beside the arcade pillars: %d rays beside %d pillar sides, %d pass through %s" % [rays, 26, through, str(examples)])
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
	sim = {"hp": 60, "health": 100, "swings": [], "knight": 60, "guardians": 40}
	game = load("res://scripts/game.gd").new()
	game.test_mode = true
	root.add_child(game)
	await process_frame
	game.test_responder = respond
	game.test_pointer = Vector2(2, 2)
	game.apply_state(state("crypt", true), false)
	game.player.global_position = near_shadow(4.5)
	game.last_safe_position = game.player.global_position
	game.current_region = "crypt"
	game.started = true
	game._update_controls()
	await frames(game.NAV_SYNC_FRAMES + 8)


func ending_closes_menu_test() -> void:
	var shadow = game.refs["npc_shadow"]
	var menu = game.choice_menu
	await teleport(near_shadow(4.5), "crypt", shadow.global_position)
	await click(screen_of(shadow))
	await frames(1)
	check(menu.visible and menu.talk_button.has_focus(), "the Talk/Attack menu is open")
	# A late reply to an earlier conversation ends the game (a peace offer answered after Esc).
	var s := state("crypt", true)
	s["ending"] = "peaceful_victory"
	game._on_dialogue_reply(true, {"ok": true, "line": "", "state": s}, game.dialogue_seq - 1)
	await frames(2)
	check(game.ending_shown and not menu.visible and game.choice_npc == null and not menu.talk_button.has_focus(), "the ending closes the menu")


func fatal_counter_attack_test() -> void:
	var p = game.player
	var shadow = game.refs["npc_shadow"]
	sim["health"] = 15
	sim["hp"] = 40
	game.apply_state(state("crypt", true), false)
	await teleport(near_shadow(2.3), "crypt", shadow.global_position)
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


## Review RC-3: a wrong vial that takes the last of the player's health ends the game in defeat. The reaction to a
## wrong vial (Hit_A) must not stand the dead player back up for the defeat scene and under the Defeat screen.
func wrong_vial_defeat_test() -> void:
	var p = game.player
	sim["health"] = 10
	var s := state("alchemy_lab", true)
	game.apply_state(s, false)
	var vial = game.interactable("vial_crimson")
	await teleport(Vector3(vial.global_position.x, 9.1, vial.global_position.z + 1.6), "alchemy_lab", vial.global_position)
	game.test_responder = Callable()   # the request is recorded; its answer arrives later, as over HTTP
	game._use(vial)
	await frames(1)
	var menu = game.choice_menu
	check(menu.visible and menu.option_buttons.has("crimson"), "the vials' menu is open %s" % str(menu.option_buttons.keys()))
	menu.option_buttons["crimson"].pressed.emit()
	await frames(15)
	check(game.test_actions.size() == 1 and game.test_actions[0]["action"] == "use_reagent", "the crimson vial is asked for %s" % str(game.test_actions))
	var st := state("alchemy_lab", true)
	st["health"] = 0
	st["ending"] = "defeat"
	game._on_action_result("use_reagent", true, {"ok": true, "state": st, "message": "The reagent burns.",
		"effects": {"health_delta": -10, "reagent": "wrong"}})
	game.test_responder = respond
	check(game.ending_shown and p.dead and p.visual.current == "Death_A",
		"the wrong vial at 10 health: the player falls (%s, dead %s)" % [p.visual.current, p.dead])
	await frames(150)
	check(p.dead and p.visual.current == "Death_A", "and stays down for the defeat scene (%s)" % p.visual.current)
	var shown: bool = await wait_for(func() -> bool: return game.ending_ui.visible, 400)
	check(shown and game.ending_ui.title.text == "Defeat" and p.visual.current == "Death_A",
		"under the Defeat screen the player still lies dead (%s, '%s')" % [p.visual.current, game.ending_ui.title.text])


## Review RC-1: "Take up the vigil" opens its confirmation (it cannot be undone) in the same menu, where "Yes, I take
## up the vigil" often lies right under the cursor. The second click of a double click, or a second click as fast,
## must not answer a question the player has not seen; a click once it is shown still does.
func vigil_double_click_test() -> void:
	var heart = game.interactable("heart")
	var menu = game.choice_menu
	var s := state("heart_chamber", true)
	for f in ["seal_truth", "seal_courage", "corvin_understood"]:
		s["flags"][f] = true
	s["seals"] = {"truth": true, "courage": true, "mercy": false}
	game.apply_state(s, false)
	game.region_request = "test"
	var window_was: Vector2i = root.size
	root.size = Vector2i(1600, 900)   # a 16:9 window, as in the review's case
	await frames(2)
	# A place in reach of the Heart from which its menu's "Take up the vigil" lies where the confirmation's Yes opens
	# (in the middle of the screen, wherever the Heart's menu was).
	var at := Vector2(-1, -1)
	var hp: Vector3 = heart.global_position
	var seen: Array = []
	for dz in [-3.0, -2.5, -2.0, 2.0, 2.5, 3.0, 3.4]:
		for dx in [0.0, -1.0, 1.0, -2.0, 2.0]:
			var pos := Vector3(hp.x + dx, -8.9, hp.z + dz)
			await teleport(pos, "heart_chamber", hp)
			if not game.object_in_reach(heart) or game.region_at(pos) != "heart_chamber":
				continue
			game._use(heart)
			await frames(1)
			var vig = menu.option_buttons.get("vigil")
			if vig == null:
				menu._choose("cancel")
				continue
			var c: Vector2 = vig.get_global_rect().get_center()
			vig.pressed.emit()
			await frames(1)
			var yes_rect: Rect2 = menu.option_buttons["accept"].get_global_rect() if menu.option_buttons.has("accept") else Rect2()
			menu._choose("cancel")
			await frames(1)
			seen.append("%s in %s" % [str(c), str(yes_rect)])
			if yes_rect.has_point(c):
				at = c
				break
		if at.x >= 0.0:
			break
	check(at.x >= 0.0 and game.test_actions.is_empty(), "a place by the Heart where \"Take up the vigil\" lies over the confirmation's Yes %s" % str(seen.slice(0, 3)))
	if at.x < 0.0:
		game.region_request = ""
		root.size = window_was
		return
	for second in ["double", "fast"]:
		game.test_actions.clear()
		game._use(heart)
		await frames(30)   # the Heart's menu read: its options take clicks
		motion(at, Vector2.ZERO)
		await click(at)
		await frames(1)
		check(menu.visible and str(game.choice_context.get("kind")) == "vigil_confirm", "%s: the click on Take up the vigil asks the second question" % second)
		await frames(8)   # about 0.15 s
		if second == "double":
			await second_click(at)
		else:
			await click(at)
		await frames(3)
		check(game.test_actions.is_empty() and menu.visible and str(game.choice_context.get("kind")) == "vigil_confirm",
			"%s click: the second click does not take up the vigil, the question stays %s" % [second, str(game.test_actions)])
		if second == "fast":
			await frames(30)
			await click(centre(menu.option_buttons["accept"]))
			await frames(2)
			check(game.test_actions.size() == 1 and game.test_actions[0]["action"] == "take_up_vigil" and not menu.visible,
				"a click on Yes once the question is shown takes up the vigil %s" % str(game.test_actions))
		elif menu.visible:
			menu._choose("cancel")
			await frames(1)
	game.region_request = ""
	root.size = window_was
	await frames(2)


## Review RC-4 / GEO-2: a left click on every object walks there and uses it, from the location's spawn point (every
## door open); the broken fountain (the Brass Key, on the main route) also from all sides of its basin.
func click_reach_tests() -> void:
	var p = game.player
	var f := door_flags(true)
	var s := {"location": "courtyard", "location_name": "Courtyard", "health": 100, "max_health": 100, "inventory": [], "flags": f,
		"shadow_hp": 60, "shadow_max_hp": 60, "knight_hp": 60, "knight_max_hp": 60, "guardians_hp": 40, "guardians_max_hp": 40,
		"enemies": {"shadow": enemy(60, 60), "hollow_knight": enemy(60, 60), "guardians": enemy(40, 40)},
		"seals": {"truth": false, "courage": false, "mercy": false}, "braziers_lit": [], "ending": null, "turn": 1,
		"stage": "x", "objective": "x", "journal": [], "notes": [], "history": [], "player_name": "P"}
	game.test_responder = func(_a: String, _args: Dictionary) -> Array:   # refused: nothing changes, no panel opens
		return [true, {"ok": false, "reason": "test", "message": ""}]
	game.apply_state(s, false)
	await wait_for(func() -> bool: return game.nav_synced(), 300)
	var tries: Array = []
	for it in game.refs["interactables"]:
		if it.kind == "door" or it.kind == "npc":
			continue
		var at: Vector3 = it.global_position
		var region: String = game.region_at(Vector3(at.x, CastleBuilder.storey_floor(at.y) + 0.1, at.z))
		tries.append([it, game.SPAWNS.get(region, Vector3.ZERO), region])
	var fountain = game.interactable("fountain")
	for start in [Vector3(8, 0.1, -6), Vector3(-6, 0.1, -12), Vector3(-6, 0.1, -6), Vector3(4.5, 0.1, -6), Vector3(0, 0.1, -12), Vector3(5, 0.1, -2)]:
		tries.append([fountain, start, "courtyard"])
	var fails: Array = []
	for t in tries:
		var it = t[0]
		game.cancel_pending_actions("test")
		if game.choice_menu.visible:
			game.choice_menu._choose("cancel")
		game.region_request = "test"   # no enter_area requests (no backend here)
		await teleport(t[1], t[2])
		game.test_actions.clear()
		var first := ""
		for attempt in 30:
			first = game.click_object(it)
			if first != "queued":
				break
			await frames(10)
		var used := func() -> bool: return not game.test_actions.is_empty() or game.choice_menu.visible
		if first == "walk":
			await wait_for(func() -> bool: return used.call() or (not p.is_following_path() and game.walk_object == null), 1500)
		if not used.call():
			fails.append("%s from %s: %s/%s" % [it.id, str(t[1]), first, game.last_walk_result])
		if game.choice_menu.visible:
			game.choice_menu._choose("cancel")
	check(tries.size() >= 30 and fails.is_empty(), "a click walks to each of %d objects and uses it %s" % [tries.size(), str(fails)])
	game.region_request = ""
	game.test_responder = respond


## Review GEO-5: [E] offers a door only through the doorway, never through a wall: in the castle gate's north-east
## corner the sun seal (in the courtyard, 3.07 m away behind the wall) is not offered. From the side a door opens from
## (in front of it), [E] still offers every door.
func door_prompt_tests() -> void:
	var p = game.player
	sim["guardians"] = 0   # overcome: they stand by the prison gate and would be nearer than it
	var s := state("castle_gate", false)
	game.apply_state(s, false)
	await wait_for(func() -> bool: return game.nav_synced(), 300)
	game.region_request = "test"
	await teleport(Vector3(10.0, 0.1, 10.0), "castle_gate")
	p.face_direction(deg_to_rad(-45))
	p.autoplay_input = Vector2(0, -1)   # into the corner, as a player walking there
	await frames(90)
	p.autoplay_input = Vector2.ZERO
	await frames(10)
	var seal = game.interactable("door_stair_seal")
	var d: float = seal.global_position.distance_to(p.global_position + Vector3(0, 1.0, 0))
	check(game.region_at(p.global_position) == "castle_gate" and d < seal.radius, "the player stands in the gate's corner, %.2f m from the sun seal" % d)
	check(game.nearest != seal and not game.hud.prompt_label.text.contains("sun-marked"),
		"no [E] prompt for the sun seal through the wall ('%s')" % game.hud.prompt_label.text)
	# Every door from in front of it, on the side the backend opens it from (world.json open_from).
	var fronts := {"door_courtyard_gate": [Vector3(0, 0.1, 10.2), "castle_gate"], "door_library_door": [Vector3(-14.0, 0.1, -10), "courtyard"],
		"door_stair_seal": [Vector3(14, 0.1, 5.8), "courtyard"], "door_hidden_door": [Vector3(10.2, 9.1, -34), "throne_room"],
		"trapdoor_lever": [Vector3(-10, -8.9, -33.2), "catacombs"], "door_prison_gate": [Vector3(6, -8.9, -6.2), "guardians_hall"],
		"door_heart_door": [Vector3(0, -8.9, 9.8), "crypt"]}
	var missing: Array = []
	for id in fronts:
		await teleport(fronts[id][0], fronts[id][1], game.interactable(id).global_position)
		if game.nearest == null or game.nearest.id != id:
			missing.append("%s (nearest %s)" % [id, game.nearest.id if game.nearest != null else "none"])
	check(missing.is_empty(), "in front of each door [E] offers it %s" % str(missing))
	game.region_request = ""


## The camera's spot against the castle: "" when the camera is in the open and nothing lies between the arm's pivot and it.
func camera_fault() -> String:
	var p = game.player
	var space = game.get_world_3d().direct_space_state
	var mask: int = 1 | game.builder.CEILING_LAYER
	var cam: Vector3 = p.camera.global_position
	var pq := PhysicsPointQueryParameters3D.new()
	pq.position = cam
	pq.collision_mask = mask
	pq.exclude = [p.get_rid()]
	var inside: Array = space.intersect_point(pq, 1)
	if not inside.is_empty():
		return "camera %s inside %s" % [str(cam), str(inside[0]["collider"].name)]
	var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(p.camera_yaw.global_position, cam, mask, [p.get_rid()]))
	if not hit.is_empty():
		return "camera %s behind %s" % [str(cam), str(hit["collider"].name)]
	return ""


## Review GEO-1: with the player's head against a ceiling (the shut trapdoor at the top of the chapel stair, the chapel's
## dais over the stair, the lintel of an archway during a jump) the camera's probe started inside that ceiling, the
## spring arm ignored it and the camera went through, into the chapel or behind the wall above the lintel (M7, G19).
func head_against_ceiling_camera_tests() -> void:
	var p = game.player
	game.region_request = "test"
	game.apply_state(state("catacombs", true), false)
	var trap = game.refs["door_chapel_trapdoor"]
	trap.set_open(false, false)   # the hatch shut, every other door open
	await frames(4)
	# The chapel stair walked up until the head meets the shut trapdoor; then the camera turned round.
	await teleport(Vector3(-7.0, -8.3, -33.75), "catacombs")
	p.face_direction(-PI / 2.0)
	p.autoplay_input = Vector2(0, -1)
	await frames(400)
	p.autoplay_input = Vector2.ZERO
	await frames(10)
	var under: Vector3 = p.global_position
	check(under.x > 3.0 and under.y > -3.0, "the walk up the chapel stair stops under the shut trapdoor (%s)" % str(under))
	var faults: Array = []
	for off in [0.0, 90.0, 180.0, -90.0]:
		p.camera_yaw.rotation.y = -PI / 2.0 + deg_to_rad(off)
		p.camera_pitch.rotation.x = deg_to_rad(-16)
		await frames(3)
		var why := camera_fault()
		if why != "":
			faults.append("trapdoor shut, yaw %+d: %s" % [off, why])
	# Jumps: on the stair under the dais (trapdoor open), and in archways on the three storeys, looking down.
	trap.set_open(true, false)
	await frames(4)
	var jumps: Array = []
	for x in [3.0, 3.3, 3.6]:
		jumps.append([Vector3(x, -9.0 + 9.0 * (x + 8.0) / 16.0 + 0.1, -33.75), "catacombs", -PI / 2.0, [0.0], [-16.0]])
	for spot in [[Vector3(-12.0, 0.05, 14.0), "castle_gate", PI / 2.0], [Vector3(0.0, 0.05, -20.0), "courtyard", 0.0],
			[Vector3(-12.0, 9.05, 14.0), "royal_hall", PI / 2.0], [Vector3(6.0, -8.95, -20.0), "catacombs", PI]]:
		jumps.append(spot + [[0.0, 90.0, 180.0, -90.0], [-40.0, -60.0]])
	var cases := 0
	for j in jumps:
		for off in j[3]:
			for pitch in j[4]:
				await teleport(j[0], j[1])
				p.face_direction(j[2])
				p.camera_yaw.rotation.y = j[2] + deg_to_rad(off)
				p.camera_pitch.rotation.x = deg_to_rad(pitch)
				await frames(6)
				Input.action_press("jump")
				await physics_frame
				Input.action_release("jump")
				cases += 1
				for i in 80:
					await physics_frame
					var why := camera_fault()
					if why != "":
						faults.append("jump at %s yaw %+d pitch %d, frame %d: %s" % [str(j[0]), off, pitch, i, why])
						break
	check(cases == 35 and faults.is_empty(), "head against a ceiling: the camera never goes through it (%d jumps, 4 turns under the trapdoor) %s"
		% [cases, str(faults.slice(0, 4))])
	game.region_request = ""
