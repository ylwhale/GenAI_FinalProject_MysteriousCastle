extends Node3D
## Gameplay orchestration. Builds the castle, turns player input into *requests*
## to the authoritative backend, and mirrors the returned state into visuals and
## UI. This script never changes game state itself: doors open, items appear and
## endings trigger only after the backend has validated and applied an action.

## Suggested first lines for each character (the dialogue panel's buttons; they fill the text box). These are the
## opening ones; quick_lines() swaps in others as the story moves on (the evidence, the knight's name, the memory).
const NPC_QUICK := {
	"aldric": ["Greetings, Sir Aldric.", "What happened to this castle?", "Can you open the gate for me?"],
	"tomas": ["Hello there, old man.", "Have you seen a key anywhere?", "Tell me about the courtyard."],
	"elowen": ["Greetings, Archivist.", "What are the braziers for?", "What was the Hollow Night?"],
	"shadow": ["Who are you?", "Why do you haunt this castle?", "What do you want from me?"],
	"hollow_knight": ["Who are you, knight?", "What are you guarding?", "Stand aside. The night is over."],
}
## The three foes (SPEC G21): the engine action a blow asks for, where each is fought, whether it can also be
## talked to (then a click asks Talk or Attack until a fight begins), its health fields in the state, and its
## animations. The stone guardians cannot be talked to: the peaceful way past them is the Oath Stone.
const ENEMIES := {
	"shadow": {"action": "fight_shadow", "location": "crypt", "talk": true, "name": "the Shadow",
		"hp": "shadow_hp", "max": "shadow_max_hp", "max_default": 60, "idle": "Idle_Combat", "strike": "Spellcast_Shoot"},
	"hollow_knight": {"action": "fight_hollow_knight", "location": "throne_room", "talk": true, "name": "the Hollow Knight",
		"hp": "knight_hp", "max": "knight_max_hp", "max_default": 60, "idle": "Idle_Combat", "strike": "1H_Melee_Attack_Chop"},
	"guardians": {"action": "fight_guardians", "location": "guardians_hall", "talk": false, "name": "the stone guardians",
		"hp": "guardians_hp", "max": "guardians_max_hp", "max_default": 40, "idle": "2H_Melee_Idle", "strike": "2H_Melee_Attack_Chop"},
}
## The prompts of the doors (and of the trapdoor's lever), by interactable id.
const DOOR_PROMPTS := {"door_courtyard_gate": "Unlock the portcullis", "door_library_door": "Unlock the library door",
	"door_stair_seal": "Touch the sun-marked seal", "door_hidden_door": "Look behind the tapestry",
	"door_chapel_trapdoor": "Open the trapdoor", "trapdoor_lever": "Pull the lever", "door_prison_gate": "Open the prison gate",
	"door_heart_door": "Open the Heart door"}
## Objects whose use is one backend action without arguments (the rest: doors, books, braziers, seals, vials, the Heart).
const OBJECT_ACTIONS := {"chest": "open_chest", "fountain": "search_fountain", "reliquary": "take_rune", "desk": "search_desk",
	"potion_shelf": "search_shelf", "memory_pedestal": "view_memory", "decree_lectern": "take_decree", "oath_stone": "recite_oath",
	"remembrance_altar": "remember_souls"}
## The three reagents of the alchemy lab (content/world.json vials) and the answers at the Seal of Truth (seals.truth.choices).
const VIALS := [["silver", "The silver vial"], ["crimson", "The crimson vial"], ["violet", "The violet vial"]]
const TRUTH_CHOICES := [["corvin", "Warden Corvin"], ["council", "The royal council"], ["aldric", "Sir Aldric"]]
## Seconds each ending's scene runs before the ending screen (E5, E6).
const ENDING_SECONDS := {"peaceful_victory": 4.6, "combat_victory": 4.2, "eternal_guardian": 7.2, "defeat": 2.5}
## Where the player stands when a save has no usable position: one point inside every location (castle_builder.gd
## REGION_TABLE), on its floor (Level I y = 0, Level II y = 9, Level III y = -9).
const SPAWNS := {
	"castle_gate": Vector3(0, 0.1, 20), "barracks": Vector3(-15.5, 0.1, 17), "courtyard": Vector3(0, 0.1, 4),
	"library": Vector3(-19.5, 0.1, -10), "chapel": Vector3(0, 0.1, -22.5), "east_stair": Vector3(14, 0.1, 10),
	"royal_gallery": Vector3(12, 9.1, 0), "royal_hall": Vector3(0, 9.1, 12), "bedchamber": Vector3(-18, 9.1, 14),
	"alchemy_lab": Vector3(-19.5, 9.1, -8), "hall_of_memories": Vector3(19.5, 9.1, -10), "throne_room": Vector3(0, 9.1, -23),
	"hidden_stair": Vector3(14, 9.1, -34), "catacombs": Vector3(-4, -8.9, -24), "lost_souls": Vector3(-6, -8.9, -16),
	"guardians_hall": Vector3(6, -8.9, -16), "crypt": Vector3(4, -8.9, -1.5), "heart_chamber": Vector3(0, -8.9, 14),
}
## The doors of content/world.json (doors.<id>.flag; tests/test_levels.gd checks this table against it). A door's
## leaf follows its flag (_sync_world), and every door that settles makes the navigation mesh be rebuilt.
const DOOR_FLAGS := {"courtyard_gate": "gate_open", "library_door": "library_open", "stair_seal": "stair_open",
	"hidden_door": "hidden_open", "chapel_trapdoor": "shortcut_open", "prison_gate": "prison_open", "heart_door": "heart_open"}
## Paths end on the target's storey: a path end more than this far above or below the target does not count.
const PATH_Y_TOLERANCE := 2.5
## The fall guard: a player outside every region and this far below the floor of the current one has fallen out.
const FALL_DEPTH := 3.0
const PICK_DISTANCE := 60.0
const NAV_SYNC_FRAMES := 20   # physics frames until a rebaked navigation mesh is used by path queries
const NAV_BAKE_FRAMES := 4    # physics frames a bake may run on a worker thread before the game waits for it
# Combat (left click on a hostile character, the Talk/Attack menu's Attack, or F). The backend applies the
# damage (engine rule fight_shadow); the client only decides whether a swing can reach its target.
const ATTACK_RANGE := 2.4     # metres between the player's and the target's centres (horizontal)
const ATTACK_COOLDOWN := 0.9  # seconds between swings
const HIT_DELAY := 0.4        # seconds into the swing animation when the blade meets the target
const SWINGS := ["1H_Melee_Attack_Slice_Diagonal", "1H_Melee_Attack_Chop", "1H_Melee_Attack_Slice_Horizontal"]

## Set before adding to the tree to build the world without contacting the backend (client tests).
var test_mode: bool = false
var last_talk_request: String = ""   # test mode records talk requests instead of sending them
var test_pointer: Variant = null     # tests: a Vector2 used instead of the mouse position for hovering
var test_actions: Array = []         # test mode records action requests ({action, args}) instead of sending them
var test_responder: Callable         # tests: (action, args) -> [ok, data], standing in for the backend ("confirm" for /confirm)
var test_requests: Array = []        # test mode records /confirm and /new_game requests ({path, body}) instead of sending them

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
var choice_menu: ChoiceMenu
var input_router: WorldInput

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
var _nav_repush_due: bool = false   # the baked mesh is pushed to the navigation server once more (bake_navigation)
var _nav_pushed_frame: int = -1000
var nav_bake_ms: float = 0.0        # how long the last navigation bake took, parse to mesh (tests report it)
var nav_bake_main_ms: float = 0.0   # the part of it on the main thread: the parse of the colliders
var _nav_task: int = -1             # the WorkerThreadPool task baking the next mesh (-1: none)
var _nav_task_mesh: NavigationMesh = null
var _nav_task_frame: int = 0
var _nav_task_t0: int = 0
# The player is lit only by the lights of the storey it is on (review GEO-3)
var lit_storey: int = 0             # that storey (1, 2, 3; 0 before the first frame)
var _storey_lights: Array = []      # [Light3D, the storey layers it lights]
var hovered_npc: NPC = null
var hovered_object: Interactable = null
var hover_action: String = ""       # what a left click would do now: talk | attack | choose | use | ""
var walk_target: NPC = null         # the character the player is walking to after a click
var walk_object: Interactable = null  # or the object
var walk_intent: String = ""        # talk | attack | use: what happens on arrival
var _queued_click: Dictionary = {}  # a click that arrived while the navigation mesh was being rebuilt
var last_click: String = ""         # talk | walk | choose | attack | approach | use | unreachable | unavailable | busy | queued
var last_walk_result: String = ""   # arrived | cancelled | conversation | stuck | end
# Combat
var _engaged: Dictionary = {}       # enemy ids the player chose to fight (Attack, F), before a blow has landed
## The player chose to fight someone (Attack, F, or a blow already landed). Setting it false forgets every choice.
var combat_engaged: bool:
	get:
		return not _engaged.is_empty()
	set(v):
		if v:
			for id in ENEMIES:
				if bool(ENEMIES[id]["talk"]):
					_engaged[id] = true
		else:
			_engaged.clear()
var swing: Dictionary = {}          # the swing in progress until its blade lands: {npc, id, hit_at}
var swing_seq: int = 0              # numbers the swings (all foes share it); the backend ignores a number it has seen
var attack_requests: int = 0        # fight requests sent (tests: one per swing at most)
var last_attack: String = ""        # attack | approach | cooldown | busy | not_hostile | unreachable | missed | cancelled | queued
var last_fight_action: String = ""  # the engine action of the last blow sent (fight_shadow, fight_hollow_knight, fight_guardians)
var choice_npc: NPC = null
# Menus and confirmations (ChoiceMenu)
var choice_context: Dictionary = {} # what the open menu asks: {kind: npc | vials | seal_truth | heart | vigil_confirm | dialogue_confirm, ...}
var pending_confirm: Dictionary = {} # a character's question waiting for the player's answer (/dialogue "confirm")
var last_refusal: String = ""       # the reason of the last request the backend refused (tests)
var last_voice: String = ""         # the last voice line shown (the sun seal's voice from below)
# Endings
var narration_area: String = ""     # the area whose introduction the subtitle shows ("" for none, or a voice)
var ending_scene: String = ""       # the ending whose scene is playing or has played
var ending_camera: Camera3D = null
var _interactables_by_id: Dictionary = {}
var _hover_materials: Array = []    # meshes of the hovered object that carry the highlight


func _ready() -> void:
	if DisplayServer.get_name() != "headless":
		Input.set_default_cursor_shape(Input.CURSOR_ARROW)
	builder = CastleBuilder.new()
	refs = builder.build(self)
	for it in refs["interactables"]:
		add_child(it)
		_interactables_by_id[it.id] = it
	for door_id in DOOR_FLAGS:
		var door: Door = refs.get("door_" + door_id)
		if door != null:
			door.settled.connect(func(_d: Door) -> void: _nav_dirty = true)
	input_router = WorldInput.new()
	input_router.name = "WorldInput"
	input_router.game = self
	add_child(input_router)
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
	for l: Light3D in find_children("*", "Light3D", true, false):
		if not (l is DirectionalLight3D) and l != player.fill_light and l.light_cull_mask & CastleBuilder.PLAYER_LAYER:
			_storey_lights.append([l, l.light_cull_mask & ~CastleBuilder.PLAYER_LAYER])
	_light_player_storey()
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
	inventory_ui.use_item.connect(_on_inventory_use)
	inventory_ui.read_item.connect(_on_inventory_read)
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
	choice_menu = ChoiceMenu.new()
	ui.add_child(choice_menu)
	choice_menu.chosen.connect(_on_choice)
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
	if test_mode:  # the client tests record the request (a refused load falls back to a new game)
		test_requests.append({"path": "/new_game", "body": {"player_name": Session.player_name}})
		return
	Backend.post("/new_game", {"player_name": Session.player_name}, _on_new_game)


## A request was accepted only when the HTTP call succeeded and the body says so: the backend answers a refused
## action, move, talk, save or load with HTTP 200 and {"ok": false, "reason", "message"} (backend/server.py), and
## such an answer changes nothing here except showing its message.
static func accepted(ok: bool, data: Dictionary) -> bool:
	return ok and bool(data.get("ok", false))


## The message of a refused request, or `fallback` when it has none.
static func refusal_text(data: Dictionary, fallback: String) -> String:
	var m := str(data.get("message", "")).strip_edges()
	return m if m != "" else fallback


func _on_new_game(ok: bool, data: Dictionary) -> void:
	if not accepted(ok, data):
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
	if not accepted(ok, data):
		last_refusal = str(data.get("reason", "error"))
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
	_refresh_quick_lines()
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
	_show(refs.get("fountain_key"), not searched)
	_show(refs.get("fountain_glint"), not searched)
	var reliquary_open := bool(flags.get("reliquary_open", false))
	var lit: Array = state.get("braziers_lit", [])
	var braziers: Dictionary = refs.get("braziers", {})
	for bid in braziers:
		var on: bool = reliquary_open or bid in lit
		var b: Dictionary = braziers[bid]
		(b["flame"] as Node3D).visible = on
		(b["light"] as Node3D).visible = on
	var rlid: Node3D = refs.get("reliquary_lid")
	if rlid and reliquary_open and not rlid.has_meta("open"):
		rlid.set_meta("open", true)
		_tween(rlid, "position:x", 1.25, animate, 1.6)
		_tween(rlid, "rotation_degrees:z", -12.0, animate, 1.6)
	_show(refs.get("rune"), reliquary_open and not bool(flags.get("rune_taken", false)))
	_sync_level_two(state, flags, animate)
	_sync_level_three(state, flags, animate)
	_sync_enemies(state, animate)


func _show(node: Variant, on: bool) -> void:
	if node is Node3D:
		(node as Node3D).visible = on


## Level II: the desk's secret drawer, the Memory Crystal, the potion on the shelf, the memory's ghosts, the decree.
func _sync_level_two(state: Dictionary, flags: Dictionary, animate: bool) -> void:
	var drawer: Node3D = refs.get("desk_drawer")
	if drawer and bool(flags.get("desk_searched", false)) and not drawer.has_meta("open"):
		drawer.set_meta("open", true)
		_tween(drawer, "position:z", drawer.position.z + 0.3, animate, 0.6)
	var crystal: Node3D = refs.get("crystal")
	if crystal and bool(flags.get("crystal_awakened", false)) and not crystal.has_meta("awake"):
		crystal.set_meta("awake", true)
		_awaken_crystal(crystal, animate)
	_show(refs.get("shelf_potion"), not bool(flags.get("shelf_searched", false)))
	var seen := bool(flags.get("memory_seen", false))
	for g in refs.get("ghosts_memory", []):
		var ghost: Node3D = g
		if ghost.visible != seen:
			ghost.visible = seen
			if seen and animate:  # the figures of the memory rise out of the light of the basin
				var full := ghost.scale
				ghost.scale = full * 0.05
				create_tween().tween_property(ghost, "scale", full, 1.2).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	var basin: Node3D = refs.get("memory_basin")
	if basin and seen and not basin.has_meta("seen"):
		basin.set_meta("seen", true)
		_flash_light(basin.global_position + Vector3(0, 0.6, 0), Color(0.55, 0.78, 1.0), 6.0, animate)
	_show(refs.get("decree_scroll"), not bool(flags.get("decree_taken", false)))


## The crystal wakes: a cold blue glow, then (once the player has lifted it free) only its light remains.
func _awaken_crystal(crystal: Node3D, animate: bool) -> void:
	var glow := StandardMaterial3D.new()
	glow.albedo_color = Color(0.55, 0.82, 1.0, 0.9)
	glow.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glow.emission_enabled = true
	glow.emission = Color(0.45, 0.78, 1.0)
	glow.emission_energy_multiplier = 5.0
	var meshes: Array = crystal.find_children("*", "MeshInstance3D", true, false)
	if crystal is MeshInstance3D:
		meshes.append(crystal)
	for m: MeshInstance3D in meshes:
		m.material_override = glow
	var l: OmniLight3D = refs.get("crystal_light")
	if l:
		l.light_color = Color(0.5, 0.78, 1.0)
		_tween(l, "light_energy", 2.6, animate, 0.8)
	if not animate:
		crystal.visible = false
		if l:
			l.light_energy = 0.6
		return
	var tw := create_tween()
	tw.tween_interval(1.8)
	tw.tween_property(crystal, "scale", Vector3.ONE * 0.05, 0.6)
	tw.tween_callback(func() -> void: crystal.visible = false)
	if l:
		tw.tween_property(l, "light_energy", 0.6, 0.8)


## Level III: the seals, the remembrance altar, the Oath Stone's words, the trapdoor's lever, the Heart.
func _sync_level_three(state: Dictionary, flags: Dictionary, animate: bool) -> void:
	var seals_state: Dictionary = state.get("seals", {}) if state.get("seals") is Dictionary else {}
	var seals: Dictionary = refs.get("seals", {})
	for id in seals:
		var lit_now := bool(seals_state.get(id, flags.get("seal_" + str(id), false)))
		var seal: Dictionary = seals[id]
		var glow: Node3D = seal["glow"]
		if glow.visible != lit_now:
			glow.visible = lit_now
			(seal["light"] as Node3D).visible = lit_now
			if lit_now and animate:
				_spark((seal["node"] as Node3D).global_position + Vector3(0, 2.0, 0))
				var l: OmniLight3D = seal["light"]
				var energy := l.light_energy
				l.light_energy = energy * 3.0
				create_tween().tween_property(l, "light_energy", energy, 1.2)
	var remembered := bool(flags.get("souls_remembered", false))
	for f in refs.get("altar_flames", []):
		(f as Node3D).visible = remembered
	_show(refs.get("altar_light"), remembered)
	var oath := bool(flags.get("oath_recited", false))
	var bright: Material = refs.get("oath_glow_material")
	for line in refs.get("oath_lines", []):
		(line as MeshInstance3D).material_override = bright if oath else null
	var handle: Node3D = refs.get("trapdoor_lever_handle")
	if handle:
		var pulled := bool(flags.get("shortcut_open", false))
		if handle.get_meta("pulled", false) != pulled:
			handle.set_meta("pulled", pulled)
			_tween(handle, "rotation_degrees:x", -35.0 if pulled else 35.0, animate, 0.5)
	# The ending that destroys it hides it in its scene, after it has trembled (review RC-2: the reply's flag hid it
	# at once, before the scene began).
	var heart: Node3D = refs.get("heart")
	if heart and bool(flags.get("heart_destroyed", false)) and state.get("ending") != "combat_victory":
		heart.visible = false


## The foes follow their status: the Shadow and the Hollow Knight fall (a death pose) when defeated, the Hollow
## Knight kneels when redeemed, the stone guardians crumble when overcome (by the sword or by the oath).
func _sync_enemies(state: Dictionary, animate: bool) -> void:
	var shadow_status := enemy_status("shadow", state)
	_set_shadow_down(shadow_status == "defeated", animate)
	_show(refs.get("shadow_chains"), shadow_status != "defeated" and shadow_status != "redeemed")
	_set_knight(enemy_status("hollow_knight", state), animate)
	var flags: Dictionary = state.get("flags", {})
	var gs := enemy_status("guardians", state)
	_set_guardians_down(gs == "defeated" or gs == "redeemed" or bool(flags.get("guardians_overcome", false)), animate)


## defeated: the death pose held, smoke and name gone. Not defeated (again): back on guard. The tests bring the
## Shadow back with a later state; the game itself never does.
func _set_shadow_down(down: bool, animate: bool) -> void:
	var shadow: NPC = refs.get("npc_shadow")
	if shadow == null or bool(shadow.get_meta("down", false)) == down:
		return
	shadow.set_meta("down", down)
	var smoke: CPUParticles3D = shadow.get_meta("smoke") if shadow.has_meta("smoke") else null
	var glow: OmniLight3D = shadow.get_meta("glow") if shadow.has_meta("glow") else null
	if down:
		_hold_pose(shadow.visual, "Death_C_Skeletons" if shadow.visual.anim.has_animation("Death_C_Skeletons") else "Death_A", animate)
		if smoke:
			smoke.emitting = false
		if glow:
			_tween(glow, "light_energy", 0.4, animate, 1.5)
		shadow.tag.visible = false
	else:
		shadow.visual.play_once(ENEMIES["shadow"]["idle"], ENEMIES["shadow"]["idle"])
		if smoke:
			smoke.emitting = true
		if glow:
			glow.light_energy = 2.0
		shadow.tag.visible = true


## The Hollow Knight: on guard (dormant, fighting), fallen (defeated) or kneeling, his sword lowered (redeemed).
func _set_knight(status: String, animate: bool) -> void:
	var knight: NPC = refs.get("npc_hollow_knight")
	if knight == null:
		return
	var pose := "kneel" if status == "redeemed" else ("fallen" if status == "defeated" else "guard")
	if str(knight.get_meta("pose", "guard")) == pose:
		return
	knight.set_meta("pose", pose)
	var glow: OmniLight3D = knight.get_meta("glow") if knight.has_meta("glow") else null
	match pose:
		"fallen":
			_hold_pose(knight.visual, "Death_C_Skeletons" if knight.visual.anim.has_animation("Death_C_Skeletons") else "Death_A", animate)
			knight.tag.visible = false
			if glow:
				_tween(glow, "light_energy", 0.0, animate, 1.2)
		"kneel":
			# No kneeling animation in the pack: the pick-up motion stopped at its lowest point, one knee down.
			_hold_pose(knight.visual, "PickUp", animate, 0.55)
			knight.tag.visible = true
			knight.set_tag_color(UITheme.GOLD)
			if glow:
				_tween(glow, "light_color", Color(1.0, 0.82, 0.55), animate, 1.5)
		_:
			knight.visual.play_once(ENEMIES["hollow_knight"]["idle"], ENEMIES["hollow_knight"]["idle"])
			knight.tag.visible = true
			knight.set_tag_color(Color(0.62, 0.80, 1.0))
			if glow:
				glow.light_energy = 1.4
				glow.light_color = Color(0.55, 0.72, 1.0)


## Plays a one-shot animation and keeps a pose: its last frame, or the frame at `at` seconds. Without animation
## (a loaded game) the pose is taken at once.
func _hold_pose(model: CharacterModel, anim_name: String, animate: bool, at: float = -1.0) -> void:
	if model == null or model.anim == null or not model.anim.has_animation(anim_name):
		return
	model.hold(anim_name)
	var length := model.anim.get_animation(anim_name).length
	var stop := length if at < 0.0 else minf(at, length)
	if not animate:
		model.anim.seek(stop, true)
		if at >= 0.0:
			model.anim.pause()
		return
	if at >= 0.0:
		var tw := create_tween()
		tw.tween_interval(stop)
		tw.tween_callback(func() -> void:
			if model.current == anim_name:
				model.anim.pause())


## The stone guardians crumble: they sink into a cloud of dust and are gone, and so are their colliders (a hidden
## body still collides), so the navigation mesh is rebuilt without them.
func _set_guardians_down(down: bool, animate: bool) -> void:
	var guardians: Array = refs.get("guardians", [])
	if guardians.is_empty() or bool((guardians[0] as NPC).get_meta("down", false)) == down:
		return
	for g: NPC in guardians:
		g.set_meta("down", down)
		if not g.has_meta("home"):
			g.set_meta("home", g.position)
		var home: Vector3 = g.get_meta("home")
		g.body.collision_layer = 0 if down else 1
		if not down:
			g.position = home
			g.scale = Vector3.ONE
			g.visible = true
			continue
		if not animate:
			g.visible = false
			continue
		_dust(g.global_position + Vector3(0, 1.0, 0))
		var tw := create_tween()
		tw.tween_property(g, "position:y", home.y - 2.4, 1.8).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		tw.parallel().tween_property(g, "scale", Vector3(1.0, 0.4, 1.0), 1.8)
		tw.tween_callback(func() -> void: g.visible = false)
	_nav_dirty = true


## A foe's status: dormant (never fought), fighting (hurt), defeated (no hit points left) or redeemed. From the
## state's enemies table (engine view), or worked out from the older per-foe fields when a state has none.
func enemy_status(id: String, state: Dictionary = {}) -> String:
	var s: Dictionary = state if not state.is_empty() else Session.state
	var table: Variant = s.get("enemies")
	if table is Dictionary and (table as Dictionary).has(id) and table[id] is Dictionary:
		return str(table[id].get("status", "dormant"))
	var e: Dictionary = ENEMIES.get(id, {})
	if e.is_empty():
		return ""
	var flags: Dictionary = s.get("flags", {}) if s.get("flags") is Dictionary else {}
	var ending := str(s.get("ending")) if s.get("ending") != null else ""
	if (id == "hollow_knight" and bool(flags.get("hollow_knight_redeemed", false))) or (id == "guardians" and bool(flags.get("oath_recited", false))) \
			or (id == "shadow" and ending in ["peaceful_victory", "eternal_guardian"]):
		return "redeemed"
	var max_hp := int(s.get(e["max"], e["max_default"]))
	var hp := int(s.get(e["hp"], max_hp))
	if hp <= 0:
		return "defeated"
	return "fighting" if hp < max_hp else "dormant"


## Doors move only when the backend's state says so. The leaf carries its own collider (door.gd), so the
## way is blocked exactly as long as the leaf is drawn in it; walking paths are rebuilt when the leaf has
## settled (Door.settled), so a path never leads through a door the backend has not opened.
func _set_door(door_id: String, open: bool, animate: bool) -> void:
	var door: Door = refs.get("door_" + door_id)
	if door != null:
		door.set_open(open, animate)


func doors_moving() -> bool:
	for door_id in DOOR_FLAGS:
		var door: Door = refs.get("door_" + door_id)
		if door != null and door.moving:
			return true
	return false


func _tween(obj: Object, prop: String, value: Variant, animate: bool, seconds: float) -> void:
	if animate:
		create_tween().tween_property(obj, prop, value, seconds).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	else:
		obj.set_indexed(prop, value)


## What can be used now, from the state (the backend still validates every use): a door until it is open, an
## object until its work is done, a character while it can be met (a defeated foe cannot; the stone guardians
## not once overcome). Prompts that depend on the state are set here.
func _refresh_interactables(state: Dictionary) -> void:
	var flags: Dictionary = state.get("flags", {})
	var lit: Array = state.get("braziers_lit", [])
	var ended := state.get("ending") != null
	var seals_state: Dictionary = state.get("seals", {}) if state.get("seals") is Dictionary else {}
	for it: Interactable in refs["interactables"]:
		match it.kind:
			"door":
				it.enabled = not bool(flags.get(DOOR_FLAGS.get(it.data.get("door"), ""), false))
				it.prompt = DOOR_PROMPTS.get(it.id, "Open the " + it.name.trim_prefix("Interact_door_").replace("_", " "))
			"brazier":
				it.enabled = not bool(flags.get("reliquary_open", false)) and not (it.data.get("brazier") in lit)
			"npc":
				var npc_id := str(it.data.get("npc", ""))
				var status := enemy_status(npc_id, state) if ENEMIES.has(npc_id) else ""
				it.enabled = not ended and status != "defeated" and not (npc_id == "guardians" and (status == "redeemed"
					or bool(flags.get("guardians_overcome", false))))
		if it.data.has("seal"):
			var seal := str(it.data["seal"])
			it.enabled = not ended and not bool(seals_state.get(seal, flags.get("seal_" + seal, false)))
		elif it.data.has("vial"):
			it.enabled = not bool(flags.get("crystal_awakened", false))
		match it.id:
			"desk":
				it.enabled = not bool(flags.get("desk_searched", false))
			"potion_shelf":
				it.enabled = not bool(flags.get("shelf_searched", false))
			"memory_pedestal":
				it.enabled = not bool(flags.get("memory_seen", false))
				it.prompt = "Set the Memory Crystal on the pedestal" if _holds("memory_crystal", state) else "Look into the basin"
			"decree_lectern":
				it.enabled = not bool(flags.get("decree_taken", false))
			"oath_stone":
				it.enabled = not bool(flags.get("guardians_overcome", false)) and not bool(flags.get("oath_recited", false))
			"remembrance_altar":
				it.enabled = not bool(flags.get("souls_remembered", false))
			"heart":
				it.enabled = not ended and not bool(flags.get("heart_destroyed", false)) and not bool(flags.get("vigil_taken", false))
			"chest":
				it.enabled = not bool(flags.get("chest_opened", false))
				it.prompt = "Open the old chest"
			"fountain":
				it.enabled = not bool(flags.get("fountain_searched", false))
				it.prompt = "Search the broken fountain"
			"reliquary":
				it.enabled = not bool(flags.get("rune_taken", false))
				it.prompt = "Take the glowing rune" if bool(flags.get("reliquary_open", false)) else "Examine the stone reliquary"


func _holds(item_id: String, state: Dictionary = {}) -> bool:
	var s: Dictionary = state if not state.is_empty() else Session.state
	for item in s.get("inventory", []):
		if item is Dictionary and item.get("id") == item_id:
			return true
	return false


# ------------------------------------------------------------- frame logic
func _physics_process(_delta: float) -> void:
	var frame := Engine.get_physics_frames()
	# A navigation mesh assigned within two physics steps of the previous one can be dropped by the navigation
	# server (found in review: the map kept the closed doors). Space the bakes, and push each mesh again a few steps
	# later; paths are trusted only some frames after that push (nav_synced). A bake runs on a worker thread; its mesh
	# is assigned when done, or after NAV_BAKE_FRAMES steps at the latest (this step then waits for it).
	if _nav_task >= 0:
		if WorkerThreadPool.is_task_completed(_nav_task) or frame - _nav_task_frame >= NAV_BAKE_FRAMES:
			_finish_bake()
	elif _nav_dirty and frame - _nav_baked_frame >= 3:
		bake_navigation()
	elif _nav_repush_due and frame - _nav_baked_frame >= 4:
		NavigationServer3D.region_set_navigation_mesh(nav_region.get_rid(), nav_region.navigation_mesh)
		_nav_repush_due = false
		_nav_pushed_frame = frame
	# Taking manual control drops a click that is waiting for the navigation mesh, as it ends a walk (found in review).
	if not _queued_click.is_empty() and not player.controls_locked and (player.manual_input() != Vector2.ZERO
			or player.autoplay_input != Vector2.ZERO or Input.is_action_just_pressed("jump")):
		_queued_click = {}
	if not _queued_click.is_empty() and nav_synced():
		var queued := _queued_click
		_queued_click = {}
		if queued.has("object"):
			click_object(queued["object"])
		elif queued.get("intent") == "attack":
			attack_npc(queued["npc"])
		else:
			last_click = _click_talk(queued["npc"])
	_update_targets()
	_light_player_storey()
	if not started or ending_shown:
		return
	var r := region_at(player.global_position)
	if fell_out(player.global_position, r):
		player.global_position = last_safe_position
		player.velocity = Vector3.ZERO
		r = region_at(last_safe_position)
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
				if it.kind == "door" and not door_in_sight(it):
					continue
				best = d
				nearest = it
	var hover: Dictionary = {}
	if can_act and not player.camera_dragging and (test_pointer != null or Input.mouse_mode == Input.MOUSE_MODE_VISIBLE):
		hover = input_router.target_at(test_pointer if test_pointer != null else get_viewport().get_mouse_position())
	set_hover(hover)
	if started:
		hud.set_prompt(_prompt_text() if can_act else "")


## [E] offers a door only through its doorway: nothing between the player's chest and the door's point but the door
## itself (its leaf, frame or lever). Found in review (GEO-5): the sun seal was offered through the castle gate's wall.
func door_in_sight(it: Interactable) -> bool:
	var q := PhysicsRayQueryParameters3D.create(player.global_position + Vector3(0, 1.0, 0), it.global_position, 1, [player.get_rid()])
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if hit.is_empty() or str((hit["collider"] as Node).get_meta("interactable_id", "")) == it.id:
		return true
	var door: Node = refs.get(it.id)
	return door is Door and door.is_ancestor_of(hit["collider"])


## The player is lit only by the lights of its storey: no shadows are cast between the storeys, so a light below or
## above shone on it through the floor slab (found in review, GEO-3: the Heart chamber's violet at the castle gate).
## The lights' cull masks change when the player's storey does, and so does the energy of the player's own fill light
## (Player.FILL_ENERGY; it lights the player alone, so it is not one of these lights).
func _light_player_storey() -> void:
	var s := LevelAtmosphere.storey_of(player.global_position.y + 1.0)
	if s == lit_storey:
		return
	lit_storey = s
	player.fill_light.light_energy = Player.FILL_ENERGY[s]
	var bit: int = CastleBuilder.LEVEL_LAYERS[s]
	for e: Array in _storey_lights:
		var l: Light3D = e[0]
		if is_instance_valid(l):
			l.light_cull_mask = int(e[1]) | (CastleBuilder.PLAYER_LAYER if int(e[1]) & bit else 0)


func _prompt_text() -> String:
	if walk_target != null:
		if walk_intent == "attack":
			return "Closing in on %s  -  move to take control" % walk_target.display_name
		return "Walking to %s  -  move to take control" % walk_target.display_name
	if walk_object != null:
		return "Walking there to %s  -  move to take control" % walk_object.prompt.to_lower()
	var near_line := ""
	if nearest != null:
		near_line = "[E]  " + nearest.prompt
		var foe: NPC = refs.get(nearest.id) if nearest.kind == "npc" and ENEMIES.has(str(nearest.data.get("npc", ""))) else null
		if foe != null and npc_disposition(foe) != "friendly":
			near_line += "     [F]  Attack" if npc_in_attack_range(foe) else ""
	match hover_action:
		"talk":
			if nearest != null and nearest.id == "npc_" + hovered_npc.npc_id:
				return "[E] or click  " + nearest.prompt
			return "[Click]  Walk to %s and talk" % hovered_npc.name_in_sentence()
		"attack":
			if not bool(ENEMIES.get(hovered_npc.npc_id, {}).get("talk", true)):
				return "[Click]  Attack the %s" % hovered_npc.display_name
			return "[Click]  Attack %s     [E]  Talk" % hovered_npc.name_in_sentence()
		"choose":
			return "[Click]  Talk to %s or fight" % hovered_npc.name_in_sentence()
		"use":
			if nearest == hovered_object:
				return "[E] or click  " + hovered_object.prompt
			return "[Click]  " + hovered_object.prompt
	return near_line


# ------------------------------------------------- navigation and selection
## Builds the walkable area from the static colliders, including closed doors, so a click-to-walk
## path never leads through a door the backend has not opened. Rebuilt whenever a door changes. The colliders are
## read here; the bake itself (17-30 ms for the three storeys, found in review GEO-4: a frame froze at every door)
## runs on a worker thread, and until its mesh is in the map nav_synced() is false, so clicks wait for it.
func bake_navigation() -> void:
	if _nav_task >= 0:   # one bake at a time: another follows once this one's mesh is in
		_nav_dirty = true
		return
	var t0 := Time.get_ticks_usec()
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
	_nav_task_mesh = nm
	_nav_task_t0 = t0
	_nav_task_frame = Engine.get_physics_frames()
	_nav_task = WorkerThreadPool.add_task(NavigationServer3D.bake_from_source_geometry_data.bind(nm, source), true, "navigation bake")
	_nav_dirty = false
	nav_bake_main_ms = (Time.get_ticks_usec() - t0) / 1000.0


## The worker's mesh goes into the map (waiting for the worker if it is not done yet).
func _finish_bake() -> void:
	WorkerThreadPool.wait_for_task_completion(_nav_task)
	_nav_task = -1
	nav_region.navigation_mesh = _nav_task_mesh
	_nav_task_mesh = null
	nav_bake_ms = (Time.get_ticks_usec() - _nav_task_t0) / 1000.0
	_nav_baked_frame = Engine.get_physics_frames()
	_nav_repush_due = true


func _exit_tree() -> void:
	if _nav_task >= 0:   # a task is waited for before its mesh and the scene go
		WorkerThreadPool.wait_for_task_completion(_nav_task)
		_nav_task = -1


func nav_synced() -> bool:
	return not _nav_dirty and _nav_task < 0 and not _nav_repush_due and not doors_moving() \
		and Engine.get_physics_frames() - _nav_pushed_frame > NAV_SYNC_FRAMES


func npc_interactable(npc_id: String) -> Interactable:
	for it: Interactable in refs["interactables"]:
		if it.kind == "npc" and it.data.get("npc") == npc_id:
			return it
	return null


func npc_available(npc: NPC) -> bool:
	var it := npc_interactable(npc.npc_id)
	return npc.visible and it != null and it.enabled


func interactable(id: String) -> Interactable:
	return _interactables_by_id.get(id)


## The first collider under a screen position (walls and closed doors stop the ray), or null.
func ray_target(screen_pos: Vector2) -> Object:
	var cam := player.camera
	var from := cam.project_ray_origin(screen_pos)
	var to := from + cam.project_ray_normal(screen_pos) * PICK_DISTANCE
	var hit := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(from, to, 1, [player.get_rid()]))
	return null if hit.is_empty() else hit["collider"]


## The character under a screen position, or null. Walls and closed doors stop the ray first.
func pick_npc_at(screen_pos: Vector2) -> NPC:
	var t: Dictionary = input_router.target_at(screen_pos)
	return t.get("npc") if t.get("kind") == "npc" else null


## friendly: talk only. hostile: a click attacks. dual: both are possible and no fight has begun, so a click
## asks (the Talk/Attack menu). Only the three foes of ENEMIES can be fought (SPEC G21):
##  - the Shadow and the Hollow Knight are dual until a fight begins (a blow has landed - their status in the
##    backend's view is "fighting" - or the player chose Attack or F), then hostile; [E] still talks to them,
##    so peace stays possible;
##  - the stone guardians are always hostile (they do not speak; [E] at the Oath Stone is the peaceful way);
##  - a defeated or redeemed foe is never attacked again (friendly).
func npc_disposition(npc: NPC) -> String:
	if not ENEMIES.has(npc.npc_id):
		return "friendly"
	var status := enemy_status(npc.npc_id)
	if status == "defeated" or status == "redeemed":
		return "friendly"
	if not bool(ENEMIES[npc.npc_id]["talk"]):
		return "hostile"
	if _engaged.has(npc.npc_id) or status == "fighting":
		return "hostile"
	return "dual"


## The bodies a character stands for: both stone guardians for "guardians", otherwise the character itself.
func npc_group(npc: NPC) -> Array:
	if npc.npc_id == "guardians" and refs.has("guardians"):
		return refs["guardians"]
	return [npc]


## Whether the player can see the character (one of a group): nothing static between their heads.
func has_line_of_sight(npc: NPC) -> bool:
	var group := npc_group(npc)
	var exclude: Array[RID] = [player.get_rid()]
	for n: NPC in group:
		exclude.append(n.body.get_rid())
	for n: NPC in group:
		var from := player.global_position + Vector3(0, 1.5, 0)
		var to := n.global_position + Vector3(0, n.head_height * 0.85, 0)
		var q := PhysicsRayQueryParameters3D.create(from, to, 1, exclude)
		if get_world_3d().direct_space_state.intersect_ray(q).is_empty():
			return true
	return false


func npc_in_talk_range(npc: NPC) -> bool:
	var it := npc_interactable(npc.npc_id)
	if it == null or it.global_position.distance_to(player.global_position + Vector3(0, 1.0, 0)) >= it.radius:
		return false
	return has_line_of_sight(npc)


## A blow can land: close enough (horizontally), nothing between the two, and the target in the player's area
## (so never through a wall, a closed door or from another room).
func npc_in_attack_range(npc: NPC, slack: float = 0.0) -> bool:
	var a := player.global_position
	var b := strike_point(npc)
	if Vector2(a.x, a.z).distance_to(Vector2(b.x, b.z)) > ATTACK_RANGE + slack:
		return false
	return region_at(b) == current_region and region_at(a) == current_region and has_line_of_sight(npc)


## Where a blow at the character lands: the character, or the nearer of the two stone guardians.
func strike_point(npc: NPC) -> Vector3:
	var best := npc.global_position
	var a := player.global_position
	for n: NPC in npc_group(npc):
		var p := n.global_position
		if Vector2(a.x, a.z).distance_to(Vector2(p.x, p.z)) < Vector2(a.x, a.z).distance_to(Vector2(best.x, best.z)):
			best = p
	return best


func object_in_reach(it: Interactable) -> bool:
	return it.global_position.distance_to(player.global_position + Vector3(0, 1.0, 0)) < it.radius


## A walking path that ends within talking range of the character, or an empty array when the
## character cannot be reached through the doors that are open now.
func path_to_npc(npc: NPC) -> PackedVector3Array:
	return path_to(npc.global_position, npc_interactable(npc.npc_id).radius - 0.4)


## A walking path that ends within `reach` (horizontal) of `target`, or an empty array when no open way leads there.
func path_to(target: Vector3, reach: float) -> PackedVector3Array:
	var map := get_world_3d().navigation_map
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


## Horizontal distance from `point` to path[index] (index -1 = the last point); INF for an empty path or a path
## point on another storey (more than PATH_Y_TOLERANCE above or below), so a path that ends right under or over
## the target never counts as reaching it.
static func _flat_distance(path: PackedVector3Array, index: int, point: Vector3) -> float:
	if path.is_empty():
		return INF
	var q := path[index if index >= 0 else path.size() - 1]
	if absf(q.y - point.y) > PATH_Y_TOLERANCE:
		return INF
	return Vector2(q.x, q.z).distance_to(Vector2(point.x, point.z))


func set_hovered(npc: NPC) -> void:
	set_hover({} if npc == null else {"kind": "npc", "npc": npc, "action": input_router.action_for(npc)})


## Hover feedback for what is under the cursor: a glow in the colour of the click's action, and a cursor
## that shows it (Cursors): talk (gold), attack (red), talk or fight (violet), use an object (pale blue).
func set_hover(target: Dictionary) -> void:
	var npc: NPC = target.get("npc")
	var obj: Interactable = target.get("interactable")
	var action: String = target.get("action", "")
	if npc == hovered_npc and obj == hovered_object and action == hover_action:
		return
	if hovered_npc != null and is_instance_valid(hovered_npc) and hovered_npc != npc:
		for n: NPC in npc_group(hovered_npc):
			n.set_highlight(false)
	if hovered_object != null and hovered_object != obj:
		_highlight_object(null)
	hovered_npc = npc
	hovered_object = obj
	hover_action = action
	if npc != null:
		for n: NPC in npc_group(npc):
			n.set_highlight(true, {"attack": NPC.HOVER_ATTACK, "choose": NPC.HOVER_CHOOSE}.get(action, NPC.HOVER_TALK))
	if obj != null:
		_highlight_object(obj)
	Cursors.apply(action if action != "" else "arrow")


func _highlight_object(it: Interactable) -> void:
	for m: MeshInstance3D in _hover_materials:
		if is_instance_valid(m):
			m.material_overlay = null
	_hover_materials.clear()
	if it == null:
		return
	var node: Node3D = refs.get("visual_" + it.id)
	if node == null and it.kind == "door":
		node = (refs.get(it.id) as Door).pivot
	if node == null:
		return
	var glow := NPC.highlight_material(NPC.HOVER_OBJECT)
	for m in node.find_children("*", "MeshInstance3D", true, false):
		(m as MeshInstance3D).material_overlay = glow
		_hover_materials.append(m)


## A left click on something in the world (from WorldInput, after the GUI and every panel had their turn).
func world_click(target: Dictionary, screen_pos: Vector2) -> String:
	if target.get("kind") == "npc":
		return click_npc(target["npc"], screen_pos)
	if target.get("kind") == "object":
		return click_object(target["interactable"])
	return "nothing"


## Left click on a character, by its disposition: talk to a friendly one (walking there first if needed),
## attack a hostile one, or ask with the Talk/Attack menu when both are possible and no fight has begun.
func click_npc(npc: NPC, screen_pos: Vector2 = Vector2(-1, -1)) -> String:
	match input_router.action_for(npc):
		"attack":
			last_click = attack_npc(npc)
		"choose":
			last_click = _open_choice(npc, screen_pos)
		_:
			last_click = _click_talk(npc)
	return last_click


func _busy() -> bool:
	return not started or ending_shown or _ui_open() or action_in_flight or player.dead


## Talk if in reach, otherwise walk there along the navigation mesh and talk on arrival. Moving by hand
## cancels the walk (player.gd).
func _click_talk(npc: NPC) -> String:
	if _busy():
		return "busy"
	if not npc_available(npc):
		hud.toast("%s will not speak now." % npc.display_name, UITheme.DIM, 2.5)
		return "unavailable"
	cancel_pending_actions("cancelled")
	if npc_in_talk_range(npc):
		player.look_at_point(npc.global_position)
		_start_talk(npc.npc_id)
		return "talk"
	if not nav_synced():
		_queued_click = {"npc": npc, "intent": "talk"}
		return "queued"
	var path := path_to_npc(npc)
	if path.is_empty():
		hud.toast("There is no open way to %s from here." % npc.display_name, UITheme.DANGER, 3.0)
		return "unreachable"
	walk_target = npc
	walk_intent = "talk"
	player.follow_path(path, func() -> bool: return npc_in_talk_range(npc))
	return "walk"


## Attack a character that can be fought: a swing at once in reach, otherwise a walk into reach and the swing
## on arrival (moving by hand cancels it). A friendly character is never attacked.
func attack_npc(npc: NPC) -> String:
	last_attack = _attack_npc(npc)
	return last_attack


func _attack_npc(npc: NPC) -> String:
	if _busy():
		return "busy"
	if npc_disposition(npc) == "friendly":
		return "not_hostile"
	if not npc_available(npc):
		return "unavailable"
	# The fight begins (the character turns hostile) only when an attack really starts or waits for the cooldown;
	# a refused attack leaves the Talk/Attack choice in place (found in review).
	if not swing.is_empty() or attack_cooldown > 0.0:
		_engaged[npc.npc_id] = true
		return "cooldown"
	cancel_pending_actions("cancelled")
	if npc_in_attack_range(npc):
		_engaged[npc.npc_id] = true
		_start_swing(npc)
		return "attack"
	if not nav_synced():
		_engaged[npc.npc_id] = true
		_queued_click = {"npc": npc, "intent": "attack"}
		return "queued"
	# Like a walk to talk, the approach may cross into the target's room through an open door (the area change is
	# validated by the backend on the way); the blow itself still needs the same room and line of sight.
	var path := path_to(strike_point(npc), ATTACK_RANGE - 0.5)
	if path.is_empty():
		hud.toast("There is no open way to %s from here." % npc.display_name, UITheme.DANGER, 3.0)
		return "unreachable"
	_engaged[npc.npc_id] = true
	walk_target = npc
	walk_intent = "attack"
	player.follow_path(path, func() -> bool: return npc_in_attack_range(npc))
	return "approach"


## Left click on a usable object: use it in reach ([E] does the same), otherwise walk there and use it.
func click_object(it: Interactable) -> String:
	last_click = _click_object(it)
	return last_click


func _click_object(it: Interactable) -> String:
	if _busy():
		return "busy"
	if not it.enabled:
		return "unavailable"
	cancel_pending_actions("cancelled")
	if object_in_reach(it):
		_use(it)
		return "use"
	if not nav_synced():
		_queued_click = {"object": it}
		return "queued"
	var path := path_to(Vector3(it.global_position.x, CastleBuilder.storey_floor(it.global_position.y), it.global_position.z), it.radius - 0.5)
	if path.is_empty():
		hud.toast("You cannot reach that from here.", UITheme.DANGER, 3.0)
		return "unreachable"
	walk_object = it
	walk_intent = "use"
	player.follow_path(path, func() -> bool: return object_in_reach(it))
	return "walk"


## Ends every automatic action that has not happened yet: a walk (to talk, attack or use), a queued click and a
## swing whose blade has not landed. Called when a conversation or any panel opens.
func cancel_pending_actions(reason: String) -> void:
	if not swing.is_empty():
		swing = {}
		last_attack = "cancelled"
	_queued_click = {}
	if player.is_following_path():
		player.stop_path(reason)
	walk_target = null
	walk_object = null
	walk_intent = ""


func _open_choice(npc: NPC, screen_pos: Vector2) -> String:
	if _busy():
		return "busy"
	if not npc_available(npc):
		return "unavailable"
	cancel_pending_actions("cancelled")
	choice_npc = npc
	choice_context = {"kind": "npc"}
	var at := screen_pos if screen_pos.x >= 0.0 else player.camera.unproject_position(npc.global_position + Vector3(0, npc.head_height, 0))
	choice_menu.open_for(npc.display_name, at)
	_update_controls()
	return "choose"


## Opens a question with options in the choice menu (open_choices); `context` says what the answer is for.
func open_menu(context: Dictionary, heading: String, question: String, options: Array, screen_pos: Vector2 = Vector2(-1, -1)) -> void:
	choice_npc = null
	choice_context = context
	choice_menu.open_choices(heading, question, options, screen_pos)
	_update_controls()


## The menu's answer: Talk/Attack for a character, or the answer to an object's question or a confirmation.
func _on_choice(choice: String) -> void:
	var npc := choice_npc
	var ctx := choice_context
	choice_npc = null
	choice_context = {}
	_update_controls()
	match str(ctx.get("kind", "npc")):
		"npc":
			if npc == null:
				return
			match choice:
				"talk":
					last_click = _click_talk(npc)
				"attack":
					last_click = attack_npc(npc)
		"vials":
			if VIALS.any(func(v: Array) -> bool: return v[0] == choice):
				_do_action("use_reagent", {"vial": choice})
				player.visual.play_once("Interact")
		"seal_truth":
			if TRUTH_CHOICES.any(func(c: Array) -> bool: return c[0] == choice):
				_do_action("activate_seal", {"seal": "truth", "answer": choice})
				player.visual.play_once("Interact")
		"heart":
			match choice:
				"destroy":
					_do_action("destroy_heart", {})
					player.visual.play_once(SWINGS[1])
				"vigil":
					_open_vigil_confirm()
		"vigil_confirm":
			if choice == "accept":
				_do_action("take_up_vigil", {})
		"dialogue_confirm":
			_answer_confirm(ctx.get("confirm", {}), choice == "accept")


func _on_path_finished(reason: String) -> void:
	last_walk_result = reason
	var npc := walk_target
	var obj := walk_object
	var intent := walk_intent
	walk_target = null
	walk_object = null
	walk_intent = ""
	if npc == null and obj == null:
		return
	match reason:
		"arrived":
			if _busy():
				return
			if intent == "attack" and npc != null:
				if npc_in_attack_range(npc):
					attack_npc(npc)
			elif intent == "use" and obj != null:
				if object_in_reach(obj) and obj.enabled:
					_use(obj)
			elif npc != null and npc_in_talk_range(npc):
				player.look_at_point(npc.global_position)
				_start_talk(npc.npc_id)
		"stuck", "end":
			hud.toast("You could not reach %s." % (npc.display_name if npc != null else "it"), UITheme.DANGER, 2.5)


## The location a point is in (by its x, z and height: rooms on the three storeys never mix), or "" in the
## neutral band along walls and doorways and outside the castle (CastleBuilder.region_at).
func region_at(p: Vector3) -> String:
	return builder.region_at(p)


## The fall guard (M6): true when the player has left the castle's volume (outside its footprint, below the lowest
## floor or above the roofs), or is in no region and has dropped FALL_DEPTH below the floor of the current one.
## The game then puts the player back at the last safe position. Walking down a stair into another location
## never triggers it: there region_at already names the location below.
func fell_out(p: Vector3, r: String) -> bool:
	if CastleBuilder.out_of_bounds(p):
		return true
	return r == "" and current_region != "" and p.y < builder.floor_of(current_region) - FALL_DEPTH


func _process(delta: float) -> void:
	_time += delta
	attack_cooldown = maxf(0.0, attack_cooldown - delta)
	if not swing.is_empty() and _time >= float(swing["hit_at"]):
		_resolve_swing()
	var rune: Node3D = refs.get("rune")
	if rune and rune.visible:
		rune.rotation.y += delta * 1.2
		rune.position.y = 1.75 + sin(_time * 2.0) * 0.08
	var heart: Node3D = refs.get("heart")
	if heart and heart.visible and ending_scene == "":  # the Heart of Dawn turns slowly and its light beats
		heart.rotation.y += delta * 0.35
		var hl: OmniLight3D = refs.get("heart_light")
		if hl:
			hl.light_energy = 3.0 + 0.8 * sin(_time * 2.4) + 0.4 * sin(_time * 4.8)


func _ui_open() -> bool:
	for c: Control in [dialogue, inventory_ui, journal_ui, book_ui, slots_ui, settings_ui, pause_menu, ending_ui, message_ui, choice_menu]:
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
		# A pending attack ends too: nothing automatic happens behind a panel or a conversation.
		cancel_pending_actions("cancelled")
		set_hover({})
	elif player.controls_locked:
		input_router.note_ui_closed()  # the click that closed the panel must not reach the world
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
	# Left clicks in the world are handled by WorldInput (world_input.gd).


func _on_panel_closed() -> void:
	if _return_to_pause:
		_return_to_pause = false
		pause_menu.open()
	_update_controls()


# ---------------------------------------------------------------- movement
func _request_enter(area: String) -> void:
	region_request = area
	Backend.post("/action", {"action": "enter_area", "args": {"area": area}}, func(ok: bool, data: Dictionary) -> void:
		_on_enter_reply(area, ok, data))


## The answer to entering an area. Accepted (or "already there"): the area is the player's. Refused (HTTP 200 with
## ok false, e.g. a locked way, or no answer at all): the player is put back and nothing else changes.
func _on_enter_reply(area: String, ok: bool, data: Dictionary) -> void:
	region_request = ""
	if accepted(ok, data) or (ok and data.get("reason") == "already_done"):
		if narration_area != "" and narration_area != area:
			hud.end_narration()
			narration_area = ""
		current_region = area
		apply_state(data.get("state", {}) if data.get("state") is Dictionary else {})
		hud.toast(str(data.get("message", "")), UITheme.GOLD, 3.0)
		var effects: Dictionary = data.get("effects", {}) if data.get("effects") is Dictionary else {}
		if bool(effects.get("first_visit", false)):
			_narrate_area(area)
		_save("autosave", true)
	else:
		# The backend refused the move (e.g. a locked door): put the player back, and end any walk to a
		# character, which would otherwise lead straight back across the border (found in review).
		last_refusal = str(data.get("reason", "error"))
		player.global_position = last_safe_position
		player.velocity = Vector3.ZERO
		cancel_pending_actions("refused")
		hud.toast(refusal_text(data, "You cannot go that way."), UITheme.DANGER)


func _narrate_area(area: String) -> void:
	Backend.post("/narrate", {"kind": "area", "location": area}, func(ok: bool, data: Dictionary) -> void:
		_on_area_narration(area, ok, data), 20.0)


## An area's introduction is shown only while the player is still in that area: the model can take longer than a
## visit (integration run: the library's shelves and braziers were described as the player stood in the barracks).
## It also ends when the player walks on into another area (it lasts 12 s; the crypt's showed in the Heart chamber).
func _on_area_narration(area: String, ok: bool, data: Dictionary) -> void:
	if ok and str(data.get("text", "")) != "" and area == current_region and ending_scene == "":
		hud.narrate(str(data["text"]), 12.0)
		narration_area = area


func face_camera_to(point: Vector3) -> void:
	var d := point - player.global_position
	player.face_direction(atan2(-d.x, -d.z))


# -------------------------------------------------------------- interaction
func _on_interact() -> void:
	if not started or ending_shown or _ui_open() or nearest == null or action_in_flight:
		return
	_use(nearest)


## What using an interactable asks for: {"action", "args"} (one backend action), {"menu": id} (a question first:
## vials, seal_truth, heart), {"talk": npc_id} or {"hint": text} (the stone guardians do not talk). The backend
## validates every action; tests/test_client.gd checks this mapping for every interactable of the castle.
func interactable_action(it: Interactable) -> Dictionary:
	match it.kind:
		"npc":
			var npc_id := str(it.data.get("npc", ""))
			if ENEMIES.has(npc_id) and not bool(ENEMIES[npc_id]["talk"]):
				return {"hint": "The stone guardians do not answer. Strike them, or speak the guard's oath at the Oath Stone."}
			return {"talk": npc_id}
		"door":
			return {"action": "open_door", "args": {"door": str(it.data.get("door", ""))}}
		"book":
			return {"action": "read_book", "args": {"book": str(it.data.get("book", ""))}}
		"brazier":
			return {"action": "light_brazier", "args": {"brazier": str(it.data.get("brazier", ""))}}
	if it.data.has("seal"):
		var seal := str(it.data["seal"])
		return {"menu": "seal_truth"} if seal == "truth" else {"action": "activate_seal", "args": {"seal": seal}}
	if it.data.has("vial"):
		return {"menu": "vials"}
	if it.id == "heart":
		return {"menu": "heart"}
	if OBJECT_ACTIONS.has(it.id):
		return {"action": OBJECT_ACTIONS[it.id], "args": {}}
	return {}


## Uses an interactable the player is in reach of ([E], or a click on it).
func _use(it: Interactable) -> void:
	cancel_pending_actions("cancelled")
	player.look_at_point(it.global_position)
	var what := interactable_action(it)
	if what.has("talk"):
		_start_talk(str(what["talk"]))
		return
	if what.has("hint"):
		hud.toast(str(what["hint"]), UITheme.DIM, 4.5)
		return
	if what.has("menu"):
		_open_object_menu(str(what["menu"]), it)
		return
	if what.has("action"):
		_do_action(str(what["action"]), what["args"])
		player.visual.play_once("Interact")


func _menu_point(it: Interactable) -> Vector2:
	var cam := get_viewport().get_camera_3d()
	if cam == null or cam.is_position_behind(it.global_position):
		return Vector2(-1, -1)
	return cam.unproject_position(it.global_position + Vector3(0, 0.6, 0))


## The questions some objects ask before anything is sent: which vial to pour, who brought the night upon Morvane
## (the Seal of Truth), what to do with the Heart of Dawn. Every menu has a safe way out (Step away; Esc).
func _open_object_menu(menu: String, it: Interactable) -> void:
	var away := {"id": "cancel", "label": "Step away", "focus": true}
	match menu:
		"vials":
			var options: Array = []
			for v: Array in VIALS:
				options.append({"id": v[0], "label": v[1]})
			options.append(away)
			open_menu({"kind": "vials"}, "The Council's Reagents", "Which reagent will you pour into the apparatus?", options, _menu_point(it))
		"seal_truth":
			var answers: Array = []
			for c: Array in TRUTH_CHOICES:
				answers.append({"id": c[0], "label": c[1]})
			answers.append(away)
			open_menu({"kind": "seal_truth"}, "The Seal of Truth", "Who brought the night upon Morvane?", answers, _menu_point(it))
		"heart":
			_open_heart_menu(it)


## The Heart of Dawn: Destroy it (only once the Shadow has fallen), Take up the vigil (only when the seals of Truth
## and Courage burn, Corvin trusts the player and he still stands), or Step away. The backend checks the same.
func _open_heart_menu(it: Interactable) -> void:
	var options: Array = []
	var flags: Dictionary = Session.state.get("flags", {})
	var shadow_down := enemy_status("shadow") == "defeated"
	var can_vigil := not shadow_down and bool(flags.get("seal_truth", false)) and bool(flags.get("seal_courage", false)) \
		and bool(flags.get("corvin_understood", false))
	var text := "The Heart of Dawn beats with stolen light. Every soul it took is still inside it."
	if shadow_down:
		options.append({"id": "destroy", "label": "Destroy the Heart", "danger": true,
			"tooltip": "Break the Heart. The curse ends, and every memory and soul inside it is lost."})
	if can_vigil:
		options.append({"id": "vigil", "label": "Take up the vigil",
			"tooltip": "Take the Heart's hunger into yourself and free Corvin. You will keep the watch in his place."})
	if options.is_empty():
		text += " While Corvin's binding holds, it can be neither broken nor taken up."
	options.append({"id": "cancel", "label": "Step away", "focus": true})
	open_menu({"kind": "heart"}, "The Heart of Dawn", text, options, _menu_point(it))


## The vigil is the one choice that cannot be taken back: it is asked a second time, explicitly.
func _open_vigil_confirm() -> void:
	open_menu({"kind": "vigil_confirm"}, "Take up the vigil?",
		"You will bind yourself to the Heart of Dawn and keep Corvin's watch in his place, for as long as the castle stands. This cannot be undone.",
		[{"id": "accept", "label": "Yes, I take up the vigil", "danger": true}, {"id": "cancel", "label": "No, not yet", "focus": true}])


## The inventory's buttons: only the healing potion can be used (drunk); the readable fragments are read.
func _on_inventory_use(item_id: String) -> void:
	if item_id != "healing_potion":
		return
	inventory_ui.close()
	_do_action("drink_potion", {})


func _on_inventory_read(item_id: String) -> void:
	inventory_ui.close()
	_do_action("read_book", {"book": item_id})


func _do_action(action: String, args: Dictionary) -> void:
	if action_in_flight:
		return
	if test_mode:
		test_actions.append({"action": action, "args": args})
		if test_responder.is_valid():
			var r: Array = test_responder.call(action, args)
			_on_action_result(action, bool(r[0]), r[1])
		return
	action_in_flight = true
	Backend.post("/action", {"action": action, "args": args}, func(ok: bool, data: Dictionary) -> void:
		action_in_flight = false
		_on_action_result(action, ok, data))


## The answer to an action. Refused (ok false in the body, or no answer): its message is shown and nothing else
## happens - no state, no panel, no animation. Accepted: the state is mirrored, then the action's own feedback.
func _on_action_result(action: String, ok: bool, data: Dictionary) -> void:
	if not accepted(ok, data):
		last_refusal = str(data.get("reason", "error"))
		hud.toast(str(data.get("message", "")), UITheme.DANGER)
		return
	last_refusal = ""
	apply_state(data.get("state", {}) if data.get("state") is Dictionary else {})
	var effects: Dictionary = data.get("effects", {}) if data.get("effects") is Dictionary else {}
	hud.toast(str(data.get("message", "")), UITheme.PARCHMENT)
	for item_id in effects.get("items_added", []):
		hud.toast("Obtained: " + _item_name(str(item_id)), UITheme.GOLD, 5.0)
	match action:
		"read_book":
			book_ui.show_book(str(effects.get("title", "")), str(effects.get("text", "")))
			_update_controls()
		"view_memory":  # the memory, in the book panel, while its figures stand in the hall
			if not ending_shown:
				book_ui.show_book(str(effects.get("title", "The Memory of the Hollow Night")), str(effects.get("text", "")))
				_update_controls()
		"open_door":
			if str(effects.get("voice", "")) != "":
				_voice(str(effects["voice"]), str(effects.get("voice_speaker", "")))
		"use_reagent":
			if effects.get("reagent") == "wrong" and not player.dead:   # a fatal vial: the death pose stays (review RC-3)
				player.visual.play_once("Hit_A")
				_shake()
		"light_brazier":
			if effects.get("puzzle") == "reset":
				_flash_braziers()
		"drink_potion":
			player.visual.play_once("Use_Item")
		"fight_shadow", "fight_hollow_knight", "fight_guardians":
			_combat_visuals(action, effects)


## A voice from somewhere else (the Shadow's, when the sun seal opens): a subtitle over the screen and a toast.
func _voice(text: String, speaker: String) -> void:
	last_voice = text
	var who := "A voice rises from far below" if speaker == "shadow" else "A voice"
	hud.narrate("%s:  \"%s\"" % [who, text], 14.0)
	narration_area = ""  # a voice is not an area's description: it may follow the player
	hud.toast(who + "...", UITheme.VIOLET, 4.0)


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
## F: an explicit attack on a foe in reach (like the Talk/Attack menu's Attack), the nearest one if several are;
## otherwise a swing at the air that changes nothing. Friendly, defeated and redeemed characters are never struck.
func _on_attack() -> void:
	# Keys are not clicks: F works while the right button turns the camera (found in review); only panels,
	# the ending, death and a request in flight stop it.
	if _busy() or attack_cooldown > 0.0 or not swing.is_empty():
		return
	if walk_intent == "attack":
		return  # an approach is under way and swings on arrival; an air swing now would only start the cooldown
	var target: NPC = null
	var best := INF
	for id in ENEMIES:
		var foe: NPC = refs.get("npc_" + id)
		if foe == null or not npc_available(foe) or npc_disposition(foe) == "friendly" or not npc_in_attack_range(foe):
			continue
		var d := player.global_position.distance_to(strike_point(foe))
		if d < best:
			best = d
			target = foe
	if target != null:
		attack_npc(target)
		return
	attack_cooldown = ATTACK_COOLDOWN
	player.visual.play_once(SWINGS[0])
	for id in ENEMIES:
		var foe: NPC = refs.get("npc_" + id)
		if current_region == ENEMIES[id]["location"] and foe != null and npc_available(foe) and npc_disposition(foe) != "friendly":
			hud.toast("Get closer to %s to strike." % ENEMIES[id]["name"], UITheme.DIM, 2.0)
			break


## Starts a swing: the animation now, the blow when the blade lands (HIT_DELAY, _resolve_swing).
func _start_swing(npc: NPC) -> void:
	attack_cooldown = ATTACK_COOLDOWN
	swing_seq += 1
	swing = {"npc": npc, "id": swing_seq, "hit_at": _time + HIT_DELAY}
	player.look_at_point(npc.global_position)
	player.visual.play_once(SWINGS[swing_seq % SWINGS.size()])


## The blade lands. If the target is still in reach and nothing has opened in between, the backend is asked to
## apply the blow (the foe's action: fight_shadow, fight_hollow_knight or fight_guardians, numbered so it can be
## applied once only; the numbers are shared by all foes); the damage, the health bars and the hit reaction follow
## its answer. One swing sends at most one request.
func _resolve_swing() -> void:
	var npc: NPC = swing["npc"]
	var id: int = swing["id"]
	swing = {}
	if _busy():
		last_attack = "cancelled"
		return
	if not npc_available(npc) or npc_disposition(npc) == "friendly" or not npc_in_attack_range(npc, 0.6):
		last_attack = "missed"
		hud.toast("Your blow falls short.", UITheme.DIM, 1.6)
		return
	attack_requests += 1
	last_fight_action = str(ENEMIES[npc.npc_id]["action"])
	_do_action(last_fight_action, {"swing": id})


## The foe a fight action is about (fight_hollow_knight -> hollow_knight), or "".
static func enemy_of_action(action: String) -> String:
	for id in ENEMIES:
		if ENEMIES[id]["action"] == action:
			return id
	return ""


## A blow the backend applied: the damage number and sparks on the foe, its hit reaction (or, for the last blow,
## its fall: _sync_enemies), and its counter-attack on the player.
func _combat_visuals(action: String, effects: Dictionary) -> void:
	var id := enemy_of_action(action)
	var foe: NPC = refs.get("npc_" + id)
	if foe == null:
		return
	var e: Dictionary = ENEMIES[id]
	var struck: NPC = foe
	for n: NPC in npc_group(foe):   # the guardian the blade met: the nearer one
		if n.global_position.distance_to(player.global_position) < struck.global_position.distance_to(player.global_position):
			struck = n
	var dealt := -int(effects.get("enemy_delta", effects.get({"shadow": "shadow_delta", "hollow_knight": "knight_delta",
		"guardians": "guardians_delta"}[id], 0)))
	var fell := str(effects.get("defeated", "")) == id or enemy_status(id) == "defeated"
	if dealt > 0:
		struck.show_hit(dealt)
		_spark(struck.global_position + Vector3(0, struck.head_height * 0.7, 0))
		if not fell:  # the final blow plays the fall instead (_sync_enemies)
			for n: NPC in npc_group(foe):
				n.visual.play_once("Hit_A" if swing_seq % 2 == 1 else "Hit_B", e["idle"])
	if int(effects.get("health_delta", 0)) < 0:
		var tw := create_tween()
		tw.tween_interval(0.45)
		tw.tween_callback(func() -> void:
			if not fell:
				struck.visual.play_once(e["strike"], e["idle"])
			if not player.dead:  # a fatal counter-attack keeps the death pose (found in review)
				player.visual.play_once("Hit_A")
				_shake())


## A grey cloud of stone dust (the guardians crumbling).
func _dust(at: Vector3) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.emitting = false
	p.amount = 40
	p.lifetime = 1.6
	p.explosiveness = 0.7
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.8
	p.direction = Vector3.UP
	p.spread = 70.0
	p.initial_velocity_min = 0.4
	p.initial_velocity_max = 1.4
	p.gravity = Vector3(0, -0.6, 0)
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.4
	var qm := QuadMesh.new()
	qm.size = Vector2(0.45, 0.45)
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.55, 0.53, 0.52, 0.45)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.billboard_keep_scale = true
	qm.material = m
	p.mesh = qm
	p.position = at
	add_child(p)
	p.emitting = true
	get_tree().create_timer(2.5).timeout.connect(p.queue_free)


## A short flare of light that fades (a memory waking, a seal kindling).
func _flash_light(at: Vector3, color: Color, energy: float, animate: bool) -> void:
	if not animate:
		return
	var l := OmniLight3D.new()
	l.light_color = color
	l.light_energy = energy
	l.omni_range = 9.0
	l.position = at
	l.light_cull_mask = 0xFFFFF
	add_child(l)
	var tw := create_tween()
	tw.tween_property(l, "light_energy", 0.0, 1.6)
	tw.tween_callback(l.queue_free)


func _spark(at: Vector3) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.emitting = false
	p.amount = 24
	p.lifetime = 0.45
	p.explosiveness = 0.95
	p.direction = Vector3.UP
	p.spread = 80.0
	p.initial_velocity_min = 2.0
	p.initial_velocity_max = 4.5
	p.gravity = Vector3(0, -6, 0)
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.3
	var ramp := Gradient.new()   # bright, then fading out
	ramp.set_color(0, Color(1.0, 0.85, 0.55, 1.0))
	ramp.set_color(1, Color(1.0, 0.45, 0.2, 0.0))
	p.color_ramp = ramp
	var qm := QuadMesh.new()
	qm.size = Vector2(0.09, 0.09)   # sparks of 5-12 cm
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	# Without keep_scale a particle billboard ignores the particle's scale: the first windowed run drew every
	# spark as a 1 m opaque square that hid the Shadow (screenshot input_13).
	m.billboard_keep_scale = true
	m.vertex_color_use_as_albedo = true
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	qm.material = m
	p.mesh = qm
	p.position = at
	add_child(p)
	p.emitting = true
	get_tree().create_timer(1.0).timeout.connect(p.queue_free)


func _shake() -> void:
	var tw := create_tween()
	for i in 6:
		tw.tween_property(player.camera, "h_offset", randf_range(-0.12, 0.12), 0.04)
	tw.tween_property(player.camera, "h_offset", 0.0, 0.05)


# ---------------------------------------------------------------- dialogue
func _start_talk(npc_id: String) -> void:
	cancel_pending_actions("conversation")  # no walk or swing goes on into a conversation
	last_talk_request = npc_id
	if test_mode:
		return
	action_in_flight = true
	Backend.post("/talk", {"npc": npc_id}, func(ok: bool, data: Dictionary) -> void:
		_on_talk_reply(npc_id, ok, data))


## The answer to /talk: the conversation opens only if the backend accepted it (ok in the body as well).
func _on_talk_reply(npc_id: String, ok: bool, data: Dictionary) -> void:
	action_in_flight = false
	if not accepted(ok, data):
		last_refusal = str(data.get("reason", "error"))
		hud.toast(refusal_text(data, "They do not answer."), UITheme.DANGER)
		return
	if ending_shown:
		return
	open_dialogue(npc_id, data)
	apply_state(data.get("state", {}) if data.get("state") is Dictionary else {})
	_update_controls()


## The suggested lines for a character now: the opening ones (NPC_QUICK), or ones that fit the phase of the story -
## what the player has found, Sir Aldric's key, confession and verdict, how the Hollow Knight stands, and for the
## Shadow the memory, Corvin understood and the seals. A line the phase has left behind is not offered ("Can you open
## the gate for me?" with the key in hand), nor one that would only hurt: an offer of peace while a seal is dark costs
## health (engine negotiate_shadow), so it is suggested only once the peace would be made (the Shadow's opening "I come
## in peace." was read as one by the local model, confirmed at 0.71). Once the tale has ended there are none. The open
## panel follows the state (apply_state).
func quick_lines(npc_id: String) -> Array:
	var s: Dictionary = Session.state
	if s.get("ending") != null:
		return []
	var flags: Dictionary = s.get("flags", {}) if s.get("flags") is Dictionary else {}
	var f := func(name: String) -> bool: return bool(flags.get(name, false))
	var evidence: Array = s.get("evidence", []) if s.get("evidence") is Array else []
	match npc_id:
		"aldric":
			var verdict := str(s["verdict"]) if s.get("verdict") != null else ""
			for v in ["forgiven", "condemned", "enlisted"]:
				if verdict == "" and f.call("aldric_" + v):
					verdict = v
			if verdict == "condemned":
				return ["What lies beneath the throne?", "Tell me about Warden Corvin.", "What happened to this castle?"]
			if verdict != "":
				return ["Thank you, Sir Aldric.", "What lies beneath the throne?", "Tell me about Warden Corvin."]
			if f.call("aldric_confessed"):
				return ["I forgive you.", "I cannot forgive you.", "Will you help me set right what you hid?"]
			if evidence.size() >= 3:
				return ["I have found Isolde's journal, the crystal and the decree.", "What did you do on the Hollow Night?", "Tell me about the Hollow Night."]
			if not evidence.is_empty():
				var names := {"isolde_journal": "I have found Isolde's journal.", "memory_crystal": "I have found the memory crystal.",
					"royal_decree": "I have found the royal decree."}
				return [names.get(evidence[0], "I have found evidence."), "What did you do on the Hollow Night?", "Tell me about the Hollow Night."]
			if f.call("aldric_offended"):   # he helps no one who threatened him until they apologise
				return ["I am sorry, Sir Aldric.", "What happened to this castle?", "Tell me about the Hollow Night."]
			if _holds("iron_key") or f.call("gate_open"):
				return ["What happened to this castle?", "Tell me about the Hollow Night.", "Who was Warden Corvin?"]
		"elowen":
			if f.call("found_contradiction"):
				return ["Who was Warden Corvin?", "Tell me about Lady Isolde.", "Which account is true?"]
			if f.call("reliquary_open") or f.call("knows_brazier_order"):   # the braziers lit, or the verse already told
				return ["Greetings, Archivist.", "What was the Hollow Night?", "Tell me about the Chronicle of Morvane."]
		"tomas":
			if _holds("royal_decree") and not f.call("tomas_passage_hint"):   # he knows where the council's stair runs
				return ["I have found the royal decree.", "Where does the council's stair run?", "What do you remember of the Hollow Night?"]
			if f.call("fountain_searched") or f.call("tomas_hint"):   # the key found, or he has told where it is
				return ["Tell me about the chapel.", "Who were the castle guard?", "What do you remember of the Hollow Night?"]
		"hollow_knight":
			if f.call("hollow_knight_redeemed") or enemy_status("hollow_knight") == "redeemed":
				return ["Thank you, Sir Gareth.", "What happened on the Hollow Night?", "Tell me about Warden Corvin."]
			if f.call("knows_knight_name") and f.call("memory_seen"):   # without the memory the name means nothing to him
				return ["Sir Gareth, captain of the guard.", "Do you remember your name?", "Stand aside. The night is over."]
		"shadow":
			if f.call("seal_truth") and f.call("seal_courage") and f.call("seal_mercy") and _holds("magical_rune"):
				return ["I offer you the Rune of Dawn.", "I offer you peace.", "What is the Heart of Dawn?"]
			if f.call("corvin_understood"):
				return ["Tell me about the three seals.", "What is the Heart of Dawn?", "Who were the lost souls?"]
			if f.call("memory_seen"):
				return ["I saw your memory. I know your sacrifice.", "Are you Warden Corvin?", "What do you want from me?"]
	return NPC_QUICK.get(npc_id, [])


## The open conversation's suggestions follow the state (after every reply, answer and late reply).
func _refresh_quick_lines() -> void:
	if dialogue != null and dialogue.visible and talking_npc != null:
		dialogue.set_suggestions(quick_lines(talking_npc.npc_id))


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
		quick_lines(npc_id), talking_npc, player_name())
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
##
## A refused turn (ok false in the body) only shows its message. A reply that carries a confirmation question
## ("confirm": {id, npc, action, question, accept, decline}) shows the character's line, then asks the question in
## the choice menu (the conversation stays open; nothing is applied until the player answers, POST /confirm).
func _on_dialogue_reply(ok: bool, data: Dictionary, conversation: int = -1) -> void:
	if conversation != -1 and conversation != dialogue_seq:
		if accepted(ok, data):
			apply_state(data.get("state", {}) if data.get("state") is Dictionary else {})
			if data.get("event") != null:
				hud.toast(str(data["event"]), UITheme.GOLD, 6.0)
		return
	dialogue.reply_received()
	if not accepted(ok, data):
		last_refusal = str(data.get("reason", "error"))
		dialogue.add_event(refusal_text(data, "The question is no longer open." if data.get("reason") == "no_pending" else "No answer came."))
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
	apply_state(data.get("state", {}) if data.get("state") is Dictionary else {})
	var confirm: Variant = data.get("confirm")
	if confirm is Dictionary and not (confirm as Dictionary).is_empty() and dialogue.visible and not ending_shown:
		ask_confirm(confirm)


## A character asks the player to confirm a verdict (U2): the question in the choice menu, Accept or Decline
## (Decline has the focus; Esc or a click beside the menu declines too). The text box is locked meanwhile, since a
## new line would drop the question the backend is waiting on.
func ask_confirm(confirm: Dictionary) -> void:
	pending_confirm = confirm
	dialogue.set_choosing(true)
	var who := str(talking_npc.display_name) if talking_npc != null else ""
	var screen := get_viewport().get_visible_rect().size
	open_menu({"kind": "dialogue_confirm", "confirm": confirm}, who, str(confirm.get("question", "Are you sure?")),
		[{"id": "accept", "label": str(confirm.get("accept", "Yes"))}, {"id": "decline", "label": str(confirm.get("decline", "Not yet")), "focus": true}],
		Vector2(screen.x / 2.0, screen.y * 0.18))


## Sends the player's answer (POST /confirm {id, accept}); the reply has the shape of a /dialogue reply.
func _answer_confirm(confirm: Dictionary, accept: bool) -> void:
	pending_confirm = {}
	dialogue.set_choosing(false)
	if not dialogue.visible:
		return
	dialogue.add_event("You answer: " + str(confirm.get("accept" if accept else "decline", "Yes" if accept else "Not yet")))
	dialogue._set_waiting(true)
	var body := {"id": str(confirm.get("id", "")), "accept": accept}
	var conversation := dialogue_seq
	if test_mode:
		test_requests.append({"path": "/confirm", "body": body})
		if test_responder.is_valid():
			var r: Array = test_responder.call("confirm", body)
			_on_dialogue_reply(bool(r[0]), r[1], conversation)
		return
	Backend.post("/confirm", body, func(ok: bool, data: Dictionary) -> void:
		_on_dialogue_reply(ok, data, conversation), 90.0)


func _end_talk() -> void:
	dialogue_seq += 1
	if str(choice_context.get("kind", "")) == "dialogue_confirm":  # the question goes with the conversation
		choice_menu.visible = false
		choice_context = {}
		_update_controls()
	pending_confirm = {}
	dialogue.set_choosing(false)
	dialogue.visible = false
	hud.narration_label.visible = true
	if talking_npc:
		talking_npc.end_talk()
		talking_npc = null
	_update_controls()


# ------------------------------------------------------------------ endings
## The four endings (E5, E6), each with its scene before the ending screen:
##  A peaceful_victory - golden light floods the Heart chamber and the freed souls rise as motes of light;
##  B combat_victory   - the Heart shatters in red and violet sparks and the crypt goes grey;
##  C eternal_guardian - a violet aura binds the player to the Heart, then the castle gate, where a new traveller
##                       walks in (the vigil goes on);
##  defeat             - the player falls.
## A conversation that ended the game stays open a moment so its last line can be read. The epilogue is asked for
## as before.
func _on_ending(ending: String) -> void:
	ending_shown = true
	if choice_menu.visible:  # a late reply can end the game while the menu is open (found in review)
		choice_menu.visible = false
		choice_npc = null
		choice_context = {}
	_update_controls()
	if dialogue.visible:
		await get_tree().create_timer(3.0).timeout
		if dialogue.visible:
			_end_talk()
	hud.narration_label.visible = false  # an area narration showed under the ending panel (final combat run)
	hud.set_prompt("")
	hud.set_scene_mode(true)   # no location or objective over the scene's shots (final vigil run: the castle gate)
	ending_scene = ending
	match ending:
		"defeat":
			player.die()
		"combat_victory":
			_scene_heart_destroyed()
		"peaceful_victory":
			_scene_redemption()
		"eternal_guardian":
			_scene_vigil()
	await get_tree().create_timer(float(ENDING_SECONDS.get(ending, 2.5))).timeout
	hud.narration_label.visible = false
	var s: Dictionary = Session.state
	ending_ui.show_ending(ending, "Turns taken: %d    Health: %d / %d" % [int(s.get("turn", 0)), int(s.get("health", 0)), int(s.get("max_health", 100))], player_name())
	_update_controls()
	Backend.post("/narrate", {"kind": "epilogue"}, func(ok: bool, data: Dictionary) -> void:
		if accepted(ok, data):   # a refused one (HTTP 200, ok false) is not shown as an empty epilogue (review RC-5)
			ending_ui.set_epilogue(str(data.get("text", "")), bool(data.get("used_model", false)))
		else:
			ending_ui.set_epilogue("The tale is told.", false, false), 60.0)


## A camera of its own for an ending's scene, made current (the player's camera stays where it was).
func _scene_camera(at: Vector3, look: Vector3) -> Camera3D:
	if ending_camera == null:
		ending_camera = Camera3D.new()
		ending_camera.name = "EndingCamera"
		ending_camera.fov = 62.0
		add_child(ending_camera)
	ending_camera.global_position = at
	ending_camera.look_at(look, Vector3.UP)
	ending_camera.current = true
	return ending_camera


func _heart_at() -> Vector3:
	var heart: Node3D = refs.get("heart")
	return heart.global_position if heart else Vector3(0, -6.9, 18.5)


## Motes of light that rise (the souls set free, the aura of the vigil) or burst (the Heart shattering).
func _burst(at: Vector3, colors: Array, amount: int, rise: bool, seconds: float) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = amount
	p.lifetime = seconds
	p.one_shot = not rise
	p.explosiveness = 0.0 if rise else 0.92
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 2.4 if rise else 0.5
	p.direction = Vector3.UP
	p.spread = 25.0 if rise else 180.0
	p.initial_velocity_min = 0.8 if rise else 3.0
	p.initial_velocity_max = 1.8 if rise else 7.5
	p.gravity = Vector3(0, 0.6, 0) if rise else Vector3(0, -4.0, 0)
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.4
	var ramp := Gradient.new()
	ramp.set_color(0, colors[0])
	ramp.set_color(1, Color(colors[1].r, colors[1].g, colors[1].b, 0.0))
	p.color_ramp = ramp
	var qm := QuadMesh.new()
	qm.size = Vector2(0.12, 0.12)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.billboard_keep_scale = true
	m.vertex_color_use_as_albedo = true
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	qm.material = m
	p.mesh = qm
	p.position = at
	add_child(p)
	p.emitting = true
	return p


## A: the Shadow is redeemed. Its light turns gold and it fades; golden light floods the Heart chamber and the
## souls rise from the Heart as motes of light.
func _scene_redemption() -> void:
	player.visual.play_once("Cheer")
	var shadow: NPC = refs.get("npc_shadow")
	var tw := create_tween()
	if shadow:
		shadow.tag.visible = false
		if shadow.has_meta("smoke"):
			(shadow.get_meta("smoke") as CPUParticles3D).emitting = false
		var glow: OmniLight3D = shadow.get_meta("glow") if shadow.has_meta("glow") else null
		if glow:
			tw.tween_property(glow, "light_color", Color(1.0, 0.85, 0.5), 1.2)
			tw.parallel().tween_property(glow, "light_energy", 9.0, 1.2)
		tw.tween_property(shadow, "scale", Vector3(0.01, 0.01, 0.01), 0.8)
		tw.tween_callback(func() -> void: shadow.visible = false)
	tw.tween_callback(func() -> void:
		var h := _heart_at()
		_scene_camera(h + Vector3(0.0, 0.6, -5.6), h + Vector3(0, 0.4, 0))
		var hl: OmniLight3D = refs.get("heart_light")
		if hl:
			var flood := create_tween().set_parallel(true)
			flood.tween_property(hl, "light_color", Color(1.0, 0.86, 0.52), 1.4)
			flood.tween_property(hl, "light_energy", 14.0, 1.8)
			flood.tween_property(hl, "omni_range", 22.0, 1.8)
		var gold := OmniLight3D.new()
		gold.light_color = Color(1.0, 0.82, 0.45)
		gold.light_energy = 0.0
		gold.omni_range = 18.0
		gold.light_cull_mask = 0xFFFFF
		gold.position = h + Vector3(0, 2.0, 0)
		add_child(gold)
		create_tween().tween_property(gold, "light_energy", 6.0, 1.6)
		_burst(h + Vector3(0, -1.0, 0), [Color(1.0, 0.95, 0.7, 1.0), Color(1.0, 0.8, 0.4)], 90, true, 3.2)
		var cam_rise := create_tween()
		cam_rise.tween_property(ending_camera, "global_position:y", h.y + 2.4, 2.6).set_trans(Tween.TRANS_SINE))


## B: the Heart is destroyed. It trembles and shatters in red and violet sparks, its light dies, and the colour
## drains from the crypt.
func _scene_heart_destroyed() -> void:
	_set_shadow_down(true, true)   # its name floated over the ending title (final combat run)
	var h := _heart_at()
	var heart: Node3D = refs.get("heart")
	_scene_camera(h + Vector3(2.2, -0.2, -5.4), h)
	var tw := create_tween()
	if heart:
		for i in 6:
			tw.tween_property(heart, "position:x", heart.position.x + (0.08 if i % 2 == 0 else -0.08), 0.08)
		tw.tween_property(heart, "position:x", heart.position.x, 0.08)
	tw.tween_callback(func() -> void:
		if heart:
			heart.visible = false
		_show(refs.get("heart_motes"), false)
		_burst(h, [Color(1.0, 0.25, 0.2, 1.0), Color(0.6, 0.2, 1.0)], 140, false, 1.6)
		_burst(h, [Color(0.75, 0.35, 1.0, 1.0), Color(1.0, 0.3, 0.3)], 80, false, 1.2)
		_spark(h)
		var hl: OmniLight3D = refs.get("heart_light")
		if hl:
			hl.light_color = Color(1.0, 0.3, 0.25)
			hl.light_energy = 12.0
			create_tween().tween_property(hl, "light_energy", 0.0, 1.4)
		_shake())
	tw.tween_interval(0.8)
	tw.tween_callback(func() -> void:
		var shadow: NPC = refs.get("npc_shadow")
		if shadow:  # the crypt, where the Shadow fell, as the colour drains away
			_scene_camera(shadow.global_position + Vector3(4.5, 2.6, -5.5), shadow.global_position + Vector3(0, 0.6, 0))
		var env: Environment = refs.get("environment")
		if env:
			env.adjustment_enabled = true
			var grey := create_tween().set_parallel(true)
			grey.tween_property(env, "adjustment_saturation", 0.12, 2.2)
			grey.tween_property(env, "adjustment_brightness", 0.8, 2.2))


## C: the player takes up the vigil. A violet aura and chains of light bind the player to the Heart; then, at the
## castle gate, a new traveller walks in, as the player once did.
func _scene_vigil() -> void:
	var h := _heart_at()
	player.look_at_point(h)
	player.visual.play_once("Spellcast_Raise", "Spellcasting")
	var me := player.global_position
	# Behind the player and to one side, measured on the floor from the Heart and kept within 5 m of it, so the
	# camera stays inside the chamber (the Heart floats 2.1 m up; a 3D offset put it under the floor, past the door).
	var flat := Vector3(me.x - h.x, 0.0, me.z - h.z)
	var away := flat.normalized() if flat.length() > 0.3 else Vector3(0, 0, -1)
	var cam := Vector3(h.x, me.y + 3.0, h.z) + away * clampf(flat.length() + 2.6, 4.2, 5.0) + away.cross(Vector3.UP) * 1.6
	_scene_camera(cam, (me + h) / 2.0 + Vector3(0, 0.6, 0))
	var aura := _burst(me + Vector3(0, 1.0, 0), [Color(0.8, 0.5, 1.0, 1.0), Color(0.45, 0.15, 0.9)], 70, true, 1.6)
	aura.emission_sphere_radius = 0.9
	var violet := OmniLight3D.new()
	violet.light_color = Color(0.7, 0.4, 1.0)
	violet.light_energy = 0.0
	violet.omni_range = 7.0
	violet.light_cull_mask = 0xFFFFF
	violet.position = me + Vector3(0, 1.6, 0)
	add_child(violet)
	create_tween().tween_property(violet, "light_energy", 4.0, 1.2)
	var chains := Node3D.new()
	chains.name = "VigilChains"
	add_child(chains)
	var lit := StandardMaterial3D.new()
	lit.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	lit.albedo_color = Color(0.75, 0.45, 1.0, 0.8)
	lit.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	lit.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	for off: Vector3 in [Vector3(0.35, 1.3, 0), Vector3(-0.35, 1.0, 0), Vector3(0, 0.6, 0.3)]:
		var a := h
		var b := me + off
		var link := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = 0.03
		cyl.bottom_radius = 0.03
		cyl.height = a.distance_to(b)
		link.mesh = cyl
		link.material_override = lit
		chains.add_child(link)
		link.global_position = (a + b) / 2.0
		link.look_at(b, Vector3.UP if absf((b - a).normalized().y) < 0.95 else Vector3.RIGHT)
		link.rotate_object_local(Vector3.RIGHT, PI / 2.0)
		link.scale = Vector3(1, 0.01, 1)
		create_tween().tween_property(link, "scale", Vector3.ONE, 1.0).set_delay(0.3)
	var hl: OmniLight3D = refs.get("heart_light")
	if hl:
		create_tween().tween_property(hl, "light_color", Color(0.7, 0.35, 1.0), 1.5)
	var shadow: NPC = refs.get("npc_shadow")
	if shadow:  # Corvin is free: the Shadow fades away
		shadow.tag.visible = false
		create_tween().tween_property(shadow, "scale", Vector3(0.01, 0.01, 0.01), 2.0)
	var tw := create_tween()
	tw.tween_interval(3.2)
	tw.tween_callback(_scene_new_traveller)


## The castle gate long after: a hooded traveller walks in towards the portcullis.
func _scene_new_traveller() -> void:
	var traveller := CharacterModel.new()
	traveller.name = "NewTraveller"
	add_child(traveller)
	traveller.setup(CastleBuilder.CHR + "Rogue_Hooded.glb", LevelThree.ROGUE_HIDE)
	traveller.scale = Vector3.ONE * 0.85
	traveller.position = Vector3(0, 0, 23.0)
	traveller.rotation.y = PI          # facing -Z, into the castle
	traveller.play("Walking_A")
	_scene_camera(Vector3(2.4, 2.0, 13.2), Vector3(0, 1.0, 20.0))
	var tw := create_tween()
	tw.tween_property(traveller, "position:z", 17.0, 3.4)
	tw.tween_callback(func() -> void: traveller.play("Idle"))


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
		_on_save_reply(slot, silent, ok, data))


## The answer to /save: "saved" only when the body says ok; a refused save always says why (even an autosave).
func _on_save_reply(slot: String, silent: bool, ok: bool, data: Dictionary) -> void:
	if not accepted(ok, data):
		last_refusal = str(data.get("reason", "error"))
		hud.toast("Save failed: " + refusal_text(data, "the game could not be written."), UITheme.DANGER)
	elif not silent:
		hud.toast("Game saved (%s)." % slot.capitalize(), UITheme.GOLD)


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
