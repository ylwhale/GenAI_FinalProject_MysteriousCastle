class_name Door
extends Node3D
## One doorway of the castle: the KayKit wall_doorway frame, colliders for its jambs, lintel and arch,
## and a moving leaf - a hinged wooden door, a lifting portcullis or a sinking stone seal.
##
## The leaf's meshes and its collider hang under one pivot node, so the collision shape is always where
## the leaf is drawn, closed, open or half-way through the animation. Built only by
## CastleBuilder.doorway(); opened only by the game when the backend's state says so (game.gd).
##
## Measured from wall_doorway.glb (DEVELOPMENT_LOG, door fix): the opening is x in [-1, 1] and 2.75 m high
## at the crown of the arch (the straight jambs end at 2.1 m); the wall is 1 m thick (z in [-0.5, 0.5]); the
## wooden leaf is 2.0 x 2.75 m with a 0.2 m slab (iron straps and rings stand out to 0.39 m) and an arched top
## like the opening. Inside the piece the leaf mesh sits at x = -0.82 with its origin 0.18 m in from its hinge
## edge; the old builder discarded that offset, which drew the closed door 0.82 m to the right and swung it on a
## 0.82 m radius away from the jamb.
##
## A leaf centred in the 1 m reveal (where the piece draws it) cannot swing: its arched top near the hinge would
## cut up to 0.6 m into the arch at 90 degrees, and its straps 0.1 m into the jamb. So a hinged leaf is hung the way
## real doors are, on the face of the wall it opens towards (-Z of the frame), hinged on that face at the jamb:
## closed, it covers the opening from that side; swinging, no part of it ever enters the wall (tests).
##
## A trapdoor (style "trapdoor") is a hatch in a floor: the Door node stands at the hatch's centre on the floor,
## the pivot on its north edge (-Z), and the leaf swings up about X until it stands against the wall.
## An optional `cover` (the tapestry over the hidden door) rolls up while the leaf opens.

signal settled(door: Door)   # an animation finished (the game rebuilds the navigation mesh then)

const OPENING_W := 2.0
const OPENING_H := 2.75
const WALL_T := 1.0
const LEAF_T := 0.2
const SLAB_T := 0.4
const SECONDS := {"hinged": 1.4, "portcullis": 2.0, "slab": 2.2, "trapdoor": 1.8}
const TRAPDOOR_W := 4.0        # trapdoor hatch: x extent
const TRAPDOOR_D := 3.5        # trapdoor hatch: z extent (from the hinge on its -Z edge)

var door_id: String = ""
var style: String = "hinged"   # hinged | portcullis | slab | trapdoor
var is_open: bool = false
var moving: bool = false
var pivot: Node3D              # the moving part: leaf meshes and leaf collider
var leaf_body: AnimatableBody3D
var leaf_shape: CollisionShape3D
var open_angle: float = 90.0   # hinged: + swings the leaf towards the frame's -Z side
var lift: float = 2.6          # portcullis: up into the slot in the lintel
var sink: float = 2.9          # slab: down below the floor
var light: OmniLight3D = null  # optional light that fades as the slab sinks
var light_energy: float = 1.5
var lift_angle: float = -90.0  # trapdoor: the hatch swings up about its hinge (X axis)
var cover: Node3D = null       # optional cloth over the doorway; its scale.y shrinks to cover_rolled as the door opens
var cover_rolled: float = 0.12
var _tween: Tween


func setup(p_id: String, p_style: String) -> void:
	door_id = p_id
	style = p_style
	pivot = Node3D.new()
	pivot.name = "Leaf"
	add_child(pivot)
	leaf_body = AnimatableBody3D.new()
	leaf_body.name = "LeafBody"
	leaf_body.collision_layer = 1
	leaf_body.collision_mask = 0
	# Not sync_to_physics: that mode follows only the body's own local transform, and here the parent pivot moves
	# (a raised portcullis kept blocking in the client test). Without it the body follows its global transform.
	leaf_body.sync_to_physics = false
	leaf_body.set_meta("interactable_id", "door_" + p_id)
	leaf_shape = CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(OPENING_W, OPENING_H, SLAB_T if style == "slab" else LEAF_T)
	leaf_shape.shape = box
	leaf_body.add_child(leaf_shape)
	pivot.add_child(leaf_body)
	if style == "trapdoor":
		box.size = Vector3(TRAPDOOR_W, LEAF_T, TRAPDOOR_D)
		pivot.position = Vector3(0.0, 0.0, -TRAPDOOR_D / 2.0)
		leaf_shape.position = Vector3(0.0, -LEAF_T / 2.0, TRAPDOOR_D / 2.0)
	elif style == "hinged":
		# Hinge axis: the left jamb's edge on the wall face the door opens towards; the leaf hangs in front of it.
		pivot.position = Vector3(-OPENING_W / 2.0, 0.0, -WALL_T / 2.0)
		leaf_shape.position = Vector3(OPENING_W / 2.0, OPENING_H / 2.0, -LEAF_T / 2.0)
	else:
		leaf_shape.position = Vector3(0.0, OPENING_H / 2.0, 0.0)


## Moves the KayKit door mesh under the pivot. A hinged leaf keeps its measured width, height and left edge and
## moves back from the middle of the reveal onto the wall face (see the header); the hinge is that left edge.
func attach_leaf(node: Node3D) -> void:
	var xf := transform_in_door(node)
	if style == "hinged" and node is MeshInstance3D:
		var box := xf * (node as MeshInstance3D).mesh.get_aabb()
		var slab_center_z := box.position.z + box.size.z / 2.0  # the slab is centred in the leaf's bounds (measured)
		xf.origin.z += -WALL_T / 2.0 - LEAF_T / 2.0 - slab_center_z
		pivot.position = Vector3(box.position.x, 0.0, -WALL_T / 2.0)
		leaf_shape.position = Vector3(box.size.x / 2.0, box.size.y / 2.0, -LEAF_T / 2.0)
		(leaf_shape.shape as BoxShape3D).size = Vector3(box.size.x, box.size.y, LEAF_T)
	node.get_parent().remove_child(node)
	pivot.add_child(node)
	node.transform = pivot.transform.affine_inverse() * xf


## The node's transform relative to this door (works before the node is inside the scene tree).
func transform_in_door(node: Node3D) -> Transform3D:
	var xf := node.transform
	var n := node.get_parent()
	while n != null and n != self:
		if n is Node3D:
			xf = (n as Node3D).transform * xf
		n = n.get_parent()
	return xf


func open_value(open: bool) -> float:
	match style:
		"hinged":
			return open_angle if open else 0.0
		"portcullis":
			return lift if open else 0.0
		"trapdoor":
			return lift_angle if open else 0.0
		_:
			return -sink if open else 0.0


func _property() -> String:
	match style:
		"hinged":
			return "rotation_degrees:y"
		"trapdoor":
			return "rotation_degrees:x"
	return "position:y"


## Opens or closes the leaf. Animated moves run in the physics step, so the leaf's collider moves with the
## leaf frame by frame; `settled` is emitted at the end (at once when not animated).
func set_open(open: bool, animate: bool) -> void:
	# The same target again while the leaf is on its way (every backend reply repeats the state) must not restart
	# the animation (found in review: the door stalled and settled late); a non-animated call still snaps it there.
	if open == is_open and (not moving or animate):
		return
	is_open = open
	if _tween:
		_tween.kill()
	var target := open_value(open)
	if not animate:
		pivot.set_indexed(_property(), target)
		if light:
			light.light_energy = 0.0 if open else light_energy
		if cover:
			cover.scale.y = cover_rolled if open else 1.0
		moving = false
		settled.emit(self)
		return
	moving = true
	_tween = create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS)
	_tween.tween_property(pivot, _property(), target, SECONDS[style]).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	if light:
		_tween.parallel().tween_property(light, "light_energy", 0.0 if open else light_energy, SECONDS[style])
	if cover:
		_tween.parallel().tween_property(cover, "scale:y", cover_rolled if open else 1.0, SECONDS[style] * 0.8)
	_tween.finished.connect(func() -> void:
		moving = false
		settled.emit(self))


## How far the leaf has moved towards open, 0..1 (tests and the open/close animation checks).
func progress() -> float:
	var full := open_value(true)
	return clampf(float(pivot.get_indexed(_property())) / full, 0.0, 1.0) if full != 0.0 else 0.0
