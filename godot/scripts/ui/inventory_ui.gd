class_name InventoryUI
extends OverlayPanel

## The items carried, each with its icon and description. The healing potion can be drunk from here (the only
## item with a use); the readable fragments of the truth (Isolde's Journal, the Royal Decree; view inventory
## entry "readable") can be read from here at any time.

signal use_item(item_id: String)
signal read_item(item_id: String)

const ICONS := {"iron_key": "res://assets/icons/iron_key.png", "brass_key": "res://assets/icons/iron_key.png",
	"healing_potion": "res://assets/icons/healing_potion.png", "magical_rune": "res://assets/icons/magical_rune.png",
	"isolde_journal": "res://assets/icons/isolde_journal.png", "memory_crystal": "res://assets/icons/memory_crystal.png",
	"royal_decree": "res://assets/icons/royal_decree.png"}
## Descriptions for a state that carries only item ids' names (the backend's view sends its own descriptions).
const DESCRIPTIONS := {
	"isolde_journal": "Lady Isolde's private journal, the first fragment of the truth. It can be read at any time.",
	"memory_crystal": "A crystal that hums with a memory. Only the pedestal in the Hall of Memories can show it.",
	"royal_decree": "A decree under the seal of the royal council, the third fragment of the truth. It can be read at any time.",
}


func show_items(items: Array) -> void:
	var who := str(Session.state.get("player_name", ""))
	title.text = "Inventory" + ("  -  " + who if who != "" else "")
	clear_content()
	if items.is_empty():
		label("Your pack is empty.", 20, UITheme.DIM)
	for item in items:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 14)
		var icon := TextureRect.new()
		icon.texture = load(ICONS.get(item.get("id"), "res://assets/icon.svg"))
		icon.custom_minimum_size = Vector2(72, 72)
		icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		if item.get("id") == "brass_key":
			icon.modulate = Color(1.0, 0.8, 0.35)
		row.add_child(icon)
		var text := VBoxContainer.new()
		text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var n := UITheme.title_label(str(item.get("name", "")) + ("   (evidence)" if bool(item.get("evidence", false)) else ""), 22)
		text.add_child(n)
		var d := Label.new()
		d.text = str(item.get("description", DESCRIPTIONS.get(item.get("id"), "")))
		d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		d.custom_minimum_size = Vector2(440, 0)
		text.add_child(d)
		row.add_child(text)
		if item.get("id") == "healing_potion":
			var b := Button.new()
			b.name = "Use"
			b.text = "Drink (Q)"
			var item_id: String = item.get("id")
			b.pressed.connect(func() -> void: use_item.emit(item_id))
			row.add_child(b)
		elif bool(item.get("readable", false)):
			var r := Button.new()
			r.name = "Read"
			r.text = "Read"
			var read_id: String = item.get("id")
			r.pressed.connect(func() -> void: read_item.emit(read_id))
			row.add_child(r)
		content.add_child(row)
	open()
