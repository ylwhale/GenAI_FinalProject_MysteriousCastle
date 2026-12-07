class_name Player
extends CharacterBody3D
## Third-person controller: camera-relative WASD/arrow movement, Shift to run, Space to jump,
## spring-arm camera with collision (hold the right mouse button to look around, wheel to zoom),
## animation state from the KayKit rig, and path following for click-to-walk.
## Path following is driven by the game (game.gd) from a navigation-mesh path; any manual movement
## key cancels it, so the player is never locked into an automatic walk.

signal interact_pressed
signal attack_pressed
signal path_finished(reason: String)   # arrived | cancelled | stuck | end

const WALK_SPEED := 4.6
const SPRINT_SPEED := 7.6
const JUMP_VELOCITY := 5.6
const GRAVITY := 15.0
const TURN_SPEED := 12.0
const ZOOM_MIN := 2.4
const ZOOM_MAX := 7.5
## The camera arm's pivot above the feet. Its probe (radius 0.25) reaches 2.0 m there, above the head (1.9 m): with
## the head against a ceiling it starts inside that ceiling, the arm's cast ignores a collider it starts in, and the
## camera went through it (review GEO-1: the shut trapdoor, the chapel's dais over its stair, a lintel in a jump).
## Then the pivot drops to PIVOT_LOW, where the probe lies inside the body's capsule.
const PIVOT_HEIGHT := 1.75
const PIVOT_LOW := 1.6

var controls_locked: bool = false:
	set(v):
		controls_locked = v
		if v:
			end_camera_drag()
var dead: bool = false
var visual: CharacterModel
var camera_yaw: Node3D
var camera_pitch: Node3D
var spring: SpringArm3D
var camera: Camera3D
var _was_on_floor: bool = true
var autoplay_input: Vector2 = Vector2.ZERO  # used by the automated playthrough
var camera_dragging: bool = false
var _drag_cursor: Vector2 = Vector2.ZERO
var _drag_moved: float = 0.0
# Path following (click-to-walk)
var nav_path: PackedVector3Array = PackedVector3Array()
var nav_index: int = 0
var nav_arrive: Callable          # returns true when the goal is reached (e.g. the NPC is in talking range)
var _nav_check_t: float = 0.0
var _nav_check_pos: Vector3 = Vector3.ZERO
var last_move_speed: float = 0.0  # horizontal speed of the last physics frame (tests)
var _probe_query: PhysicsShapeQueryParameters3D


func _init() -> void:
	name = "Player"
	collision_layer = 2
	collision_mask = 1 | CastleBuilder.CEILING_LAYER
	var shape := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.42
	capsule.height = 1.9
	shape.shape = capsule
	shape.position = Vector3(0, 0.95, 0)
	add_child(shape)
	visual = CharacterModel.new()
	add_child(visual)
	visual.setup("res://assets/kaykit/characters/Rogue_Hooded.glb", ["1H_Crossbow", "2H_Crossbow", "Throwable", "Knife_Offhand"])
	visual.scale = Vector3.ONE * 0.85
	camera_yaw = Node3D.new()
	camera_yaw.name = "CameraYaw"
	camera_yaw.top_level = true
	add_child(camera_yaw)
	camera_pitch = Node3D.new()
	camera_pitch.rotation.x = deg_to_rad(-16)
	camera_yaw.add_child(camera_pitch)
	spring = SpringArm3D.new()
	spring.spring_length = 4.6
	spring.margin = 0.25
	spring.collision_mask = 1 | CastleBuilder.CEILING_LAYER  # walls, doors, ceilings, beams and arches
	var probe := SphereShape3D.new()
	probe.radius = 0.25
	spring.shape = probe
	camera_pitch.add_child(spring)
	camera = Camera3D.new()
	camera.fov = 68
	camera.near = 0.08
	camera.far = 300
	spring.add_child(camera)
	# A soft fill light above the player on the camera's side, for the player's meshes only (its cull mask is their
	# layer): on Level III, lit by little but the violet ambient, the player was a dark shape seen from behind (final
	# runs). Nothing else is lit by it, so each storey keeps its own light; game.gd sets its energy for the storey
	# (FILL_ENERGY). No shadow: it would only darken the player's own body.
	fill_light = OmniLight3D.new()
	fill_light.name = "PlayerFill"
	fill_light.light_cull_mask = 1 << (PORTRAIT_HIDDEN_LAYER - 1)
	fill_light.light_color = Color(0.86, 0.86, 1.0)
	fill_light.light_specular = 0.15
	fill_light.shadow_enabled = false
	fill_light.omni_range = 6.0
	fill_light.position = Vector3(0, 0.8, 2.2)
	fill_light.light_energy = FILL_ENERGY[1]
	camera_yaw.add_child(fill_light)


const PORTRAIT_HIDDEN_LAYER := 2  # render layer of the player's meshes, which the dialogue portrait camera skips
## The fill light's energy on each storey: a touch under the moon and the torches of Levels I and II, more in the dark
## of Level III.
const FILL_ENERGY := {1: 0.3, 2: 0.3, 3: 0.6}
var fill_light: OmniLight3D


func _ready() -> void:
	spring.add_excluded_object(get_rid())
	camera.current = true
	# The dialogue portrait camera stands between the character and the player; from close up the player's own
	# body blocked the face (found in review). The player's meshes go on their own layer, which that camera skips.
	_set_render_layer(visual)


func _set_render_layer(node: Node) -> void:
	if node is VisualInstance3D:
		(node as VisualInstance3D).layers = 1 << (PORTRAIT_HIDDEN_LAYER - 1)
	for c in node.get_children():
		_set_render_layer(c)


## A right-button release outside the window never arrives; end the look-around when the window loses focus
## (found in review: the mouse could stay captured).
func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		end_camera_drag()


func face_direction(yaw: float) -> void:
	camera_yaw.rotation.y = yaw
	visual.rotation.y = yaw + PI


# ------------------------------------------------------------------ camera
func rotate_camera(relative: Vector2) -> void:
	var sens: float = Settings.mouse_sensitivity
	camera_yaw.rotate_y(-relative.x * sens)
	var dy: float = relative.y * sens * (-1.0 if Settings.invert_y else 1.0)
	camera_pitch.rotation.x = clampf(camera_pitch.rotation.x - dy, deg_to_rad(-60), deg_to_rad(30))


func begin_camera_drag(cursor: Vector2) -> void:
	camera_dragging = true
	_drag_cursor = cursor
	_drag_moved = 0.0
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func end_camera_drag() -> void:
	if not camera_dragging:
		return
	camera_dragging = false
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		get_viewport().warp_mouse(_drag_cursor)  # back where the drag started (viewport coordinates; found in review)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT and not event.pressed:
		end_camera_drag()
		return
	if controls_locked or dead:
		return
	if event is InputEventMouseButton and event.pressed:
		match event.button_index:
			MOUSE_BUTTON_RIGHT:
				begin_camera_drag(event.position)
				get_viewport().set_input_as_handled()
			MOUSE_BUTTON_WHEEL_UP:
				spring.spring_length = clampf(spring.spring_length - 0.4, ZOOM_MIN, ZOOM_MAX)
			MOUSE_BUTTON_WHEEL_DOWN:
				spring.spring_length = clampf(spring.spring_length + 0.4, ZOOM_MIN, ZOOM_MAX)
	elif event is InputEventMouseMotion and (camera_dragging or Input.mouse_mode == Input.MOUSE_MODE_CAPTURED):
		rotate_camera(event.relative)
		_drag_moved += event.relative.length()
		get_viewport().set_input_as_handled()
	elif event.is_action_pressed("interact"):
		interact_pressed.emit()
	elif event.is_action_pressed("attack"):
		attack_pressed.emit()


# ---------------------------------------------------------- path following
func follow_path(points: PackedVector3Array, arrive: Callable = Callable()) -> void:
	nav_path = points
	nav_index = 0
	nav_arrive = arrive
	_nav_check_t = 0.0
	_nav_check_pos = global_position


func is_following_path() -> bool:
	return nav_index < nav_path.size()


func stop_path(reason: String) -> void:
	if not is_following_path():
		return
	nav_path = PackedVector3Array()
	nav_index = 0
	path_finished.emit(reason)


func manual_input() -> Vector2:
	return Input.get_vector("move_left", "move_right", "move_forward", "move_back")


func _path_direction(delta: float) -> Vector3:
	if nav_arrive.is_valid() and nav_arrive.call():
		stop_path("arrived")
		return Vector3.ZERO
	while nav_index < nav_path.size():
		var p := nav_path[nav_index]
		var flat := Vector3(p.x - global_position.x, 0, p.z - global_position.z)
		if flat.length() > 0.35:
			break
		nav_index += 1
	if nav_index >= nav_path.size():
		nav_path = PackedVector3Array()
		nav_index = 0
		path_finished.emit("arrived" if nav_arrive.is_valid() and nav_arrive.call() else "end")
		return Vector3.ZERO
	_nav_check_t += delta
	if _nav_check_t >= 1.2:  # no progress for a while: blocked by something the path did not know about
		if global_position.distance_to(_nav_check_pos) < 0.3:
			stop_path("stuck")
			return Vector3.ZERO
		_nav_check_t = 0.0
		_nav_check_pos = global_position
	var target := nav_path[nav_index]
	return Vector3(target.x - global_position.x, 0, target.z - global_position.z).normalized()


func _remaining_path() -> float:
	var total := 0.0
	var prev := global_position
	for i in range(nav_index, nav_path.size()):
		total += Vector2(prev.x, prev.z).distance_to(Vector2(nav_path[i].x, nav_path[i].z))
		prev = nav_path[i]
	return total


# ------------------------------------------------------------------ physics
const CLOSE_CAMERA := 0.9  # metres: a camera pushed this close by a wall stops drawing the player's own body


func _physics_process(delta: float) -> void:
	camera_yaw.global_position = global_position + Vector3(0, PIVOT_HEIGHT, 0)
	if _probe_blocked():
		camera_yaw.global_position = global_position + Vector3(0, PIVOT_LOW, 0)
	# Pushed in by a wall, the camera would look through the inside of the player's head.
	camera.set_cull_mask_value(PORTRAIT_HIDDEN_LAYER, spring.get_hit_length() > CLOSE_CAMERA)
	if not is_on_floor():
		velocity.y -= GRAVITY * delta
	var input := Vector2.ZERO
	var dir := Vector3.ZERO
	var speed := WALK_SPEED
	if not controls_locked and not dead:
		input = manual_input()
		if autoplay_input != Vector2.ZERO:
			input = autoplay_input
		var jump := Input.is_action_just_pressed("jump")
		if (input != Vector2.ZERO or jump) and is_following_path():
			stop_path("cancelled")  # manual control always wins over click-to-walk
		if jump and is_on_floor():
			velocity.y = JUMP_VELOCITY
			visual.play_once("Jump_Start", "Jump_Idle")
		if input != Vector2.ZERO:
			var basis_yaw := Basis(Vector3.UP, camera_yaw.rotation.y)
			dir = basis_yaw * Vector3(input.x, 0, input.y)
			dir.y = 0
			dir = dir.normalized() if dir.length() > 0.01 else Vector3.ZERO
			speed = SPRINT_SPEED if Input.is_action_pressed("sprint") else WALK_SPEED
		elif is_following_path():
			dir = _path_direction(delta)
			speed = SPRINT_SPEED if _remaining_path() > 6.0 else WALK_SPEED
	elif is_following_path():
		stop_path("cancelled")
	var target := dir * speed
	velocity.x = lerpf(velocity.x, target.x, clampf(delta * 12.0, 0, 1))
	velocity.z = lerpf(velocity.z, target.z, clampf(delta * 12.0, 0, 1))
	move_and_slide()
	last_move_speed = Vector2(velocity.x, velocity.z).length()
	if dir != Vector3.ZERO:
		var want := atan2(dir.x, dir.z)
		visual.rotation.y = lerp_angle(visual.rotation.y, want, clampf(delta * TURN_SPEED, 0, 1))
	_update_animation()


## Whether the camera arm's probe, at the pivot, already overlaps a wall, door or ceiling.
func _probe_blocked() -> bool:
	if _probe_query == null:
		_probe_query = PhysicsShapeQueryParameters3D.new()
		_probe_query.shape = spring.shape
		_probe_query.collision_mask = spring.collision_mask
		_probe_query.exclude = [get_rid()]
	_probe_query.transform = Transform3D(Basis(), camera_yaw.global_position)
	return not get_world_3d().direct_space_state.intersect_shape(_probe_query, 1).is_empty()


func _update_animation() -> void:
	if dead:
		return
	var on_floor := is_on_floor()
	var horizontal := Vector2(velocity.x, velocity.z).length()
	if not on_floor:
		visual.play("Jump_Idle")
	elif not _was_on_floor:
		visual.play_once("Jump_Land", "Idle")
	elif horizontal > 6.0:
		visual.play("Running_A")
	elif horizontal > 0.6:
		visual.play("Walking_A", 0.2, 1.1)
	else:
		visual.play("Idle")
	_was_on_floor = on_floor


func look_at_point(point: Vector3) -> void:
	var d := point - global_position
	visual.rotation.y = atan2(d.x, d.z)


func die() -> void:
	dead = true
	stop_path("cancelled")
	visual.hold("Death_A")
