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
const PICK_DISTANCE := 60.0
const NAV_SYNC_FRAMES := 20   # physics frames until a rebaked navigation mesh is used by path queries

## Set before adding to the tree to build the world without contacting the backend (client tests).
var test_mode: bool = false
var last_talk_request: String = ""   # test mode records talk requests instead of sending them
var test_pointer: Variant = null     # tests: a Vector2 used instead of the mouse position for hovering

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
var dialogue_seq: int = 0           # counts conversations; a reply from an earlier one is not shown in this one
var action_in_flight: bool = false
var attack_cooldown: float = 0.0
var ending_shown: bool = false
var last_dialogue: Dictionary = {}
var _return_to_pause: bool = false
var autoplay: bool = false  # automated playthrough
var _time: float = 0.0
# Mouse selection and click-to-walk
var nav_region: NavigationRegion3D
var _nav_dirty: bool = false
var _nav_baked_frame: int = -1000
var hovered_npc: NPC = null
var walk_target: NPC = null         # the character the player is walking to after a click
var _queued_click: NPC = null       # a click that arrived while the navigation mesh was being rebuilt
var last_click: String = ""         # talk | walk | unreachable | unavailable | busy | queued
var last_walk_result: String = ""   # arrived | cancelled | stuck | end


func _ready() -> void:
	if DisplayServer.get_name() != "headless":
		Input.set_default_cursor_shape(Input.CURSOR_ARROW)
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
	player.path_finished.connect(_on_path_finished)
	nav_region = NavigationRegion3D.new()
	nav_region.name = "Navigation"
	add_child(nav_region)
	bake_navigation()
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
	elif "--input-test" in OS.get_cmdline_user_args() and ResourceLoader.exists("res://tests/input_test.gd"):
		var tester := Node.new()  # windowed input test (development builds only; tests/ is not exported)
		tester.set_script(load("res://tests/input_test.gd"))
		tester.set("game", self)
		add_child(tester)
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
		_post_new_game()


func _post_new_game() -> void:
	Backend.post("/new_game", {"player_name": Session.player_name}, _on_new_game)


func _on_new_game(ok: bool, data: Dictionary) -> void:
	if not ok:
		_on_backend_failed(str(data.get("message", "Could not start a new game.")))
		return
	_start_with(data.get("state", {}), refs["spawn"], 0.0)
	if str(data.get("name_problem", "")) != "":
		hud.toast(str(data.get("name_message", "That name cannot be used.")) + " You will be called %s." % player_name(), UITheme.DANGER, 7.0)
	else:
		hud.toast("Welcome to Castle Morvane, %s." % player_name(), UITheme.GOLD, 4.0)
	hud.toast("Objective: " + str(Session.state.get("objective", "")), UITheme.GOLD, 6.0)
	_narrate_area(current_region)


func player_name() -> String:
	return str(Session.state.get("player_name", "Traveler"))


func _on_loaded(ok: bool, data: Dictionary) -> void:
	Session.start_mode = "new"
	if not ok:
		hud.toast("Could not load that save: " + str(data.get("message", "")), UITheme.DANGER, 7.0)
		_post_new_game()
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
	_nav_dirty = true  # walking paths must follow the doors the backend has opened, and only those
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
	if _nav_dirty:
		bake_navigation()
	if _queued_click != null and nav_synced():
		var queued := _queued_click
		_queued_click = null
		click_npc(queued)
	_update_targets()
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


## Keyboard target ([E]: the nearest usable thing in reach, never a character behind a wall),
## mouse hover (the character under the cursor) and the prompt line. Runs in the physics step
## because it casts rays.
func _update_targets() -> void:
	nearest = null
	var can_act := started and not ending_shown and not _ui_open()
	if can_act:
		var best := INF
		for it: Interactable in refs["interactables"]:
			if not it.enabled:
				continue
			var d := it.global_position.distance_to(player.global_position + Vector3(0, 1.0, 0))
			if d < it.radius and d < best:
				if it.kind == "npc" and not has_line_of_sight(refs["npc_" + str(it.data["npc"])]):
					continue
				best = d
				nearest = it
	var hover: NPC = null
	if can_act and not player.camera_dragging and (test_pointer != null or Input.mouse_mode == Input.MOUSE_MODE_VISIBLE):
		hover = pick_npc_at(test_pointer if test_pointer != null else get_viewport().get_mouse_position())
	set_hovered(hover)
	if started:
		hud.set_prompt(_prompt_text() if can_act else "")


func _prompt_text() -> String:
	if walk_target != null:
		return "Walking to %s  -  move to take control" % walk_target.display_name
	if nearest != null:
		if hovered_npc != null and nearest.id == "npc_" + hovered_npc.npc_id:
			return "[E] or click  " + nearest.prompt
		return "[E]  " + nearest.prompt
	if hovered_npc != null:
		return "[Click]  Walk to %s and talk" % hovered_npc.display_name
	return ""


# ------------------------------------------------- navigation and selection
## Builds the walkable area from the static colliders, including closed doors, so a click-to-walk
## path never leads through a door the backend has not opened. Rebuilt whenever a door changes.
func bake_navigation() -> void:
	var nm := NavigationMesh.new()
	nm.agent_radius = 0.5
	nm.agent_height = 1.75
	nm.agent_max_climb = 0.25
	nm.cell_size = 0.25
	nm.cell_height = 0.25
	nm.geometry_parsed_geometry_type = NavigationMesh.PARSED_GEOMETRY_STATIC_COLLIDERS
	nm.geometry_collision_mask = 1
	var source := NavigationMeshSourceGeometryData3D.new()
	NavigationServer3D.parse_source_geometry_data(nm, source, self)
	NavigationServer3D.bake_from_source_geometry_data(nm, source)
	nav_region.navigation_mesh = nm
	_nav_baked_frame = Engine.get_physics_frames()
	_nav_dirty = false


func nav_synced() -> bool:
	return not _nav_dirty and Engine.get_physics_frames() - _nav_baked_frame > NAV_SYNC_FRAMES


func npc_interactable(npc_id: String) -> Interactable:
	for it: Interactable in refs["interactables"]:
		if it.kind == "npc" and it.data.get("npc") == npc_id:
			return it
	return null


func npc_available(npc: NPC) -> bool:
	var it := npc_interactable(npc.npc_id)
	return npc.visible and it != null and it.enabled


## The character under a screen position, or null. Walls and closed doors stop the ray first.
func pick_npc_at(screen_pos: Vector2) -> NPC:
	var cam := player.camera
	var from := cam.project_ray_origin(screen_pos)
	var to := from + cam.project_ray_normal(screen_pos) * PICK_DISTANCE
	var hit := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(from, to, 1, [player.get_rid()]))
	if hit.is_empty() or hit["collider"] == null or not (hit["collider"] as Object).has_meta("npc_id"):
		return null
	var npc: NPC = refs.get("npc_" + str((hit["collider"] as Object).get_meta("npc_id")))
	return npc if npc != null and npc_available(npc) else null


func has_line_of_sight(npc: NPC) -> bool:
	var from := player.global_position + Vector3(0, 1.5, 0)
	var to := npc.global_position + Vector3(0, npc.head_height * 0.85, 0)
	var q := PhysicsRayQueryParameters3D.create(from, to, 1, [player.get_rid(), npc.body.get_rid()])
	return get_world_3d().direct_space_state.intersect_ray(q).is_empty()


func npc_in_talk_range(npc: NPC) -> bool:
	var it := npc_interactable(npc.npc_id)
	if it == null or it.global_position.distance_to(player.global_position + Vector3(0, 1.0, 0)) >= it.radius:
		return false
	return has_line_of_sight(npc)


## A walking path that ends within talking range of the character, or an empty array when the
## character cannot be reached through the doors that are open now.
func path_to_npc(npc: NPC) -> PackedVector3Array:
	var map := get_world_3d().navigation_map
	var target := npc.global_position
	var reach := npc_interactable(npc.npc_id).radius - 0.4
	var me := player.global_position
	var path := NavigationServer3D.map_get_path(map, me, target, true)
	if _flat_distance(path, -1, target) <= reach:
		return path
	# On a prop the player can jump onto (a table, a tomb), the nearest navmesh island is its top and the path
	# cannot leave it (found in review). Plan from the character back towards the player instead: that path ends on
	# the floor beside the prop, and the player steps down to it. Only when the player stands clearly above that
	# end and right next to it, so a path can never start on the far side of a wall or a closed door.
	var back := NavigationServer3D.map_get_path(map, target, me, true)
	if back.is_empty() or _flat_distance(back, 0, target) > reach:
		return PackedVector3Array()
	var foot := back[back.size() - 1]
	if me.y - foot.y < 0.4 or Vector2(me.x, me.z).distance_to(Vector2(foot.x, foot.z)) > 2.0:
		return PackedVector3Array()
	back.reverse()
	return back


## Horizontal distance from `point` to path[index] (index -1 = the last point); INF for an empty path.
static func _flat_distance(path: PackedVector3Array, index: int, point: Vector3) -> float:
	if path.is_empty():
		return INF
	var q := path[index if index >= 0 else path.size() - 1]
	return Vector2(q.x, q.z).distance_to(Vector2(point.x, point.z))


func set_hovered(npc: NPC) -> void:
	if npc == hovered_npc:
		return
	if hovered_npc != null and is_instance_valid(hovered_npc):
		hovered_npc.set_highlight(false)
	hovered_npc = npc
	if npc != null:
		npc.set_highlight(true)
	if DisplayServer.get_name() != "headless":
		Input.set_default_cursor_shape(Input.CURSOR_POINTING_HAND if npc != null else Input.CURSOR_ARROW)


## Left click on a character: talk if in reach, otherwise walk there along the navigation mesh and
## talk on arrival. Moving by hand cancels the walk (player.gd).
func click_npc(npc: NPC) -> String:
	last_click = _click_npc(npc)
	return last_click


func _click_npc(npc: NPC) -> String:
	if not started or ending_shown or _ui_open() or action_in_flight or player.dead:
		return "busy"
	if not npc_available(npc):
		hud.toast("%s will not speak now." % npc.display_name, UITheme.DIM, 2.5)
		return "unavailable"
	walk_target = null
	player.stop_path("cancelled")
	if npc_in_talk_range(npc):
		player.look_at_point(npc.global_position)
		_start_talk(npc.npc_id)
		return "talk"
	if not nav_synced():
		_queued_click = npc
		return "queued"
	var path := path_to_npc(npc)
	if path.is_empty():
		hud.toast("There is no open way to %s from here." % npc.display_name, UITheme.DANGER, 3.0)
		return "unreachable"
	walk_target = npc
	player.follow_path(path, func() -> bool: return npc_in_talk_range(npc))
	return "walk"


func _on_path_finished(reason: String) -> void:
	last_walk_result = reason
	var npc := walk_target
	walk_target = null
	if npc == null:
		return
	match reason:
		"arrived":
			if npc_in_talk_range(npc) and started and not ending_shown and not _ui_open() and not action_in_flight:
				player.look_at_point(npc.global_position)
				_start_talk(npc.npc_id)
		"stuck", "end":
			hud.toast("You could not reach %s." % npc.display_name, UITheme.DANGER, 2.5)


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


func _ui_open() -> bool:
	for c: Control in [dialogue, inventory_ui, journal_ui, book_ui, slots_ui, settings_ui, pause_menu, ending_ui, message_ui]:
		if c.visible:
			return true
	return false


## The cursor stays visible during play (to point at characters); holding the right mouse button
## captures it while the camera turns (player.gd). Any open panel locks movement.
func _update_controls() -> void:
	var locked := _ui_open() or not started or ending_shown
	if locked:
		# The paused tree does not run the player's physics step, which is where a path is normally cancelled,
		# so stop it here (found in review: after Resume the player kept walking without starting the talk).
		if walk_target != null or player.is_following_path():
			player.stop_path("cancelled")
		walk_target = null
		_queued_click = null
		set_hovered(null)
	player.controls_locked = locked
	if DisplayServer.get_name() != "headless" and not player.camera_dragging and Input.mouse_mode != Input.MOUSE_MODE_VISIBLE:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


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
	elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		var npc := pick_npc_at(event.position)
		if npc != null:
			get_viewport().set_input_as_handled()
			click_npc(npc)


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
			# The backend refused the move (e.g. a locked door): put the player back, and end any walk to a
			# character, which would otherwise lead straight back across the border (found in review).
			player.global_position = last_safe_position
			player.velocity = Vector3.ZERO
			if player.is_following_path():
				player.stop_path("refused")
			walk_target = null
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
	walk_target = null
	player.stop_path("cancelled")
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
	last_talk_request = npc_id
	if test_mode:
		return
	action_in_flight = true
	Backend.post("/talk", {"npc": npc_id}, func(ok: bool, data: Dictionary) -> void:
		action_in_flight = false
		if not ok:
			hud.toast(str(data.get("message", "They do not answer.")), UITheme.DANGER)
			return
		open_dialogue(npc_id, data)
		apply_state(data.get("state", {}))
		_update_controls())


## Shows the conversation panel for a /talk reply (also used directly by the client tests).
func open_dialogue(npc_id: String, data: Dictionary) -> void:
	dialogue_seq += 1
	talking_npc = refs.get("npc_" + npc_id)
	talking_npc.talking = true
	talking_npc.face_point(player.global_position)
	face_camera_to(talking_npc.global_position)
	player.look_at_point(talking_npc.global_position)
	hud.narration_label.visible = false  # never show narration through the dialogue panel
	dialogue.open(str(data.get("npc_name", talking_npc.display_name)), str(data.get("npc_title", "")), data.get("history", []),
		NPC_QUICK.get(npc_id, []), talking_npc, player_name())
	dialogue.add_npc_line(str(data.get("line", "")))
	dialogue.set_source(Backend.status_text() + "   |   Enter or Send to speak, Esc or Close to leave")
	_update_controls()


func _on_dialogue_send(text: String) -> void:
	if talking_npc == null or test_mode:
		dialogue.reply_received()
		return
	var npc_id := talking_npc.npc_id
	var conversation := dialogue_seq
	Backend.post("/dialogue", {"npc": npc_id, "text": text}, func(ok: bool, data: Dictionary) -> void:
		_on_dialogue_reply(ok, data, conversation), 90.0)


## `conversation` is the dialogue_seq the line was sent in. A reply that arrives after that panel was closed
## (or another character's panel opened) only updates the game state; it is not shown under the wrong name
## and does not unlock the input of the new conversation (found in review).
func _on_dialogue_reply(ok: bool, data: Dictionary, conversation: int = -1) -> void:
	if conversation != -1 and conversation != dialogue_seq:
		if ok:
			apply_state(data.get("state", {}))
			if data.get("event") != null:
				hud.toast(str(data["event"]), UITheme.GOLD, 6.0)
		return
	dialogue.reply_received()
	if not ok:
		dialogue.add_event(str(data.get("message", "No answer came.")))
		return
	last_dialogue = data
	hud.show_debug(data)
	var d: Dictionary = data.get("diagnostics", {})
	var tag := "local AI" if bool(data.get("used_model", false)) else "scripted"
	if bool(data.get("used_model", false)) and str(d.get("prompt", "")).begins_with("npc_action_followup"):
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
	dialogue_seq += 1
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
				shadow.tag.visible = false  # its name floated over the ending title (final combat run)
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
	hud.narration_label.visible = false  # an area narration showed under the ending panel (final combat run)
	var s: Dictionary = Session.state
	ending_ui.show_ending(ending, "Turns taken: %d    Health: %d / %d" % [int(s.get("turn", 0)), int(s.get("health", 0)), int(s.get("max_health", 100))], player_name())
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
	set_hovered(null)  # the cursor shape is global and would survive the scene reload (found in review)
	get_tree().paused = false
	Session.start_mode = "load"
	Session.load_slot = slot
	get_tree().reload_current_scene()


func _go_to_menu() -> void:
	set_hovered(null)
	get_tree().paused = false
	get_tree().change_scene_to_file("res://scenes/main_menu.tscn")
