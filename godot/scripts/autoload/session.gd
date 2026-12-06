extends Node
## Read-only client mirror of the authoritative backend state.

signal state_changed(state: Dictionary)

var state: Dictionary = {}
var start_mode: String = "new"   # "new" | "load"
var load_slot: String = ""
var player_name: String = ""     # chosen on the naming screen; "" = the default; the backend validates it


func set_state(new_state: Dictionary) -> void:
	if new_state.is_empty():
		return
	state = new_state
	state_changed.emit(state)


func flag(name: String) -> bool:
	return bool(state.get("flags", {}).get(name, false))


func has_item(item_id: String) -> bool:
	for item in state.get("inventory", []):
		if item.get("id", "") == item_id:
			return true
	return false
