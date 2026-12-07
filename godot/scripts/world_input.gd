class_name WorldInput
extends Node
## The one place that decides what a mouse click in the 3D world means. Priorities, highest first:
##
##  1. User interface. Godot delivers every input event to the GUI first; a Control under the cursor (the
##     dialogue panel, its text box, Send, Close, the history, any menu, the Talk/Attack menu's backdrop)
##     consumes it, and a consumed event never reaches _unhandled_input below. Keys typed into a focused
##     text box are consumed the same way.
##  2. Blocking panels. While any panel is open (dialogue, inventory, journal, book, saves, settings, pause,
##     Talk/Attack choice, messages) world input is off: no clicks, no hover, movement and camera locked
##     (game._update_controls, which also cancels any walk or pending attack). The click that closes a panel
##     cannot reach the world either: clicks are ignored for two frames after a panel closes.
##  3. Camera. The right button (held, dragged) turns the camera and the wheel zooms (player.gd); a left
##     click while the right button is held is ignored.
##  4. World clicks (left button), by what is under the cursor (the first thing the mouse ray hits, so a
##     wall or a closed door hides what is behind it):
##       friendly character -> walk there if needed, then talk (never an attack)
##       hostile character  -> walk into reach if needed, then attack (validated by the backend)
##       character that can be talked to or fought (the Shadow before any fight) -> the Talk/Attack menu
##       usable object      -> walk there if needed, then use it ([E] does the same in reach)
##
## The same classification drives the hover feedback: a coloured glow on the target and a cursor that
## shows the action (Cursors).

var game   # game.gd
var ui_closed_frame: int = -100     # process frame in which the last blocking panel closed
var last_world_click: String = ""   # what the last left click did (tests): "" | ignored:<why> | <action result>

const CLOSE_GUARD_FRAMES := 2


## Why world input is off right now ("" = it is on).
func blocked_reason() -> String:
	if not game.started:
		return "not_started"
	if game.ending_shown:
		return "ending"
	if game.player.dead:
		return "dead"
	if game._ui_open():
		return "ui"
	if game.player.camera_dragging or (DisplayServer.get_name() != "headless" and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED):
		return "camera"
	if Engine.get_process_frames() - ui_closed_frame <= CLOSE_GUARD_FRAMES:
		return "ui_just_closed"
	return ""


func world_input_allowed() -> bool:
	return blocked_reason() == ""


## What the cursor is over: {} or {"kind": "npc", "npc": NPC, "action": talk|attack|choose}
## or {"kind": "object", "interactable": Interactable, "action": "use"}.
func target_at(screen_pos: Vector2) -> Dictionary:
	var hit: Object = game.ray_target(screen_pos)
	if hit == null:
		return {}
	if hit.has_meta("npc_id"):
		var npc: NPC = game.refs.get("npc_" + str(hit.get_meta("npc_id")))
		if npc == null or not game.npc_available(npc):
			return {}
		return {"kind": "npc", "npc": npc, "action": action_for(npc)}
	if hit.has_meta("interactable_id"):
		var it: Interactable = game.interactable(str(hit.get_meta("interactable_id")))
		if it == null or not it.enabled or it.kind == "npc":
			return {}
		return {"kind": "object", "interactable": it, "action": "use"}
	return {}


## What a left click on this character does: talk (friendly), attack (hostile), choose (both are possible
## and no fight has begun - never assume an attack).
func action_for(npc: NPC) -> String:
	match game.npc_disposition(npc):
		"hostile":
			return "attack"
		"dual":
			return "choose"
		_:
			return "talk"


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT):
		return
	var why := blocked_reason()
	if why != "":
		last_world_click = "ignored:" + why
		if why == "ui_just_closed" or why == "camera":
			get_viewport().set_input_as_handled()
		return
	var target := target_at(event.position)
	if target.is_empty():
		last_world_click = "nothing"
		return
	get_viewport().set_input_as_handled()
	last_world_click = game.world_click(target, event.position)


## Called by the game whenever the panels' open/closed state changes.
func note_ui_closed() -> void:
	ui_closed_frame = Engine.get_process_frames()
