extends Node3D
## Title screen over a live, slowly drifting view of the castle. Starts the
## backend immediately so the local model loads while the player reads the menu.

var camera: Camera3D
var status: Label
var buttons: Dictionary = {}
var slots_ui: SlotsUI
var settings_ui: SettingsUI
var about_ui: OverlayPanel
var name_ui: OverlayPanel
var name_edit: LineEdit
var name_error: Label
var name_count: Label
var begin_button: Button
var _t: float = 0.0
var _autosave_exists: bool = false
var _scripted_run: bool = false  # autoplay drives the menu: a refused name starts with the default instead


func _ready() -> void:
	get_tree().paused = false
	var builder := CastleBuilder.new()
	var built: Dictionary = builder.build(self, true, [1])  # the title view looks into the gate hall: Level I only (LEVEL_DESIGN.md)
	for it: Node in built["interactables"]:   # nothing is interacted with here, and they are never added to the tree
		it.free()
	camera = Camera3D.new()
	camera.fov = 62
	add_child(camera)
	camera.current = true
	_build_ui()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	Backend.status_changed.connect(func(_i: Dictionary) -> void: _refresh())
	Backend.backend_ready.connect(_on_ready)
	Backend.backend_failed.connect(func(m: String) -> void:
		status.text = m
		status.add_theme_color_override("font_color", UITheme.DANGER))
	Backend.start_backend()
	if Backend.is_ready:
		_on_ready()
	_refresh()
	if Array(OS.get_cmdline_user_args()).any(func(a: String) -> bool: return a.begins_with("--autoplay")):
		_autoplay_start()
	elif "--input-test" in OS.get_cmdline_user_args():
		_input_test_start()


func _build_ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var root := Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.theme = UITheme.make()
	layer.add_child(root)
	var shade := ColorRect.new()
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	shade.color = Color(0, 0, 0, 0.25)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(shade)
	var col := VBoxContainer.new()
	col.position = Vector2(110, 150)
	col.add_theme_constant_override("separation", 14)
	root.add_child(col)
	col.add_child(UITheme.title_label("Mysterious Castle", 82))
	var sub := UITheme.title_label("The Shadow Beneath", 34, UITheme.PARCHMENT)
	col.add_child(sub)
	var spacer := Control.new()
	spacer.custom_minimum_size = Vector2(0, 36)
	col.add_child(spacer)
	for entry in [["new", "New Game"], ["continue", "Continue"], ["load", "Load Game"], ["settings", "Settings"], ["about", "About & Credits"], ["quit", "Quit"]]:
		var b := Button.new()
		b.text = entry[1]
		b.custom_minimum_size = Vector2(340, 52)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		var key: String = entry[0]
		b.pressed.connect(func() -> void: _on_button(key))
		col.add_child(b)
		buttons[key] = b
	status = Label.new()
	status.position = Vector2(110, 820)
	status.add_theme_color_override("font_color", UITheme.DIM)
	status.add_theme_font_size_override("font_size", 17)
	root.add_child(status)
	var offline := Label.new()
	offline.text = "Runs fully offline - characters are voiced by a local language model on this Mac."
	offline.position = Vector2(110, 846)
	offline.add_theme_color_override("font_color", UITheme.DIM)
	offline.add_theme_font_size_override("font_size", 14)
	root.add_child(offline)
	slots_ui = SlotsUI.new()
	slots_ui.slot_chosen.connect(func(slot: String, _mode: String) -> void: _start("load", slot))
	root.add_child(slots_ui)
	settings_ui = SettingsUI.new()
	root.add_child(settings_ui)
	about_ui = OverlayPanel.new()
	root.add_child(about_ui)
	_build_name_ui(root)


## Naming screen shown before a new game. The name is checked by the backend (POST /check_name),
## which is the only place that decides whether a name is acceptable.
func _build_name_ui(root: Control) -> void:
	name_ui = OverlayPanel.new()
	name_ui.title.text = "Who enters the castle?"
	name_ui.panel.custom_minimum_size = Vector2(720, 360)
	name_ui.label("The people of Castle Morvane will call you by this name. Letters from any language, spaces, apostrophes, hyphens and dots; up to 24 characters.", 17, UITheme.DIM)
	name_edit = LineEdit.new()
	name_edit.max_length = 24
	name_edit.placeholder_text = "Traveler"
	name_edit.custom_minimum_size = Vector2(660, 56)
	name_edit.add_theme_font_size_override("font_size", 28)
	name_edit.add_theme_font_override("font", UITheme.serif())
	name_edit.text_submitted.connect(func(_t: String) -> void: confirm_name())
	name_edit.text_changed.connect(func(t: String) -> void:
		name_error.text = ""
		name_count.text = "%d / 24" % t.length())
	name_ui.content.add_child(name_edit)
	name_count = name_ui.label("0 / 24", 14, UITheme.DIM)
	name_count.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	name_error = name_ui.label("", 17, UITheme.DANGER)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 14)
	begin_button = Button.new()
	begin_button.text = "Begin"
	begin_button.custom_minimum_size = Vector2(200, 50)
	begin_button.pressed.connect(confirm_name)
	row.add_child(begin_button)
	var default_b := Button.new()
	default_b.text = "Use \"Traveler\""
	default_b.custom_minimum_size = Vector2(200, 50)
	default_b.pressed.connect(func() -> void:
		name_edit.text = ""
		confirm_name())
	row.add_child(default_b)
	name_ui.content.add_child(row)
	name_ui.close_button.text = "Back"
	name_ui.closed.connect(func() -> void: _set_menu_focusable(true))
	root.add_child(name_ui)


## While the naming screen is open, Tab and the arrow keys must stay inside it (found in review: focus could
## move to the hidden menu buttons, and Space on "Continue" skipped the naming screen).
func _set_menu_focusable(on: bool) -> void:
	for b: Button in buttons.values():
		b.focus_mode = Control.FOCUS_ALL if on else Control.FOCUS_NONE


## The focused LineEdit takes the first Esc to stop editing, so the naming screen closes on Esc here
## (found in review: Back needed two presses).
func _input(event: InputEvent) -> void:
	if name_ui != null and name_ui.visible and event is InputEventKey and event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		name_ui.close()


func show_name_screen() -> void:
	name_edit.text = Session.player_name
	name_count.text = "%d / 24" % name_edit.text.length()
	name_error.text = ""
	begin_button.disabled = false
	_set_menu_focusable(false)
	name_ui.open()
	name_edit.grab_focus()
	name_edit.select_all()


func confirm_name() -> void:
	if begin_button.disabled:
		return
	var raw := name_edit.text.strip_edges()
	if raw == "":
		Session.player_name = ""
		_start("new", "")
		return
	begin_button.disabled = true
	name_error.text = ""
	Backend.post("/check_name", {"player_name": raw}, func(ok: bool, data: Dictionary) -> void:
		begin_button.disabled = false
		if ok and bool(data.get("ok", false)):
			Session.player_name = str(data.get("player_name", ""))
			_start("new", "")
		elif _scripted_run:
			# Autoplay and the input test must not wait on the naming screen forever (found in review): start
			# with the default name, so the game scene's own timeouts and --quit-after still apply.
			print("AUTOPLAY menu: name not accepted (%s); starting with the default name" % str(data.get("problem", data.get("message", "no answer"))))
			Session.player_name = ""
			_start("new", "")
		else:
			name_error.text = str(data.get("message", "That name cannot be used.")) if ok else "The castle could not hear you; try again."
			# Enter ended editing; without this, typing does nothing until the box is clicked (found in review).
			name_edit.grab_focus()
			name_edit.edit()
			name_edit.select_all())


func _on_ready() -> void:
	Backend.get_json("/saves", func(ok: bool, data: Dictionary) -> void:
		_autosave_exists = false
		if ok:
			for s in data.get("saves", []):
				if s.get("slot") == "autosave" and s.get("exists", false) and not s.get("corrupted", false):
					_autosave_exists = true
		_refresh())
	_refresh()


func _refresh() -> void:
	var ready := Backend.is_ready
	buttons["new"].disabled = not ready
	buttons["continue"].disabled = not ready or not _autosave_exists
	buttons["load"].disabled = not ready
	if not Backend.failed:
		status.text = Backend.status_text()


func _on_button(key: String) -> void:
	match key:
		"new":
			show_name_screen()
		"continue":
			_start("load", "autosave")
		"load":
			slots_ui.show_slots("load")
		"settings":
			settings_ui.show_settings()
		"about":
			about_ui.title.text = "About"
			about_ui.clear_content()
			about_ui.label("Mysterious Castle: The Shadow Beneath - a University of Chicago Generative AI course project.", 18)
			about_ui.label("NPC dialogue, area narration and the epilogue are generated by a quantized Qwen3.5-4B model running locally through llama.cpp. A deterministic rules engine decides every change to the game world; the model can only propose actions, which are validated first.", 16, UITheme.DIM)
			about_ui.label("3D characters and castle pieces: KayKit Adventurers, Skeletons and Dungeon Remastered by Kay Lousberg (CC0). Item icons and portraits were AI-generated during an earlier course assignment. Fonts: system fonts. Full list: ASSET_CREDITS.md.", 16, UITheme.DIM)
			about_ui.open()
		"quit":
			Backend.shutdown()
			get_tree().quit()


func _start(mode: String, slot: String) -> void:
	Session.start_mode = mode
	Session.load_slot = slot
	get_tree().change_scene_to_file("res://scenes/game.tscn")


func _process(delta: float) -> void:
	_t += delta
	camera.position = camera_at(_t)
	camera.look_at(MENU_LOOK_AT)


const MENU_LOOK_AT := Vector3(-1.0, 2.6, -4.0)


## The title screen's camera: a slow drift on the near side of the gate hall's arcade, looking through its
## central arch. The earlier path (x 4..10) ran through an arcade pillar and an arch once the halls had
## roofs (found in review); tests/test_interaction.gd sweeps this path against the castle.
static func camera_at(t: float) -> Vector3:
	var a := t * 0.05
	return Vector3(sin(a) * 1.5, 3.3 + sin(a * 0.7) * 0.3, 20.5 + cos(a) * 1.5)


func _autoplay_start() -> void:
	_scripted_run = true
	# macOS stops drawing fully covered windows; keep the capture window in front.
	if DisplayServer.get_name() != "headless":
		get_window().always_on_top = true
		DisplayServer.window_move_to_foreground()
	print("AUTOPLAY menu: waiting for backend")
	var shots := _shots_dir()
	DirAccess.make_dir_recursive_absolute(shots)
	while not Backend.is_ready and not Backend.failed:
		await get_tree().process_frame
	var t0 := Time.get_ticks_msec()
	while Backend.model_status in ["loading", "idle"] and Time.get_ticks_msec() - t0 < 120000:
		await get_tree().create_timer(0.5).timeout
	await get_tree().create_timer(1.5).timeout
	if DisplayServer.get_name() != "headless":
		if await _capture(shots.path_join("00_main_menu.png")):
			print("AUTOPLAY menu: screenshot 00_main_menu")
	show_name_screen()
	name_edit.text = _autoplay_name()
	name_count.text = "%d / 24" % name_edit.text.length()
	await get_tree().create_timer(0.6).timeout
	if DisplayServer.get_name() != "headless":
		if await _capture(shots.path_join("00b_naming_screen.png")):
			print("AUTOPLAY menu: screenshot 00b_naming_screen")
	confirm_name()


## A scripted run's capture of the menu. As in autoplay.gd's shot(): a window that something shrank gets the project's
## size back first, and a window that is not drawn (minimized or covered) is skipped after 5 s instead of waiting
## forever for a frame. Returns whether the file was written.
func _capture(file: String) -> bool:
	var want := Vector2i(int(ProjectSettings.get_setting("display/window/size/viewport_width")),
			int(ProjectSettings.get_setting("display/window/size/viewport_height")))
	var w := get_window()
	if w.mode == Window.MODE_WINDOWED and w.size != want:
		print("AUTOPLAY menu: window was resized to %dx%d; restoring %dx%d before the screenshot" % [w.size.x, w.size.y, want.x, want.y])
		w.size = want
		var t1 := Time.get_ticks_msec()
		while w.size != want and Time.get_ticks_msec() - t1 < 2000:
			await get_tree().process_frame
		for i in 3:
			await get_tree().process_frame
	var drawn := [false]
	RenderingServer.frame_post_draw.connect(func() -> void: drawn[0] = true, CONNECT_ONE_SHOT)
	var t0 := Time.get_ticks_msec()
	while not drawn[0] and Time.get_ticks_msec() - t0 < 5000:
		await get_tree().process_frame
	if not drawn[0]:
		print("AUTOPLAY menu: window not drawn for 5 s - screenshot %s skipped" % file.get_file())
		return false
	var img := get_viewport().get_texture().get_image()
	if img.get_size() != want:
		print("AUTOPLAY menu: WARNING: screenshot %s is %dx%d, not the project size" % [file.get_file(), img.get_width(), img.get_height()])
	img.save_png(file)
	return true


## Windowed input test (tests/input_test.gd): types the name on the naming screen with key events.
func _input_test_start() -> void:
	if DisplayServer.get_name() != "headless":
		get_window().always_on_top = true
		DisplayServer.window_move_to_foreground()
	while not Backend.is_ready and not Backend.failed:
		await get_tree().process_frame
	await get_tree().create_timer(1.0).timeout
	var notes: Array = []  # [passed, what]; tests/input_test.gd reports them once the game scene runs
	var b: Button = buttons["new"]
	b.pressed.emit()
	await get_tree().create_timer(0.4).timeout
	_tap_key(KEY_ESCAPE)
	await get_tree().create_timer(0.3).timeout
	notes.append([not name_ui.visible, "one Esc closes the naming screen"])
	b.pressed.emit()
	await get_tree().create_timer(0.4).timeout
	var inside := true
	for i in 6:
		_tap_key(KEY_TAB)
		await get_tree().process_frame
		var f := get_viewport().gui_get_focus_owner()
		inside = inside and f != null and name_ui.is_ancestor_of(f)
	notes.append([inside, "Tab keeps the focus inside the naming screen"])
	name_edit.grab_focus()
	name_edit.edit()
	name_edit.select_all()
	await _type_text("Narrator")
	_tap_key(KEY_ENTER)
	var t0 := Time.get_ticks_msec()
	while name_error.text == "" and Time.get_ticks_msec() - t0 < 8000:
		await get_tree().process_frame
	await get_tree().create_timer(0.3).timeout
	notes.append([name_ui.visible and name_error.text != "", "a reserved name is refused with a message (%s)" % name_error.text])
	notes.append([name_edit.is_editing(), "the name box still takes keys after the refusal"])
	await _type_text(_autoplay_name())
	notes.append([name_edit.text == _autoplay_name(), "typing replaces the refused name (%s)" % name_edit.text])
	print("INPUT_TEST menu: typed name \"%s\"" % name_edit.text)
	if DisplayServer.get_name() != "headless":
		await _capture(_shots_dir().path_join("input_00_naming_screen.png"))
	Session.set_meta("input_test_menu", notes)
	_tap_key(KEY_ENTER)
	# Never wait here forever (found in review): if the name was not accepted, start with the default name so
	# that the game scene's timeouts end the test.
	await get_tree().create_timer(20.0).timeout
	if is_inside_tree():
		print("INPUT_TEST menu: the name was not accepted; starting with the default name")
		Session.player_name = ""
		_start("new", "")


func _type_text(text: String) -> void:
	for ch in text:
		for pressed in [true, false]:
			var ev := InputEventKey.new()
			ev.unicode = ch.unicode_at(0)
			ev.pressed = pressed
			Input.parse_input_event(ev)
		await get_tree().process_frame
	await get_tree().create_timer(0.3).timeout


func _tap_key(code: int) -> void:
	for pressed in [true, false]:
		var ev := InputEventKey.new()
		ev.keycode = code
		ev.physical_keycode = code
		ev.pressed = pressed
		Input.parse_input_event(ev)


static func _autoplay_name() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--name="):
			return a.trim_prefix("--name=")
	return "Élise"


static func _shots_dir() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--shots="):
			return a.trim_prefix("--shots=")
	return ProjectSettings.globalize_path("user://screenshots")
