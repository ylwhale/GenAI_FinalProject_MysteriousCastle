class_name BookUI
extends OverlayPanel


func show_book(book_title: String, text: String) -> void:
	title.text = book_title
	clear_content()
	var l := label(text, 22, Color(0.25, 0.18, 0.10))
	l.add_theme_font_override("font", UITheme.serif())
	var parchment := StyleBoxFlat.new()
	parchment.bg_color = Color(0.90, 0.84, 0.68)
	parchment.border_color = Color(0.45, 0.33, 0.18)
	parchment.set_border_width_all(3)
	parchment.set_corner_radius_all(4)
	parchment.set_content_margin_all(28)
	panel.add_theme_stylebox_override("panel", parchment)
	title.add_theme_color_override("font_color", Color(0.35, 0.2, 0.08))
	open()
