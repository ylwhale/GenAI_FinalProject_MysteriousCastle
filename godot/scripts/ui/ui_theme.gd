class_name UITheme
## Programmatic theme: dark translucent panels, gold trim, serif headings.

const GOLD := Color(0.86, 0.70, 0.38)
const PARCHMENT := Color(0.95, 0.91, 0.80)
const DIM := Color(0.70, 0.66, 0.60)
const PANEL := Color(0.07, 0.06, 0.09, 0.90)
const VIOLET := Color(0.70, 0.55, 1.0)
const DANGER := Color(0.85, 0.25, 0.22)


static func serif() -> Font:
	var f := SystemFont.new()
	f.font_names = PackedStringArray(["Palatino", "Book Antiqua", "Georgia", "Times New Roman", "serif"])
	return f


static func sans() -> Font:
	var f := SystemFont.new()
	f.font_names = PackedStringArray(["Avenir Next", "Helvetica Neue", "Segoe UI", "Arial", "sans-serif"])
	return f


static func panel_box(alpha: float = 0.9, border: Color = GOLD) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(PANEL.r, PANEL.g, PANEL.b, alpha)
	sb.border_color = border
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(6)
	sb.set_content_margin_all(14)
	sb.shadow_color = Color(0, 0, 0, 0.5)
	sb.shadow_size = 8
	return sb


static func make() -> Theme:
	var t := Theme.new()
	t.default_font = sans()
	t.default_font_size = 18
	t.set_stylebox("panel", "PanelContainer", panel_box())
	t.set_stylebox("panel", "Panel", panel_box())
	t.set_color("font_color", "Label", PARCHMENT)
	t.set_color("default_color", "RichTextLabel", PARCHMENT)
	t.set_font("normal_font", "RichTextLabel", sans())
	t.set_font("bold_font", "RichTextLabel", serif())
	t.set_font("italics_font", "RichTextLabel", serif())
	var normal := panel_box(0.75, Color(GOLD.r, GOLD.g, GOLD.b, 0.55))
	normal.set_content_margin_all(8)
	normal.content_margin_left = 16
	normal.content_margin_right = 16
	var hover := normal.duplicate() as StyleBoxFlat
	hover.bg_color = Color(0.20, 0.15, 0.10, 0.95)
	hover.border_color = GOLD
	var pressed := hover.duplicate() as StyleBoxFlat
	pressed.bg_color = Color(0.30, 0.22, 0.12, 1.0)
	var disabled := normal.duplicate() as StyleBoxFlat
	disabled.bg_color = Color(0.1, 0.1, 0.1, 0.6)
	disabled.border_color = Color(0.4, 0.4, 0.4, 0.4)
	for state in ["normal", "focus"]:
		t.set_stylebox(state, "Button", normal)
	t.set_stylebox("hover", "Button", hover)
	t.set_stylebox("pressed", "Button", pressed)
	t.set_stylebox("disabled", "Button", disabled)
	t.set_color("font_color", "Button", PARCHMENT)
	t.set_color("font_hover_color", "Button", GOLD)
	t.set_color("font_disabled_color", "Button", Color(0.5, 0.5, 0.5))
	t.set_font("font", "Button", serif())
	t.set_font_size("font_size", "Button", 20)
	var edit := panel_box(0.95, Color(GOLD.r, GOLD.g, GOLD.b, 0.7))
	edit.set_content_margin_all(10)
	t.set_stylebox("normal", "LineEdit", edit)
	t.set_stylebox("focus", "LineEdit", edit)
	t.set_color("font_color", "LineEdit", PARCHMENT)
	t.set_color("font_placeholder_color", "LineEdit", DIM)
	var bar_bg := StyleBoxFlat.new()
	bar_bg.bg_color = Color(0.1, 0.05, 0.05, 0.85)
	bar_bg.set_corner_radius_all(4)
	bar_bg.border_color = Color(0, 0, 0, 0.8)
	bar_bg.set_border_width_all(1)
	var bar_fill := StyleBoxFlat.new()
	bar_fill.bg_color = DANGER
	bar_fill.set_corner_radius_all(4)
	t.set_stylebox("background", "ProgressBar", bar_bg)
	t.set_stylebox("fill", "ProgressBar", bar_fill)
	t.set_color("font_color", "CheckBox", PARCHMENT)
	return t


static func title_label(text: String, size: int = 30, color: Color = GOLD) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", serif())
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	l.add_theme_constant_override("shadow_offset_x", 2)
	l.add_theme_constant_override("shadow_offset_y", 2)
	return l
