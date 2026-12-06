class_name NPC
extends Node3D
## An AI-driven character body: animated model, collider, floating name tag.

var npc_id: String = ""
var display_name: String = ""
var visual: CharacterModel
var tag: Label3D
var talking: bool = false
var _base_yaw: float = 0.0
var _target_yaw: float = 0.0
var _gesture_cooldown: float = 0.0


static func make(p_id: String, p_name: String, glb: String, hide_nodes: Array, at: Vector3, yaw_deg: float, scale_f: float = 0.85) -> NPC:
	var n := NPC.new()
	n.npc_id = p_id
	n.display_name = p_name
	n.name = "NPC_" + p_id
	n.position = at
	n.visual = CharacterModel.new()
	n.add_child(n.visual)
	n.visual.setup(glb, hide_nodes)
	n.visual.scale = Vector3.ONE * scale_f
	n._base_yaw = deg_to_rad(yaw_deg)
	n._target_yaw = n._base_yaw
	n.visual.rotation.y = n._base_yaw
	var body := StaticBody3D.new()
	body.collision_layer = 1
	var shape := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.5
	cap.height = 2.0
	shape.shape = cap
	shape.position = Vector3(0, 1.0, 0)
	body.add_child(shape)
	n.add_child(body)
	n.tag = Label3D.new()
	n.tag.text = p_name
	n.tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	n.tag.font = UITheme.serif()
	n.tag.font_size = 44
	n.tag.pixel_size = 0.005
	n.tag.outline_size = 10
	n.tag.modulate = UITheme.GOLD
	n.tag.position = Vector3(0, 2.55 * scale_f / 0.85, 0)
	n.tag.no_depth_test = false
	n.add_child(n.tag)
	return n


func face_point(point: Vector3) -> void:
	var d := point - global_position
	_target_yaw = atan2(d.x, d.z)


func end_talk() -> void:
	talking = false
	_target_yaw = _base_yaw


func gesture() -> void:
	if _gesture_cooldown <= 0.0:
		visual.play_once("Interact" if randf() < 0.6 else "Use_Item", "Idle")
		_gesture_cooldown = 2.5


func _process(delta: float) -> void:
	_gesture_cooldown = maxf(0.0, _gesture_cooldown - delta)
	visual.rotation.y = lerp_angle(visual.rotation.y, _target_yaw, clampf(delta * 5.0, 0, 1))
