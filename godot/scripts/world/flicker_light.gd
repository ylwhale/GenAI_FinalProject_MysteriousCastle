extends OmniLight3D
## Subtle torch flicker.

var _base: float = 1.0
var _t: float = 0.0


func _ready() -> void:
	_base = light_energy
	_t = randf() * 100.0


func _process(delta: float) -> void:
	_t += delta
	light_energy = _base * (0.88 + 0.08 * sin(_t * 7.3) + 0.05 * sin(_t * 13.1 + 1.7))
