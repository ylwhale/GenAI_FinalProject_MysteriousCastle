extends Node
## Automated playthrough (user arg `--autoplay`) of the three storeys of "The Curse of Morvane". It captures real
## gameplay screenshots and is the end-to-end test of the client with the real backend and the local model.
##
## It drives the entry points a human uses - walking into areas, the interact key [E], left clicks on characters
## and objects (then the walk there), typing into the dialogue box and pressing Enter, the menus (Talk/Attack, the
## vials, the Seal of Truth, the Heart, a character's confirmation question), the journal and inventory keys and
## combat clicks - and never calls a state-changing backend endpoint itself. Long moves are teleports from one
## location into the next, just across the doorway between them, so every change of location is still requested
## from the backend by the game's own border check and validated there (adjacent locations and open doors only);
## inside a location the player is put next to what is used. Dialogue is free text answered by the real local
## model, so outcomes vary: each conversation is retried with rephrasings, and every attempt is logged.
##
## Routes (--route=):
##   peaceful  ending peaceful_victory. Level I: Sir Aldric asked for the key, Tomas's hint, the fountain, the
##             library, both accounts, the Vigil Verse, the braziers, the rune; the barracks' Roll and Oath and the
##             chapel's Book of the Lost; the sun seal (the voice). Level II: the portrait, the desk and the journal
##             (read from the inventory); the notes, the silver vial, the crystal; the Hall of Memories; the Hollow
##             Knight persuaded by his name and the memory; the decree. Sir Aldric's confession, "forgive" confirmed
##             in the menu; the hidden door. Level III: the Seal of Truth (the council), the oath at the Oath Stone,
##             the Seal of Courage, the prison gate; the Shadow told that his sacrifice is understood; the lost souls
##             remembered and the Seal of Mercy; the offer of peace.
##   combat    ending combat_victory: one wrong vial, the Hollow Knight fought, Sir Aldric condemned, the stone
##             guardians fought, the Shadow struck down, the heart door, "Destroy the Heart" in the Heart's menu.
##   vigil     ending eternal_guardian: the Hollow Knight fought, Sir Aldric enlisted (he teaches the oath), the
##             Seals of Truth and Courage, Corvin understood, the heart door, "Take up the vigil" and its second
##             confirmation.
## Otherwise each route takes the shortest legal path.
##
## Extra user args: --shots=<dir>  --quit-after  --route=peaceful|combat|vigil
## Writes <shots>/autoplay_log_<route>.txt; with --quit-after the exit code is 0 only when the route's ending was
## reached with no failure.

const EXPECTED := {"peaceful": "peaceful_victory", "combat": "combat_victory", "vigil": "eternal_guardian"}
const VIAL_IDS := ["vial_silver", "vial_crimson", "vial_violet"]   # one menu for the three

## Player poses for the room screenshots: position (feet), facing (degrees, 0 = north / -Z, 90 = west), camera
## pitch (degrees, negative looks down). Each lies inside its location (tests/visual_probe.gd uses the same poses).
const VIEWS := {
	"castle_gate": [Vector3(0, 0.1, 20), 0.0, -16.0],
	"courtyard": [Vector3(0, 0.1, 5), 0.0, -10.0],
	"library": [Vector3(-19.5, 0.1, -10), 90.0, -12.0],
	"barracks": [Vector3(-20, 0.1, 16), 90.0, -12.0],
	"chapel": [Vector3(0, 0.1, -25), 0.0, -10.0],
	"east_stair": [Vector3(20, 4.6, 22), 90.0, 6.0],
	"east_stair_top": [Vector3(14, 9.1, 10), 180.0, -22.0],
	"royal_gallery": [Vector3(12, 9.1, 2), 0.0, -6.0],
	"royal_hall": [Vector3(0, 9.1, 18), 180.0, -4.0],
	"bedchamber": [Vector3(-20, 9.1, 16), 90.0, -10.0],
	"alchemy_lab": [Vector3(-22, 9.1, -5), 30.0, -10.0],
	"hall_of_memories": [Vector3(21, 9.1, -5), -45.0, -10.0],
	"throne_room": [Vector3(0, 9.1, -22.5), 0.0, -5.0],
	"hidden_stair": [Vector3(16, 0.1, -33), 180.0, -28.0],
	"catacombs": [Vector3(-4, -8.9, -24), 0.0, -8.0],
	"lost_souls": [Vector3(-6, -8.9, -12), 90.0, -10.0],
	"guardians_hall": [Vector3(6, -8.9, -16), 180.0, -5.0],
	"crypt": [Vector3(4, -8.9, -1.5), 180.0, -5.0],
	"heart_chamber": [Vector3(-5, -8.9, 15), -125.0, 0.0],
}

# What the player says. Every line is free text for the real model; the later lines of a list are rephrasings,
# used only when the earlier ones did not reach the conversation's goal.
const ALDRIC_KEY := [
	"Good evening, Sir Aldric. I have come to lift the curse on this castle. Would you trust me with the gate key?",
	"I give you my word that I will protect the castle and its people. Please lend me the key so I can help.",
	"Please, noble knight, I only want to help end the Shadow's curse. May I have the iron key?"]
const TOMAS_HINT := [
	"Hello, Tomas. Have you seen a brass key anywhere? The library door is locked.",
	"Please, it matters. Do you know where the library key went?",
	"Tomas, I need the library key to stop the Shadow. Where could it be?"]
const KNIGHT_NAME := [
	"Sir Gareth Vane, captain of the Morvane Guard: I know your true name. I saw the memory of the Hollow Night. Remember who you were.",
	"Gareth, you were the captain of the guard. Remember your name, and remember Warden Corvin.",
	"Your name is Sir Gareth Vane. You were captain of the guard on the Hollow Night. Remember who you once were."]
const CONFESS := [
	"Sir Aldric, I have found Isolde's journal, the memory crystal and the royal decree. Confess what you did on the Hollow Night.",
	"Here is the proof: Isolde's journal, the memory crystal and the council's decree. Admit the truth, Sir Aldric.",
	"I hold all three fragments of the truth. What did you do on the Hollow Night, Sir Aldric?"]
const FORGIVE := [
	"I forgive you, Sir Aldric.",
	"Sir Aldric, you are forgiven. I pardon you for your part in the lie.",
	"I forgive you. You kept the council's lie, but you have told the truth now."]
const CONDEMN := [
	"I cannot forgive you, Sir Aldric. You are guilty, and I condemn you for the lie.",
	"You are condemned, Sir Aldric. You deserve no forgiveness for what you hid.",
	"I will never forgive you. I judge you guilty of the council's lie."]
const ENLIST := [
	"Sir Aldric, help me end the curse. Teach me the oath of the guard and stand with me to set right what you hid.",
	"Help me end the curse, Sir Aldric, and set right what you hid.",
	"Will you help me break the curse, Sir Aldric? Teach me the oath and atone with me."]
const SACRIFICE := [
	"I saw your memory of the Hollow Night. I understand your sacrifice, Corvin: you bound the darkness with your own life.",
	"Warden Corvin, I have seen the memory. You were never the villain; you gave yourself to save them all.",
	"I watched your memory. I know what you did: you held the Heart's hunger with your life. It was not your fault."]
const PEACE := [
	"Warden Corvin, the three seals burn and I bring the Rune of Dawn. I offer you peace; rest now.",
	"I offer you the Rune of Dawn, in peace. Let the morning come at last, Corvin.",
	"Corvin, take the Rune of Dawn. I want no fight; I offer you peace and set you free."]

var game
var shots_dir: String = ""
var take_shots: bool = true
var route: String = "peaceful"
var log_lines: PackedStringArray = []
var failures: PackedStringArray = []
var conversations: Array = []   # {npc, goal, attempts, reached, seconds} per conversation (the summary at the end)
var shots_taken: int = 0
var _t0: int = 0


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


# ------------------------------------------------------------------ basics
func _log(text: String) -> void:
	var line := "[%7.1fs] %s" % [Time.get_ticks_msec() / 1000.0, text]
	print("AUTOPLAY ", line)
	log_lines.append(line)


func _fail(text: String) -> void:
	failures.append(text)
	_log("FAIL: " + text)


## The capture is the viewport texture, which follows the window: a window that something shrank during a run
## (seen in the v3 offline test) gave small screenshots, so the project's size is restored before each capture.
func _restore_window_size() -> void:
	var want := Vector2i(int(ProjectSettings.get_setting("display/window/size/viewport_width")),
			int(ProjectSettings.get_setting("display/window/size/viewport_height")))
	var w := get_window()
	if w.mode != Window.MODE_WINDOWED or w.size == want:
		return
	_log("window was resized to %dx%d; restoring %dx%d before the screenshot" % [w.size.x, w.size.y, want.x, want.y])
	w.size = want
	await wait_until(func() -> bool: return w.size == want, 2.0)
	for i in 3:
		await get_tree().process_frame


func shot(file: String) -> void:
	if not take_shots:
		return
	await _restore_window_size()
	await get_tree().create_timer(0.25).timeout
	var drawn := [false]
	RenderingServer.frame_post_draw.connect(func() -> void: drawn[0] = true, CONNECT_ONE_SHOT)
	if not await wait_until(func() -> bool: return drawn[0], 5.0):
		_fail("window not drawn for 5 s (minimized/occluded?) - screenshot %s skipped" % file)
		return
	var img := get_viewport().get_texture().get_image()
	if img.get_size() != Vector2i(int(ProjectSettings.get_setting("display/window/size/viewport_width")),
			int(ProjectSettings.get_setting("display/window/size/viewport_height"))):
		_log("WARNING: screenshot %s is %dx%d, not the project size" % [file, img.get_width(), img.get_height()])
	img.save_png(shots_dir.path_join(file + ".png"))
	shots_taken += 1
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


func holds(item: String) -> bool:
	return Session.has_item(item)


## The game is idle: no request in flight, no area change pending, the navigation mesh in use is the current one.
func settled() -> bool:
	return not game.action_in_flight and game.region_request == "" and game.nav_synced()


func status_line() -> String:
	var s: Dictionary = Session.state
	return "health=%s knight=%s guardians=%s shadow=%s" % [s.get("health"), s.get("knight_hp"), s.get("guardians_hp"), s.get("shadow_hp")]


# ------------------------------------------------------------- real input
func press_key(code: int) -> void:
	for pressed in [true, false]:
		var ev := InputEventKey.new()
		ev.keycode = code
		ev.physical_keycode = code
		ev.pressed = pressed
		Input.parse_input_event(ev)
		await get_tree().process_frame


## Typed characters (key events carrying the character, as a keyboard sends them), one per frame.
func type_text(text: String) -> void:
	for i in text.length():
		for pressed in [true, false]:
			var ev := InputEventKey.new()
			ev.unicode = text.unicode_at(i)
			ev.pressed = pressed
			Input.parse_input_event(ev)
		await get_tree().process_frame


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


func wheel_at(canvas_pos: Vector2, button: int, times: int) -> void:
	var window_pos: Vector2 = get_viewport().get_final_transform() * canvas_pos
	for i in times:
		for pressed in [true, false]:
			var ev := InputEventMouseButton.new()
			ev.button_index = button
			ev.pressed = pressed
			ev.position = window_pos
			ev.global_position = window_pos
			Input.parse_input_event(ev)
		await get_tree().process_frame


func screen_pos(npc: NPC) -> Vector2:
	return game.player.camera.unproject_position(npc.global_position + Vector3(0, npc.head_height * 0.6, 0))


func button_center(b: Control) -> Vector2:
	return b.get_global_rect().get_center()


# ---------------------------------------------------------------- movement
func go_to(pos: Vector3, look_at: Vector3) -> void:
	game.player.global_position = pos
	game.player.velocity = Vector3.ZERO
	game.face_camera_to(look_at)
	game.player.look_at_point(look_at)
	await wait(0.3)


## A screenshot pose inside the current location (VIEWS): the camera's pitch is set as a player would with a drag
## of the right mouse button, and put back afterwards.
func view(key: String, file: String, settle: float = 2.0) -> void:
	var v: Array = VIEWS[key]
	var pos: Vector3 = v[0]
	if game.region_at(pos) != game.current_region:
		_fail("view %s lies in %s, not in %s" % [key, game.region_at(pos), game.current_region])
		return
	var yaw := deg_to_rad(float(v[1]))
	await go_to(pos, pos + Vector3(-sin(yaw), 0.0, -cos(yaw)) * 6.0)
	var pitch: Node3D = game.player.camera_pitch
	var before := pitch.rotation.x
	pitch.rotation.x = deg_to_rad(float(v[2]))
	await wait(settle)
	await shot(file)
	pitch.rotation.x = before


## One step into a neighbouring location: the player is put just across the doorway between the two (the nearest
## one if there are several), on a walkable spot, and the game's border check asks the backend to enter the area.
## The backend refuses a location that is not adjacent or a door that is closed; the game then puts the player back.
func step_into(area: String) -> bool:
	var from: String = game.current_region
	if from == area:
		return true
	await wait_until(func() -> bool: return game.region_request == "" and not game.action_in_flight, 15.0)
	var entry: Variant = entry_point(from, area)
	if entry == null:
		_fail("no doorway from %s to %s" % [from, area])
		return false
	var p: Vector3 = entry
	await go_to(p, p + (p - game.player.global_position).normalized() * 4.0 + Vector3(0, 1.0, 0))
	if not await wait_until(func() -> bool: return game.current_region == area and game.region_request == "", 15.0):
		_fail("did not enter %s from %s (refusal: %s, now in %s)" % [area, from, game.last_refusal, game.current_region])
		return false
	_log("entered %s (from %s)" % [area, from])
	return true


func travel(areas: Array) -> bool:
	for a in areas:
		if not await step_into(str(a)):
			return false
	return true


## A point just inside `to`, across a doorway from `from` (CastleBuilder crossings), on the navigation mesh.
func entry_point(from: String, to: String) -> Variant:
	var map: RID = game.get_world_3d().navigation_map
	var me: Vector3 = game.player.global_position
	var best: Variant = null
	var best_d := INF
	for c: Dictionary in game.refs["crossings"]:
		var pair: Array = c["between"]
		if not (from in pair and to in pair):
			continue
		var at: Vector3 = c["at"]
		for dist: float in [1.8, 2.6, 3.4]:
			var found := false
			for d: Vector3 in [Vector3(1, 0, 0), Vector3(-1, 0, 0), Vector3(0, 0, 1), Vector3(0, 0, -1)]:
				var p: Vector3 = at + d * dist + Vector3(0, 0.1, 0)
				if game.region_at(p) != to:
					continue
				var q: Vector3 = NavigationServer3D.map_get_closest_point(map, p)
				if Vector2(q.x - p.x, q.z - p.z).length() > 0.35 or absf(q.y - at.y) > 0.6:
					continue
				var dd := me.distance_to(at)
				if dd < best_d:
					best_d = dd
					best = p
				found = true
				break
			if found:
				break
	return best


## A walkable spot from which the interactable is the nearest usable thing in reach ([E] uses it), preferably on its
## side towards the middle of the room (the camera behind the player then looks at it). `alike` are interactables
## that do the same (the three vials open one menu) and may be nearer.
func stand_spot(it: Interactable, alike: Array = []) -> Variant:
	var map: RID = game.get_world_3d().navigation_map
	var c := it.global_position
	var floor_y := CastleBuilder.storey_floor(c.y)
	var region: String = game.current_region
	var rects: Array = game.builder.regions[region]["rects"]
	var room := (rects[0] as Rect2).get_center()
	for rect: Rect2 in rects:
		if rect.grow(1.0).has_point(Vector2(c.x, c.z)):
			room = rect.get_center()
	var toward := atan2(room.y - c.z, room.x - c.x)
	for r: float in [1.5, 1.9, 1.2, 2.3, 0.9, 2.7, 3.1, 3.4]:
		for k in 24:
			var a := toward + ceilf(k / 2.0) * deg_to_rad(15.0) * (1.0 if k % 2 == 1 else -1.0)
			var p := Vector3(c.x + cos(a) * r, floor_y + 0.1, c.z + sin(a) * r)
			if game.region_at(p) != region:
				continue
			var q: Vector3 = NavigationServer3D.map_get_closest_point(map, p)
			if Vector2(q.x - p.x, q.z - p.z).length() > 0.3 or absf(q.y - floor_y) > 0.6:
				continue
			var head := p + Vector3(0, 1.0, 0)
			var d := head.distance_to(c)
			if d > it.radius - 0.25:
				continue
			var clash := false
			for other: Interactable in game.refs["interactables"]:
				if other != it and other.enabled and not other.id in alike and head.distance_to(other.global_position) < other.radius \
						and head.distance_to(other.global_position) <= d + 0.05:
					clash = true
					break
			if not clash:
				return p
	return null


# ------------------------------------------------------------------ objects
## Uses an object with the interact key: the player is put next to it, waits until it is the prompt's target, and
## presses [E]. `done` checks the outcome in the state; a refused action fails with the backend's reason. `alike`
## as in stand_spot.
func use(id: String, done: Callable = Callable(), alike: Array = []) -> bool:
	var it: Interactable = game.interactable(id)
	if it == null:
		_fail("no interactable " + id)
		return false
	await wait_until(settled, 10.0)
	if not it.enabled:
		_fail("%s is not usable now" % id)
		return false
	var spot: Variant = stand_spot(it, alike)
	if spot == null:
		_fail("no place to stand at %s in %s" % [id, game.current_region])
		return false
	await go_to(spot, it.global_position)
	var targeted := func() -> bool: return (game.nearest == it or (game.nearest != null and game.nearest.id in alike)) and not game.action_in_flight
	if not await wait_until(targeted, 5.0):
		_fail("could not reach %s (the prompt is for %s)" % [id, game.nearest.id if game.nearest != null else "nothing"])
		return false
	var prompt: String = game.hud.prompt_label.text
	game.last_refusal = "pending"
	await press_key(KEY_E)
	if game.choice_menu.visible:
		_log("[E] %s (\"%s\"): the %s menu" % [id, prompt, game.choice_context.get("kind", "?")])
		return true
	await wait_until(func() -> bool: return not game.action_in_flight, 30.0)
	await wait(0.3)
	var ok: bool = game.last_refusal == "" and (not done.is_valid() or done.call())
	_log("[E] %s (\"%s\"): %s  %s" % [id, prompt, "ok" if ok else "REFUSED (%s)" % game.last_refusal, status_line()])
	if not ok:
		_fail("using %s did not work (reason: %s)" % [id, game.last_refusal])
	return ok


## Reads a document in the world with [E]; the book panel opens, is photographed if `file` is given, and is closed
## with Esc.
func read(id: String, file: String = "") -> bool:
	if not await use(id):
		return false
	if not await wait_until(func() -> bool: return game.book_ui.visible, 3.0):
		_fail("the book panel did not open for " + id)
		return false
	_log("reading \"%s\"" % game.book_ui.title.text)
	if file != "":
		await wait(0.6)
		await shot(file)
	await close_panel()
	return true


## Esc closes the open panel (book, journal, inventory).
func close_panel() -> void:
	await press_key(KEY_ESCAPE)
	await wait(0.3)
	if game._ui_open() and not game.dialogue.visible:
		_fail("Esc did not close the panel")


## A screen point on the object that a left click would hit (the mouse ray meets its click box first).
func object_screen_point(it: Interactable) -> Variant:
	var cam: Camera3D = game.player.camera
	for dy: float in [0.0, -0.3, 0.3, -0.6, 0.6, -0.9]:
		var w := it.global_position + Vector3(0, dy, 0)
		if cam.is_position_behind(w):
			continue
		var sp := cam.unproject_position(w)
		var t: Dictionary = game.input_router.target_at(sp)
		if t.get("kind") == "object" and t.get("interactable") == it:
			return sp
	return null


## A left click on an object from `from` (a few metres away): the game walks there and uses it on arrival.
func click_object(id: String, from: Vector3, hover_file: String = "") -> bool:
	var it: Interactable = game.interactable(id)
	await go_to(from, it.global_position)
	await wait_until(settled, 10.0)
	var sp: Variant = object_screen_point(it)
	if sp == null:
		_fail("%s is not under the cursor from %s" % [id, from])
		return false
	if hover_file != "":
		game.test_pointer = sp  # the hover glow, without moving the user's real cursor
		await wait(0.3)
		await shot(hover_file)
		game.test_pointer = null
	game.last_click = ""
	click_at(sp)
	await wait_until(func() -> bool: return game.last_click != "", 2.0)
	_log("clicked %s from %.1f m: %s" % [id, from.distance_to(it.global_position), game.last_click])
	if not game.last_click in ["walk", "use"]:
		_fail("a click on %s did not use it (%s)" % [id, game.last_click])
		return false
	return true


## Answers the open menu with a click on an option's button.
func choose(option: String, menu_file: String = "") -> bool:
	if not await wait_until(func() -> bool: return game.choice_menu.visible, 15.0):
		_fail("no menu opened for " + option)
		return false
	await wait(0.4)
	var kind := str(game.choice_context.get("kind", ""))
	_log("menu %s: \"%s\" - %s, options %s" % [kind, game.choice_menu.title.text, game.choice_menu.text.text,
		game.choice_menu.option_buttons.keys()])
	if menu_file != "":
		await shot(menu_file)
	var b: Button = game.choice_menu.option_buttons.get(option)
	if b == null or b.disabled:
		_fail("the %s menu does not offer %s (%s)" % [kind, option, game.choice_menu.option_buttons.keys()])
		return false
	game.last_refusal = "pending"
	click_at(button_center(b))
	if not await wait_until(func() -> bool: return not game.choice_menu.visible or str(game.choice_context.get("kind", "")) != kind, 2.0):
		_fail("the click on %s did not answer the menu" % option)
		return false
	await wait(0.1)
	await wait_until(func() -> bool: return not game.action_in_flight, 30.0)
	await wait(0.3)
	_log("chose %s in the %s menu (%s)  %s" % [option, kind, "ok" if game.last_refusal in ["", "pending"] else game.last_refusal, status_line()])
	return true


# --------------------------------------------------------------- dialogue
## Starts a conversation the way a player does with the mouse: from a few metres away, a left click on the character
## (a real input event at its screen position); for a character that can also be fought, Talk in the Talk/Attack
## menu; then the walk along the navigation mesh, and the dialogue opening on arrival.
func talk(npc_id: String, start: Vector3, prefix: String = "") -> bool:
	var npc: NPC = game.refs["npc_" + npc_id]
	await go_to(start, npc.global_position + Vector3(0, 1.0, 0))
	await wait_until(settled, 10.0)
	var sp := screen_pos(npc)
	if prefix != "":
		game.test_pointer = sp  # the hover highlight, without moving the user's real cursor
		await wait(0.3)
		await shot(prefix + "a_hover_" + npc_id)
		game.test_pointer = null
	game.last_click = ""
	click_at(sp)
	if not await wait_until(func() -> bool: return game.last_click != "", 2.0):
		_fail("left click on %s was not registered" % npc_id)
		return false
	_log("clicked %s from %.1f m: %s" % [npc_id, game.player.global_position.distance_to(npc.global_position), game.last_click])
	if game.last_click == "choose":
		await wait(0.4)
		if prefix != "":
			await shot(prefix + "b_talk_or_attack_" + npc_id)
		click_at(button_center(game.choice_menu.talk_button))
		await wait_until(func() -> bool: return not game.choice_menu.visible, 2.0)
		_log("chose Talk: %s" % game.last_click)
	if prefix != "" and game.last_click == "walk":
		await wait(0.5)
		await shot(prefix + "c_click_to_walk_" + npc_id)
	if not await wait_until(func() -> bool: return game.dialogue.visible and not game.action_in_flight, 30.0):
		_fail("dialogue with %s did not open (click %s, walk %s)" % [npc_id, game.last_click, game.last_walk_result])
		return false
	_log("dialogue with %s open (walk: %s, %.1f m): \"%s\"" % [npc_id, game.last_walk_result,
		game.player.global_position.distance_to(npc.global_position), last_dialogue_line()])
	return true


## The newest line in the conversation panel (the greeting, or on a later visit the end of the history).
func last_dialogue_line() -> String:
	var text: String = game.dialogue.log_view.get_parsed_text().strip_edges()
	return text.get_slice("\n", text.get_slice_count("\n") - 1)


## Types a line into the dialogue box and presses Enter; returns the reply (the game's copy of it).
func say(text: String) -> Dictionary:
	var dl: DialogueUI = game.dialogue
	await wait_until(func() -> bool: return not dl.waiting and not dl.choosing, 120.0)
	dl.input.grab_focus()
	await type_text(text)
	if dl.input.text != text:
		_fail("typed \"%s\" but the box holds \"%s\"" % [text, dl.input.text])
	game.last_dialogue = {}
	var t0 := Time.get_ticks_msec()
	await press_key(KEY_ENTER)
	if not dl.waiting:
		_fail("Enter did not send \"%s\"" % text)
		return {}
	await wait_until(func() -> bool: return not dl.waiting, 120.0)
	var d: Dictionary = game.last_dialogue
	var diag: Dictionary = d.get("diagnostics", {})
	var conf: Variant = d.get("confirm")
	_log("say(%s): \"%s\" -> \"%s\" intent=%s route=%s downgraded=%s action=%s confirm=%s model=%s %.1fs" % [
		d.get("npc", "?"), text, d.get("line", ""), d.get("intent"), diag.get("intent_route"), diag.get("intent_downgraded"),
		d.get("applied_action"), (conf as Dictionary).get("action") if conf is Dictionary else null, d.get("used_model"),
		(Time.get_ticks_msec() - t0) / 1000.0])
	return d


## A conversation towards a goal: the lines are said in turn until `done` holds. A reply that asks the player to
## confirm a verdict opens the confirmation menu: the answer is Accept for `verdict` (the engine action wanted) and
## Decline for any other.
func converse(npc_id: String, goal: String, lines: Array, done: Callable, reply_file: String, verdict: String = "",
		confirm_file: String = "") -> bool:
	var t0 := Time.get_ticks_msec()
	var attempts := 0
	var confirm_shot := confirm_file
	for i in lines.size():
		attempts += 1
		var d: Dictionary = await say(lines[i])
		var conf: Variant = d.get("confirm")
		if conf is Dictionary and not (conf as Dictionary).is_empty():
			await answer_confirm(conf, verdict, confirm_shot)  # the menu's screenshot first, then the outcome's
			confirm_shot = ""
		var reached: bool = done.call()
		if reply_file != "" and (reached or i == lines.size() - 1):
			await shot(reply_file)  # the reply that reached the goal (or the last one)
		if reached:
			conversations.append({"npc": npc_id, "goal": goal, "attempts": attempts, "reached": true,
				"seconds": (Time.get_ticks_msec() - t0) / 1000.0})
			_log("conversation with %s: %s after %d attempt(s)" % [npc_id, goal, attempts])
			return true
		await wait(0.5)
	conversations.append({"npc": npc_id, "goal": goal, "attempts": attempts, "reached": false, "seconds": (Time.get_ticks_msec() - t0) / 1000.0})
	_fail("conversation goal with %s not reached: %s (%d attempts)" % [npc_id, goal, attempts])
	return false


func answer_confirm(conf: Dictionary, verdict: String, file: String) -> void:
	if not await wait_until(func() -> bool: return game.choice_menu.visible and str(game.choice_context.get("kind", "")) == "dialogue_confirm", 5.0):
		_fail("the reply asked to confirm %s but no menu opened" % conf.get("action"))
		return
	await wait(0.5)
	var accept := str(conf.get("action", "")) == verdict
	_log("confirmation asked: \"%s\" [%s / %s] for %s -> %s" % [conf.get("question"), conf.get("accept"), conf.get("decline"),
		conf.get("action"), "accept" if accept else "decline"])
	if file != "":
		await shot(file)
	var b: Button = game.choice_menu.option_buttons.get("accept" if accept else "decline")
	if b == null:
		_fail("the confirmation menu has no %s button" % ("accept" if accept else "decline"))
		return
	click_at(button_center(b))
	await wait(0.2)
	await wait_until(func() -> bool: return not game.dialogue.waiting, 120.0)
	var d: Dictionary = game.last_dialogue
	_log("confirm(%s): \"%s\" action=%s  verdict=%s" % [accept, d.get("line", ""), d.get("applied_action"), Session.state.get("verdict")])


## Esc closes the conversation.
func leave_dialogue() -> void:
	if game.dialogue.visible:
		await wait_until(func() -> bool: return not game.dialogue.waiting, 60.0)
		await press_key(KEY_ESCAPE)
		await wait(0.4)
		if game.dialogue.visible:
			_fail("Esc did not close the dialogue")


# ------------------------------------------------------------------ combat
## A fight the way a player fights: a left click on the foe (Attack in the Talk/Attack menu for a foe that can also
## be talked to), the walk into reach and the swing, then a click per swing until the backend's state says the foe
## has fallen.
func fight(npc_id: String, start: Vector3, menu_file: String = "", hit_file: String = "", down_file: String = "") -> bool:
	var npc: NPC = game.refs["npc_" + npc_id]
	await go_to(start, npc.global_position + Vector3(0, 1.0, 0))
	await wait_until(settled, 10.0)
	var sent: int = game.attack_requests
	game.last_click = ""
	click_at(screen_pos(npc))
	if not await wait_until(func() -> bool: return game.last_click != "", 2.0):
		_fail("left click on %s was not registered" % npc_id)
		return false
	_log("clicked %s from %.1f m: %s (%s)" % [npc_id, game.player.global_position.distance_to(npc.global_position),
		game.last_click, game.hover_action])
	if game.last_click == "choose":
		await wait(0.4)
		if menu_file != "":
			await shot(menu_file)
		click_at(button_center(game.choice_menu.attack_button))
		await wait(0.1)
		_log("chose Attack: %s" % game.last_attack)
	if not await wait_until(func() -> bool: return game.attack_requests > sent and not game.action_in_flight, 15.0):
		_fail("the first blow at %s was not struck (attack: %s, walk: %s)" % [npc_id, game.last_attack, game.last_walk_result])
		return false
	_log("first blow at %s (%s): %s" % [npc_id, game.last_fight_action, status_line()])
	await wait(0.35)
	if hit_file != "":
		await shot(hit_file)
	var clicks := 1
	while game.enemy_status(npc_id) != "defeated" and Session.state.get("ending") == null and clicks < 12:
		await wait_until(func() -> bool: return game.attack_cooldown <= 0.0 and game.swing.is_empty() and not game.action_in_flight, 5.0)
		await wait(0.2)
		sent = game.attack_requests
		click_at(screen_pos(npc))
		clicks += 1
		await wait_until(func() -> bool: return game.attack_requests > sent or (game.swing.is_empty() and game.last_attack != "attack"), 3.0)
		await wait_until(func() -> bool: return not game.action_in_flight, 10.0)
		_log("click %d on %s: %s  %s" % [clicks, npc_id, game.last_attack, status_line()])
	if game.enemy_status(npc_id) != "defeated":
		_fail("%s did not fall after %d clicks (%s)" % [npc_id, clicks, status_line()])
		return false
	await wait(2.0)
	if down_file != "":
		await shot(down_file)
	_log("%s defeated: %s" % [npc_id, status_line()])
	return true


# ------------------------------------------------------------------ panels
## The journal ([J]): a screenshot with its quest sections, a second one scrolled down with the mouse wheel.
func journal(file: String, scrolled_file: String = "") -> void:
	await wait_until(func() -> bool: return not game._ui_open() and not game.action_in_flight, 5.0)
	await press_key(KEY_J)
	if not await wait_until(func() -> bool: return game.journal_ui.visible, 2.0):
		_fail("J did not open the journal")
		return
	await wait(0.6)
	var quests: Array = Session.state.get("quests", [])
	var summary: PackedStringArray = []
	for q: Dictionary in quests:
		summary.append("%s %s (%d/%d)" % [q.get("id"), "done" if q.get("done") else ("active" if q.get("active") else "-"),
			(q.get("steps", []) as Array).filter(func(s: Dictionary) -> bool: return bool(s.get("done"))).size(), (q.get("steps", []) as Array).size()])
	_log("journal: sections %s; %s; stage %s" % [game.journal_ui.sections, ", ".join(summary), Session.state.get("stage")])
	await shot(file)
	if scrolled_file != "":
		await wheel_at(button_center(game.journal_ui.scroll), MOUSE_BUTTON_WHEEL_DOWN, 25)
		await wait(0.5)
		_log("journal scrolled to %d" % game.journal_ui.scroll.scroll_vertical)
		await shot(scrolled_file)
	await press_key(KEY_J)
	await wait(0.3)
	if game.journal_ui.visible:
		_fail("J did not close the journal")


## The inventory ([I]), then the Read button of a held document (a left click), its text, and Esc.
func inventory_read(item_id: String, inv_file: String, book_file: String) -> bool:
	await wait_until(func() -> bool: return not game._ui_open() and not game.action_in_flight, 5.0)
	await press_key(KEY_I)
	if not await wait_until(func() -> bool: return game.inventory_ui.visible, 2.0):
		_fail("I did not open the inventory")
		return false
	await wait(0.6)
	var items: Array = Session.state.get("inventory", [])
	var names: PackedStringArray = []
	var index := -1
	for i in items.size():
		names.append(str(items[i].get("name")))
		if items[i].get("id") == item_id:
			index = i
	_log("inventory: %s" % ", ".join(names))
	await shot(inv_file)
	var row: Node = game.inventory_ui.content.get_child(index) if index >= 0 and index < game.inventory_ui.content.get_child_count() else null
	var b: Button = row.get_node_or_null("Read") if row != null else null
	if b == null:
		_fail("no Read button for " + item_id)
		await close_panel()
		return false
	game.last_refusal = "pending"
	click_at(button_center(b))
	if not await wait_until(func() -> bool: return game.book_ui.visible, 10.0):
		_fail("Read did not open %s (%s)" % [item_id, game.last_refusal])
		return false
	_log("read from the inventory: \"%s\"" % game.book_ui.title.text)
	await wait(0.6)
	await shot(book_file)
	await close_panel()
	return true


# ------------------------------------------------------------------ ending
## Waits for the ending's scene, photographs it at the given seconds into it, then the ending screen with the epilogue.
## A shot may also wait for a moment of the scene ([seconds, file, condition]): the scene begins while the last menu or
## reply is still being handled here, so a time alone can miss a short effect (the combat run's "heart shatters" shot
## at 0.9 s showed the crypt, after the burst).
func ending(scene_shots: Array, screen_file: String) -> void:
	if not await wait_until(func() -> bool: return game.ending_scene != "", 40.0):
		_fail("no ending scene (ending %s)" % Session.state.get("ending"))
		return
	var t0 := Time.get_ticks_msec()
	_log("ending scene: %s  %s" % [game.ending_scene, status_line()])
	for s: Array in scene_shots:
		var due := float(s[0]) - (Time.get_ticks_msec() - t0) / 1000.0
		if due > 0.0:
			await wait(due)
		if s.size() > 2:
			await wait_until(s[2], 5.0)
		await shot(str(s[1]))
	if not await wait_until(func() -> bool: return game.ending_ui.visible, 20.0):
		_fail("the ending screen did not show")
		return
	await wait_until(func() -> bool: return game.ending_ui.source.text != "", 90.0)
	await wait(1.5)
	await shot(screen_file)
	_log("ending: %s | \"%s\" | %s | epilogue: %s | %s" % [Session.state.get("ending"), game.ending_ui.title.text,
		game.ending_ui.subtitle.text, game.ending_ui.body.text, game.ending_ui.source.text])


# --------------------------------------------------------------------- run
func _run() -> void:
	_t0 = Time.get_ticks_msec()
	_log("autoplay start, route=%s, shots=%s" % [route, take_shots])
	if not EXPECTED.has(route):
		_fail("unknown route " + route)
		_finish()
		return
	if not await wait_until(func() -> bool: return game.started, 90.0):
		_fail("game did not start")
		_finish()
		return
	await wait_until(func() -> bool: return not (Backend.model_status in ["loading", "idle"]), 120.0)
	_log("model status: %s (%s)" % [Backend.model_status, Backend.model_name])
	await wait(3.0)
	await shot("01_castle_gate")
	match route:
		"peaceful":
			await _peaceful()
		"combat":
			await _combat()
		"vigil":
			await _vigil()
	_finish()


## Level I in brief (combat and vigil): the key from Sir Aldric, the gate, the fountain, the library, the Vigil
## Verse, the braziers, the rune and the sun seal.
func _level_one_short() -> bool:
	if not await talk("aldric", Vector3(0.5, 0.1, 16.0)):
		return false
	if not await converse("aldric", "iron_key", ALDRIC_KEY, func() -> bool: return holds("iron_key"), "02_dialogue_aldric"):
		return false
	await leave_dialogue()
	if not await use("door_courtyard_gate", func() -> bool: return flag("gate_open")):
		return false
	await wait(2.2)
	if not await step_into("courtyard"):
		return false
	if not await use("fountain", func() -> bool: return holds("brass_key")):
		return false
	if not await use("door_library_door", func() -> bool: return flag("library_open")):
		return false
	await wait(1.6)
	if not await step_into("library"):
		return false
	await read("book_vigil_verse")
	for b in ["sun", "moon", "star"]:
		await use("brazier_" + b)
	if not await use("reliquary", func() -> bool: return holds("magical_rune")):
		return false
	if not await step_into("courtyard"):
		return false
	if not await use("door_stair_seal", func() -> bool: return flag("stair_open")):
		return false
	await wait(1.8)
	_log("the voice: \"%s\"" % game.last_voice)
	if game.last_voice == "":
		_fail("no voice line when the sun seal opened")
	await shot("03_sun_seal_voice")
	return true


## Up the Eastern Staircase into the Royal Galleries.
func _up_the_east_stair(stair_file: String = "", gallery_file: String = "") -> bool:
	if not await step_into("east_stair"):
		return false
	if stair_file != "":
		await view("east_stair", stair_file, 1.5)
	if not await step_into("royal_gallery"):
		return false
	if gallery_file != "":
		await view("royal_gallery", gallery_file, 1.5)
	return true


## Through the hidden door and down the Hidden Staircase to the catacombs.
func _down_the_hidden_stair(door_file: String = "", stair_file: String = "", catacombs_file: String = "") -> bool:
	if not await use("door_hidden_door", func() -> bool: return flag("hidden_open")):
		return false
	await wait(2.4)
	if door_file != "":
		await shot(door_file)
	if not await step_into("hidden_stair"):
		return false
	if stair_file != "":
		await view("hidden_stair", stair_file, 1.5)
	if not await step_into("catacombs"):
		return false
	if catacombs_file != "":
		await view("catacombs", catacombs_file, 2.0)
	return true


func _peaceful() -> void:
	# --- Level I: Sir Aldric and the gate ------------------------------
	if not await talk("aldric", Vector3(0.5, 0.1, 16.0), "02"):
		return
	if not await converse("aldric", "iron_key", ALDRIC_KEY, func() -> bool: return holds("iron_key"), "02_dialogue_aldric"):
		return
	Settings.show_debug = true
	game.hud.debug_label.visible = true
	game.hud.show_debug(game.last_dialogue)
	await shot("03_ai_debug_overlay")
	Settings.show_debug = false
	game.hud.debug_label.visible = false
	await leave_dialogue()
	if not await use("door_courtyard_gate", func() -> bool: return flag("gate_open")):
		return
	await wait(2.2)
	await shot("04_portcullis_open")
	if not await step_into("courtyard"):
		return
	await view("courtyard", "05_courtyard", 2.5)
	await press_key(KEY_ESCAPE)   # the pause menu
	if await wait_until(func() -> bool: return game.pause_menu.visible, 2.0):
		await shot("06_pause_menu")
		await press_key(KEY_ESCAPE)
		await wait(0.3)
	else:
		_fail("Esc did not open the pause menu")

	# --- Old Tomas, the fountain, the library ----------------------------
	if await talk("tomas", Vector3(-1.0, 0.1, 2.5)):
		await converse("tomas", "tomas_hint", TOMAS_HINT, func() -> bool: return flag("tomas_hint"), "07_dialogue_tomas")
		await leave_dialogue()
	if not await use("fountain", func() -> bool: return holds("brass_key")):
		return
	if not await use("door_library_door", func() -> bool: return flag("library_open")):
		return
	await wait(1.6)
	if not await step_into("library"):
		return
	await view("library", "08_library", 2.5)
	await read("book_chronicle")
	await read("book_hollow_night", "09_book_hidden_account")
	if not flag("found_contradiction"):
		_fail("the two accounts were read but found_contradiction is not set")
	await read("book_vigil_verse")
	for b in ["sun", "moon", "star"]:
		await use("brazier_" + b)
	await go_to(Vector3(-24, 0.1, -7.0), Vector3(-24, 1.2, -11))
	await wait(1.5)
	await shot("10_braziers_reliquary")
	if not await use("reliquary", func() -> bool: return holds("magical_rune")):
		return

	# --- The barracks and the chapel -----------------------------------
	if not await travel(["courtyard", "castle_gate", "barracks"]):
		return
	await view("barracks", "11_barracks", 2.0)
	await read("book_guard_roll")
	await read("book_guard_oath", "12_book_guard_oath")
	if not await travel(["castle_gate", "courtyard", "chapel"]):
		return
	await view("chapel", "13_chapel", 2.0)
	await read("book_book_of_the_lost", "14_book_of_the_lost")
	if not (flag("knows_knight_name") and flag("knows_guard_oath") and flag("knows_lost_names")):
		_fail("the barracks' and chapel's books did not teach the name, the oath and the lost names")

	# --- The sun seal -----------------------------------------------------
	if not await step_into("courtyard"):
		return
	if not await use("door_stair_seal", func() -> bool: return flag("stair_open")):
		return
	await wait(1.8)
	_log("the voice: \"%s\"" % game.last_voice)
	if game.last_voice == "":
		_fail("no voice line when the sun seal opened")
	await shot("15_sun_seal_voice")
	await journal("16_journal_level_one")

	# --- Level II: the portrait, the desk and the journal ------------------
	if not await _up_the_east_stair("17_east_stair", "18_royal_gallery"):
		return
	if not await step_into("royal_hall"):
		return
	await view("royal_hall", "19_royal_hall", 2.0)
	await read("book_isolde_portrait", "20_portrait_inscription")
	if not await step_into("bedchamber"):
		return
	if not await use("desk", func() -> bool: return holds("isolde_journal")):
		return
	await wait(1.0)
	await shot("21_bedchamber_desk")
	await inventory_read("isolde_journal", "22_inventory_evidence", "23_isolde_journal")

	# --- The notes, the silver vial and the crystal -------------------------
	if not await travel(["royal_hall", "royal_gallery", "alchemy_lab"]):
		return
	await view("alchemy_lab", "24_alchemy_lab", 2.0)
	await read("book_lab_notes")
	if not await use("vial_silver", Callable(), VIAL_IDS):
		return
	await choose("silver", "25_vials_menu")
	if not holds("memory_crystal"):
		_fail("the silver vial did not wake the crystal (%s)" % game.last_refusal)
		return
	await wait(0.8)
	await shot("26_crystal_awakened")

	# --- The Hall of Memories -----------------------------------------------
	if not await travel(["royal_gallery", "hall_of_memories"]):
		return
	await view("hall_of_memories", "27_hall_of_memories", 2.0)
	if not await use("memory_pedestal", func() -> bool: return flag("memory_seen")):
		return
	if await wait_until(func() -> bool: return game.book_ui.visible, 3.0):
		await wait(0.6)
		await shot("28_memory_of_the_hollow_night")
		await close_panel()
	await view("hall_of_memories", "29_memory_ghosts", 1.5)

	# --- The Hollow Knight, persuaded --------------------------------------
	if not await travel(["royal_gallery", "throne_room"]):
		return
	await view("throne_room", "30_throne_room", 2.0)
	if not await talk("hollow_knight", Vector3(2.5, 9.1, -21.5), "31"):
		return
	if not await converse("hollow_knight", "hollow_knight_redeemed", KNIGHT_NAME, func() -> bool: return flag("hollow_knight_redeemed"),
			"32_dialogue_hollow_knight"):
		return
	await leave_dialogue()
	await go_to(Vector3(2.5, 9.1, -23.5), game.refs["npc_hollow_knight"].global_position + Vector3(0, 1.0, 0))
	await wait(1.5)
	await shot("33_hollow_knight_redeemed")
	if not await use("decree_lectern", func() -> bool: return holds("royal_decree")):
		return
	await journal("34_journal_level_two", "34b_journal_level_two_scrolled")

	# --- The confrontation with Sir Aldric --------------------------------
	if not await travel(["royal_gallery", "east_stair", "courtyard", "castle_gate"]):
		return
	if not await talk("aldric", Vector3(0.5, 0.1, 16.0)):
		return
	if not await converse("aldric", "aldric_confessed", CONFESS, func() -> bool: return flag("aldric_confessed"), "35_dialogue_aldric_confession"):
		return
	if not await converse("aldric", "aldric_forgiven", FORGIVE, func() -> bool: return flag("aldric_forgiven"), "37_aldric_forgiven",
			"forgive_aldric", "36_verdict_forgive_confirm"):
		return
	await leave_dialogue()
	if not await travel(["courtyard", "east_stair", "royal_gallery", "throne_room"]):
		return
	if not await _down_the_hidden_stair("38_hidden_door_open", "39_hidden_stair", "40_catacombs"):
		return

	# --- Level III: the Seal of Truth, the oath, the Seal of Courage -------
	if not await use("seal_truth"):
		return
	await choose("council", "41_seal_of_truth_menu")
	if not flag("seal_truth"):
		_fail("the Seal of Truth did not kindle (%s)" % game.last_refusal)
		return
	await wait(1.2)
	await shot("42_seal_of_truth_lit")
	if not await step_into("guardians_hall"):
		return
	await view("guardians_hall", "43_guardians_hall", 2.0)
	if not await use("oath_stone", func() -> bool: return flag("guardians_overcome")):
		return
	await wait(2.4)
	await shot("44_oath_recited")
	if not await use("seal_courage", func() -> bool: return flag("seal_courage")):
		return
	await wait(1.0)
	await shot("45_seal_of_courage")
	if not await use("door_prison_gate", func() -> bool: return flag("prison_open")):
		return
	await wait(2.4)
	if not await step_into("crypt"):
		return
	await view("crypt", "46_crypt_shadow", 2.0)

	# --- The Shadow understood; the lost souls and the Seal of Mercy -------
	if not await talk("shadow", Vector3(4.0, -8.9, -1.5), "47"):
		return
	if not await converse("shadow", "corvin_understood", SACRIFICE, func() -> bool: return flag("corvin_understood"), "48_dialogue_shadow_sacrifice"):
		return
	await leave_dialogue()
	if not await travel(["guardians_hall", "catacombs", "lost_souls"]):
		return
	await view("lost_souls", "49_lost_souls", 2.0)
	if not await use("remembrance_altar", func() -> bool: return flag("souls_remembered")):
		return
	await wait(1.2)
	await shot("50_souls_remembered")
	if not await use("seal_mercy", func() -> bool: return flag("seal_mercy")):
		return
	await wait(1.0)
	await shot("51_seal_of_mercy")
	await journal("52_journal_level_three", "52b_journal_level_three_scrolled")

	# --- The offer of peace ----------------------------------------------
	if not await travel(["catacombs", "guardians_hall", "crypt"]):
		return
	if not await talk("shadow", Vector3(4.0, -8.9, -1.5)):
		return
	await converse("shadow", "peaceful_victory", PEACE, func() -> bool: return Session.state.get("ending") != null, "53_dialogue_shadow_peace")
	await ending([[1.2, "54a_ending_scene_shadow_redeemed"], [3.6, "54b_ending_scene_dawn"]], "55_ending_screen")


func _combat() -> void:
	if not await _level_one_short():
		return
	# --- Level II: the desk, a wrong vial, the crystal ---------------------
	if not await _up_the_east_stair():
		return
	if not await step_into("royal_hall"):
		return
	await read("book_isolde_portrait")
	if not await step_into("bedchamber"):
		return
	if not await use("desk", func() -> bool: return holds("isolde_journal")):
		return
	if not await travel(["royal_hall", "royal_gallery", "alchemy_lab"]):
		return
	var health: int = int(Session.state.get("health", 0))
	if not await use("vial_crimson", Callable(), VIAL_IDS):
		return
	await choose("crimson", "04_vials_menu")
	await wait(0.4)
	await shot("05_wrong_vial")
	_log("the wrong vial: health %d -> %s" % [health, Session.state.get("health")])
	if int(Session.state.get("health", 0)) >= health or holds("memory_crystal"):
		_fail("the crimson vial did not hurt (%s)" % status_line())
	if not await use("vial_silver", Callable(), VIAL_IDS):
		return
	await choose("silver")
	if not holds("memory_crystal"):
		_fail("the silver vial did not wake the crystal (%s)" % game.last_refusal)
		return

	# --- The Hollow Knight fought -----------------------------------------
	if not await travel(["royal_gallery", "throne_room"]):
		return
	if not await fight("hollow_knight", Vector3(2.5, 9.1, -21.5), "06_hollow_knight_talk_or_attack", "07_fight_hollow_knight",
			"08_hollow_knight_defeated"):
		return
	if not await use("decree_lectern", func() -> bool: return holds("royal_decree")):
		return

	# --- Sir Aldric condemned --------------------------------------------
	if not await travel(["royal_gallery", "east_stair", "courtyard", "castle_gate"]):
		return
	if not await talk("aldric", Vector3(0.5, 0.1, 16.0)):
		return
	if not await converse("aldric", "aldric_confessed", CONFESS, func() -> bool: return flag("aldric_confessed"), "09_dialogue_aldric_confession"):
		return
	if not await converse("aldric", "aldric_condemned", CONDEMN, func() -> bool: return flag("aldric_condemned"), "11_aldric_condemned",
			"condemn_aldric", "10_verdict_condemn_confirm"):
		return
	await leave_dialogue()

	# --- Level III: the guardians and the Shadow fought ----------------------
	if not await travel(["courtyard", "east_stair", "royal_gallery", "throne_room"]):
		return
	if not await _down_the_hidden_stair():
		return
	if not await step_into("guardians_hall"):
		return
	if not await fight("guardians", Vector3(6.0, -8.9, -11.0), "", "12_fight_guardians", "13_guardians_fallen"):
		return
	if not await use("door_prison_gate", func() -> bool: return flag("prison_open")):
		return
	await wait(2.4)
	if not await step_into("crypt"):
		return
	if not await fight("shadow", Vector3(4.0, -8.9, -1.5), "14_shadow_talk_or_attack", "15_fight_shadow", "16_shadow_defeated"):
		return
	if Session.state.get("ending") != null:
		_fail("the Shadow's fall ended the game (%s)" % Session.state.get("ending"))
		return
	await journal("17_journal")

	# --- The Heart destroyed -----------------------------------------------
	if not await use("door_heart_door", func() -> bool: return flag("heart_open")):
		return
	await wait(2.4)
	if not await step_into("heart_chamber"):
		return
	await view("heart_chamber", "18_heart_chamber", 2.0)
	if not await click_object("heart", Vector3(0.0, -8.9, 13.6), "19a_hover_heart"):
		return
	await choose("destroy", "19b_heart_menu")
	# The shot follows the Heart's burst (it is hidden as it bursts, 0.56 s in; the crypt follows 0.8 s later).
	var heart: Node3D = game.refs.get("heart")
	await ending([[0.0, "20a_ending_scene_heart_shatters", func() -> bool: return heart == null or not heart.visible],
		[3.4, "20b_ending_scene_grey_crypt"]], "21_ending_screen")


func _vigil() -> void:
	if not await _level_one_short():
		return
	# --- Level II: the desk, the crystal, the memory, the Knight fought ------
	if not await _up_the_east_stair():
		return
	if not await step_into("royal_hall"):
		return
	await read("book_isolde_portrait")
	if not await step_into("bedchamber"):
		return
	if not await use("desk", func() -> bool: return holds("isolde_journal")):
		return
	if not await travel(["royal_hall", "royal_gallery", "alchemy_lab"]):
		return
	if not await use("vial_silver", Callable(), VIAL_IDS):
		return
	await choose("silver")
	if not holds("memory_crystal"):
		_fail("the silver vial did not wake the crystal (%s)" % game.last_refusal)
		return
	if not await travel(["royal_gallery", "hall_of_memories"]):
		return
	if not await use("memory_pedestal", func() -> bool: return flag("memory_seen")):
		return
	if await wait_until(func() -> bool: return game.book_ui.visible, 3.0):
		await close_panel()
	if not await travel(["royal_gallery", "throne_room"]):
		return
	if not await fight("hollow_knight", Vector3(2.5, 9.1, -21.5), "", "04_fight_hollow_knight", "05_hollow_knight_defeated"):
		return
	if not await use("decree_lectern", func() -> bool: return holds("royal_decree")):
		return

	# --- Sir Aldric enlisted: he teaches the oath --------------------------
	if not await travel(["royal_gallery", "east_stair", "courtyard", "castle_gate"]):
		return
	if not await talk("aldric", Vector3(0.5, 0.1, 16.0)):
		return
	if not await converse("aldric", "aldric_confessed", CONFESS, func() -> bool: return flag("aldric_confessed"), "06_dialogue_aldric_confession"):
		return
	if not await converse("aldric", "aldric_enlisted", ENLIST, func() -> bool: return flag("aldric_enlisted"), "08_aldric_enlisted",
			"enlist_aldric", "07_verdict_enlist_confirm"):
		return
	if not flag("knows_guard_oath"):
		_fail("Sir Aldric was enlisted but the oath is not known")
	await leave_dialogue()

	# --- Level III: the Seals of Truth and Courage, Corvin understood --------
	if not await travel(["courtyard", "east_stair", "royal_gallery", "throne_room"]):
		return
	if not await _down_the_hidden_stair():
		return
	if not await use("seal_truth"):
		return
	await choose("council", "09_seal_of_truth_menu")
	if not flag("seal_truth"):
		_fail("the Seal of Truth did not kindle (%s)" % game.last_refusal)
		return
	if not await step_into("guardians_hall"):
		return
	if not await use("oath_stone", func() -> bool: return flag("guardians_overcome")):
		return
	await wait(2.4)
	await shot("10_oath_recited")
	if not await use("seal_courage", func() -> bool: return flag("seal_courage")):
		return
	if not await use("door_prison_gate", func() -> bool: return flag("prison_open")):
		return
	await wait(2.4)
	if not await step_into("crypt"):
		return
	if not await talk("shadow", Vector3(4.0, -8.9, -1.5), "11"):
		return
	if not await converse("shadow", "corvin_understood", SACRIFICE, func() -> bool: return flag("corvin_understood"), "12_dialogue_shadow_sacrifice"):
		return
	await leave_dialogue()
	await journal("13_journal")

	# --- The vigil taken up -------------------------------------------------
	if not await use("door_heart_door", func() -> bool: return flag("heart_open")):
		return
	await wait(2.4)
	if not await step_into("heart_chamber"):
		return
	await view("heart_chamber", "14_heart_chamber", 2.0)
	if not await use("heart"):
		return
	if not await choose("vigil", "15_heart_menu"):
		return
	await choose("accept", "16_vigil_confirm")
	await ending([[1.6, "17a_ending_scene_vigil"], [5.2, "17b_ending_scene_new_traveller"]], "18_ending_screen")


func _finish() -> void:
	var ending_id := str(Session.state.get("ending"))
	var seconds := (Time.get_ticks_msec() - _t0) / 1000.0
	var tries := 0
	for c: Dictionary in conversations:
		tries += int(c["attempts"])
		_log("conversation summary: %s -> %s: %s after %d attempt(s), %.1f s" % [c["npc"], c["goal"],
			"reached" if c["reached"] else "NOT reached", c["attempts"], c["seconds"]])
	_log("route %s: %d conversations, %d lines said, %d screenshots, %.1f s" % [route, conversations.size(), tries, shots_taken, seconds])
	var expected := str(EXPECTED.get(route, ""))
	if ending_id != expected:
		_fail("the route %s ended with %s, expected %s" % [route, ending_id, expected])
	_log("AUTOPLAY_RESULT route=%s ending=%s expected=%s failures=%d" % [route, ending_id, expected, failures.size()])
	var f := FileAccess.open(shots_dir.path_join("autoplay_log_%s.txt" % route), FileAccess.WRITE)
	if f:
		f.store_string("\n".join(log_lines) + "\n")
		f.close()
	if "--quit-after" in OS.get_cmdline_user_args():
		Backend.shutdown()
		get_tree().quit(0 if ending_id == expected and failures.is_empty() else 1)
