class_name LevelAtmosphere
extends Node
## The ambient light and the fog of the castle's one WorldEnvironment follow the storey the camera is on: the
## cool moonlight of Level I, the warm gold of Level II, the violet dark of Level III (LEVEL_DESIGN.md §6).
## It acts only when the camera changes storey (blending over BLEND seconds), so an effect that sets the
## environment while the camera stays on one storey (an ending) is not undone; `enabled = false` stops it.

const PRESETS := {
	1: {"ambient_light_color": Color(0.34, 0.37, 0.55), "ambient_light_energy": 0.8,
		"fog_light_color": Color(0.20, 0.22, 0.32), "volumetric_fog_albedo": Color(0.55, 0.58, 0.75)},
	2: {"ambient_light_color": Color(0.46, 0.39, 0.38), "ambient_light_energy": 0.75,
		"fog_light_color": Color(0.30, 0.23, 0.20), "volumetric_fog_albedo": Color(0.78, 0.64, 0.56)},
	3: {"ambient_light_color": Color(0.27, 0.21, 0.42), "ambient_light_energy": 0.7,
		"fog_light_color": Color(0.16, 0.10, 0.27), "volumetric_fog_albedo": Color(0.58, 0.42, 0.88)},
}
const BLEND := 1.2

var environment: Environment
var enabled: bool = true
var storey: int = 0   # the storey whose preset is applied (0 before the first frame)
var _tween: Tween


func _process(_delta: float) -> void:
	if not enabled or environment == null:
		return
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var s := storey_of(cam.global_position.y)
	if s != storey:
		apply(s, storey != 0)


## The storey (1, 2 or 3) a camera at height y is on.
static func storey_of(y: float) -> int:
	if y >= CastleBuilder.HIGHEST_FLOOR - 0.5:
		return 2
	return 1 if y >= -0.5 else 3


func apply(s: int, animate: bool) -> void:
	storey = s
	if _tween:
		_tween.kill()
	var preset: Dictionary = PRESETS[s]
	if not animate:
		for prop in preset:
			environment.set(prop, preset[prop])
		return
	_tween = create_tween().set_parallel(true)
	for prop in preset:
		_tween.tween_property(environment, prop, preset[prop], BLEND)
