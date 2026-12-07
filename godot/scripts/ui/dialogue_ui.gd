class_name DialogueUI
extends PanelContainer
## Free-text conversation with an NPC: live portrait, name, history, text input with Send,
## a thinking indicator while the local model answers, and Close (or Esc).
## The reply arrives asynchronously; the game restores the controls when the panel closes.

signal send_requested(text: String)
signal closed

var npc_label: Label
var log_view: RichTextLabel
var input: LineEdit
var send_button: Button
var close_button: Button
var thinking: Label
var source_label: Label
var suggestions: HBoxContainer
var portrait_frame: PanelContainer
var portrait_rect: TextureRect
var portrait_view: SubViewport
var portrait_cam: Camera3D
var portrait_name: Label
var waiting: bool = false
var choosing: bool = false   # a confirmation question is open (game.gd, ChoiceMenu): nothing can be sent
var npc_name: String = ""
var player_name: String = "You"
var portrait_npc: NPC = null
var _dots_t: float = 0.0


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	offset_left = 160
	offset_right = -160
	offset_top = -420
	offset_bottom = -24
	theme = UITheme.make()
	var outer := HBoxContainer.new()
	outer.add_theme_constant_override("separation", 16)
	add_child(outer)
	# Portrait: a small camera in the 3D world framing the character's face (see _place_portrait_camera).
	var pcol := VBoxContainer.new()
	pcol.add_theme_constant_override("separation", 6)
	outer.add_child(pcol)
	portrait_frame = PanelContainer.new()
	portrait_frame.add_theme_stylebox_override("panel", UITheme.panel_box(1.0, UITheme.GOLD))
	pcol.add_child(portrait_frame)
	portrait_view = SubViewport.new()
	portrait_view.size = Vector2i(320, 320)
	portrait_view.msaa_3d = Viewport.MSAA_2X
	portrait_view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(portrait_view)
	portrait_cam = Camera3D.new()
	portrait_cam.fov = 36
	portrait_cam.near = 0.05
	portrait_cam.far = 40
	portrait_cam.set_cull_mask_value(2, false)  # Player.PORTRAIT_HIDDEN_LAYER: never film the player's back
	portrait_view.add_child(portrait_cam)
	portrait_rect = TextureRect.new()
	portrait_rect.custom_minimum_size = Vector2(176, 176)
	portrait_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	portrait_rect.texture = portrait_view.get_texture()
	portrait_frame.add_child(portrait_rect)
	portrait_name = UITheme.title_label("", 20)
	portrait_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	portrait_name.custom_minimum_size = Vector2(176, 0)
	portrait_name.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	pcol.add_child(portrait_name)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 8)
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	outer.add_child(col)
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
	log_view.selection_enabled = true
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
	input.placeholder_text = "Say anything... (Enter to send, Esc to close)"
	input.max_length = 400
	input.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	input.text_submitted.connect(func(_t: String) -> void: _submit())
	row.add_child(input)
	send_button = Button.new()
	send_button.text = "Send"
	send_button.pressed.connect(_submit)
	row.add_child(send_button)
	close_button = Button.new()
	close_button.text = "Close"
	close_button.pressed.connect(func() -> void: closed.emit())
	row.add_child(close_button)
	visible = false
	visibility_changed.connect(func() -> void:
		portrait_view.render_target_update_mode = SubViewport.UPDATE_ALWAYS if visible and portrait_npc != null else SubViewport.UPDATE_DISABLED)


func open(p_npc_name: String, title: String, history: Array, quick: Array, npc: NPC = null, p_player_name: String = "You") -> void:
	npc_name = p_npc_name
	player_name = p_player_name if p_player_name.strip_edges() != "" else "You"
	npc_label.text = p_npc_name + ("  -  " + title if title != "" else "")
	portrait_name.text = p_npc_name
	portrait_npc = npc
	portrait_frame.visible = npc != null
	if npc != null and portrait_cam.is_inside_tree():
		portrait_cam.current = true  # current within the portrait viewport only
		_place_portrait_camera()
	log_view.clear()
	for turn in history:
		if turn.get("role") == "player":
			_append_player(str(turn.get("text", "")))
		else:
			_append_npc(str(turn.get("text", "")), "")
	set_suggestions(quick)
	visible = true
	portrait_view.render_target_update_mode = SubViewport.UPDATE_ALWAYS if npc != null else SubViewport.UPDATE_DISABLED
	waiting = false
	choosing = false
	_set_waiting(false)
	input.grab_focus()


## The suggested lines (buttons over the text box). The game sets them again whenever the state changes, so they follow
## the conversation (game.gd quick_lines); the same lines leave the buttons as they are.
func set_suggestions(quick: Array) -> void:
	if suggestion_texts() == quick:
		return
	for c in suggestions.get_children():
		suggestions.remove_child(c)
		c.queue_free()
	for q in quick:
		var b := Button.new()
		b.text = q
		b.tooltip_text = "Puts this into the text box; edit it or press Enter to send."
		b.add_theme_font_size_override("font_size", 15)
		b.pressed.connect(func() -> void: use_suggestion(q))
		b.disabled = waiting or choosing
		suggestions.add_child(b)


func suggestion_texts() -> Array:
	return suggestions.get_children().map(func(b: Node) -> String: return (b as Button).text)


## A suggested question fills the text box instead of sending it, so it can be edited first.
func use_suggestion(text: String) -> void:
	if waiting or choosing:
		return
	input.text = text
	input.caret_column = text.length()
	input.grab_focus()


func add_npc_line(line: String, tag: String = "") -> void:
	_append_npc(line, tag)


static func _esc(text: String) -> String:
	return text.replace("[", "[lb]")


func _append_player(text: String) -> void:
	log_view.append_text("[color=#a9b8d8][b]%s:[/b] %s[/color]\n" % [_esc(player_name), _esc(text)])


func _append_npc(text: String, tag: String) -> void:
	var t := "" if tag == "" else " [color=#8a8170][font_size=13](%s)[/font_size][/color]" % tag
	log_view.append_text("[color=#d8b26a][b]%s:[/b][/color] %s%s\n" % [_esc(npc_name), _esc(text), t])


func add_event(text: String) -> void:
	log_view.append_text("[color=#b08cff][i]* %s[/i][/color]\n" % _esc(text))


func _submit() -> void:
	if waiting or choosing:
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
	_lock_input(v or choosing)
	_dots_t = 0.0
	if v:
		thinking.text = "%s is thinking..." % npc_name


## While the player answers a character's question (the confirmation menu), the text box, Send and the
## suggestions are off: a new line would replace the question the backend is waiting on.
func set_choosing(v: bool) -> void:
	choosing = v
	_lock_input(v or waiting)
	if not v and visible and not waiting:
		input.grab_focus()


func _lock_input(locked: bool) -> void:
	send_button.disabled = locked
	input.editable = not locked
	for b in suggestions.get_children():
		(b as Button).disabled = locked


func set_source(text: String) -> void:
	source_label.text = text


## Frames the character's head from the front; follows the character as it turns to the player.
func _place_portrait_camera() -> void:
	if portrait_npc == null or not is_instance_valid(portrait_npc) or not portrait_cam.is_inside_tree():
		return
	var yaw := portrait_npc.visual.rotation.y
	var fwd := Vector3(sin(yaw), 0.0, cos(yaw))
	var face := portrait_npc.global_position + Vector3(0, portrait_npc.head_height * 0.72, 0)
	portrait_cam.global_position = face + fwd * 1.7 + Vector3(0, 0.08, 0)
	portrait_cam.look_at(face, Vector3.UP)


func _process(delta: float) -> void:
	if visible and portrait_npc != null:
		_place_portrait_camera()
	if waiting:
		_dots_t += delta
		var n := int(_dots_t * 3.0) % 4
		thinking.text = "%s is thinking%s  (local model, %.0fs)" % [npc_name, ".".repeat(n), _dots_t]


## Esc closes the panel even while the text box has focus (the text box would otherwise take it).
func _input(event: InputEvent) -> void:
	if visible and event is InputEventKey and event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		closed.emit()
