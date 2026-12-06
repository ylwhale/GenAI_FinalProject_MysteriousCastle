extends Node
## Windowed input test: drives the real game window with synthesized OS-level input events
## (keyboard, mouse buttons, mouse motion, wheel, typed characters) against the real backend and
## the local model. Run from the repository root:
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
	_finish()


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
	await shot(shot_name)


func _finish() -> void:
	log_line("INPUT_TEST_RESULT passed=%d failed=%d" % [passed, failed])
	var f := FileAccess.open(shots_dir.path_join("input_test_log.txt"), FileAccess.WRITE)
	if f:
		f.store_string("\n".join(lines) + "\n")
		f.close()
	Backend.shutdown()
	get_tree().quit(0 if failed == 0 else 1)
