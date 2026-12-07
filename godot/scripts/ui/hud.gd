class_name HUD
extends Control
## Objective, health, interaction prompt, toasts, narration, AI status, debug overlay.
## Top left: the storey ("Level II — The Forgotten Truth") over the location name. Top right, under the
## player's health: the health bar of the foe of this location (the boss bar), only while the player is there.

## The foes and the one location each is fought in (engine rules: fight_hollow_knight, fight_guardians, fight_shadow).
const BOSSES := {
	"throne_room": {"id": "hollow_knight", "name": "The Hollow Knight", "color": Color(0.45, 0.62, 0.95), "hp": "knight_hp", "max": "knight_max_hp", "max_default": 60},
	"guardians_hall": {"id": "guardians", "name": "The Stone Guardians", "color": Color(0.62, 0.60, 0.58), "hp": "guardians_hp", "max": "guardians_max_hp", "max_default": 40},
	"crypt": {"id": "shadow", "name": "The Shadow", "color": Color(0.5, 0.25, 0.85), "hp": "shadow_hp", "max": "shadow_max_hp", "max_default": 60},
}
const ROMAN := ["", "I", "II", "III", "IV"]

var level_label: Label
var location_label: Label
var name_label: Label
var objective_label: Label
var health_bar: ProgressBar
var health_text: Label
var shadow_box: VBoxContainer      # the boss bar (named for the Shadow, its first foe)
var boss_label: Label
var shadow_bar: ProgressBar
var boss_fill: StyleBoxFlat
var boss_id: String = ""           # the foe the boss bar shows now ("" = hidden)
var prompt_label: Label
var toast_box: VBoxContainer
var narration_label: Label
var ai_status: Label
var debug_label: RichTextLabel
var header_left: VBoxContainer     # the storey, the location and the objective
var header_right: VBoxContainer    # the player's name and health, the boss bar, the AI status
var _narration_t: float = 0.0


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	theme = UITheme.make()
	var tl := VBoxContainer.new()
	tl.position = Vector2(28, 22)
	tl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(tl)
	header_left = tl
	level_label = Label.new()
	level_label.add_theme_font_override("font", UITheme.serif())
	level_label.add_theme_font_size_override("font_size", 17)
	level_label.add_theme_color_override("font_color", UITheme.DIM.lightened(0.25))
	level_label.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	level_label.add_theme_constant_override("shadow_offset_x", 1)
	level_label.add_theme_constant_override("shadow_offset_y", 1)
	level_label.visible = false
	tl.add_child(level_label)
	location_label = UITheme.title_label("", 30)
	tl.add_child(location_label)
	objective_label = Label.new()
	objective_label.add_theme_font_size_override("font_size", 19)
	# The column ends left of the toasts (x 380 of 1600): at 620 px wide, the level line pushed the objective under the
	# first toast in every v3 screenshot ("Objective: Speak with Sir Aldric ..." behind "Welcome to Castle Morvane").
	objective_label.custom_minimum_size = Vector2(340, 0)
	objective_label.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	objective_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	objective_label.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	objective_label.add_theme_constant_override("shadow_offset_x", 1)
	objective_label.add_theme_constant_override("shadow_offset_y", 1)
	tl.add_child(objective_label)
	var tr := VBoxContainer.new()
	tr.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	tr.offset_left = -330
	tr.offset_top = 24
	tr.offset_right = -28
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(tr)
	header_right = tr
	name_label = UITheme.title_label("", 26)
	name_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	# A 24-character name must not widen the column past the screen edge (found in review): trim with "…".
	name_label.clip_text = true
	name_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	name_label.custom_minimum_size = Vector2(300, 0)
	tr.add_child(name_label)
	health_text = Label.new()
	health_text.text = "Health"
	health_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	tr.add_child(health_text)
	health_bar = ProgressBar.new()
	health_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	health_bar.custom_minimum_size = Vector2(300, 18)
	health_bar.max_value = 100
	health_bar.value = 100
	health_bar.show_percentage = false
	tr.add_child(health_bar)
	shadow_box = VBoxContainer.new()
	shadow_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	boss_label = Label.new()
	boss_label.text = "The Shadow"
	boss_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	boss_label.add_theme_color_override("font_color", UITheme.VIOLET)
	shadow_box.add_child(boss_label)
	shadow_bar = ProgressBar.new()
	shadow_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	shadow_bar.custom_minimum_size = Vector2(300, 14)
	shadow_bar.max_value = 60
	shadow_bar.show_percentage = false
	boss_fill = StyleBoxFlat.new()
	boss_fill.bg_color = Color(0.5, 0.25, 0.85)
	boss_fill.set_corner_radius_all(4)
	shadow_bar.add_theme_stylebox_override("fill", boss_fill)
	shadow_box.add_child(shadow_bar)
	shadow_box.visible = false
	tr.add_child(shadow_box)
	ai_status = Label.new()
	ai_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	ai_status.add_theme_font_size_override("font_size", 15)
	ai_status.add_theme_color_override("font_color", UITheme.DIM)
	tr.add_child(ai_status)
	prompt_label = Label.new()
	prompt_label.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	prompt_label.offset_top = -190
	prompt_label.offset_bottom = -150
	prompt_label.offset_left = -400
	prompt_label.offset_right = 400
	prompt_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	prompt_label.add_theme_font_override("font", UITheme.serif())
	prompt_label.add_theme_font_size_override("font_size", 24)
	prompt_label.add_theme_color_override("font_color", UITheme.GOLD)
	prompt_label.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.9))
	prompt_label.add_theme_constant_override("outline_size", 8)
	add_child(prompt_label)
	toast_box = VBoxContainer.new()
	toast_box.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	toast_box.offset_left = -420
	toast_box.offset_right = 420
	toast_box.offset_top = 96
	toast_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	toast_box.add_theme_constant_override("separation", 6)
	add_child(toast_box)
	narration_label = Label.new()
	narration_label.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	narration_label.offset_left = -560
	narration_label.offset_right = 560
	narration_label.offset_top = -140
	narration_label.offset_bottom = -40
	narration_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	narration_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	narration_label.add_theme_font_override("font", UITheme.serif())
	narration_label.add_theme_font_size_override("font_size", 22)
	narration_label.add_theme_color_override("font_color", Color(0.92, 0.88, 1.0))
	narration_label.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.95))
	narration_label.add_theme_constant_override("outline_size", 7)
	add_child(narration_label)
	debug_label = RichTextLabel.new()
	debug_label.bbcode_enabled = true
	debug_label.fit_content = true
	debug_label.scroll_active = false
	debug_label.position = Vector2(28, 150)
	debug_label.custom_minimum_size = Vector2(560, 0)
	debug_label.size = Vector2(560, 420)
	debug_label.add_theme_font_size_override("normal_font_size", 14)
	debug_label.add_theme_stylebox_override("normal", UITheme.panel_box(0.75, Color(0.5, 0.4, 0.8, 0.6)))
	debug_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	debug_label.visible = false
	add_child(debug_label)


func update_state(state: Dictionary) -> void:
	location_label.text = str(state.get("location_name", ""))
	name_label.text = str(state.get("player_name", ""))
	name_label.add_theme_font_size_override("font_size", 26 if name_label.text.length() <= 14 else 20)
	objective_label.text = "Objective: " + str(state.get("objective", ""))
	var hp: int = int(state.get("health", 100))
	health_bar.max_value = int(state.get("max_health", 100))
	create_tween().tween_property(health_bar, "value", hp, 0.35)
	health_text.text = "Health  %d / %d" % [hp, int(state.get("max_health", 100))]
	var level := int(state.get("level", 0))
	level_label.visible = level > 0
	if level > 0:
		var roman: String = ROMAN[level] if level < ROMAN.size() else str(level)
		var level_title := str(state.get("level_title", ""))
		level_label.text = "Level " + roman + (" — " + level_title if level_title != "" else "")
	_update_boss(state)


## The boss bar: the foe of the player's location, while it has not been redeemed (a defeated foe shows an empty
## bar). Hit points come from view.enemies, or from the older per-foe fields when a state has no enemies table.
func _update_boss(state: Dictionary) -> void:
	var boss: Dictionary = BOSSES.get(str(state.get("location", "")), {})
	var enemies: Dictionary = state.get("enemies", {}) if state.get("enemies") is Dictionary else {}
	var info: Dictionary = enemies.get(boss.get("id", ""), {}) if not boss.is_empty() else {}
	var status := str(info.get("status", ""))
	var on := not boss.is_empty() and state.get("ending") == null and status != "redeemed"
	shadow_box.visible = on
	boss_id = str(boss["id"]) if on else ""
	if not on:
		return
	var max_hp := int(info.get("max_hp", state.get(boss["max"], boss["max_default"])))
	var hp := int(info.get("hp", state.get(boss["hp"], max_hp)))
	boss_label.text = str(boss["name"]) + ("  -  defeated" if status == "defeated" or hp <= 0 else "")
	boss_label.add_theme_color_override("font_color", (boss["color"] as Color).lightened(0.25))
	boss_fill.bg_color = boss["color"]
	shadow_bar.max_value = max_hp
	create_tween().tween_property(shadow_bar, "value", hp, 0.35)


## An ending's scene (game.gd _on_ending) is shown without the two headers: its shots leave the player's location
## (the vigil ends at the castle gate under "Heart of Dawn Chamber", final vigil run). The toasts that tell the
## ending stay. A new game or a load builds a new HUD.
func set_scene_mode(on: bool) -> void:
	header_left.visible = not on
	header_right.visible = not on


func set_prompt(text: String) -> void:
	prompt_label.text = text


func toast(text: String, color: Color = UITheme.PARCHMENT, seconds: float = 4.5) -> void:
	if text.strip_edges() == "":
		return
	var panel := PanelContainer.new()
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE  # clicks go through to the characters behind
	panel.add_theme_stylebox_override("panel", UITheme.panel_box(0.82))
	var l := Label.new()
	l.text = text
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.custom_minimum_size = Vector2(760, 0)
	l.add_theme_color_override("font_color", color)
	panel.add_child(l)
	toast_box.add_child(panel)
	while toast_box.get_child_count() > 3:
		toast_box.get_child(0).queue_free()
		toast_box.remove_child(toast_box.get_child(0))
	var tw := create_tween()
	tw.tween_interval(seconds)
	tw.tween_property(panel, "modulate:a", 0.0, 0.8)
	tw.tween_callback(panel.queue_free)


func narrate(text: String, seconds: float = 9.0) -> void:
	narration_label.text = text
	narration_label.modulate.a = 0.0
	_narration_t = seconds
	create_tween().tween_property(narration_label, "modulate:a", 1.0, 0.8)


## Fades the subtitle out now (the player has left the area it describes).
func end_narration() -> void:
	if _narration_t > 0.0:
		_narration_t = 0.0
		create_tween().tween_property(narration_label, "modulate:a", 0.0, 0.5)


func set_ai_status(text: String) -> void:
	ai_status.text = text


func show_debug(info: Dictionary) -> void:
	if info.is_empty():
		debug_label.text = "[b]AI debug[/b]\nNo dialogue yet."
		return
	var d: Dictionary = info.get("diagnostics", {})
	var scores: Variant = d.get("intent_scores")
	var score_text := "-"
	if scores is Dictionary:
		var pairs: Array = []
		for k in scores:
			pairs.append([k, float(scores[k])])
		pairs.sort_custom(func(a, b): return a[1] > b[1])
		var parts := PackedStringArray()
		for p in pairs.slice(0, 3):
			parts.append("%s %.2f" % [p[0], p[1]])
		score_text = ", ".join(parts)
	var prop: Dictionary = d.get("proposal", {}) if d.get("proposal") is Dictionary else {}
	debug_label.text = ("[b][color=#d8b26a]AI debug (F3)[/color][/b]\n"
		+ "intent: %s via %s\nscores: %s\n" % [info.get("intent", "?"), d.get("intent_route", "?"), score_text]
		+ "retrieved: %s\n" % [", ".join(PackedStringArray(d.get("retrieved", [])))]
		+ "proposal: %s (%s) -> valid=%s %s\n" % [prop.get("action", "none"), prop.get("reason", ""), d.get("action_valid", false), d.get("action_reject", "")]
		+ "applied: %s\ngeneration: %s, prompt %s, attempts %s\n" % [info.get("applied_action", null), d.get("gen_route", "?"), d.get("prompt", "-"), int(d.get("attempts", 0))]
		+ "output checks: %s\nused model: %s | gen %.2fs | total %.2fs" % [str(d.get("output_problems", [])), info.get("used_model", false), float(d.get("gen_seconds", 0.0) if d.get("gen_seconds") != null else 0.0), float(d.get("total_seconds", 0.0))])


func _process(delta: float) -> void:
	if _narration_t > 0.0:
		_narration_t -= delta
		if _narration_t <= 0.0:
			create_tween().tween_property(narration_label, "modulate:a", 0.0, 1.0)
