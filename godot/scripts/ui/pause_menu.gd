class_name PauseMenu
extends OverlayPanel

signal action(name: String)


func _init() -> void:
	super._init()
	title.text = "Paused"
	close_button.text = "Resume"
	for entry in [["Save Game", "save"], ["Load Game", "load"], ["Journal", "journal"], ["Settings", "settings"], ["Main Menu", "menu"], ["Quit to Desktop", "quit"]]:
		var b := Button.new()
		b.text = entry[0]
		b.custom_minimum_size = Vector2(360, 48)
		b.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		var n: String = entry[1]
		b.pressed.connect(func() -> void: action.emit(n))
		content.add_child(b)
	panel.custom_minimum_size = Vector2(460, 460)
