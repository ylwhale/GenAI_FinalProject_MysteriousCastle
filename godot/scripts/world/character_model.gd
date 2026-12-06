class_name CharacterModel
extends Node3D
## Wraps a KayKit rigged character (.glb) and its AnimationPlayer.

const LOOPING := ["Idle", "Walking_A", "Walking_B", "Running_A", "Running_B", "Jump_Idle", "Spellcasting",
	"Sit_Chair_Idle", "Sit_Floor_Idle", "Blocking", "Idle_B", "Idle_Combat", "Unarmed_Idle", "2H_Melee_Idle", "Lie_Idle"]

var model: Node3D
var anim: AnimationPlayer
var current: String = ""
var _return_to: String = "Idle"
var _oneshot_left: float = 0.0


func setup(glb_path: String, hide_nodes: Array = []) -> CharacterModel:
	model = (load(glb_path) as PackedScene).instantiate()
	add_child(model)
	anim = model.find_child("AnimationPlayer", true, false) as AnimationPlayer
	for node_name in hide_nodes:
		var n := model.find_child(node_name, true, false)
		if n is Node3D:
			(n as Node3D).visible = false
	if anim:
		for a in LOOPING:
			if anim.has_animation(a):
				anim.get_animation(a).loop_mode = Animation.LOOP_LINEAR
		play("Idle")
	return self


func meshes() -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	for n in model.find_children("*", "MeshInstance3D", true, false):
		if (n as MeshInstance3D).visible:
			out.append(n)
	return out


func play(anim_name: String, blend: float = 0.2, speed: float = 1.0) -> void:
	if anim == null or not anim.has_animation(anim_name):
		return
	if _oneshot_left > 0.0 and anim_name != current:
		_return_to = anim_name
		return
	if current == anim_name and anim.is_playing():
		return
	current = anim_name
	anim.play(anim_name, blend, speed)


func play_once(anim_name: String, then: String = "Idle", speed: float = 1.0) -> float:
	if anim == null or not anim.has_animation(anim_name):
		return 0.0
	current = anim_name
	_return_to = then
	anim.play(anim_name, 0.12, speed)
	_oneshot_left = anim.get_animation(anim_name).length / speed
	return _oneshot_left


func hold(anim_name: String) -> void:
	## Play a one-shot animation and stay on its last frame (e.g. death).
	if anim == null or not anim.has_animation(anim_name):
		return
	current = anim_name
	_oneshot_left = 1e9
	anim.play(anim_name, 0.15)


func _process(delta: float) -> void:
	if _oneshot_left > 0.0 and _oneshot_left < 1e8:
		_oneshot_left -= delta
		if _oneshot_left <= 0.0:
			_oneshot_left = 0.0
			var next := _return_to
			current = ""
			play(next, 0.2)
