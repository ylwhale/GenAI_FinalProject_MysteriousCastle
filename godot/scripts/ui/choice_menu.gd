class_name ChoiceMenu
extends Control
## Talk or Attack, for a character that supports both (the Shadow, before any fight has begun).
## A click on such a character opens this menu instead of guessing: Talk starts a peaceful conversation,
## Attack starts the fight (and only then do plain clicks on the character attack, game.gd).
## It is a blocking panel: a transparent backdrop over the whole screen takes every click outside the two
## buttons (closing the menu), so no click reaches the world while it is open. Talk has the focus, so
## Enter or Space never starts a fight by accident; Esc cancels.

signal chosen(choice: String)   # talk | attack | cancel

var backdrop: Control
var panel: PanelContainer
var title: Label
var talk_button: Button
var attack_button: Button
var hint: Label


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	theme = UITheme.make()
	backdrop = Control.new()
	backdrop.name = "Backdrop"
	backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	backdrop.gui_input.connect(_on_backdrop_input)
	add_child(backdrop)
	panel = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", UITheme.panel_box(0.94, UITheme.VIOLET))
	add_child(panel)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 10)
	panel.add_child(col)
	title = UITheme.title_label("", 26, UITheme.VIOLET)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(title)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 18)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	col.add_child(row)
	talk_button = Button.new()
	talk_button.text = "Talk"
	talk_button.tooltip_text = "Speak with them in peace."
	talk_button.custom_minimum_size = Vector2(150, 48)
	talk_button.pressed.connect(func() -> void: _choose("talk"))
	row.add_child(talk_button)
	row.add_child(VSeparator.new())
	attack_button = Button.new()
	attack_button.text = "Attack"
	attack_button.tooltip_text = "Start a fight. You can still try to talk later."
	attack_button.custom_minimum_size = Vector2(150, 48)
	attack_button.add_theme_color_override("font_color", UITheme.DANGER.lightened(0.25))
	attack_button.add_theme_color_override("font_hover_color", UITheme.DANGER.lightened(0.45))
	attack_button.pressed.connect(func() -> void: _choose("attack"))
	row.add_child(attack_button)
	hint = Label.new()
	hint.text = "Esc or a click elsewhere to cancel"
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.add_theme_font_size_override("font_size", 14)
	hint.add_theme_color_override("font_color", UITheme.DIM)
	col.add_child(hint)
	visible = false


## Opens next to the clicked character (clamped to the screen).
func open_for(who: String, screen_pos: Vector2) -> void:
	title.text = who
	visible = true
	panel.reset_size()
	var screen := get_viewport_rect().size
	var size_now := panel.get_combined_minimum_size()
	panel.position = Vector2(clampf(screen_pos.x - size_now.x / 2.0, 16, screen.x - size_now.x - 16),
		clampf(screen_pos.y + 40.0, 16, screen.y - size_now.y - 16))
	talk_button.grab_focus()


func _choose(choice: String) -> void:
	if not visible:
		return
	visible = false
	chosen.emit(choice)


func _on_backdrop_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		backdrop.accept_event()
		if event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN, MOUSE_BUTTON_WHEEL_LEFT, MOUSE_BUTTON_WHEEL_RIGHT]:
			return
		_choose("cancel")


func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey and event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		_choose("cancel")
