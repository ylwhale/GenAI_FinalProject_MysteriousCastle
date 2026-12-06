class_name SettingsUI
extends OverlayPanel


func show_settings() -> void:
	title.text = "Settings"
	clear_content()
	_slider("Mouse sensitivity", 0.0008, 0.008, Settings.mouse_sensitivity, func(v: float) -> void: Settings.mouse_sensitivity = v)
	_slider("Master volume", 0.0, 1.0, Settings.master_volume, func(v: float) -> void: Settings.master_volume = v)
	_check("Invert mouse Y", Settings.invert_y, func(v: bool) -> void: Settings.invert_y = v)
	_check("Fullscreen", Settings.fullscreen, func(v: bool) -> void: Settings.fullscreen = v)
	_check("AI dialogue (local language model)", Settings.ai_enabled, func(v: bool) -> void:
		Settings.ai_enabled = v
		if Backend.is_ready:
			Backend.post("/settings", {"use_llm": v}, func(_ok: bool, _d: Dictionary) -> void: pass))
	_check("Show AI debug overlay (F3)", Settings.show_debug, func(v: bool) -> void: Settings.show_debug = v)
	label("Model: " + Backend.status_text(), 15, UITheme.DIM)
	open()


func close() -> void:
	Settings.save_settings()
	Settings.apply()
	super.close()


func _slider(text: String, lo: float, hi: float, value: float, setter: Callable) -> void:
	var row := HBoxContainer.new()
	var l := Label.new()
	l.text = text
	l.custom_minimum_size = Vector2(280, 0)
	row.add_child(l)
	var s := HSlider.new()
	s.min_value = lo
	s.max_value = hi
	s.step = (hi - lo) / 100.0
	s.value = value
	s.custom_minimum_size = Vector2(360, 24)
	s.value_changed.connect(func(v: float) -> void: setter.call(v))
	row.add_child(s)
	content.add_child(row)


func _check(text: String, value: bool, setter: Callable) -> void:
	var c := CheckBox.new()
	c.text = text
	c.button_pressed = value
	c.toggled.connect(func(v: bool) -> void: setter.call(v))
	content.add_child(c)
