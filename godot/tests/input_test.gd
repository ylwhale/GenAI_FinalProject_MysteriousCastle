extends Node
## Windowed input test: drives the real game window with synthesized OS-level input events
## (keyboard, mouse buttons, mouse motion, wheel, typed characters) against the real backend and
## the local model: movement, jumping, the camera, collisions with a closed door, hover and click-to-walk,
## a conversation typed into the dialogue box, the walk up and down the Eastern Staircase with the keys,
## and the Talk/Attack menu, a conversation and a fight with the Hollow Knight. The quest steps between
## (the sun seal; the way to the Throne Room) are applied by the backend's engine (POST /action). Run from
## the repository root:
##   godot --path godot -- --input-test --shots=<dir>
## The main menu types the name (default "Élise") on the naming screen with key events first.
## Results are printed as INPUT_TEST lines and written to <dir>/input_test_log.txt; the exit code
## is 0 only if every check passed. Not exported with the app (tests/ is excluded).

var game
var shots_dir: String = ""
var passed: int = 0
var failed: int = 0
var lines: PackedStringArray = []


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="):
			shots_dir = a.trim_prefix("--shots=")
	if shots_dir == "":
		shots_dir = ProjectSettings.globalize_path("user://screenshots")
	DirAccess.make_dir_recursive_absolute(shots_dir)
	_run()


func log_line(text: String) -> void:
	var line := "[%7.1fs] %s" % [Time.get_ticks_msec() / 1000.0, text]
	print("INPUT_TEST ", line)
	lines.append(line)


func check(cond: bool, what: String) -> void:
	if cond:
		passed += 1
	else:
		failed += 1
	log_line(("ok   " if cond else "FAIL ") + what)


func wait(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout


func wait_until(cond: Callable, timeout_s: float) -> bool:
	var t0 := Time.get_ticks_msec()
	while not cond.call():
		if Time.get_ticks_msec() - t0 > timeout_s * 1000.0:
			return false
		await get_tree().process_frame
	return true


func shot(file: String) -> void:
	await wait(0.2)
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(shots_dir.path_join(file + ".png"))
	log_line("screenshot " + file)


# ------------------------------------------------------------ input events
func key(code: int, pressed: bool) -> void:
	var ev := InputEventKey.new()
	ev.keycode = code
	ev.physical_keycode = code
	ev.pressed = pressed
	Input.parse_input_event(ev)


func hold(code: int, seconds: float) -> void:
	key(code, true)
	await wait(seconds)
	key(code, false)
	await wait(0.15)


func tap(code: int) -> void:
	key(code, true)
	await get_tree().process_frame
	key(code, false)
	await get_tree().process_frame


func type_text(text: String) -> void:
	for i in text.length():
		for pressed in [true, false]:
			var ev := InputEventKey.new()
			ev.unicode = text.unicode_at(i)
			ev.pressed = pressed
			Input.parse_input_event(ev)
		await get_tree().process_frame


func to_window(canvas_pos: Vector2) -> Vector2:
	return get_viewport().get_final_transform() * canvas_pos


func mouse_button(button: int, pressed: bool, canvas_pos: Vector2) -> void:
	var ev := InputEventMouseButton.new()
	ev.button_index = button
	ev.pressed = pressed
	ev.position = to_window(canvas_pos)
	ev.global_position = ev.position
	Input.parse_input_event(ev)


func mouse_motion(canvas_pos: Vector2, relative: Vector2) -> void:
	var ev := InputEventMouseMotion.new()
	ev.position = to_window(canvas_pos)
	ev.global_position = ev.position
	ev.relative = relative
	Input.parse_input_event(ev)


func screen_pos_of(npc: NPC) -> Vector2:
	return game.player.camera.unproject_position(npc.global_position + Vector3(0, npc.head_height * 0.6, 0))


func place(pos: Vector3, look_at: Vector3) -> void:
	game.player.global_position = pos
	game.player.velocity = Vector3.ZERO
	game.last_safe_position = pos
	game.face_camera_to(look_at)
	await wait(0.5)


# --------------------------------------------------------------------- run
func _run() -> void:
	log_line("input test start")
	if not await wait_until(func() -> bool: return game.started, 90.0):
		check(false, "game started")
		_finish()
		return
	await wait_until(func() -> bool: return not (Backend.model_status in ["loading", "idle"]), 120.0)
	log_line("model: %s (%s)" % [Backend.model_status, Backend.model_name])
	await wait(2.0)
	var p: Player = game.player
	var aldric: NPC = game.refs["npc_aldric"]
	var tomas: NPC = game.refs["npc_tomas"]
	for note in Session.get_meta("input_test_menu", [[false, "naming screen checks ran"]]):
		check(bool(note[0]), "naming screen: " + str(note[1]))
	var who: String = str(Session.state.get("player_name", ""))
	check(who == "Élise", "name typed on the naming screen reached the game state (%s)" % who)
	check(game.hud.name_label.text == who, "HUD shows the name")
	check(not p.controls_locked and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "playing with a visible cursor")
	log_line("viewport final transform: %s, window size %s" % [get_viewport().get_final_transform(), get_window().size])

	# --- Keyboard movement
	await place(Vector3(0, 0.1, 20), Vector3(0, 1, 10))
	var start := p.global_position
	await hold(KEY_W, 1.0)
	check(start.z - p.global_position.z > 3.0, "W walks forward (%.2f m)" % (start.z - p.global_position.z))
	start = p.global_position
	key(KEY_SHIFT, true)
	key(KEY_S, true)
	await wait(0.8)
	var run_speed := p.last_move_speed
	key(KEY_S, false)
	key(KEY_SHIFT, false)
	await wait(0.3)
	check(run_speed > 7.0 and p.global_position.z > start.z + 3.0, "Shift+S runs backwards (%.2f m/s)" % run_speed)
	start = p.global_position
	await hold(KEY_LEFT, 0.6)
	check(start.x - p.global_position.x > 1.5, "Left arrow strafes left (%.2f m)" % (start.x - p.global_position.x))
	await hold(KEY_RIGHT, 0.6)
	var floor_y := p.global_position.y
	key(KEY_SPACE, true)
	var top := floor_y
	for i in 30:
		await get_tree().physics_frame
		top = maxf(top, p.global_position.y)
	key(KEY_SPACE, false)
	await wait(0.8)
	check(top - floor_y > 0.6 and p.is_on_floor(), "Space jumps and lands (%.2f m)" % (top - floor_y))

	# --- Camera: hold the right button and drag; wheel zooms
	var center := get_viewport().get_visible_rect().size / 2.0
	var yaw0 := p.camera_yaw.rotation.y
	mouse_button(MOUSE_BUTTON_RIGHT, true, center)
	await wait(0.1)
	check(p.camera_dragging and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED, "right button captures the mouse for looking around")
	for i in 10:
		mouse_motion(center, Vector2(-25, 0))
		await get_tree().process_frame
	mouse_button(MOUSE_BUTTON_RIGHT, false, center)
	await wait(0.2)
	check(absf(angle_difference(p.camera_yaw.rotation.y, yaw0)) > 0.3, "dragging turns the camera (%.2f rad)" % angle_difference(p.camera_yaw.rotation.y, yaw0))
	check(not p.camera_dragging and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "releasing the button frees the cursor")
	var arm := p.spring.spring_length
	for i in 3:
		mouse_button(MOUSE_BUTTON_WHEEL_UP, true, center)
		mouse_button(MOUSE_BUTTON_WHEEL_UP, false, center)
		await get_tree().process_frame
	check(p.spring.spring_length < arm - 0.5, "wheel zooms in (%.1f -> %.1f)" % [arm, p.spring.spring_length])
	for i in 3:
		mouse_button(MOUSE_BUTTON_WHEEL_DOWN, true, center)
		mouse_button(MOUSE_BUTTON_WHEEL_DOWN, false, center)
		await get_tree().process_frame

	# --- Collision with the closed portcullis, walking and jumping
	await place(Vector3(0, 0.1, 11.5), Vector3(0, 1, 0))
	key(KEY_W, true)
	for i in 4:
		await tap(KEY_SPACE)
		await wait(0.45)
	key(KEY_W, false)
	await wait(0.4)
	check(p.global_position.z > 8.3 and game.current_region == "castle_gate", "the closed portcullis blocks the way (z=%.2f)" % p.global_position.z)
	await shot("input_01_blocked_by_portcullis")

	# --- Hover with the real cursor, then click to walk and talk
	await place(Vector3(0.5, 0.1, 16.5), aldric.global_position + Vector3(0, 1, 0))
	var sp := screen_pos_of(aldric)
	Input.warp_mouse(to_window(sp))
	await wait(0.3)
	log_line("cursor at %s (wanted %s)" % [get_viewport().get_mouse_position(), sp])
	check(game.hovered_npc == aldric and aldric.highlighted, "the cursor over Sir Aldric highlights him")
	await shot("input_02_hover_aldric")
	game.last_click = ""
	mouse_button(MOUSE_BUTTON_LEFT, true, sp)
	mouse_button(MOUSE_BUTTON_LEFT, false, sp)
	await wait(0.4)
	check(game.last_click == "walk" and p.is_following_path(), "a left click starts the walk to him (%s)" % game.last_click)
	await shot("input_03_click_to_walk")
	var opened := await wait_until(func() -> bool: return game.dialogue.visible, 30.0)
	check(opened and game.last_walk_result == "arrived", "on arrival the dialogue opens (%s)" % game.last_walk_result)
	if opened:
		await wait(1.0)
		await shot("input_04_dialogue_open")
		await converse("Hello, Sir Aldric. Do you remember my name?", "input_05_dialogue_reply_1")
		await converse("Then tell me, what lies beyond the gate?", "input_06_dialogue_reply_2")
		for line in ["Please, Sir Aldric, may I have the iron key? I want to end the curse.",
				"I give you my word I will protect the castle. Please lend me the gate key.",
				"Noble knight, I only want to end the Shadow's curse. May I have the iron key?"]:
			if Session.has_item("iron_key"):
				break
			await converse(line, "")
		check(Session.has_item("iron_key"), "Sir Aldric gave the iron key (needed for the walk to the Eastern Staircase)")
		key(KEY_ESCAPE, true)
		await get_tree().process_frame
		key(KEY_ESCAPE, false)
		await wait(0.4)
		check(not game.dialogue.visible and not p.controls_locked, "Esc closes the dialogue and gives the controls back")
		start = p.global_position
		await hold(KEY_S, 0.6)
		check(p.global_position.distance_to(start) > 1.5, "the player walks again after the dialogue")

	# --- A manual key cancels the walk; locked doors stop clicks
	await place(Vector3(0.5, 0.1, 17.5), aldric.global_position + Vector3(0, 1, 0))
	sp = screen_pos_of(aldric)
	mouse_button(MOUSE_BUTTON_LEFT, true, sp)
	mouse_button(MOUSE_BUTTON_LEFT, false, sp)
	await wait(0.4)
	await hold(KEY_A, 0.3)
	check(not p.is_following_path() and game.last_walk_result == "cancelled" and not game.dialogue.visible, "pressing A cancels the walk")
	await place(Vector3(1.0, 0.1, 13.0), tomas.global_position + Vector3(0, 1, 0))
	check(game.click_npc(tomas) == "unreachable", "Old Tomas behind the closed portcullis cannot be walked to")
	await shot("input_07_unreachable_behind_gate")
	if Session.has_item("iron_key"):
		var entered := await to_east_stair()
		check(entered, "walked through the open sun seal into the Eastern Staircase")
		if entered:
			await stair_walk()
			if await to_throne_room():
				await knight_checks()
			else:
				check(false, "reached the Throne Room")
	else:
		check(false, "reached the Eastern Staircase")
	_finish()


## The quest steps up to the sun seal, applied by the backend's engine (POST /action, validated as always); the
## client mirrors the state as in play. Then the walk by the keys: from the courtyard through the open seal into the
## Eastern Staircase, where crossing the border makes the client ask the backend to enter the area.
func to_east_stair() -> bool:
	for step in [["open_door", {"door": "courtyard_gate"}], ["enter_area", {"area": "courtyard"}], ["open_chest", {}],
			["search_fountain", {}], ["open_door", {"door": "library_door"}], ["enter_area", {"area": "library"}],
			["read_book", {"book": "vigil_verse"}], ["light_brazier", {"brazier": "sun"}], ["light_brazier", {"brazier": "moon"}],
			["light_brazier", {"brazier": "star"}], ["take_rune", {}], ["enter_area", {"area": "courtyard"}],
			["open_door", {"door": "stair_seal"}]]:
		var res := {}
		Backend.post("/action", {"action": step[0], "args": step[1]}, func(ok: bool, data: Dictionary) -> void:
			res["ok"] = ok and bool(data.get("ok", false))
			res["data"] = data)
		await wait_until(func() -> bool: return res.has("ok"), 20.0)
		if not res.get("ok", false):
			log_line("quest step %s %s refused: %s" % [step[0], step[1], res.get("data", {}).get("reason", "timeout")])
			return false
		game.apply_state(res["data"].get("state", {}))
		if step[0] == "enter_area":
			game.current_region = str(step[1]["area"])
			await place(game.SPAWNS[step[1]["area"]] if game.SPAWNS.has(step[1]["area"]) else game.player.global_position, game.player.global_position + Vector3(0, 0, -5))
	var p: Player = game.player
	await place(Vector3(14, 0.1, 4.5), Vector3(14, 1.0, 12))   # in the courtyard, facing the seal (south)
	await wait(2.5)   # the seal finished sinking; the navigation mesh is rebuilt
	await shot("input_08_stair_seal_open")
	await hold(KEY_W, 1.6)
	var entered := await wait_until(func() -> bool: return Session.state.get("location") == "east_stair", 20.0)
	log_line("walked to %s (region %s, at %s)" % [Session.state.get("location"), game.current_region, p.global_position])
	check(game.region_at(p.global_position) == "east_stair" and p.global_position.y < 1.0, "W walked the player through the doorway onto the staircase's floor")
	await shot("input_09_east_stair")
	return entered


## Turns the camera to `yaw_deg` (0 = north / -Z, 90 = west), as a player does with the mouse, and holds W until
## `until` holds (or `timeout_s`).
func walk(yaw_deg: float, until: Callable, timeout_s: float) -> bool:
	game.player.face_direction(deg_to_rad(yaw_deg))
	await get_tree().process_frame
	key(KEY_W, true)
	var ok := await wait_until(until, timeout_s)
	key(KEY_W, false)
	await wait(0.35)
	return ok


## Up and down the Eastern Staircase with the keys: the first flight (east side, 0 -> 4.5 m), the south corridor,
## the second flight (west side, 4.5 -> 9 m) to the upper landing, through the archway into the Royal Galleries
## (the border makes the client ask the backend to enter the area), and all the way back down to the tower's foot.
func stair_walk() -> void:
	var p: Player = game.player
	await place(Vector3(26, 0.1, 10.0), Vector3(26, 1.0, 20))   # the north-east corner, at the foot of the first flight
	await wait(0.5)
	await walk(180.0, func() -> bool: return p.global_position.z > 21.6, 6.0)
	check(p.global_position.y > 4.3 and game.current_region == "east_stair",
		"W climbs the first flight to the south-east landing (y=%.2f, z=%.1f)" % [p.global_position.y, p.global_position.z])
	await walk(90.0, func() -> bool: return p.global_position.x < 14.6, 6.0)
	check(absf(p.global_position.y - 4.5) < 0.4 and p.global_position.x < 15.0,
		"W walks the south corridor at 4.5 m (x=%.1f, y=%.2f)" % [p.global_position.x, p.global_position.y])
	await walk(0.0, func() -> bool: return p.global_position.z < 10.4, 6.0)
	check(p.global_position.y > 8.8 and game.region_at(p.global_position) == "east_stair",
		"W climbs the second flight to the upper landing at 9 m (y=%.2f, z=%.1f)" % [p.global_position.y, p.global_position.z])
	await shot("input_10_east_stair_upper_landing")
	await walk(0.0, func() -> bool: return Session.state.get("location") == "royal_gallery", 6.0)
	await wait(0.5)
	check(Session.state.get("location") == "royal_gallery" and game.current_region == "royal_gallery" and p.global_position.y > 8.8,
		"W walks through the archway onto Level II: the backend moved the player to the Royal Galleries (%s)" % Session.state.get("location"))
	check(game.hud.level_label.text.begins_with("Level II"), "the HUD names the storey (%s)" % game.hud.level_label.text)
	await shot("input_11_royal_gallery")
	# ... and down again
	await walk(180.0, func() -> bool: return p.global_position.z > 21.6, 8.0)
	check(Session.state.get("location") == "east_stair" and absf(p.global_position.y - 4.5) < 0.4,
		"W walks back into the tower and down the second flight (%s, y=%.2f)" % [Session.state.get("location"), p.global_position.y])
	await walk(-90.0, func() -> bool: return p.global_position.x > 25.4, 6.0)
	await walk(0.0, func() -> bool: return p.global_position.z < 11.0, 6.0)
	check(p.global_position.y < 0.5 and game.region_at(p.global_position) == "east_stair" and Session.state.get("location") == "east_stair",
		"W walks down the first flight to the foot of the tower (y=%.2f)" % p.global_position.y)
	await shot("input_12_east_stair_foot")


## The steps from the Eastern Staircase to the Throne Room, applied by the backend's engine (POST /action, validated
## as always: adjacent locations only); the client mirrors the state and the player is put in the room.
func to_throne_room() -> bool:
	for area in ["royal_gallery", "throne_room"]:
		var res := {}
		Backend.post("/action", {"action": "enter_area", "args": {"area": area}}, func(ok: bool, data: Dictionary) -> void:
			res["ok"] = ok and bool(data.get("ok", false))
			res["data"] = data)
		await wait_until(func() -> bool: return res.has("ok"), 20.0)
		if not res.get("ok", false):
			log_line("enter_area %s refused: %s" % [area, res.get("data", {}).get("reason", "timeout")])
			return false
		game.apply_state(res["data"].get("state", {}))
		game.current_region = area
		await place(game.SPAWNS[area], game.player.global_position + Vector3(0, 0, -5))
	await place(Vector3(0, 9.1, -22.5), game.refs["npc_hollow_knight"].global_position + Vector3(0, 1, 0))
	await wait(1.5)
	await shot("input_13_throne_room")
	return game.current_region == "throne_room"


func click(canvas_pos: Vector2) -> void:
	mouse_motion(canvas_pos, Vector2.ZERO)
	await get_tree().process_frame
	mouse_button(MOUSE_BUTTON_LEFT, true, canvas_pos)
	await get_tree().process_frame
	mouse_button(MOUSE_BUTTON_LEFT, false, canvas_pos)
	await get_tree().process_frame


## The Hollow Knight can be talked to or fought: hover and the Talk/Attack menu, a conversation typed in the chat
## (the keys move nothing meanwhile), then the fight by clicks, one blow per swing, [E] still talking after blows.
func knight_checks() -> void:
	var p: Player = game.player
	var knight: NPC = game.refs["npc_hollow_knight"]
	var router: WorldInput = game.input_router
	var menu: ChoiceMenu = game.choice_menu
	var dl: DialogueUI = game.dialogue
	var hp := func() -> int: return int(Session.state.get("knight_hp", -1))

	# Hover and the Talk/Attack menu
	var sp := screen_pos_of(knight)
	Input.warp_mouse(to_window(sp))
	mouse_motion(sp, Vector2.ZERO)
	await wait(0.3)
	check(game.hovered_npc == knight and game.hover_action == "choose" and Cursors.current == "choose",
		"the cursor over the Hollow Knight shows Talk-or-fight (%s)" % Cursors.current)
	await shot("input_14_hover_knight")
	await click(sp)
	await wait(0.2)
	check(menu.visible and menu.mode == "npc" and not game.combat_engaged and game.attack_requests == 0,
		"a click on the Hollow Knight opens Talk/Attack, nothing attacked")
	await shot("input_15_talk_or_attack")

	# Talk: the walk, then the conversation; the chat takes the keys and clicks.
	await click(menu.talk_button.get_global_rect().get_center())
	var opened := await wait_until(func() -> bool: return dl.visible and not dl.waiting, 40.0)
	check(opened and not game.combat_engaged, "Talk walks to the Hollow Knight and opens a peaceful conversation")
	if not opened:
		return
	# The conversation opens on arrival, while the player still walks; once the controls lock, the walk eases to
	# a stop within about 0.3 s (the first windowed run measured this 0.25 m slide). Type only after that.
	var rested := await wait_until(func() -> bool: return Vector2(p.velocity.x, p.velocity.z).length() < 0.02, 2.0)
	check(rested and p.controls_locked, "the player comes to rest once the conversation has locked the controls")
	var at := p.global_position
	await click(dl.input.get_global_rect().get_center())
	await hold(KEY_W, 0.5)
	for code in [KEY_A, KEY_S, KEY_D, KEY_SPACE, KEY_F, KEY_E]:
		await tap(code)
	await type_text("wasd f")
	await wait(0.3)
	check(p.global_position.distance_to(at) < 0.05 and game.swing.is_empty() and game.attack_requests == 0,
		"W, A, S, D, Space, F and E typed in the chat move and attack nothing (moved %.3f m)" % p.global_position.distance_to(at))
	check(dl.input.text.ends_with("wasd f") and dl.visible, "the typed letters went into the chat box (%s)" % dl.input.text)
	await shot("input_16_typing_in_chat")
	dl.input.clear()
	router.last_world_click = ""
	await click(dl.log_view.get_global_rect().get_center())
	await click(screen_pos_of(knight))
	check(game.attack_requests == 0 and game.swing.is_empty() and not menu.visible and router.last_world_click in ["", "ignored:ui"],
		"clicks on the history and on the Hollow Knight during the conversation do nothing (%s)" % router.last_world_click)
	dl.input.grab_focus()
	await type_text("Who are you, knight?")
	await click(dl.send_button.get_global_rect().get_center())
	await wait(0.3)
	check(dl.waiting, "a click on Send sends")
	var answered := await wait_until(func() -> bool: return not dl.waiting, 120.0)
	log_line("dialogue: \"Who are you, knight?\" -> \"%s\" (model=%s, intent=%s)" % [game.last_dialogue.get("line", ""),
		game.last_dialogue.get("used_model"), game.last_dialogue.get("intent")])
	check(answered and game.attack_requests == 0 and hp.call() == 60 and Session.state.get("ending") == null,
		"the Hollow Knight answers; no fight started")
	await shot("input_17_knight_answers")
	router.last_world_click = ""
	await click(dl.close_button.get_global_rect().get_center())
	await click(screen_pos_of(knight))
	check(not dl.visible and game.attack_requests == 0 and not menu.visible and router.last_world_click == "ignored:ui_just_closed",
		"Close closes the chat, and a click right after it does not reach the world (%s)" % router.last_world_click)
	await wait(0.3)
	check(not p.controls_locked, "controls are back after the conversation")

	# Attack from the menu, then plain clicks attack; the cooldown allows one blow per swing.
	await place(Vector3(2.0, 9.1, -23.5), knight.global_position + Vector3(0, 1, 0))
	await click(screen_pos_of(knight))
	await wait(0.2)
	check(menu.visible, "before any blow the menu asks again")
	await click(menu.attack_button.get_global_rect().get_center())
	await wait(0.1)
	check(game.combat_engaged and game.last_attack in ["approach", "attack"], "Attack: approach and swing (%s)" % game.last_attack)
	var hit := await wait_until(func() -> bool: return hp.call() == 40, 15.0)
	await wait(0.1)
	check(hit and knight.find_children("DamageNumber", "Label3D", true, false).size() > 0 and game.last_fight_action == "fight_hollow_knight",
		"the blow lands: Hollow Knight 60 -> 40, damage number shown (%s)" % game.last_fight_action)
	check(game.hud.shadow_box.visible and game.hud.boss_id == "hollow_knight", "the boss bar shows the Hollow Knight")
	await shot("input_18_attack_hit")
	await wait_until(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty() and not game.action_in_flight, 5.0)
	var sent: int = game.attack_requests
	for i in 5:
		await click(screen_pos_of(knight))
	await wait(2.0)
	check(game.attack_requests == sent + 1 and hp.call() == 20,
		"five quick clicks: one swing, one blow (requests %d, Hollow Knight %d)" % [game.attack_requests - sent, hp.call()])

	# [E] still talks after blows: peace stays possible.
	await tap(KEY_E)
	var talk_again := await wait_until(func() -> bool: return dl.visible and not dl.waiting, 30.0)
	check(talk_again, "[E] opens a conversation with the Hollow Knight after the blows")
	await shot("input_19_talk_after_blows")
	key(KEY_ESCAPE, true)
	await get_tree().process_frame
	key(KEY_ESCAPE, false)
	await wait(0.5)
	check(not dl.visible and not p.controls_locked, "Esc closes it")

	# The last blow: the Hollow Knight falls; in this story that ends nothing.
	await wait_until(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty() and not game.action_in_flight, 5.0)
	await click(screen_pos_of(knight))
	var fell := await wait_until(func() -> bool: return hp.call() == 0, 10.0)
	await wait(1.5)
	check(fell and game.enemy_status("hollow_knight") == "defeated" and knight.visual.current.begins_with("Death") and Session.state.get("ending") == null,
		"the last blow fells the Hollow Knight; he plays his fall and the game goes on (%s, health %s)" % [knight.visual.current, Session.state.get("health")])
	await shot("input_20_knight_defeated")


func converse(text: String, shot_name: String) -> void:
	var dl: DialogueUI = game.dialogue
	await wait_until(func() -> bool: return not dl.waiting, 120.0)
	dl.input.grab_focus()
	await type_text(text)
	check(dl.input.text == text, "typed into the dialogue box")
	key(KEY_ENTER, true)
	await get_tree().process_frame
	key(KEY_ENTER, false)
	await wait(0.3)
	check(dl.waiting and dl.thinking.visible, "Enter sends; the thinking indicator shows")
	var t0 := Time.get_ticks_msec()
	var answered := await wait_until(func() -> bool: return not dl.waiting, 120.0)
	var d: Dictionary = game.last_dialogue
	log_line("dialogue: \"%s\" -> \"%s\" (model=%s, prompt=%s, %.1fs)" % [text, d.get("line", ""), d.get("used_model"),
		d.get("diagnostics", {}).get("prompt"), (Time.get_ticks_msec() - t0) / 1000.0])
	check(answered and str(d.get("line", "")) != "", "the character answers")
	check(dl.log_view.get_parsed_text().contains("%s: %s" % [game.player_name(), text]), "the history shows the player's name and words")
	if shot_name != "":
		await shot(shot_name)


func _finish() -> void:
	log_line("INPUT_TEST_RESULT passed=%d failed=%d" % [passed, failed])
	var f := FileAccess.open(shots_dir.path_join("input_test_log.txt"), FileAccess.WRITE)
	if f:
		f.store_string("\n".join(lines) + "\n")
		f.close()
	Backend.shutdown()
	get_tree().quit(0 if failed == 0 else 1)
