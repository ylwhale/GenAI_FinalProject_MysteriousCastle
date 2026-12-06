extends Node3D
## Graybox prototype: build all level geometry programmatically, no imported assets.
## Mysterious Castle v0.1 - movement, castle, knight, key, crypt, rune,
## local-LLM dialogue integration (optional), and save/load.

const PLAYER_SCRIPT = preload("res://scripts/player.gd")
const STATE_SCRIPT = preload("res://scripts/game_state.gd")
const AI_SCRIPT = preload("res://scripts/local_ai.gd")

var player
var knight: Node3D
var crypt_door: Node3D
var rune: Node3D
var state
var local_ai

var hud_label: Label
var hint_label: Label
var dialog_panel: PanelContainer
var dialog_text: Label
var reply_input: LineEdit
var send_button: Button
var dialogue_open: bool = false
var awaiting_reply: bool = false


func _ready() -> void:
    state = STATE_SCRIPT.new()
    _create_environment()
    _create_castle()
    _create_player()
    _create_interface()

    local_ai = AI_SCRIPT.new()
    local_ai.name = "LocalAI"
    add_child(local_ai)
    local_ai.response_ready.connect(_on_ai_response)
    player.interact_requested.connect(_interact)
    player.save_requested.connect(_save_game)
    player.load_requested.connect(_load_game)
    _sync_level_with_state()
    _refresh_hud()


func _create_environment() -> void:
    var env := Environment.new()
    env.background_mode = Environment.BG_COLOR
    env.background_color = Color(0.07, 0.10, 0.16)
    env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color = Color(0.25, 0.29, 0.44)
    env.ambient_light_energy = 0.85
    var world_env := WorldEnvironment.new()
    world_env.environment = env
    add_child(world_env)

    var sun := DirectionalLight3D.new()
    sun.rotation_degrees = Vector3(-55.0, 26.0, 0.0)
    sun.light_color = Color(0.68, 0.75, 1.0)
    sun.light_energy = 0.7
    add_child(sun)


func _material(color: Color, glow: bool = false) -> StandardMaterial3D:
    var material := StandardMaterial3D.new()
    material.albedo_color = color
    material.roughness = 0.85
    if glow:
        material.emission_enabled = true
        material.emission = color
        material.emission_energy_multiplier = 1.8
    return material


func _box(part_name: String, center: Vector3, box_size: Vector3, color: Color, solid: bool = true) -> Node3D:
    var root: Node3D
    if solid:
        root = StaticBody3D.new()
    else:
        root = Node3D.new()
    root.name = part_name
    root.position = center
    add_child(root)
    var mesh_instance := MeshInstance3D.new()
    var mesh := BoxMesh.new()
    mesh.size = box_size
    mesh_instance.mesh = mesh
    mesh_instance.material_override = _material(color)
    root.add_child(mesh_instance)
    if solid:
        var shape_node := CollisionShape3D.new()
        var shape := BoxShape3D.new()
        shape.size = box_size
        shape_node.shape = shape
        root.add_child(shape_node)
    return root


func _light_at(at: Vector3, color: Color, power: float = 2.0) -> void:
    var lamp := OmniLight3D.new()
    lamp.position = at
    lamp.light_color = color
    lamp.light_energy = power
    lamp.omni_range = 7.0
    add_child(lamp)


func _create_castle() -> void:
    var stone := Color(0.24, 0.26, 0.32)
    var floor_color := Color(0.15, 0.17, 0.20)
    var pillar_color := Color(0.34, 0.34, 0.39)

    # Courtyard, front wall, and outer defensive walls.
    _box("CourtyardGround", Vector3(0, -0.5, 0), Vector3(28, 1, 29), floor_color)
    _box("LeftWall", Vector3(-14, 2.8, 0), Vector3(1, 5.6, 29), stone)
    _box("RightWall", Vector3(14, 2.8, 0), Vector3(1, 5.6, 29), stone)
    _box("FrontLeftWall", Vector3(-8.5, 2.8, 14), Vector3(11, 5.6, 1), stone)
    _box("FrontRightWall", Vector3(8.5, 2.8, 14), Vector3(11, 5.6, 1), stone)
    _box("FrontGateLintel", Vector3(0, 4.65, 14), Vector3(6, 2, 1), pillar_color)

    # Crypt entrance: the center is a real doorway, blocked by a locked door.
    _box("RearLeftWall", Vector3(-8, 2.8, -14), Vector3(12, 5.6, 1), stone)
    _box("RearRightWall", Vector3(8, 2.8, -14), Vector3(12, 5.6, 1), stone)
    _box("CryptLintel", Vector3(0, 4.65, -14), Vector3(4, 2, 1), pillar_color)
    crypt_door = _box("LockedCryptDoor", Vector3(0, 1.8, -14), Vector3(3.7, 3.6, 0.55), Color(0.18, 0.30, 0.38))

    # A small accessible crypt beyond the door.
    _box("CryptFloor", Vector3(0, -0.5, -21.5), Vector3(12, 1, 15), Color(0.11, 0.13, 0.17))
    _box("CryptLeftWall", Vector3(-6, 2.8, -21.5), Vector3(1, 5.6, 15), stone)
    _box("CryptRightWall", Vector3(6, 2.8, -21.5), Vector3(1, 5.6, 15), stone)
    _box("CryptBackWall", Vector3(0, 2.8, -29), Vector3(13, 5.6, 1), stone)

    for p in [Vector3(-10, 1.9, -8), Vector3(10, 1.9, -8), Vector3(-10, 1.9, 8), Vector3(10, 1.9, 8)]:
        _box("CourtyardPillar", p, Vector3(1.3, 3.8, 1.3), pillar_color)

    for p in [Vector3(-10, 3.1, -7), Vector3(10, 3.1, -7), Vector3(-4, 3.1, -23), Vector3(4, 3.1, -23)]:
        _box("Torch", p, Vector3(0.32, 0.7, 0.32), Color(0.93, 0.48, 0.19), false)
        _light_at(p, Color(1.0, 0.55, 0.20))

    knight = Node3D.new()
    knight.name = "SirAldric"
    knight.position = Vector3(0, 0, 3)
    add_child(knight)
    var knight_body := MeshInstance3D.new()
    var knight_mesh := CapsuleMesh.new()
    knight_mesh.radius = 0.48
    knight_mesh.height = 2.0
    knight_body.mesh = knight_mesh
    knight_body.position = Vector3(0, 1, 0)
    knight_body.material_override = _material(Color(0.40, 0.48, 0.64))
    knight.add_child(knight_body)
    var knight_label := Label3D.new()
    knight_label.text = "SIR ALDRIC [E]"
    knight_label.position = Vector3(0, 2.45, 0)
    knight_label.font_size = 38
    knight_label.pixel_size = 0.006
    knight.add_child(knight_label)

    rune = Node3D.new()
    rune.name = "MagicalRune"
    rune.position = Vector3(0, 1.2, -24)
    add_child(rune)
    var rune_mesh := MeshInstance3D.new()
    var sphere := SphereMesh.new()
    sphere.radius = 0.65
    sphere.height = 1.3
    rune_mesh.mesh = sphere
    rune_mesh.material_override = _material(Color(0.18, 0.89, 0.98), true)
    rune.add_child(rune_mesh)
    var rune_label := Label3D.new()
    rune_label.text = "MAGICAL RUNE [E]"
    rune_label.position = Vector3(0, 1.7, 0)
    rune_label.font_size = 36
    rune_label.pixel_size = 0.006
    rune.add_child(rune_label)
    _light_at(rune.position + Vector3(0, 1, 0), Color(0.25, 0.78, 1), 2.7)


func _create_player() -> void:
    player = CharacterBody3D.new()
    player.name = "Player"
    player.position = Vector3(0, 1.0, 9)
    player.set_script(PLAYER_SCRIPT)

    var collider := CollisionShape3D.new()
    var capsule := CapsuleShape3D.new()
    capsule.height = 1.8
    capsule.radius = 0.38
    collider.shape = capsule
    player.add_child(collider)

    var avatar := MeshInstance3D.new()
    var avatar_mesh := CapsuleMesh.new()
    avatar_mesh.height = 1.8
    avatar_mesh.radius = 0.38
    avatar.mesh = avatar_mesh
    avatar.material_override = _material(Color(0.76, 0.78, 0.82))
    player.add_child(avatar)

    var pivot := Node3D.new()
    pivot.name = "CameraPivot"
    pivot.position = Vector3(0, 1.1, 0)
    player.add_child(pivot)
    var camera := Camera3D.new()
    camera.name = "ThirdPersonCamera"
    camera.position = Vector3(0, 1.5, 4.5)
    camera.rotation_degrees = Vector3(-18, 0, 0)
    camera.current = true
    pivot.add_child(camera)
    add_child(player)


func _create_interface() -> void:
    var layer := CanvasLayer.new()
    layer.name = "HUD"
    add_child(layer)
    var root_control := Control.new()
    root_control.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    root_control.mouse_filter = Control.MOUSE_FILTER_IGNORE
    layer.add_child(root_control)

    hud_label = Label.new()
    hud_label.position = Vector2(18, 18)
    hud_label.add_theme_font_size_override("font_size", 19)
    hud_label.add_theme_color_override("font_color", Color(0.96, 0.95, 0.89))
    root_control.add_child(hud_label)

    hint_label = Label.new()
    hint_label.position = Vector2(18, 158)
    hint_label.add_theme_font_size_override("font_size", 16)
    hint_label.text = "WASD move | Mouse look | Space jump | E interact | F5 save | F9 load | Esc cursor"
    root_control.add_child(hint_label)

    dialog_panel = PanelContainer.new()
    dialog_panel.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
    dialog_panel.offset_left = 24
    dialog_panel.offset_right = -24
    dialog_panel.offset_top = -218
    dialog_panel.offset_bottom = -24
    dialog_panel.mouse_filter = Control.MOUSE_FILTER_STOP
    root_control.add_child(dialog_panel)

    var padding := MarginContainer.new()
    padding.add_theme_constant_override("margin_left", 18)
    padding.add_theme_constant_override("margin_right", 18)
    padding.add_theme_constant_override("margin_top", 14)
    padding.add_theme_constant_override("margin_bottom", 14)
    dialog_panel.add_child(padding)
    var column := VBoxContainer.new()
    column.add_theme_constant_override("separation", 10)
    padding.add_child(column)

    dialog_text = Label.new()
    dialog_text.text = "Sir Aldric: The castle is waiting."
    dialog_text.custom_minimum_size = Vector2(0, 92)
    dialog_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    dialog_text.add_theme_font_size_override("font_size", 19)
    column.add_child(dialog_text)

    var actions := HBoxContainer.new()
    actions.add_theme_constant_override("separation", 10)
    column.add_child(actions)
    reply_input = LineEdit.new()
    reply_input.placeholder_text = "Ask the knight something about the castle..."
    reply_input.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    reply_input.max_length = 400
    reply_input.text_submitted.connect(_on_line_submitted)
    actions.add_child(reply_input)

    send_button = Button.new()
    send_button.text = "Speak"
    send_button.pressed.connect(_submit_message)
    actions.add_child(send_button)
    var close_button := Button.new()
    close_button.text = "Close"
    close_button.pressed.connect(_close_dialogue)
    actions.add_child(close_button)

    dialog_panel.visible = false


func _interact() -> void:
    if dialogue_open:
        return
    if player.global_position.distance_to(knight.global_position) < 3.7:
        var first_meeting: bool = state.meet_knight()
        _refresh_hud()
        dialogue_open = true
        player.controls_locked = true
        player.velocity = Vector3.ZERO
        Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
        dialog_panel.visible = true
        if first_meeting:
            dialog_text.text = "Sir Aldric: Stranger, take this iron key. The crypt holds an ancient rune. You will need it."
        else:
            dialog_text.text = "Sir Aldric: I still guard the gate. What would you like to ask?"
        reply_input.grab_focus()
        return

    if player.global_position.distance_to(Vector3(0, 1.0, -14)) < 3.6:
        if state.unlock_crypt():
            _sync_level_with_state()
            _refresh_hud()
            hint_label.text = "The iron key opened the crypt! Explore inside."
        else:
            hint_label.text = "The crypt gate is locked. Find the iron key."
        return

    if rune.visible and player.global_position.distance_to(rune.global_position) < 3.0:
        if state.collect_rune():
            _sync_level_with_state()
            _refresh_hud()
            hint_label.text = "Magical rune acquired! Prototype quest complete."
        return
    hint_label.text = "Nothing nearby to interact with. Approach Sir Aldric or the crypt."


func _on_line_submitted(_message: String) -> void:
    _submit_message()


func _submit_message() -> void:
    if not dialogue_open or awaiting_reply:
        return
    var player_line: String = reply_input.text.strip_edges()
    if player_line.is_empty():
        return
    awaiting_reply = true
    send_button.disabled = true
    dialog_text.text = "Sir Aldric: Thinking locally... (offline fallback if no model is running)"
    reply_input.clear()
    local_ai.ask_knight(player_line, state.to_dictionary())


func _on_ai_response(line: String, used_model: bool) -> void:
    awaiting_reply = false
    send_button.disabled = false
    if dialogue_open:
        dialog_text.text = "Sir Aldric: " + line
        if used_model:
            hint_label.text = "Dialogue generated locally by llama.cpp; game state remains unchanged."
        else:
            hint_label.text = "Scripted fallback dialogue (no compatible local model response)."


func _close_dialogue() -> void:
    dialogue_open = false
    dialog_panel.visible = false
    player.controls_locked = false
    Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _sync_level_with_state() -> void:
    var opened: bool = bool(state.flags.get("crypt_open", false))
    crypt_door.visible = not opened
    crypt_door.collision_layer = 0 if opened else 1
    rune.visible = not state.has_item("magical_rune")


func _refresh_hud() -> void:
    var objective := "Meet Sir Aldric at the castle gate"
    match state.quest_stage:
        "investigate_crypt":
            objective = "Unlock the crypt using the iron key"
        "explore_crypt":
            objective = "Search the crypt for the magical rune"
        "rune_found":
            objective = "Rune recovered - first playable quest complete"
    var inventory_line := ", ".join(PackedStringArray(state.inventory)) if not state.inventory.is_empty() else "empty"
    hud_label.text = "MYSTERIOUS CASTLE - OFFLINE RPG v0.1\nQUEST: %s\nINVENTORY: %s" % [objective, inventory_line]


func _save_game() -> void:
    hint_label.text = "Saved to user://" if state.save_game(player.global_position) else "Save failed."


func _load_game() -> void:
    var loaded: Dictionary = state.load_game()
    if loaded.is_empty():
        hint_label.text = "No valid save found."
        return
    var xyz: Variant = loaded.get("player_position", [])
    if xyz is Array and xyz.size() == 3:
        player.global_position = Vector3(float(xyz[0]), float(xyz[1]), float(xyz[2]))
    _sync_level_with_state()
    _refresh_hud()
    hint_label.text = "Save loaded."
