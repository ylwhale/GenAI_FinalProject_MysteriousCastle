class_name OverlayPanel
extends Control
## Centered modal panel with a title, content column and a close button. The content scrolls when it is
## taller than the screen allows (a long journal, a long document); otherwise the panel just fits it.

signal closed

var panel: PanelContainer
var title: Label
var scroll: ScrollContainer
var content: VBoxContainer
var close_button: Button
var _fit_wait: int = 0


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	theme = UITheme.make()
	process_mode = Node.PROCESS_MODE_ALWAYS
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.55)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(dim)
	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(center)
	panel = PanelContainer.new()
	panel.custom_minimum_size = Vector2(720, 420)
	center.add_child(panel)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 12)
	panel.add_child(col)
	title = UITheme.title_label("", 32)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(title)
	# With vertical scrolling off the scroll container is exactly as tall as its content (the panel's old layout);
	# _fit turns scrolling on only when the content would not fit on the screen.
	scroll = ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(scroll)
	content = VBoxContainer.new()
	content.add_theme_constant_override("separation", 10)
	content.size_flags_vertical = Control.SIZE_EXPAND_FILL
	content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.add_child(content)
	close_button = Button.new()
	close_button.text = "Close"
	close_button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	close_button.pressed.connect(close)
	col.add_child(close_button)
	visible = false


func open() -> void:
	visible = true
	scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.custom_minimum_size = Vector2.ZERO
	scroll.scroll_vertical = 0
	_fit_wait = 2   # wrapped labels know their height once the containers have laid them out
	set_process(true)


## Caps the content at the screen height minus room for the title and the close button; scrolls the rest.
func _fit() -> void:
	var limit := maxf(240.0, get_viewport_rect().size.y - 240.0)
	if content.get_combined_minimum_size().y > limit:
		scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
		scroll.custom_minimum_size = Vector2(content.get_combined_minimum_size().x + 16.0, limit)


func _process(_delta: float) -> void:
	if _fit_wait <= 0:
		set_process(false)
		return
	_fit_wait -= 1
	if _fit_wait == 0:
		_fit()


func close() -> void:
	visible = false
	closed.emit()


func clear_content() -> void:
	for c in content.get_children():
		content.remove_child(c)
		c.queue_free()


func label(text: String, size: int = 18, color: Color = UITheme.PARCHMENT) -> Label:
	var l := Label.new()
	l.text = text
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.custom_minimum_size = Vector2(660, 0)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	content.add_child(l)
	return l


func _unhandled_key_input(event: InputEvent) -> void:
	if visible and event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		close()
