extends Node3D
## Gameplay orchestration. Builds the castle, turns player input into *requests*
## to the authoritative backend, and mirrors the returned state into visuals and
## UI. This script never changes game state itself: doors open, items appear and
## endings trigger only after the backend has validated and applied an action.

const NPC_QUICK := {
	"aldric": ["Greetings, Sir Aldric.", "What happened to this castle?", "Can you open the gate for me?"],
	"tomas": ["Hello there, old man.", "Have you seen a key anywhere?", "Tell me about the courtyard."],
	"elowen": ["Greetings, Archivist.", "What are the braziers for?", "What was the Hollow Night?"],
	"shadow": ["Who are you?", "I come in peace.", "What do you want from me?"],
}
const SPAWNS := {
	"castle_gate": Vector3(0, 0.1, 20), "courtyard": Vector3(0, 0.1, 4),
	"library": Vector3(-19.5, 0.1, -10), "crypt": Vector3(19.5, 0.1, -10),
}
const DOOR_FLAGS := {"courtyard_gate": "gate_open", "library_door": "library_open", "crypt_seal": "crypt_open"}

## Set before adding to the tree to build the world without contacting the backend (client tests).
var test_mode: bool = false

var builder: CastleBuilder
var refs: Dictionary = {}
var player: Player
var ui: CanvasLayer
var hud: HUD
var dialogue: DialogueUI
var inventory_ui: InventoryUI
var journal_ui: JournalUI
var book_ui: BookUI
var slots_ui: SlotsUI
var settings_ui: SettingsUI
var pause_menu: PauseMenu
var ending_ui: EndingUI
var message_ui: OverlayPanel

var started: bool = false
var current_region: String = ""
var region_request: String = ""
var last_safe_position: Vector3 = Vector3.ZERO
var nearest: Interactable = null
var talking_npc: NPC = null
var action_in_flight: bool = false
var attack_cooldown: float = 0.0
var ending_shown: bool = false
var last_dialogue: Dictionary = {}
var _return_to_pause: bool = false
var autoplay: bool = false  # automated playthrough: never capture the user's mouse
var _time: float = 0.0


func _ready() -> void:
	builder = CastleBuilder.new()
	refs = builder.build(self)
	for it in refs["interactables"]:
		add_child(it)
	player = Player.new()
	add_child(player)
	player.global_position = refs["spawn"]
	player.face_direction(0.0)
	player.controls_locked = true
	last_safe_position = player.global_position
	player.interact_pressed.connect(_on_interact)
	player.attack_pressed.connect(_on_attack)
	_build_ui()
	Backend.status_changed.connect(func(_info: Dictionary) -> void: hud.set_ai_status(Backend.status_text()))
	Backend.backend_failed.connect(_on_backend_failed)
	hud.set_ai_status(Backend.status_text())
	hud.debug_label.visible = Settings.show_debug
	if Array(OS.get_cmdline_user_args()).any(func(a: String) -> bool: return a.begins_with("--autoplay")):
		autoplay = true
		var auto := Node.new()
		auto.set_script(load("res://scripts/autoplay.gd"))
		auto.set("game", self)
		add_child(auto)
	if test_mode:
		return
	if Backend.failed:
		_on_backend_failed("The AI backend could not be started.")
	elif Backend.is_ready:
		_begin()
	else:
		Backend.backend_ready.connect(_begin, CONNECT_ONE_SHOT)
		Backend.start_backend()


func _build_ui() -> void:
	ui = CanvasLayer.new()
	ui.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(ui)
	hud = HUD.new()
	ui.add_child(hud)
	dialogue = DialogueUI.new()
	ui.add_child(dialogue)
	dialogue.send_requested.connect(_on_dialogue_send)
	dialogue.closed.connect(_end_talk)
	inventory_ui = InventoryUI.new()
	inventory_ui.use_item.connect(func(_id: String) -> void:
		inventory_ui.close()
		_do_action("drink_potion", {}))
	journal_ui = JournalUI.new()
	book_ui = BookUI.new()
	slots_ui = SlotsUI.new()
	slots_ui.slot_chosen.connect(_on_slot_chosen)
	settings_ui = SettingsUI.new()
	pause_menu = PauseMenu.new()
	pause_menu.action.connect(_on_pause_action)
	pause_menu.closed.connect(_on_pause_closed)
	message_ui = OverlayPanel.new()
	for panel in [inventory_ui, journal_ui, book_ui, slots_ui, settings_ui, message_ui]:
		ui.add_child(panel)
		panel.closed.connect(_on_panel_closed)
	ui.add_child(pause_menu)
	ending_ui = EndingUI.new()
	ending_ui.to_menu.connect(_go_to_menu)
	ending_ui.load_requested.connect(func() -> void: slots_ui.show_slots("load"))
	ui.add_child(ending_ui)
	ui.move_child(slots_ui, -1)


# ------------------------------------------------------------------ startup
func _begin() -> void:
	hud.set_ai_status(Backend.status_text())
	Backend.post("/settings", {"use_llm": Settings.ai_enabled}, func(_ok: bool, _d: Dictionary) -> void: pass)
	if Session.start_mode == "load" and Session.load_slot != "":
		Backend.post("/load", {"slot": Session.load_slot}, _on_loaded)
	else:
		Backend.post("/new_game", {}, _on_new_game)


func _on_new_game(ok: bool, data: Dictionary) -> void:
	if not ok:
		_on_backend_failed(str(data.get("message", "Could not start a new game.")))
		return
	_start_with(data.get("state", {}), refs["spawn"], 0.0)
	hud.toast("Objective: " + str(Session.state.get("objective", "")), UITheme.GOLD, 6.0)
	_narrate_area(current_region)


func _on_loaded(ok: bool, data: Dictionary) -> void:
	Session.start_mode = "new"
	if not ok:
		hud.toast("Could not load that save: " + str(data.get("message", "")), UITheme.DANGER, 7.0)
		Backend.post("/new_game", {}, _on_new_game)
		return
	var state: Dictionary = data.get("state", {})
	var location := str(state.get("location", "castle_gate"))
	var p: Dictionary = data.get("player", {})
	var pos: Vector3 = SPAWNS.get(location, refs["spawn"])
	var yaw := 0.0
	var saved: Array = p.get("position", [])
	if saved.size() == 3:
		var candidate := Vector3(float(saved[0]), float(saved[1]) + 0.1, float(saved[2]))
		if region_at(candidate) == location:  # never trust a position outside the saved area
			pos = candidate
	var rot: Array = p.get("rotation", [])
	if rot.size() == 3:
		yaw = float(rot[1])
	_start_with(state, pos, yaw)
	hud.toast("Game loaded.", UITheme.GOLD)


func _start_with(state: Dictionary, pos: Vector3, yaw: float) -> void:
	player.global_position = pos
	player.velocity = Vector3.ZERO
	player.face_direction(yaw)
	last_safe_position = pos
	current_region = str(state.get("location", "castle_gate"))
	apply_state(state, false)
	started = true
	_update_controls()


func _on_backend_failed(message: String) -> void:
	message_ui.title.text = "The castle will not wake"
	message_ui.clear_content()
	message_ui.label(message)
	message_ui.label("The game's rules and AI run in a local helper process. It could not be reached, so the game cannot continue. Nothing was sent over the network.", 16, UITheme.DIM)
	message_ui.close_button.text = "Main Menu"
	message_ui.closed.connect(_go_to_menu, CONNECT_ONE_SHOT)
	message_ui.open()
	_update_controls()


# ------------------------------------------------------------- state mirror
func apply_state(state: Dictionary, animate: bool = true) -> void:
	if state.is_empty():
		return
	Session.set_state(state)
	hud.update_state(state)
	_sync_world(state, animate)
	_refresh_interactables(state)
	if state.get("ending") != null and not ending_shown:
		_on_ending(str(state["ending"]))


func _sync_world(state: Dictionary, animate: bool) -> void:
	var flags: Dictionary = state.get("flags", {})
	for door_id in DOOR_FLAGS:
		_set_door(door_id, bool(flags.get(DOOR_FLAGS[door_id], false)), animate)
	var lid: Node3D = refs.get("chest_lid")
	if lid and bool(flags.get("chest_opened", false)) and not lid.has_meta("open"):
		lid.set_meta("open", true)
		_tween(lid, "rotation_degrees:x", -70.0, animate, 0.8)
	var searched := bool(flags.get("fountain_searched", false))
	(refs["fountain_key"] as Node3D).visible = not searched
	(refs["fountain_glint"] as Node3D).visible = not searched
	var reliquary_open := bool(flags.get("reliquary_open", false))
	var lit: Array = state.get("braziers_lit", [])
	for bid in refs["braziers"]:
		var on: bool = reliquary_open or bid in lit
		var b: Dictionary = refs["braziers"][bid]
		(b["flame"] as Node3D).visible = on
		(b["light"] as Node3D).visible = on
	var rlid: Node3D = refs["reliquary_lid"]
	if reliquary_open and not rlid.has_meta("open"):
		rlid.set_meta("open", true)
		_tween(rlid, "position:x", 1.25, animate, 1.6)
		_tween(rlid, "rotation_degrees:z", -12.0, animate, 1.6)
	(refs["rune"] as Node3D).visible = reliquary_open and not bool(flags.get("rune_taken", false))


func _set_door(door_id: String, open: bool, animate: bool) -> void:
	var d: Dictionary = refs.get("door_" + door_id, {})
	if d.is_empty() or bool(d.get("open", false)) == open:
		return
	d["open"] = open
	var blocker: StaticBody3D = d["blocker"]
	blocker.collision_layer = 0 if open else 1
	var vis: Node3D = d.get("visual")
	if vis == null:
		return
	match door_id:
		"courtyard_gate":
			_tween(vis, "position:y", 2.6 if open else 0.0, animate, 2.0)
		"library_door":
			_tween(vis, "rotation_degrees:y", -105.0 if open else 0.0, animate, 1.4)
		"crypt_seal":
			_tween(vis, "position:y", -2.9 if open else 0.0, animate, 2.2)
			var l: OmniLight3D = d.get("light")
			if l:
				_tween(l, "light_energy", 0.0 if open else 1.5, animate, 2.2)


func _tween(obj: Object, prop: String, value: Variant, animate: bool, seconds: float) -> void:
	if animate:
		create_tween().tween_property(obj, prop, value, seconds).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	else:
		obj.set_indexed(prop, value)


func _refresh_interactables(state: Dictionary) -> void:
	var flags: Dictionary = state.get("flags", {})
	var lit: Array = state.get("braziers_lit", [])
	var ended := state.get("ending") != null
	for it: Interactable in refs["interactables"]:
		match it.kind:
			"door":
				it.enabled = not bool(flags.get(DOOR_FLAGS.get(it.data.get("door"), ""), false))
				it.prompt = "Open the " + it.name.trim_prefix("Interact_door_").replace("_", " ")
			"brazier":
				it.enabled = not bool(flags.get("reliquary_open", false)) and not (it.data.get("brazier") in lit)
			"npc":
				it.enabled = not ended and (it.data.get("npc") != "shadow" or int(state.get("shadow_hp", 0)) > 0)
		match it.id:
			"chest":
				it.enabled = not bool(flags.get("chest_opened", false))
				it.prompt = "Open the old chest"
			"fountain":
				it.enabled = not bool(flags.get("fountain_searched", false))
				it.prompt = "Search the broken fountain"
			"reliquary":
				it.enabled = not bool(flags.get("rune_taken", false))
				it.prompt = "Take the glowing rune" if bool(flags.get("reliquary_open", false)) else "Examine the stone reliquary"
			"door_courtyard_gate":
				it.prompt = "Unlock the portcullis"
			"door_library_door":
				it.prompt = "Unlock the library door"
			"door_crypt_seal":
				it.prompt = "Touch the sun-marked seal"


# ------------------------------------------------------------- frame logic
func _physics_process(_delta: float) -> void:
	if not started or ending_shown:
		return
	if player.global_position.y < -6.0:
		player.global_position = last_safe_position
		player.velocity = Vector3.ZERO
	var r := region_at(player.global_position)
	if r == current_region:
		last_safe_position = player.global_position
	elif r != "" and region_request == "":
		_request_enter(r)


func region_at(p: Vector3) -> String:
	for r in builder.regions:
		var rect: Rect2 = builder.regions[r]
		if rect.grow(-0.6).has_point(Vector2(p.x, p.z)):
			return r
	return ""


func _process(delta: float) -> void:
	_time += delta
	attack_cooldown = maxf(0.0, attack_cooldown - delta)
	var rune: Node3D = refs.get("rune")
	if rune and rune.visible:
		rune.rotation.y += delta * 1.2
		rune.position.y = 1.75 + sin(_time * 2.0) * 0.08
	if not started:
		return
	nearest = null
	if not _ui_open() and not ending_shown:
		var best := INF
		for it: Interactable in refs["interactables"]:
			if not it.enabled:
				continue
			var d := it.global_position.distance_to(player.global_position + Vector3(0, 1.0, 0))
			if d < it.radius and d < best:
				best = d
				nearest = it
	hud.set_prompt("[E]  " + nearest.prompt if nearest else "")


func _ui_open() -> bool:
	for c: Control in [dialogue, inventory_ui, journal_ui, book_ui, slots_ui, settings_ui, pause_menu, ending_ui, message_ui]:
		if c.visible:
			return true
	return false


func _update_controls() -> void:
	var locked := _ui_open() or not started or ending_shown
	player.controls_locked = locked
	var want := Input.MOUSE_MODE_VISIBLE if locked else Input.MOUSE_MODE_CAPTURED
	if autoplay:
		want = Input.MOUSE_MODE_VISIBLE
	if DisplayServer.get_name() != "headless" and Input.mouse_mode != want:
		Input.mouse_mode = want


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		if not _ui_open() and started and not ending_shown:
			_open_pause()
		return
	if not started or ending_shown:
		return
	if event.is_action_pressed("inventory"):
		if inventory_ui.visible:
			inventory_ui.close()
		elif not _ui_open():
			inventory_ui.show_items(Session.state.get("inventory", []))
			_update_controls()
	elif event.is_action_pressed("journal"):
		if journal_ui.visible:
			journal_ui.close()
		elif not _ui_open():
			journal_ui.show_journal(Session.state)
			_update_controls()
	elif _ui_open():
		return
	elif event.is_action_pressed("drink_potion"):
		_do_action("drink_potion", {})
	elif event.is_action_pressed("toggle_debug"):
		Settings.show_debug = not Settings.show_debug
		hud.debug_label.visible = Settings.show_debug
		hud.show_debug(last_dialogue)
	elif event.is_action_pressed("quick_save"):
		_save("slot1", false)
	elif event.is_action_pressed("quick_load"):
		_load("slot1")
	elif event is InputEventMouseButton and event.pressed and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		_update_controls()


func _on_panel_closed() -> void:
	if _return_to_pause:
		_return_to_pause = false
		pause_menu.open()
	_update_controls()


# ---------------------------------------------------------------- movement
func _request_enter(area: String) -> void:
	region_request = area
	Backend.post("/action", {"action": "enter_area", "args": {"area": area}}, func(ok: bool, data: Dictionary) -> void:
		region_request = ""
		if ok or data.get("reason") == "already_done":
			current_region = area
			apply_state(data.get("state", {}))
			hud.toast(str(data.get("message", "")), UITheme.GOLD, 3.0)
			var effects: Dictionary = data.get("effects", {})
			if bool(effects.get("first_visit", false)):
				_narrate_area(area)
			_save("autosave", true)
		else:
			# The backend refused the move (e.g. a locked door): put the player back.
			player.global_position = last_safe_position
			player.velocity = Vector3.ZERO
			hud.toast(str(data.get("message", "You cannot go that way.")), UITheme.DANGER)
			apply_state(data.get("state", {})))


func _narrate_area(area: String) -> void:
	Backend.post("/narrate", {"kind": "area", "location": area}, func(ok: bool, data: Dictionary) -> void:
		if ok and str(data.get("text", "")) != "":
			hud.narrate(str(data["text"]), 12.0), 20.0)


func face_camera_to(point: Vector3) -> void:
	var d := point - player.global_position
	player.face_direction(atan2(-d.x, -d.z))


# -------------------------------------------------------------- interaction
func _on_interact() -> void:
	if not started or ending_shown or _ui_open() or nearest == null or action_in_flight:
		return
	var it := nearest
	player.look_at_point(it.global_position)
	match it.kind:
		"npc":
			_start_talk(str(it.data["npc"]))
			return
		"door":
			_do_action("open_door", {"door": it.data["door"]})
		"book":
			_do_action("read_book", {"book": it.data["book"]})
		"brazier":
			_do_action("light_brazier", {"brazier": it.data["brazier"]})
		_:
			match it.id:
				"chest":
					_do_action("open_chest", {})
				"fountain":
					_do_action("search_fountain", {})
				"reliquary":
					_do_action("take_rune", {})
	player.visual.play_once("Interact")


func _do_action(action: String, args: Dictionary) -> void:
	if action_in_flight:
		return
	action_in_flight = true
	Backend.post("/action", {"action": action, "args": args}, func(ok: bool, data: Dictionary) -> void:
		action_in_flight = false
		_on_action_result(action, ok, data))


func _on_action_result(action: String, ok: bool, data: Dictionary) -> void:
	apply_state(data.get("state", {}))
	var effects: Dictionary = data.get("effects", {}) if data.get("effects") is Dictionary else {}
	hud.toast(str(data.get("message", "")), UITheme.PARCHMENT if ok else UITheme.DANGER)
	if not ok:
		return
	for item_id in effects.get("items_added", []):
		hud.toast("Obtained: " + _item_name(str(item_id)), UITheme.GOLD, 5.0)
	match action:
		"read_book":
			book_ui.show_book(str(effects.get("title", "")), str(effects.get("text", "")))
			_update_controls()
		"light_brazier":
			if effects.get("puzzle") == "reset":
				_flash_braziers()
		"drink_potion":
			player.visual.play_once("Use_Item")
		"fight_shadow":
			_combat_visuals(int(effects.get("health_delta", 0)))


func _item_name(item_id: String) -> String:
	for item in Session.state.get("inventory", []):
		if item.get("id") == item_id:
			return str(item.get("name", item_id))
	return item_id.replace("_", " ").capitalize()


func _flash_braziers() -> void:
	for bid in refs["braziers"]:
		var b: Dictionary = refs["braziers"][bid]
		var flame: Node3D = b["flame"]
		flame.visible = true
		var tw := create_tween()
		tw.tween_interval(0.35)
		tw.tween_callback(func() -> void: flame.visible = false)


# ------------------------------------------------------------------ combat
func _on_attack() -> void:
	if not started or ending_shown or _ui_open() or attack_cooldown > 0.0:
		return
	attack_cooldown = 0.9
	player.visual.play_once("1H_Melee_Attack_Slice_Diagonal")
	var shadow: NPC = refs.get("npc_shadow")
	if current_region != "crypt" or shadow == null or not shadow.visible or action_in_flight:
		return
	if player.global_position.distance_to(shadow.global_position) > 4.5 or int(Session.state.get("shadow_hp", 0)) <= 0:
		hud.toast("Get closer to the Shadow to strike it.", UITheme.DIM, 2.0)
		return
	player.look_at_point(shadow.global_position)
	_do_action("fight_shadow", {})


func _combat_visuals(health_delta: int) -> void:
	var shadow: NPC = refs.get("npc_shadow")
	if shadow == null:
		return
	shadow.visual.play_once("Hit_A", "Idle_Combat")
	if health_delta < 0:
		var tw := create_tween()
		tw.tween_interval(0.45)
		tw.tween_callback(func() -> void:
			shadow.visual.play_once("Spellcast_Shoot", "Idle_Combat")
			player.visual.play_once("Hit_A")
			_shake())


func _shake() -> void:
	var tw := create_tween()
	for i in 6:
		tw.tween_property(player.camera, "h_offset", randf_range(-0.12, 0.12), 0.04)
	tw.tween_property(player.camera, "h_offset", 0.0, 0.05)


# ---------------------------------------------------------------- dialogue
func _start_talk(npc_id: String) -> void:
	action_in_flight = true
	Backend.post("/talk", {"npc": npc_id}, func(ok: bool, data: Dictionary) -> void:
		action_in_flight = false
		if not ok:
			hud.toast(str(data.get("message", "They do not answer.")), UITheme.DANGER)
			return
		talking_npc = refs.get("npc_" + npc_id)
		talking_npc.talking = true
		talking_npc.face_point(player.global_position)
		face_camera_to(talking_npc.global_position)
		player.look_at_point(talking_npc.global_position)
		hud.narration_label.visible = false  # never show narration through the dialogue panel
		dialogue.open(str(data.get("npc_name", "")), str(data.get("npc_title", "")), data.get("history", []), NPC_QUICK.get(npc_id, []))
		dialogue.add_npc_line(str(data.get("line", "")))
		dialogue.set_source(Backend.status_text() + "   |   type anything, Enter to speak, Esc to leave")
		apply_state(data.get("state", {}))
		_update_controls())


func _on_dialogue_send(text: String) -> void:
	if talking_npc == null:
		dialogue.reply_received()
		return
	var npc_id := talking_npc.npc_id
	Backend.post("/dialogue", {"npc": npc_id, "text": text}, func(ok: bool, data: Dictionary) -> void:
		_on_dialogue_reply(ok, data), 90.0)


func _on_dialogue_reply(ok: bool, data: Dictionary) -> void:
	dialogue.reply_received()
	if not ok:
		dialogue.add_event(str(data.get("message", "No answer came.")))
		return
	last_dialogue = data
	hud.show_debug(data)
	var d: Dictionary = data.get("diagnostics", {})
	var tag := "local AI" if bool(data.get("used_model", false)) else "scripted"
	if bool(data.get("used_model", false)) and str(d.get("prompt", "")) == "npc_action_followup.v1":
		tag = "scripted outcome + local AI"  # the first sentence states the outcome from content/action_lines.json
	if dialogue.visible:
		dialogue.add_npc_line(str(data.get("line", "")), tag)
		if data.get("event") != null:
			dialogue.add_event(str(data["event"]))
		dialogue.set_source("intent: %s via %s  |  reply: %s  |  %.1fs" % [data.get("intent", "?"), d.get("intent_route", "?"),
			d.get("gen_route", "?"), float(d.get("total_seconds", 0.0))])
	if data.get("event") != null:
		hud.toast(str(data["event"]), UITheme.GOLD, 6.0)
	if talking_npc:
		talking_npc.gesture()
	apply_state(data.get("state", {}))


func _end_talk() -> void:
	dialogue.visible = false
	hud.narration_label.visible = true
	if talking_npc:
		talking_npc.end_talk()
		talking_npc = null
	_update_controls()


# ------------------------------------------------------------------ endings
func _on_ending(ending: String) -> void:
	ending_shown = true
	_update_controls()
	var shadow: NPC = refs.get("npc_shadow")
	match ending:
		"defeat":
			player.die()
		"combat_victory":
			if shadow:
				shadow.visual.hold("Death_A")
				(shadow.get_meta("smoke") as CPUParticles3D).emitting = false
		"peaceful_victory":
			player.visual.play_once("Cheer")
			if shadow:
				var glow: OmniLight3D = shadow.get_meta("glow")
				var tw := create_tween()
				tw.tween_property(glow, "light_color", Color(1.0, 0.85, 0.5), 1.5)
				tw.parallel().tween_property(glow, "light_energy", 9.0, 1.5)
				tw.tween_property(shadow, "scale", Vector3(0.01, 0.01, 0.01), 1.4)
				tw.tween_callback(func() -> void: shadow.visible = false)
	await get_tree().create_timer(4.0 if dialogue.visible else 2.5).timeout
	if dialogue.visible:
		_end_talk()
	var s: Dictionary = Session.state
	ending_ui.show_ending(ending, "Turns taken: %d    Health: %d / %d" % [int(s.get("turn", 0)), int(s.get("health", 0)), int(s.get("max_health", 100))])
	_update_controls()
	Backend.post("/narrate", {"kind": "epilogue"}, func(ok: bool, data: Dictionary) -> void:
		if ok:
			ending_ui.set_epilogue(str(data.get("text", "")), bool(data.get("used_model", false)))
		else:
			ending_ui.set_epilogue("The tale is told.", false, false), 60.0)


# -------------------------------------------------------- pause, save, load
func _open_pause() -> void:
	get_tree().paused = true
	pause_menu.open()
	_update_controls()


func _on_pause_closed() -> void:
	if not _return_to_pause:
		get_tree().paused = false
	_update_controls()


func _on_pause_action(what: String) -> void:
	match what:
		"save", "load", "journal", "settings":
			_return_to_pause = true
			pause_menu.visible = false
			match what:
				"save":
					slots_ui.show_slots("save")
				"load":
					slots_ui.show_slots("load")
				"journal":
					journal_ui.show_journal(Session.state)
				"settings":
					settings_ui.show_settings()
		"menu":
			_go_to_menu()
		"quit":
			Backend.shutdown()
			get_tree().quit()


func _on_slot_chosen(slot: String, mode: String) -> void:
	if mode == "save":
		_save(slot, false)
	else:
		_load(slot)


func player_record() -> Dictionary:
	var p := player.global_position
	return {"position": [p.x, p.y, p.z], "rotation": [0.0, player.camera_yaw.rotation.y, 0.0]}


func _save(slot: String, silent: bool) -> void:
	if not started or ending_shown:
		if not silent:
			hud.toast("You cannot save now.", UITheme.DANGER)
		return
	Backend.post("/save", {"slot": slot, "player": player_record()}, func(ok: bool, data: Dictionary) -> void:
		if not ok:
			hud.toast("Save failed: " + str(data.get("message", "")), UITheme.DANGER)
		elif not silent:
			hud.toast("Game saved (%s)." % slot.capitalize(), UITheme.GOLD))


func _load(slot: String) -> void:
	get_tree().paused = false
	Session.start_mode = "load"
	Session.load_slot = slot
	get_tree().reload_current_scene()


func _go_to_menu() -> void:
	get_tree().paused = false
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")
