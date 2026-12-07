extends Node
## Automated demo playthrough (user arg `--autoplay`). Used to capture real
## gameplay screenshots and as an end-to-end smoke test of client + backend.
##
## It drives the same entry points a human uses - walking into areas, the
## interact key, a left click on a character (then the walk to it), typing into
## the dialogue box, the Talk/Attack menu, clicks on the Shadow - and never calls state-changing backend
## endpoints directly. Movement between distant points is a teleport (the region
## change is still validated by the backend); the last metres to a character are
## walked along the navigation mesh after the click.
## Dialogue is free text answered by the real local model, so outcomes vary;
## each conversation is retried with a rephrasing up to three times and every
## attempt is logged.
##
## Extra user args: --shots=<dir>  --quit-after  --route=peaceful|combat

var game
var shots_dir: String = ""
var take_shots: bool = true
var route: String = "peaceful"
var log_lines: PackedStringArray = []
var failures: PackedStringArray = []


func _ready() -> void:
	take_shots = DisplayServer.get_name() != "headless"
	if take_shots:
		get_window().always_on_top = true
		DisplayServer.window_move_to_foreground()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="):
			shots_dir = a.trim_prefix("--shots=")
		elif a.begins_with("--route="):
			route = a.trim_prefix("--route=")
	if shots_dir == "":
		shots_dir = ProjectSettings.globalize_path("user://screenshots")
	DirAccess.make_dir_recursive_absolute(shots_dir)
	_run()


func _log(text: String) -> void:
	var line := "[%7.1fs] %s" % [Time.get_ticks_msec() / 1000.0, text]
	print("AUTOPLAY ", line)
	log_lines.append(line)


func _fail(text: String) -> void:
	failures.append(text)
	_log("FAIL: " + text)


func shot(file: String) -> void:
	if not take_shots:
		return
	await get_tree().create_timer(0.25).timeout
	var drawn := [false]
	RenderingServer.frame_post_draw.connect(func() -> void: drawn[0] = true, CONNECT_ONE_SHOT)
	if not await wait_until(func() -> bool: return drawn[0], 5.0):
		_fail("window not drawn for 5 s (minimized/occluded?) - screenshot %s skipped" % file)
		return
	var img := get_viewport().get_texture().get_image()
	img.save_png(shots_dir.path_join(file + ".png"))
	_log("screenshot " + file)


func wait(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout


func wait_until(cond: Callable, timeout_s: float) -> bool:
	var t0 := Time.get_ticks_msec()
	while not cond.call():
		if Time.get_ticks_msec() - t0 > timeout_s * 1000.0:
			return false
		await get_tree().process_frame
	return true


func flag(f: String) -> bool:
	return Session.flag(f)


func find_interactable(id: String) -> Interactable:
	for it in game.refs["interactables"]:
		if it.id == id:
			return it
	return null


func go_to(pos: Vector3, look_at: Vector3) -> void:
	game.player.global_position = pos
	game.player.velocity = Vector3.ZERO
	game.face_camera_to(look_at)
	game.player.look_at_point(look_at)
	await wait(0.3)


func enter(area: String, pos: Vector3, look_at: Vector3) -> void:
	await go_to(pos, look_at)
	if not await wait_until(func() -> bool: return game.current_region == area and game.region_request == "", 15.0):
		_fail("did not enter " + area)
	else:
		_log("entered " + area)


func use(id: String, offset: Vector3 = Vector3(0, 0, 1.6)) -> bool:
	var it := find_interactable(id)
	if it == null:
		_fail("no interactable " + id)
		return false
	var base := it.global_position
	await go_to(Vector3(base.x, 0.1, base.z) + offset, base)
	if not await wait_until(func() -> bool: return game.nearest == it and not game.action_in_flight, 5.0):
		_fail("could not reach " + id)
		return false
	game._on_interact()
	await wait_until(func() -> bool: return not game.action_in_flight, 30.0)
	await wait(0.4)
	_log("used %s" % id)
	return true


## Starts a conversation the way a player does with the mouse: from a few metres away, a left
## click on the character (a real input event at its screen position), the walk along the
## navigation mesh, and the dialogue opening on arrival.
func talk(npc_id: String, start: Vector3, shot_prefix: String = "") -> bool:
	var npc: NPC = game.refs["npc_" + npc_id]
	await go_to(start, npc.global_position + Vector3(0, 1.0, 0))
	await wait_until(func() -> bool: return not game.action_in_flight and game.nav_synced() and game.region_request == "", 10.0)
	var sp: Vector2 = game.player.camera.unproject_position(npc.global_position + Vector3(0, npc.head_height * 0.6, 0))
	if shot_prefix != "":
		game.test_pointer = sp  # show the hover highlight without moving the user's real cursor
		await wait(0.3)
		await shot(shot_prefix + "a_hover_" + npc_id)
		game.test_pointer = null
	game.last_click = ""
	click_at(sp)
	if not await wait_until(func() -> bool: return game.last_click != "", 2.0):
		_fail("left click on %s was not registered; selecting it directly" % npc_id)
		game.click_npc(npc)
	_log("clicked %s from %.1f m: %s" % [npc_id, game.player.global_position.distance_to(npc.global_position), game.last_click])
	if shot_prefix != "" and game.last_click == "walk":
		await wait(0.5)
		await shot(shot_prefix + "b_click_to_walk_" + npc_id)
	if not await wait_until(func() -> bool: return game.dialogue.visible, 30.0):
		_fail("dialogue with %s did not open (click %s, walk %s)" % [npc_id, game.last_click, game.last_walk_result])
		return false
	_log("dialogue with %s open (walk: %s, distance %.1f m)" % [npc_id, game.last_walk_result,
		game.player.global_position.distance_to(npc.global_position)])
	return true


func click_at(canvas_pos: Vector2) -> void:
	var window_pos: Vector2 = get_viewport().get_final_transform() * canvas_pos
	var motion := InputEventMouseMotion.new()
	motion.position = window_pos
	motion.global_position = window_pos
	Input.parse_input_event(motion)
	for pressed in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT
		ev.pressed = pressed
		ev.position = window_pos
		ev.global_position = window_pos
		Input.parse_input_event(ev)


func screen_pos(npc: NPC) -> Vector2:
	return game.player.camera.unproject_position(npc.global_position + Vector3(0, npc.head_height * 0.6, 0))


func press_key(code: int) -> void:
	for pressed in [true, false]:
		var ev := InputEventKey.new()
		ev.keycode = code
		ev.physical_keycode = code
		ev.pressed = pressed
		Input.parse_input_event(ev)
		await get_tree().process_frame


func say(text: String) -> Dictionary:
	game.dialogue.input.text = text
	game.dialogue._submit()
	var t0 := Time.get_ticks_msec()
	await wait_until(func() -> bool: return not game.dialogue.waiting, 120.0)
	var d: Dictionary = game.last_dialogue
	var diag: Dictionary = d.get("diagnostics", {})
	_log("say(%s): \"%s\" -> \"%s\" intent=%s route=%s action=%s model=%s %.1fs" % [
		d.get("npc", "?"), text, d.get("line", ""), d.get("intent"), diag.get("intent_route"),
		d.get("applied_action"), d.get("used_model"), (Time.get_ticks_msec() - t0) / 1000.0])
	return d


func converse(npc_id: String, lines: Array, done: Callable, shot_name: String) -> void:
	for i in lines.size():
		await say(lines[i])
		if i == 0 and shot_name != "":
			await shot(shot_name)
		if done.call():
			return
		await wait(0.5)
	if not done.call():
		_fail("conversation goal with %s not reached" % npc_id)


func leave_dialogue() -> void:
	if game.dialogue.visible:
		game._end_talk()
	await wait(0.4)


func _run() -> void:
	_log("autoplay start, route=%s, shots=%s" % [route, take_shots])
	if not await wait_until(func() -> bool: return game.started, 90.0):
		_fail("game did not start")
		_finish()
		return
	await wait_until(func() -> bool: return not (Backend.model_status in ["loading", "idle"]), 120.0)
	_log("model status: %s (%s)" % [Backend.model_status, Backend.model_name])
	await wait(3.0)
	await shot("01_castle_gate")

	# --- Sir Aldric and the gate --------------------------------------
	if await talk("aldric", Vector3(0.5, 0.1, 16.0), "02"):
		await converse("aldric", [
			"Good evening, Sir Aldric. I have come to lift the curse on this castle. Would you trust me with the gate key?",
			"I give you my word that I will protect the castle and its people. Please lend me the key so I can help.",
			"Please, noble knight, I only want to help end the Shadow's curse. May I have the iron key?"],
			func() -> bool: return Session.has_item("iron_key"), "02_dialogue_aldric")
		Settings.show_debug = true
		game.hud.debug_label.visible = true
		game.hud.show_debug(game.last_dialogue)
		await shot("03_ai_debug_overlay")
		Settings.show_debug = false
		game.hud.debug_label.visible = false
		await leave_dialogue()
	await use("door_courtyard_gate", Vector3(0, 0, 2.0))
	await wait(2.2)
	await shot("04_portcullis_open")
	await enter("courtyard", Vector3(0, 0.1, 4.0), Vector3(0, 1.5, -6))
	await wait(2.5)
	await shot("05_courtyard")

	# --- Pause menu (shown once) ----------------------------------------
	game._open_pause()
	await shot("06_pause_menu")
	game.pause_menu.close()
	await wait(0.3)

	# --- Old Tomas and the fountain --------------------------------------
	if await talk("tomas", Vector3(-1.0, 0.1, 2.5)):
		await converse("tomas", [
			"Hello, Tomas. Have you seen a brass key anywhere? The library door is locked.",
			"Please, it matters. Do you know where the library key went?",
			"Tomas, I need the library key to stop the Shadow. Where could it be?"],
			func() -> bool: return flag("tomas_hint"), "07_dialogue_tomas")
		await leave_dialogue()
	await use("fountain", Vector3(0, 0, 3.4))
	await use("chest", Vector3(1.8, 0, 0))
	game.inventory_ui.show_items(Session.state.get("inventory", []))
	await shot("08_inventory")
	game.inventory_ui.close()

	# --- The library --------------------------------------------------
	await use("door_library_door", Vector3(2.0, 0, 0))
	await wait(1.6)
	await enter("library", Vector3(-18.5, 0.1, -10), Vector3(-24, 1.2, -11))
	await wait(2.5)
	await shot("09_library")
	if await talk("elowen", Vector3(-18.5, 0.1, -10)):
		await converse("elowen", [
			"Greetings, Archivist. How should the three braziers be lit?",
			"I need to open the reliquary. In what order do the braziers burn?",
			"Please share the Vigil Verse with me so I can light the braziers."],
			func() -> bool: return flag("knows_brazier_order"), "10_dialogue_elowen")
		await leave_dialogue()
	if not flag("knows_brazier_order"):
		await use("book_vigil_verse", Vector3(0, 0, 1.6))
		game.book_ui.close()
	await use("book_hollow_night", Vector3(0, 0, 1.6))
	await shot("11_book")
	game.book_ui.close()
	for bid in ["sun", "moon", "star"]:
		var offsets := {"sun": Vector3(0, 0, 1.4), "moon": Vector3(0, 0, -1.4), "star": Vector3(0, 0, 1.6)}
		await use("brazier_" + bid, offsets[bid])
		await wait(0.6)
	await go_to(Vector3(-24, 0.1, -7.5), Vector3(-24, 1.2, -11))
	await wait(1.8)
	await shot("12_braziers_reliquary")
	await use("reliquary", Vector3(0, 0, 1.8))
	game.journal_ui.show_journal(Session.state)
	await shot("13_journal")
	game.journal_ui.close()

	# --- The crypt ------------------------------------------------------
	await enter("courtyard", Vector3(-13.0, 0.1, -10), Vector3(16, 1.5, -10))
	await use("door_crypt_seal", Vector3(-2.0, 0, 0))
	await wait(2.4)
	await enter("crypt", Vector3(19.0, 0.1, -10), Vector3(27, 1.5, -10))
	await wait(2.5)
	await shot("14_crypt_shadow")
	# The Shadow can be talked to or fought, so a left click asks (the Talk/Attack menu). Both routes choose
	# Attack: the combat route fights on with clicks; the peaceful route lands one blow and then talks with [E],
	# which shows that a blow does not close the way to peace.
	var shadow: NPC = game.refs["npc_shadow"]
	await go_to(Vector3(19.5, 0.1, -10), shadow.global_position + Vector3(0, 1.0, 0))
	await wait_until(func() -> bool: return not game.action_in_flight and game.nav_synced() and game.region_request == "", 10.0)
	game.test_pointer = screen_pos(shadow)  # the hover highlight, without moving the user's real cursor
	await wait(0.3)
	await shot("15a_hover_shadow")
	game.test_pointer = null
	click_at(screen_pos(shadow))
	if await wait_until(func() -> bool: return game.choice_menu.visible, 2.0):
		await shot("15b_talk_or_attack")
		click_at(game.choice_menu.attack_button.get_global_rect().get_center())
	else:
		_fail("a click on the Shadow did not open the Talk/Attack menu (click: %s)" % game.last_click)
		game.attack_npc(shadow)
	await wait(0.1)
	_log("chose Attack: %s from %.1f m" % [game.last_attack, game.player.global_position.distance_to(shadow.global_position)])
	if not await wait_until(func() -> bool: return game.attack_requests >= 1 and not game.action_in_flight, 15.0):
		_fail("the first blow was not struck (attack: %s, walk: %s)" % [game.last_attack, game.last_walk_result])
	await shot("15c_combat_hit")
	_log("first blow: shadow_hp=%s health=%s" % [Session.state.get("shadow_hp"), Session.state.get("health")])
	if route == "combat":
		var clicks := 0
		while Session.state.get("ending") == null and not game.ending_shown and clicks < 12:
			await wait_until(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty() and not game.action_in_flight, 5.0)
			var sent: int = game.attack_requests
			click_at(screen_pos(shadow))
			clicks += 1
			await wait_until(func() -> bool: return game.attack_requests > sent or game.swing.is_empty() and game.last_attack != "attack", 3.0)
			await wait_until(func() -> bool: return not game.action_in_flight, 10.0)
			_log("click %d on the Shadow: %s, shadow_hp=%s health=%s" % [clicks, game.last_attack, Session.state.get("shadow_hp"), Session.state.get("health")])
			await wait(0.3)
	else:
		await wait(1.2)  # the Shadow's counter-attack plays out
		game.last_talk_request = ""
		await press_key(KEY_E)
		if not await wait_until(func() -> bool: return game.dialogue.visible, 15.0):
			_fail("[E] did not start a conversation with the Shadow after the blow (talk request: %s)" % game.last_talk_request)
		else:
			_log("[E] after the blow: conversation with the Shadow open (shadow_hp=%s)" % Session.state.get("shadow_hp"))
			await converse("shadow", [
				"Warden Corvin, I know who you were. I bring the Rune of Dawn. Your vigil is over; please rest in peace.",
				"I offer you the Rune of Dawn, in peace. Let the morning come at last, Corvin.",
				"I do not want to fight. Take this rune of dawn and be at peace."],
				func() -> bool: return Session.state.get("ending") != null, "16_dialogue_shadow")

	# --- Ending ---------------------------------------------------------
	if await wait_until(func() -> bool: return game.ending_ui.visible, 20.0):
		await wait_until(func() -> bool: return game.ending_ui.source.text != "", 90.0)
		await wait(1.5)
		await shot("17_ending")
		_log("ending: %s | epilogue: %s | %s" % [Session.state.get("ending"), game.ending_ui.body.text, game.ending_ui.source.text])
	else:
		_fail("no ending reached")
	_finish()


func _finish() -> void:
	var ending := str(Session.state.get("ending"))
	_log("AUTOPLAY_RESULT ending=%s failures=%d" % [ending, failures.size()])
	var f := FileAccess.open(shots_dir.path_join("autoplay_log_%s.txt" % route), FileAccess.WRITE)
	if f:
		f.store_string("\n".join(log_lines) + "\n")
		f.close()
	if "--quit-after" in OS.get_cmdline_user_args():
		var expected := "combat_victory" if route == "combat" else "peaceful_victory"
		Backend.shutdown()
		get_tree().quit(0 if ending == expected and failures.is_empty() else 1)
