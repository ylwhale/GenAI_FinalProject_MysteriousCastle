extends Node
## Player preferences (persisted to user://settings.cfg) and the input map.

signal changed

const PATH := "user://settings.cfg"

var mouse_sensitivity: float = 0.0028
var invert_y: bool = false
var fullscreen: bool = false
var master_volume: float = 0.8
var ai_enabled: bool = true
var show_debug: bool = false

const INPUTS := {
	"move_forward": [KEY_W, KEY_UP],
	"move_back": [KEY_S, KEY_DOWN],
	"move_left": [KEY_A, KEY_LEFT],
	"move_right": [KEY_D, KEY_RIGHT],
	"jump": [KEY_SPACE],
	"sprint": [KEY_SHIFT],
	"interact": [KEY_E],
	"attack": [KEY_F],
	"inventory": [KEY_I, KEY_TAB],
	"journal": [KEY_J],
	"drink_potion": [KEY_Q],
	"pause": [KEY_ESCAPE],
	"toggle_debug": [KEY_F3],
	"quick_save": [KEY_F5],
	"quick_load": [KEY_F9],
}


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_register_inputs()
	load_settings()
	apply()


func _register_inputs() -> void:
	for action in INPUTS:
		if not InputMap.has_action(action):
			InputMap.add_action(action)
		for key in INPUTS[action]:
			var ev := InputEventKey.new()
			ev.physical_keycode = key
			InputMap.action_add_event(action, ev)
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	InputMap.action_add_event("attack", click)


func load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(PATH) != OK:
		return
	mouse_sensitivity = clampf(float(cfg.get_value("controls", "mouse_sensitivity", mouse_sensitivity)), 0.0005, 0.01)
	invert_y = bool(cfg.get_value("controls", "invert_y", invert_y))
	fullscreen = bool(cfg.get_value("video", "fullscreen", fullscreen))
	master_volume = clampf(float(cfg.get_value("audio", "master_volume", master_volume)), 0.0, 1.0)
	ai_enabled = bool(cfg.get_value("ai", "enabled", ai_enabled))
	show_debug = bool(cfg.get_value("ai", "show_debug", show_debug))


func save_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("controls", "mouse_sensitivity", mouse_sensitivity)
	cfg.set_value("controls", "invert_y", invert_y)
	cfg.set_value("video", "fullscreen", fullscreen)
	cfg.set_value("audio", "master_volume", master_volume)
	cfg.set_value("ai", "enabled", ai_enabled)
	cfg.set_value("ai", "show_debug", show_debug)
	cfg.save(PATH)


func apply() -> void:
	if DisplayServer.get_name() != "headless":
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if fullscreen else DisplayServer.WINDOW_MODE_WINDOWED)
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(master_volume, 0.0001)))
	changed.emit()
