class_name ChoiceMenu
extends Control
## Talk or Attack, for a character that supports both (the Shadow, before any fight has begun).
## A click on such a character opens this menu instead of guessing: Talk starts a peaceful conversation,
## Attack starts the fight (and only then do plain clicks on the character attack, game.gd).
## It is a blocking panel: a transparent backdrop over the whole screen takes every click outside the two
## buttons (closing the menu), so no click reaches the world while it is open. Talk has the focus, so
## Enter or Space never starts a fight by accident; Esc cancels.
##
## The same panel asks the other questions of the game (open_choices): which vial to pour, who brought the night
## upon Morvane (the Seal of Truth), what to do with the Heart of Dawn, and a confirmation a character asks for in
## a conversation. Each option is a button with an id; the option marked "focus" (the safe one) has the focus.
## Such a question takes no mouse click for ARM_SECONDS after it opens (its options fade in meanwhile), and no second
## click of a double click for DOUBLE_CLICK_SECONDS: "Take up the vigil" opens its irreversible confirmation in this
## same panel, often with "Yes" right under the cursor, and the second click of a double click answered a question
## the player had never seen (review RC-1). Keys are not held back (the safe option has the focus).

signal chosen(choice: String)   # talk | attack | cancel, or the id of an open_choices option

const ARM_SECONDS := 0.35
const DOUBLE_CLICK_SECONDS := 1.0

var backdrop: Control
var panel: PanelContainer
var title: Label
var text: Label
var talk_row: HBoxContainer
var talk_button: Button
var attack_button: Button
var options_box: VBoxContainer
var option_buttons: Dictionary = {}   # option id -> Button (open_choices)
var hint: Label
var mode: String = ""                 # npc (Talk/Attack) | options
var open_seconds: float = INF         # game time since open_choices opened the question (INF: the Talk/Attack menu)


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
	text = Label.new()
	text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	text.custom_minimum_size = Vector2(420, 0)
	text.add_theme_font_size_override("font_size", 18)
	text.visible = false
	col.add_child(text)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 18)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	col.add_child(row)
	talk_row = row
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
	options_box = VBoxContainer.new()
	options_box.add_theme_constant_override("separation", 8)
	options_box.visible = false
	col.add_child(options_box)
	hint = Label.new()
	hint.text = "Esc or a click elsewhere to cancel"
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.add_theme_font_size_override("font_size", 14)
	hint.add_theme_color_override("font_color", UITheme.DIM)
	col.add_child(hint)
	visible = false


## Opens next to the clicked character (clamped to the screen).
func open_for(who: String, screen_pos: Vector2) -> void:
	mode = "npc"
	open_seconds = INF
	title.text = who
	text.visible = false
	talk_row.visible = true
	options_box.visible = false
	_show_at(screen_pos)
	talk_button.grab_focus()


## A question with any number of answers: options are {"id", "label", "tooltip"?, "danger"?, "disabled"?,
## "focus"?}. A disabled option is shown greyed out (with its tooltip saying why). Esc or a click outside
## answers "cancel". screen_pos (-1, -1) = the middle of the screen.
func open_choices(heading: String, question: String, options: Array, screen_pos: Vector2 = Vector2(-1, -1)) -> void:
	mode = "options"
	title.text = heading
	text.text = question
	text.visible = question != ""
	talk_row.visible = false
	for c in options_box.get_children():
		options_box.remove_child(c)
		c.queue_free()
	option_buttons.clear()
	var focus: Button = null
	for o: Dictionary in options:
		var b := Button.new()
		var oid := str(o.get("id", ""))
		b.name = "Option_" + oid
		b.text = str(o.get("label", oid))
		b.tooltip_text = str(o.get("tooltip", ""))
		b.custom_minimum_size = Vector2(320, 44)
		b.disabled = bool(o.get("disabled", false))
		if bool(o.get("danger", false)):
			b.add_theme_color_override("font_color", UITheme.DANGER.lightened(0.25))
			b.add_theme_color_override("font_hover_color", UITheme.DANGER.lightened(0.45))
		b.pressed.connect(func() -> void: _choose(oid))
		options_box.add_child(b)
		option_buttons[oid] = b
		if not b.disabled and (focus == null or bool(o.get("focus", false))):
			focus = b
	options_box.visible = true
	open_seconds = 0.0
	options_box.modulate.a = 0.4
	var at := screen_pos
	if at.x < 0.0:
		var screen := get_viewport_rect().size
		at = Vector2(screen.x / 2.0, screen.y * 0.3)
	_show_at(at)
	if focus != null:
		focus.grab_focus()


func _show_at(screen_pos: Vector2) -> void:
	visible = true
	panel.reset_size()
	var screen := get_viewport_rect().size
	var size_now := panel.get_combined_minimum_size()
	panel.position = Vector2(clampf(screen_pos.x - size_now.x / 2.0, 16, maxf(16.0, screen.x - size_now.x - 16)),
		clampf(screen_pos.y + 40.0, 16, maxf(16.0, screen.y - size_now.y - 16)))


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


func _process(delta: float) -> void:
	if visible and open_seconds < DOUBLE_CLICK_SECONDS:
		open_seconds += delta
		options_box.modulate.a = clampf(0.4 + 0.6 * open_seconds / ARM_SECONDS, 0.4, 1.0)


## Whether a mouse button event is held back from the open question (see the header).
func ignores_click(event: InputEventMouseButton) -> bool:
	return open_seconds < ARM_SECONDS or (event.pressed and event.double_click and open_seconds < DOUBLE_CLICK_SECONDS)


func _input(event: InputEvent) -> void:
	if visible and event is InputEventMouseButton and ignores_click(event):
		get_viewport().set_input_as_handled()   # before the buttons and the backdrop see it
		return
	if visible and event is InputEventKey and event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		_choose("cancel")
