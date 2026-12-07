class_name Cursors
extends RefCounted
## Mouse cursors that say what a left click will do: an arrow with a speech bubble (talk), a sword
## (attack), a bubble and a sword (choose between talking and fighting) or a hand (use an object).
## Drawn from small inline SVGs at runtime, so no image assets are needed.

const ARROW := "<path d='M2 2 L2 23 L8 17 L12 26 L15.5 24.5 L11.5 16 L19.5 16 Z' fill='#f4ead2' stroke='#14101a' stroke-width='1.6' stroke-linejoin='round'/>"
const BUBBLE := "<path d='M22 17 h14 a3 3 0 0 1 3 3 v8 a3 3 0 0 1 -3 3 h-7 l-5 5 v-5 h-2 a3 3 0 0 1 -3 -3 v-8 a3 3 0 0 1 3 -3 z' fill='#dcb260' stroke='#14101a' stroke-width='1.5'/><circle cx='25' cy='24' r='1.4' fill='#14101a'/><circle cx='29.5' cy='24' r='1.4' fill='#14101a'/><circle cx='34' cy='24' r='1.4' fill='#14101a'/>"
const SWORD := "<path d='M38 18 L35 17 L24 28 L26 30 Z' fill='#e9eef2' stroke='#14101a' stroke-width='1.4' stroke-linejoin='round'/><path d='M21.5 27 L27 32.5' stroke='#d8402f' stroke-width='3' stroke-linecap='round'/><path d='M23.5 31.5 L20 35' stroke='#6b3b22' stroke-width='3' stroke-linecap='round'/>"
const HAND := "<path d='M26 36 c-3 0 -6 -3 -6 -6 v-6 c0 -1.5 2.4 -1.5 2.4 0 v3 v-9 c0 -1.6 2.6 -1.6 2.6 0 v7 v-9 c0 -1.6 2.6 -1.6 2.6 0 v9 v-7.5 c0 -1.6 2.6 -1.6 2.6 0 v8 v-5 c0 -1.6 2.6 -1.6 2.6 0 v8 c0 4 -3 7.5 -7 7.5 z' fill='#a8d8ff' stroke='#14101a' stroke-width='1.4' stroke-linejoin='round'/>"

static var _images: Dictionary = {}
static var current: String = "arrow"


static func _svg(body: String) -> String:
	return "<svg xmlns='http://www.w3.org/2000/svg' width='40' height='40' viewBox='0 0 40 40'>" + body + "</svg>"


static func image(kind: String) -> Image:
	if not _images.has(kind):
		var body := ARROW
		match kind:
			"talk":
				body += BUBBLE
			"attack":
				body += SWORD
			"choose":
				body += BUBBLE.replace("#dcb260", "#b48cff") + SWORD
			"use":
				body += HAND
		var img := Image.new()
		img.load_svg_from_string(_svg(body), 1.0)
		_images[kind] = img
	return _images[kind]


## kind: arrow | talk | attack | choose | use. No-op without a display (headless tests track `current`).
static func apply(kind: String) -> void:
	if kind == current:
		return
	current = kind
	if DisplayServer.get_name() == "headless":
		return
	if kind == "arrow":
		Input.set_custom_mouse_cursor(null, Input.CURSOR_ARROW)
	else:
		Input.set_custom_mouse_cursor(image(kind), Input.CURSOR_ARROW, Vector2(2, 2))
	Input.set_default_cursor_shape(Input.CURSOR_ARROW)
