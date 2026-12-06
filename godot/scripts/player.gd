extends CharacterBody3D
## Third-person controller. The world builds its simple visual/collision nodes.

signal interact_requested
signal save_requested
signal load_requested

const WALK_SPEED: float = 6.0
const JUMP_SPEED: float = 4.5
const LOOK_SENSITIVITY: float = 0.0025
const GRAVITY: float = 9.8

var controls_locked: bool = false
var camera_pivot: Node3D


func _ready() -> void:
    camera_pivot = get_node("CameraPivot") as Node3D
    Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _unhandled_input(event: InputEvent) -> void:
    if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and not controls_locked:
        rotate_y(-event.relative.x * LOOK_SENSITIVITY)
        camera_pivot.rotation.x = clampf(
            camera_pivot.rotation.x - event.relative.y * LOOK_SENSITIVITY,
            deg_to_rad(-50.0), deg_to_rad(25.0)
        )

    if event is InputEventKey and event.pressed and not event.echo:
        if event.keycode == KEY_ESCAPE:
            Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED else Input.MOUSE_MODE_CAPTURED
        elif not controls_locked:
            match event.keycode:
                KEY_E:
                    interact_requested.emit()
                KEY_F5:
                    save_requested.emit()
                KEY_F9:
                    load_requested.emit()


func _physics_process(delta: float) -> void:
    if not is_on_floor():
        velocity.y -= GRAVITY * delta
    elif not controls_locked and Input.is_key_pressed(KEY_SPACE):
        velocity.y = JUMP_SPEED

    var axis := Vector2.ZERO
    if not controls_locked:
        axis.x = float(Input.is_key_pressed(KEY_D)) - float(Input.is_key_pressed(KEY_A))
        axis.y = float(Input.is_key_pressed(KEY_S)) - float(Input.is_key_pressed(KEY_W))
    axis = axis.normalized()

    var movement := (global_transform.basis * Vector3(axis.x, 0.0, axis.y)).normalized()
    velocity.x = movement.x * WALK_SPEED
    velocity.z = movement.z * WALK_SPEED
    move_and_slide()
