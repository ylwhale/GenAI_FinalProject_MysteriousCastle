class_name EndingUI
extends Control

signal to_menu
signal load_requested

## The four endings (SPEC E5, E6): A the Shadow redeemed, B the Heart destroyed, C the vigil taken up, and defeat.
const TITLES := {
	"peaceful_victory": ["The Dawn of Redemption", Color(1.0, 0.85, 0.45)],
	"combat_victory": ["Victory at a Cost", Color(0.92, 0.42, 0.30)],
	"eternal_guardian": ["The Eternal Guardian", Color(0.72, 0.52, 1.0)],
	"defeat": ["Defeat", Color(0.8, 0.2, 0.2)],
}

var title: Label
var hero: Label
var subtitle: Label
var body: Label
var body_scroll: ScrollContainer
var source: Label
var buttons: HBoxContainer


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	theme = UITheme.make()
	process_mode = Node.PROCESS_MODE_ALWAYS
	var bg := ColorRect.new()
	bg.color = Color(0.02, 0.01, 0.04, 0.82)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)
	# The column fills the screen's height and the epilogue scrolls between the title and the buttons: the v3 retelling
	# of a whole peaceful run (about 2,000 characters) pushed the title off the top and the buttons off the bottom of a
	# centred column (integration run), so the ending screen could not be left.
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 14)
	col.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	col.anchor_top = 0.0
	col.anchor_bottom = 1.0
	col.offset_left = -460
	col.offset_right = 460
	col.offset_top = 28
	col.offset_bottom = -28
	add_child(col)
	title = UITheme.title_label("", 64)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(title)
	hero = UITheme.title_label("", 30, UITheme.GOLD)
	hero.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(hero)
	subtitle = UITheme.title_label("", 24, UITheme.PARCHMENT)
	subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(subtitle)
	body_scroll = ScrollContainer.new()
	body_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(body_scroll)
	body = Label.new()
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	body.vertical_alignment = VERTICAL_ALIGNMENT_CENTER  # a short epilogue sits in the middle of the free space
	body.custom_minimum_size = Vector2(860, 0)
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_theme_font_override("font", UITheme.serif())
	body.add_theme_font_size_override("font_size", 22)
	body_scroll.add_child(body)
	source = Label.new()
	source.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	source.add_theme_color_override("font_color", UITheme.DIM)
	source.add_theme_font_size_override("font_size", 14)
	col.add_child(source)
	buttons = HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_CENTER
	buttons.add_theme_constant_override("separation", 16)
	col.add_child(buttons)
	var menu := Button.new()
	menu.text = "Main Menu"
	menu.pressed.connect(func() -> void: to_menu.emit())
	buttons.add_child(menu)
	var load_b := Button.new()
	load_b.name = "LoadButton"
	load_b.text = "Load a Save"
	load_b.pressed.connect(func() -> void: load_requested.emit())
	buttons.add_child(load_b)
	var quit := Button.new()
	quit.text = "Quit"
	quit.pressed.connect(func() -> void: get_tree().quit())
	buttons.add_child(quit)
	visible = false


func show_ending(ending: String, stats: String, who: String = "") -> void:
	var entry: Array = TITLES.get(ending, ["The End", UITheme.GOLD])
	title.text = entry[0]
	title.add_theme_color_override("font_color", entry[1])
	hero.text = "The Tale of " + who if who != "" else ""
	hero.visible = who != ""
	subtitle.text = stats
	body.text = "The chronicler is writing your tale..."
	source.text = ""
	modulate.a = 0.0
	visible = true
	create_tween().tween_property(self, "modulate:a", 1.0, 1.2)


func set_epilogue(text: String, used_model: bool, retold: bool = true) -> void:
	body.text = text
	body_scroll.scroll_vertical = 0
	if not retold:
		source.text = "The epilogue could not be loaded."
	elif used_model:
		source.text = "Your choices are retold from the game's record; the opening and closing lines are by the local language model."
	else:
		source.text = "Your choices are retold from the game's record (scripted opening and closing)."
