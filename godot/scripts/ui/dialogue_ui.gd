class_name DialogueUI
extends PanelContainer
## Free-text conversation with an NPC. The reply arrives asynchronously.

signal send_requested(text: String)
signal closed

var npc_label: Label
var log_view: RichTextLabel
var input: LineEdit
var send_button: Button
var thinking: Label
var source_label: Label
var suggestions: HBoxContainer
var waiting: bool = false
var npc_name: String = ""
var _dots_t: float = 0.0


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	offset_left = 220
	offset_right = -220
	offset_top = -400
	offset_bottom = -24
	theme = UITheme.make()
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 8)
	add_child(col)
	var header := HBoxContainer.new()
	col.add_child(header)
	npc_label = UITheme.title_label("", 28)
	npc_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	header.add_child(npc_label)
	source_label = Label.new()
	source_label.add_theme_font_size_override("font_size", 14)
	source_label.add_theme_color_override("font_color", UITheme.DIM)
	header.add_child(source_label)
	log_view = RichTextLabel.new()
	log_view.bbcode_enabled = true
	log_view.scroll_following = true
	log_view.custom_minimum_size = Vector2(0, 190)
	log_view.size_flags_vertical = Control.SIZE_EXPAND_FILL
	log_view.add_theme_font_size_override("normal_font_size", 19)
	log_view.add_theme_font_size_override("bold_font_size", 19)
	col.add_child(log_view)
	thinking = Label.new()
	thinking.add_theme_color_override("font_color", UITheme.VIOLET)
	thinking.visible = false
	col.add_child(thinking)
	suggestions = HBoxContainer.new()
	suggestions.add_theme_constant_override("separation", 8)
	col.add_child(suggestions)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	col.add_child(row)
	input = LineEdit.new()
	input.placeholder_text = "Say anything... (Enter to speak, Esc to leave)"
	input.max_length = 400
	input.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	input.text_submitted.connect(func(_t: String) -> void: _submit())
	row.add_child(input)
	send_button = Button.new()
	send_button.text = "Speak"
	send_button.pressed.connect(_submit)
	row.add_child(send_button)
	var close := Button.new()
	close.text = "Leave"
	close.pressed.connect(func() -> void: closed.emit())
	row.add_child(close)
	visible = false


func open(p_npc_name: String, title: String, history: Array, quick: Array) -> void:
	npc_name = p_npc_name
	npc_label.text = p_npc_name + "  -  " + title
	log_view.clear()
	for turn in history:
		if turn.get("role") == "player":
			_append_player(str(turn.get("text", "")))
		else:
			_append_npc(str(turn.get("text", "")), "")
	for c in suggestions.get_children():
		c.queue_free()
	for q in quick:
		var b := Button.new()
		b.text = q
		b.add_theme_font_size_override("font_size", 15)
		b.pressed.connect(func() -> void:
			input.text = q
			_submit())
		suggestions.add_child(b)
	visible = true
	waiting = false
	_set_waiting(false)
	input.grab_focus()


func add_npc_line(line: String, tag: String = "") -> void:
	_append_npc(line, tag)


func _append_player(text: String) -> void:
	log_view.append_text("[color=#a9b8d8][b]You:[/b] %s[/color]\n" % text.replace("[", "[lb]"))


func _append_npc(text: String, tag: String) -> void:
	var t := "" if tag == "" else " [color=#8a8170][font_size=13](%s)[/font_size][/color]" % tag
	log_view.append_text("[color=#d8b26a][b]%s:[/b][/color] %s%s\n" % [npc_name, text.replace("[", "[lb]"), t])


func add_event(text: String) -> void:
	log_view.append_text("[color=#b08cff][i]* %s[/i][/color]\n" % text.replace("[", "[lb]"))


func _submit() -> void:
	if waiting:
		return
	var text := input.text.strip_edges()
	if text == "":
		return
	input.clear()
	_append_player(text)
	_set_waiting(true)
	send_requested.emit(text)


func reply_received() -> void:
	_set_waiting(false)
	input.grab_focus()


func _set_waiting(v: bool) -> void:
	waiting = v
	thinking.visible = v
	send_button.disabled = v
	input.editable = not v
	_dots_t = 0.0


func set_source(text: String) -> void:
	source_label.text = text


func _process(delta: float) -> void:
	if waiting:
		_dots_t += delta
		var n := int(_dots_t * 3.0) % 4
		thinking.text = "%s is thinking%s  (local model, %.0fs)" % [npc_name, ".".repeat(n), _dots_t]


func _unhandled_key_input(event: InputEvent) -> void:
	if visible and event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		closed.emit()
