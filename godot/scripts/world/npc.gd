class_name NPC
extends Node3D
## An AI-driven character body: animated model, collider, floating name tag.
## The collider carries the NPC id (meta "npc_id") so a mouse ray can tell which character was clicked.

var npc_id: String = ""
var display_name: String = ""
var visual: CharacterModel
var tag: Label3D
var body: StaticBody3D
var talking: bool = false
var highlighted: bool = false
var head_height: float = 1.6
var _base_yaw: float = 0.0
var _target_yaw: float = 0.0
var _gesture_cooldown: float = 0.0
var _tag_color: Color = UITheme.GOLD
var highlight_color: Color = UITheme.GOLD
static var _highlight_materials: Dictionary = {}
## Hover colours by what a left click will do (game.gd): talk, attack, or a choice of the two.
const HOVER_TALK := Color(1.0, 0.78, 0.38)
const HOVER_ATTACK := Color(1.0, 0.24, 0.18)
const HOVER_CHOOSE := Color(0.78, 0.55, 1.0)
const HOVER_OBJECT := Color(0.62, 0.86, 1.0)
const HIGHLIGHT_SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_back, fog_disabled;
uniform vec3 glow : source_color = vec3(1.0, 0.78, 0.38);
void fragment() {
	// Only surfaces seen edge-on glow, so the character keeps its colours inside a gold outline.
	float rim = smoothstep(0.6, 1.0, 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0));
	ALBEDO = glow * rim * 0.8;
}
"""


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
	n.head_height = 1.62 * scale_f / 0.85
	n._base_yaw = deg_to_rad(yaw_deg)
	n._target_yaw = n._base_yaw
	n.visual.rotation.y = n._base_yaw
	n.body = StaticBody3D.new()
	n.body.collision_layer = 1
	n.body.set_meta("npc_id", p_id)
	var shape := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.5
	cap.height = 2.0 * scale_f / 0.85
	shape.shape = cap
	shape.position = Vector3(0, cap.height / 2.0, 0)
	n.body.add_child(shape)
	n.add_child(n.body)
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


## The name inside a sentence: "Talk to the Hollow Knight", not "Talk to The Hollow Knight" (integration run).
func name_in_sentence() -> String:
	return "the " + display_name.substr(4) if display_name.begins_with("The ") else display_name


func set_tag_color(c: Color) -> void:
	_tag_color = c
	if not highlighted:
		tag.modulate = c


## A rim-glow overlay material in one colour (shared by everything highlighted in that colour).
static func highlight_material(color: Color) -> ShaderMaterial:
	var key := color.to_html(false)
	if not _highlight_materials.has(key):
		var sh := Shader.new()
		sh.code = HIGHLIGHT_SHADER
		var m := ShaderMaterial.new()
		m.shader = sh
		m.set_shader_parameter("glow", color)
		_highlight_materials[key] = m
	return _highlight_materials[key]


## Mouse-over feedback: a brighter, larger name tag and a rim glow on the character's meshes, in the
## colour of what a click will do (gold: talk, red: attack, violet: choose between talking and fighting).
func set_highlight(on: bool, color: Color = HOVER_TALK) -> void:
	if on == highlighted and (not on or color == highlight_color):
		return
	highlighted = on
	highlight_color = color
	tag.modulate = color.lightened(0.45) if on else _tag_color
	tag.font_size = 52 if on else 44
	tag.text = ("> " + display_name + " <") if on else display_name
	for m in visual.meshes():
		m.material_overlay = highlight_material(color) if on else null


## A blow landed: a short bright flash on the meshes and a damage number that rises and fades.
func show_hit(damage: int) -> void:
	var flash := highlight_material(Color(1.0, 0.95, 0.85))
	for m in visual.meshes():
		m.material_overlay = flash
	var tw := create_tween()
	tw.tween_interval(0.12)
	tw.tween_callback(func() -> void:
		for m in visual.meshes():
			m.material_overlay = highlight_material(highlight_color) if highlighted else null)
	var num := Label3D.new()
	num.text = "-%d" % damage
	num.font = UITheme.serif()
	num.font_size = 72
	num.pixel_size = 0.006
	num.outline_size = 14
	num.modulate = Color(1.0, 0.42, 0.3)
	num.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	num.no_depth_test = true
	num.position = Vector3(randf_range(-0.25, 0.25), head_height + 0.5, 0)
	num.name = "DamageNumber"
	add_child(num)
	var rise := create_tween()
	rise.tween_property(num, "position:y", num.position.y + 0.9, 0.9).set_ease(Tween.EASE_OUT)
	rise.parallel().tween_property(num, "modulate:a", 0.0, 0.9).set_delay(0.3)
	rise.tween_callback(num.queue_free)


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
