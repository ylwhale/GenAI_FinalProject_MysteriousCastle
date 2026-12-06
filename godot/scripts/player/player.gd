class_name Player
extends CharacterBody3D
## Third-person controller: camera-relative movement, spring-arm camera with
## collision, sprint, jump, and animation state from the KayKit rig.

signal interact_pressed
signal attack_pressed

const WALK_SPEED := 4.6
const SPRINT_SPEED := 7.6
const JUMP_VELOCITY := 5.6
const GRAVITY := 15.0
const TURN_SPEED := 12.0

var controls_locked: bool = false
var dead: bool = false
var visual: CharacterModel
var camera_yaw: Node3D
var camera_pitch: Node3D
var spring: SpringArm3D
var camera: Camera3D
var _was_on_floor: bool = true
var autoplay_input: Vector2 = Vector2.ZERO  # used by the automated playthrough


func _init() -> void:
	name = "Player"
	collision_layer = 2
	collision_mask = 1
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
	spring.collision_mask = 1
	var probe := SphereShape3D.new()
	probe.radius = 0.25
	spring.shape = probe
	camera_pitch.add_child(spring)
	camera = Camera3D.new()
	camera.fov = 68
	camera.near = 0.08
	camera.far = 300
	spring.add_child(camera)


func _ready() -> void:
	spring.add_excluded_object(get_rid())
	camera.current = true


func face_direction(yaw: float) -> void:
	camera_yaw.rotation.y = yaw
	visual.rotation.y = yaw + PI


func _unhandled_input(event: InputEvent) -> void:
	if controls_locked or dead:
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var sens: float = Settings.mouse_sensitivity
		camera_yaw.rotate_y(-event.relative.x * sens)
		var dy: float = event.relative.y * sens * (-1.0 if Settings.invert_y else 1.0)
		camera_pitch.rotation.x = clampf(camera_pitch.rotation.x - dy, deg_to_rad(-60), deg_to_rad(30))
	elif event.is_action_pressed("interact"):
		interact_pressed.emit()
	elif event.is_action_pressed("attack") and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		attack_pressed.emit()


func _physics_process(delta: float) -> void:
	camera_yaw.global_position = global_position + Vector3(0, 1.75, 0)
	if not is_on_floor():
		velocity.y -= GRAVITY * delta
	var input := Vector2.ZERO
	if not controls_locked and not dead:
		input = Input.get_vector("move_left", "move_right", "move_forward", "move_back")
		if autoplay_input != Vector2.ZERO:
			input = autoplay_input
		if Input.is_action_just_pressed("jump") and is_on_floor():
			velocity.y = JUMP_VELOCITY
			visual.play_once("Jump_Start", "Jump_Idle")
	var basis_yaw := Basis(Vector3.UP, camera_yaw.rotation.y)
	var dir := (basis_yaw * Vector3(input.x, 0, input.y))
	dir.y = 0
	dir = dir.normalized() if dir.length() > 0.01 else Vector3.ZERO
	var sprinting := Input.is_action_pressed("sprint") and not controls_locked
	var speed := SPRINT_SPEED if sprinting else WALK_SPEED
	var target := dir * speed
	velocity.x = lerpf(velocity.x, target.x, clampf(delta * 12.0, 0, 1))
	velocity.z = lerpf(velocity.z, target.z, clampf(delta * 12.0, 0, 1))
	move_and_slide()
	if dir != Vector3.ZERO:
		var want := atan2(dir.x, dir.z)
		visual.rotation.y = lerp_angle(visual.rotation.y, want, clampf(delta * TURN_SPEED, 0, 1))
	_update_animation()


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
	visual.hold("Death_A")
