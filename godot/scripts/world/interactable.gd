class_name Interactable
extends Node3D
## A point the player can use with [E]. The game decides what the use means.

var id: String = ""
var prompt: String = ""
var radius: float = 2.6
var enabled: bool = true
var kind: String = ""      # npc | door | object | book | brazier
var data: Dictionary = {}


static func make(p_id: String, p_kind: String, p_prompt: String, at: Vector3, p_radius: float = 2.6, p_data: Dictionary = {}) -> Interactable:
	var it := Interactable.new()
	it.id = p_id
	it.kind = p_kind
	it.prompt = p_prompt
	it.position = at
	it.radius = p_radius
	it.data = p_data
	it.name = "Interact_" + p_id
	return it
