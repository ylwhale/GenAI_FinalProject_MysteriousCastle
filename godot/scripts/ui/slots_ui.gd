class_name SlotsUI
extends OverlayPanel
## Save / load slot picker backed by GET /saves.

signal slot_chosen(slot: String, mode: String)

var mode: String = "save"


func show_slots(p_mode: String) -> void:
	mode = p_mode
	title.text = "Save Game" if mode == "save" else "Load Game"
	clear_content()
	label("Reading the archive...", 18, UITheme.DIM)
	open()
	Backend.get_json("/saves", _on_saves)


func _on_saves(ok: bool, data: Dictionary) -> void:
	clear_content()
	if not ok:
		label("Could not read saves: " + str(data.get("message", "")), 18, UITheme.DANGER)
		return
	for entry in data.get("saves", []):
		var slot: String = entry.get("slot", "")
		if mode == "save" and slot == "autosave":
			continue
		var b := Button.new()
		var info := "empty"
		if entry.get("exists", false):
			info = "%s - %s - %s (turn %s)" % [entry.get("player_name", "Traveler"), entry.get("saved_at", "?"),
				str(entry.get("location", "?")).replace("_", " ").capitalize(), entry.get("turn", "?")]
			if entry.get("corrupted", false):
				info = "corrupted"
		b.text = "%s:  %s" % [slot.capitalize(), info]
		b.custom_minimum_size = Vector2(640, 48)
		b.disabled = mode == "load" and not entry.get("exists", false)
		b.pressed.connect(func() -> void:
			close()
			slot_chosen.emit(slot, mode))
		content.add_child(b)
