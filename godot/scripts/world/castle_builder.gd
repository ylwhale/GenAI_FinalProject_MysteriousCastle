class_name CastleBuilder
extends RefCounted
## Assembles Castle Morvane from modular CC0 KayKit pieces (4 m grid).
##
## Layout (top view, -Z is north):
##   Library  [-32..-16] x [-20..0]   | Courtyard [-16..16] x [-20..8] | Crypt [16..32] x [-20..0]
##                                      Castle Gate [-12..12] x [8..24]  (player spawn at z=20)
## Colliders are explicit boxes so physics never depends on mesh import settings.

const DUN := "res://assets/kaykit/dungeon/"
const CHR := "res://assets/kaykit/characters/"

var root: Node3D
var refs: Dictionary = {}
var interactables: Array[Interactable] = []
var regions: Dictionary = {
	"castle_gate": Rect2(-12, 8, 24, 16),
	"courtyard": Rect2(-16, -20, 32, 28),
	"library": Rect2(-32, -20, 16, 20),
	"crypt": Rect2(16, -20, 16, 20),
}
var _scenes: Dictionary = {}
var _mats: Dictionary = {}


func build(p_root: Node3D, with_npcs: bool = true) -> Dictionary:
	root = p_root
	_environment()
	_gate_area()
	_courtyard()
	_library()
	_crypt()
	if with_npcs:
		_npcs()
	refs["regions"] = regions
	refs["interactables"] = interactables
	refs["spawn"] = Vector3(0, 0.1, 20)
	return refs


# ------------------------------------------------------------------ helpers
func piece(file: String, pos: Vector3, rot_deg: float = 0.0, parent: Node3D = null, scale_f: float = 1.0) -> Node3D:
	if not _scenes.has(file):
		_scenes[file] = load(DUN + file + ".glb")
	var inst: Node3D = (_scenes[file] as PackedScene).instantiate()
	inst.position = pos
	inst.rotation_degrees.y = rot_deg
	if scale_f != 1.0:
		inst.scale = Vector3.ONE * scale_f
	(parent if parent else root).add_child(inst)
	return inst


func collider(center: Vector3, size: Vector3, parent: Node3D = null, rot_deg: float = 0.0) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.collision_layer = 1
	body.position = center
	body.rotation_degrees.y = rot_deg
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	shape.shape = box
	body.add_child(shape)
	(parent if parent else root).add_child(body)
	return body


func mat(key: String, color: Color, emission: float = 0.0, alpha: float = 1.0, rough: float = 0.85) -> StandardMaterial3D:
	if _mats.has(key):
		return _mats[key]
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(color.r, color.g, color.b, alpha)
	m.roughness = rough
	if emission > 0.0:
		m.emission_enabled = true
		m.emission = color
		m.emission_energy_multiplier = emission
	if alpha < 1.0:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mats[key] = m
	return m


func mesh_box(size: Vector3, pos: Vector3, material: Material, parent: Node3D = null) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = material
	mi.position = pos
	(parent if parent else root).add_child(mi)
	return mi


func mesh_cyl(top_r: float, bottom_r: float, h: float, pos: Vector3, material: Material, parent: Node3D = null, segments: int = 24) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = top_r
	cm.bottom_radius = bottom_r
	cm.height = h
	cm.radial_segments = segments
	mi.mesh = cm
	mi.material_override = material
	mi.position = pos
	(parent if parent else root).add_child(mi)
	return mi


func light(pos: Vector3, color: Color, energy: float = 2.0, rng: float = 8.0, flicker: bool = true, shadows: bool = false) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = color
	l.light_energy = energy
	l.omni_range = rng
	l.omni_attenuation = 1.4
	l.shadow_enabled = shadows
	if flicker:
		l.set_script(load("res://scripts/world/flicker_light.gd"))
	root.add_child(l)
	return l


func sign_label(text: String, pos: Vector3, rot_deg: float, color: Color = UITheme.GOLD, size: int = 64) -> Label3D:
	var l := Label3D.new()
	l.text = text
	l.font = UITheme.serif()
	l.font_size = size
	l.pixel_size = 0.006
	l.outline_size = 12
	l.modulate = color
	l.position = pos
	l.rotation_degrees.y = rot_deg
	root.add_child(l)
	return l


## A straight wall of `count` 4 m pieces starting at `start`, running along +X (axis "x") or +Z (axis "z").
func wall_line(start: Vector3, count: int, axis: String, stacks: int = 2, variants: Array = ["wall"], rot_override: float = -1.0) -> void:
	var dir := Vector3.RIGHT if axis == "x" else Vector3.BACK
	var rot := (0.0 if axis == "x" else 90.0) if rot_override < 0.0 else rot_override
	for i in count:
		var center := start + dir * (2.0 + 4.0 * i)
		for s in stacks:
			var v: String = variants[(i + s * 3) % variants.size()] if s == 0 else "wall"
			piece(v, center + Vector3(0, 4.0 * s, 0), rot)
	var length := 4.0 * count
	var mid := start + dir * (length / 2.0) + Vector3(0, 2.0 * stacks, 0)
	collider(mid, Vector3(length, 4.0 * stacks, 1.0) if axis == "x" else Vector3(1.0, 4.0 * stacks, length))


func floor_area(rect: Rect2, tiles: Array, y: float = 0.0) -> void:
	var cols := int(rect.size.x / 4.0)
	var rows := int(rect.size.y / 4.0)
	for cx in cols:
		for rz in rows:
			var f: String = tiles[(cx * 7 + rz * 3) % tiles.size()]
			piece(f, Vector3(rect.position.x + 2 + 4 * cx, y, rect.position.y + 2 + 4 * rz), 90.0 * ((cx + rz) % 4))
	collider(Vector3(rect.position.x + rect.size.x / 2, y - 0.5, rect.position.y + rect.size.y / 2), Vector3(rect.size.x, 1.0, rect.size.y))


## Doorway piece with collision posts and a blocking door body (returned in refs).
func doorway(door_id: String, center: Vector3, rot_deg: float, stacks: int = 2) -> Node3D:
	var frame := Node3D.new()
	frame.name = "Door_" + door_id
	frame.position = center
	frame.rotation_degrees.y = rot_deg
	root.add_child(frame)
	var dw := piece("wall_doorway", Vector3.ZERO, 0.0, frame)
	for s in range(1, stacks):
		piece("wall", Vector3(0, 4.0 * s, 0), 0.0, frame)
	collider(Vector3(-1.5, 2.0 * stacks, 0), Vector3(1.0, 4.0 * stacks, 1.0), frame)
	collider(Vector3(1.5, 2.0 * stacks, 0), Vector3(1.0, 4.0 * stacks, 1.0), frame)
	collider(Vector3(0, 2.75 + (4.0 * stacks - 2.75) / 2.0, 0), Vector3(2.0, 4.0 * stacks - 2.75, 1.0), frame)
	var blocker := collider(Vector3(0, 1.4, 0), Vector3(2.0, 2.8, 0.35), frame)
	var door_mesh := dw.find_child("wall_doorway_door", true, false) as Node3D
	refs["door_" + door_id] = {"frame": frame, "blocker": blocker, "door_mesh": door_mesh, "open": false}
	return frame


# ------------------------------------------------------------- environment
func _environment() -> void:
	var env := Environment.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.02, 0.03, 0.08)
	sky_mat.sky_horizon_color = Color(0.16, 0.14, 0.26)
	sky_mat.ground_bottom_color = Color(0.02, 0.02, 0.03)
	sky_mat.ground_horizon_color = Color(0.10, 0.09, 0.15)
	sky_mat.sun_angle_max = 8.0
	var sky := Sky.new()
	sky.sky_material = sky_mat
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	# Flat moonlit ambient: the night sky is too dark to light shadowed areas readably.
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.34, 0.37, 0.55)
	env.ambient_light_energy = 0.8
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.05
	env.glow_enabled = true
	env.glow_intensity = 0.7
	env.glow_bloom = 0.08
	env.ssao_enabled = true
	env.ssao_intensity = 1.4
	env.fog_enabled = true
	env.fog_light_color = Color(0.20, 0.22, 0.32)
	env.fog_density = 0.012
	env.fog_sky_affect = 0.6
	env.volumetric_fog_enabled = true
	env.volumetric_fog_density = 0.012
	env.volumetric_fog_albedo = Color(0.55, 0.58, 0.75)
	env.volumetric_fog_length = 48.0
	var we := WorldEnvironment.new()
	we.environment = env
	root.add_child(we)
	refs["environment"] = env
	var moon := DirectionalLight3D.new()
	moon.name = "Moon"
	# High moon in the north: lights the faces the player looks at, short wall shadows.
	moon.rotation_degrees = Vector3(-64, 200, 0)
	moon.light_color = Color(0.66, 0.74, 1.0)
	moon.light_energy = 0.75
	moon.shadow_enabled = true
	moon.directional_shadow_max_distance = 60.0
	root.add_child(moon)


# --------------------------------------------------------------- castle gate
func _gate_area() -> void:
	floor_area(Rect2(-12, 8, 24, 16), ["floor_dirt_large", "floor_dirt_large_rocky", "floor_dirt_large"])
	wall_line(Vector3(-12, 0, 24), 6, "x", 2, ["wall", "wall_cracked", "wall", "wall_window_open"])
	piece("wall_gated", Vector3(-2, 0, 24.01), 0)  # the outer gate, closed behind the player
	piece("wall_gated", Vector3(2, 0, 24.01), 0)
	wall_line(Vector3(-12, 0, 8), 4, "z", 2, ["wall", "wall_cracked"])
	wall_line(Vector3(12, 0, 8), 4, "z", 2, ["wall", "wall_window_open"])
	# Shared wall between gate and courtyard, with the portcullis at x=0.
	wall_line(Vector3(-16, 0, 8), 3, "x", 2)
	piece("wall_half", Vector3(-4, 0, 8), 0)
	piece("wall_half", Vector3(-4, 4, 8), 0)
	piece("wall_half", Vector3(2, 0, 8), 0)
	piece("wall_half", Vector3(2, 4, 8), 0)
	collider(Vector3(-3, 4, 8), Vector3(2, 8, 1))
	collider(Vector3(3, 4, 8), Vector3(2, 8, 1))
	wall_line(Vector3(4, 0, 8), 3, "x", 2)
	var gate := doorway("courtyard_gate", Vector3(0, 0, 8), 0)
	var dm: Node3D = refs["door_courtyard_gate"]["door_mesh"]
	if dm:
		dm.visible = false
	var bars := Node3D.new()
	bars.name = "Portcullis"
	gate.add_child(bars)
	var iron := mat("iron", Color(0.16, 0.16, 0.18), 0.0, 1.0, 0.5)
	for i in 7:
		mesh_box(Vector3(0.09, 2.8, 0.09), Vector3(-0.9 + i * 0.3, 1.4, 0), iron, bars)
	for j in 4:
		mesh_box(Vector3(2.0, 0.08, 0.08), Vector3(0, 0.4 + j * 0.7, 0), iron, bars)
	refs["door_courtyard_gate"]["visual"] = bars
	for p in [Vector3(-12, 0, 24), Vector3(12, 0, 24), Vector3(-12, 0, 8), Vector3(12, 0, 8)]:
		piece("pillar", p, 0)
		piece("pillar", p + Vector3(0, 4, 0), 0)
	for p in [Vector3(-2.6, 2.6, 8.6), Vector3(2.6, 2.6, 8.6)]:
		piece("torch_mounted", p, 0)
		light(p + Vector3(0, 0.5, 0.4), Color(1.0, 0.56, 0.24), 3.0, 9.0, true, true)
	for p in [Vector3(-11.4, 2.6, 16), Vector3(11.4, 2.6, 16)]:
		piece("torch_mounted", p, 90 if p.x < 0 else -90)
		light(p + Vector3(0.4 if p.x < 0 else -0.4, 0.5, 0), Color(1.0, 0.56, 0.24), 2.5, 8.0)
	for x in [-7.0, 7.0]:
		piece("banner_patternA_red", Vector3(x, 4.5, 8.55), 0)
	piece("barrel_large", Vector3(-10, 0, 21.5), 0)
	piece("barrel_small_stack", Vector3(-9.8, 0, 19), 30)
	piece("crates_stacked", Vector3(9.5, 0, 21.0), 15)
	piece("box_stacked", Vector3(9.3, 0, 12.0), 0, null, 0.6)
	collider(Vector3(-10, 1, 20.5), Vector3(2.2, 2, 4))
	collider(Vector3(9.5, 1, 21), Vector3(2.4, 2, 2.4))
	collider(Vector3(9.3, 1, 12), Vector3(2.2, 2, 2.2))
	piece("sword_shield", Vector3(6.5, 2.4, 8.55), 0)
	sign_label("COURTYARD", Vector3(0, 3.55, 8.6), 0, UITheme.GOLD, 48)


# ---------------------------------------------------------------- courtyard
func _courtyard() -> void:
	floor_area(Rect2(-16, -20, 32, 28), ["floor_tile_large", "floor_tile_large", "floor_tile_large_rocks", "floor_tile_large", "floor_dirt_large"])
	# West wall (library door at z=-10) and east wall (crypt seal at z=-10).
	wall_line(Vector3(-16, 0, -20), 2, "z", 2)
	doorway("library_door", Vector3(-16, 0, -10), 90)
	wall_line(Vector3(-16, 0, -8), 4, "z", 2, ["wall", "wall_cracked", "wall"])
	wall_line(Vector3(16, 0, -20), 2, "z", 2)
	doorway("crypt_seal", Vector3(16, 0, -10), 90)
	wall_line(Vector3(16, 0, -8), 4, "z", 2, ["wall", "wall_broken", "wall"])
	wall_line(Vector3(-16, 0, -20), 8, "x", 2, ["wall", "wall_window_open", "wall", "wall_cracked"])
	for p in [Vector3(-16, 0, -20), Vector3(16, 0, -20), Vector3(-16, 0, 8), Vector3(16, 0, 8)]:
		piece("pillar_decorated", p, 0)
		piece("pillar", p + Vector3(0, 4, 0), 0)
	# Library door: hinged wooden door.
	var lib: Dictionary = refs["door_library_door"]
	var dm: Node3D = lib["door_mesh"]
	if dm:
		var hinge := Node3D.new()
		hinge.name = "Hinge"
		hinge.position = Vector3(-1, 0, 0)
		dm.get_parent().add_child(hinge)
		dm.get_parent().remove_child(dm)
		hinge.add_child(dm)
		dm.position = Vector3(1, 0, 0)
		lib["visual"] = hinge
	# Crypt seal: stone slab with a glowing sun sigil instead of the wooden door.
	var seal: Dictionary = refs["door_crypt_seal"]
	if seal["door_mesh"]:
		(seal["door_mesh"] as Node3D).visible = false
	var slab := Node3D.new()
	slab.name = "Seal"
	(seal["frame"] as Node3D).add_child(slab)
	mesh_box(Vector3(2.0, 2.75, 0.4), Vector3(0, 1.375, 0), mat("seal_stone", Color(0.30, 0.29, 0.33)), slab)
	var sigil := mesh_cyl(0.45, 0.45, 0.06, Vector3(0, 1.6, -0.23), mat("sun_sigil", Color(1.0, 0.75, 0.3), 3.0), slab)
	sigil.rotation_degrees.x = 90
	var sigil2 := mesh_cyl(0.45, 0.45, 0.06, Vector3(0, 1.6, 0.23), mat("sun_sigil", Color(1.0, 0.75, 0.3), 3.0), slab)
	sigil2.rotation_degrees.x = 90
	seal["visual"] = slab
	seal["light"] = light(Vector3(15.2, 1.8, -10), Color(1.0, 0.7, 0.3), 1.5, 5.0, false)
	sign_label("GREAT LIBRARY", Vector3(-15.4, 3.55, -10), 90, UITheme.GOLD, 48)
	sign_label("CRYPT", Vector3(15.4, 3.55, -10), -90, UITheme.VIOLET, 48)
	# Fountain (procedural; KayKit has none).
	var stone := mat("fountain_stone", Color(0.42, 0.41, 0.45))
	var f := Node3D.new()
	f.name = "Fountain"
	f.position = Vector3(0, 0, -6)
	root.add_child(f)
	mesh_cyl(2.5, 2.7, 0.8, Vector3(0, 0.4, 0), stone, f)
	mesh_cyl(2.15, 2.15, 0.05, Vector3(0, 0.62, 0), mat("water", Color(0.18, 0.35, 0.55), 0.6, 0.85, 0.05), f)
	mesh_cyl(0.45, 0.6, 1.6, Vector3(0, 1.4, 0), stone, f)
	mesh_cyl(1.1, 0.5, 0.35, Vector3(0, 2.3, 0), stone, f)
	piece("rubble_half", Vector3(1.6, 0.0, -1.0), 200, f, 0.35)
	var body := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	var cyl := CylinderShape3D.new()
	cyl.radius = 2.65
	cyl.height = 1.6
	cs.shape = cyl
	cs.position = Vector3(0, 0.8, 0)
	body.add_child(cs)
	f.add_child(body)
	var key := piece("key", Vector3(0.9, 0.7, 0.6), 30, f)
	key.rotation_degrees.x = 90
	refs["fountain_key"] = key
	refs["fountain_glint"] = light(Vector3(0.9, 1.0, -5.4), Color(1.0, 0.85, 0.4), 0.8, 2.5, true)
	# Chest with an animated lid.
	var chest := piece("chest", Vector3(-13.6, 0, 2.5), 90)
	refs["chest_lid"] = chest.find_child("chest_lid", true, false)
	collider(Vector3(-13.6, 0.65, 2.5), Vector3(1.5, 1.3, 1.8))
	# Dressing.
	for p in [Vector3(-14, 0, -17.5), Vector3(13.5, 0, -17.6)]:
		piece("crates_stacked", p, 20)
		collider(p + Vector3(0, 1, 0), Vector3(2.4, 2, 2.4))
	piece("barrel_large", Vector3(13.8, 0, 5.0), 0)
	collider(Vector3(13.8, 1, 5.0), Vector3(1.8, 2, 1.8))
	piece("rubble_large", Vector3(-9, 0, -18.6), 0, null, 0.55)
	piece("floor_tile_small_weeds_A", Vector3(-6, 0.02, 2), 0)
	piece("floor_tile_small_weeds_B", Vector3(7, 0.02, -12), 45)
	piece("floor_tile_small_weeds_A", Vector3(-8, 0.02, -13), 10)
	for p in [Vector3(-8, 0, -6), Vector3(8, 0, -6)]:
		piece("column", p, 0, null, 1.4)
		collider(p + Vector3(0, 1, 0), Vector3(1, 2, 1))
	for p in [Vector3(-15.4, 2.6, -4), Vector3(-15.4, 2.6, -16), Vector3(15.4, 2.6, -4), Vector3(15.4, 2.6, -16)]:
		piece("torch_mounted", p, 90 if p.x < 0 else -90)
		light(p + Vector3(0.45 if p.x < 0 else -0.45, 0.5, 0), Color(1.0, 0.56, 0.24), 2.8, 9.0)
	piece("torch_mounted", Vector3(0, 2.6, -19.4), 0)
	light(Vector3(0, 3.1, -19.0), Color(1.0, 0.56, 0.24), 2.6, 9.0)
	piece("banner_shield_red", Vector3(-6, 4.4, -19.45), 0)
	piece("banner_shield_red", Vector3(6, 4.4, -19.45), 0)


# ------------------------------------------------------------------ library
func _library() -> void:
	floor_area(Rect2(-32, -20, 16, 20), ["floor_wood_large"])
	wall_line(Vector3(-32, 0, -20), 4, "x", 2, ["wall_shelves", "wall_shelves", "wall_window_open"], 0.0)
	wall_line(Vector3(-32, 0, 0), 4, "x", 2, ["wall_shelves", "wall", "wall_shelves"], 180.0)
	wall_line(Vector3(-32, 0, -20), 5, "z", 2, ["wall_shelves", "wall_shelves", "wall"], 90.0)
	collider(Vector3(-24, 8.25, -10), Vector3(16, 0.5, 20))
	mesh_box(Vector3(16, 0.5, 20), Vector3(-24, 8.25, -10), mat("ceiling_wood", Color(0.20, 0.14, 0.10)))
	for p in [Vector3(-32, 0, -20), Vector3(-32, 0, 0)]:
		piece("pillar", p, 0)
		piece("pillar", p + Vector3(0, 4, 0), 0)
	# Books on three tables.
	var books := {"chronicle": [Vector3(-29.5, 0, -4.5), Color(0.55, 0.15, 0.12)],
		"hollow_night": [Vector3(-29.5, 0, -15.5), Color(0.15, 0.18, 0.40)],
		"vigil_verse": [Vector3(-18.8, 0, -16.5), Color(0.75, 0.62, 0.25)]}
	for book_id in books:
		var at: Vector3 = books[book_id][0]
		piece("table_medium", at, 0)
		collider(at + Vector3(0, 0.5, 0), Vector3(2, 1, 2))
		var b := mesh_box(Vector3(0.55, 0.12, 0.4), at + Vector3(0.1, 1.06, 0), mat("book_" + book_id, books[book_id][1], 0.25), null)
		b.rotation_degrees.y = 18
		piece("candle_lit", at + Vector3(-0.6, 1.0, 0.5), 0, null, 0.8)
		light(at + Vector3(-0.6, 1.9, 0.5), Color(1.0, 0.7, 0.4), 1.4, 5.0)
		interactables.append(Interactable.make("book_" + book_id, "book", "Read the book", at + Vector3(0, 1.0, 0), 2.6, {"book": book_id}))
	piece("table_long_decorated_A", Vector3(-28.5, 0, -10), 0)
	collider(Vector3(-28.5, 0.5, -10), Vector3(2, 1, 4))
	piece("shelf_small_candles", Vector3(-31.3, 1.8, -10), 90)
	# Reliquary and braziers (procedural).
	var stone := mat("reliquary_stone", Color(0.45, 0.43, 0.48))
	var rel := Node3D.new()
	rel.name = "Reliquary"
	rel.position = Vector3(-24, 0, -11)
	root.add_child(rel)
	mesh_box(Vector3(1.3, 1.0, 1.3), Vector3(0, 0.5, 0), stone, rel)
	var lid := mesh_box(Vector3(1.45, 0.16, 1.45), Vector3(0, 1.08, 0), mat("reliquary_lid", Color(0.35, 0.33, 0.38)), rel)
	collider(Vector3(-24, 0.6, -11), Vector3(1.4, 1.2, 1.4))
	var rune := Node3D.new()
	rune.name = "Rune"
	rune.position = Vector3(0, 1.75, 0)
	rel.add_child(rune)
	var gem := mesh_box(Vector3(0.32, 0.5, 0.18), Vector3.ZERO, mat("rune", Color(0.72, 0.45, 1.0), 5.0), rune)
	gem.rotation_degrees = Vector3(0, 0, 0)
	var rl := OmniLight3D.new()
	rl.light_color = Color(0.75, 0.55, 1.0)
	rl.light_energy = 2.5
	rl.omni_range = 5.0
	rune.add_child(rl)
	refs["reliquary_lid"] = lid
	refs["rune"] = rune
	interactables.append(Interactable.make("reliquary", "object", "Reliquary", Vector3(-24, 1.0, -11), 2.6))
	var brazier_defs := {"sun": [Vector3(-27.5, 0, -8.0), Color(1.0, 0.72, 0.25), "SUN"],
		"moon": [Vector3(-20.5, 0, -8.0), Color(0.65, 0.78, 1.0), "MOON"],
		"star": [Vector3(-24.0, 0, -15.0), Color(0.85, 0.65, 1.0), "STAR"]}
	var braziers := {}
	for bid in brazier_defs:
		var at: Vector3 = brazier_defs[bid][0]
		var col: Color = brazier_defs[bid][1]
		var node := Node3D.new()
		node.name = "Brazier_" + bid
		node.position = at
		root.add_child(node)
		mesh_cyl(0.32, 0.42, 1.0, Vector3(0, 0.5, 0), stone, node, 12)
		mesh_cyl(0.62, 0.3, 0.3, Vector3(0, 1.12, 0), mat("brazier_bowl", Color(0.22, 0.2, 0.2), 0.0, 1.0, 0.4), node, 16)
		var emblem := Label3D.new()
		emblem.text = brazier_defs[bid][2]
		emblem.font = UITheme.serif()
		emblem.font_size = 54
		emblem.pixel_size = 0.005
		emblem.outline_size = 10
		emblem.modulate = col
		emblem.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
		emblem.position = Vector3(0, 2.05, 0)
		node.add_child(emblem)
		var flame := mesh_cyl(0.0, 0.35, 0.7, Vector3(0, 1.55, 0), mat("flame_" + bid, col, 6.0, 0.9), node, 10)
		var fl := OmniLight3D.new()
		fl.light_color = col
		fl.light_energy = 3.0
		fl.omni_range = 7.0
		fl.position = Vector3(0, 1.8, 0)
		fl.set_script(load("res://scripts/world/flicker_light.gd"))
		node.add_child(fl)
		collider(at + Vector3(0, 0.6, 0), Vector3(0.9, 1.2, 0.9))
		braziers[bid] = {"flame": flame, "light": fl}
		interactables.append(Interactable.make("brazier_" + bid, "brazier", "Light the %s brazier" % brazier_defs[bid][2].capitalize(), at + Vector3(0, 1.0, 0), 2.3, {"brazier": bid}))
	refs["braziers"] = braziers
	for p in [Vector3(-20, 6.5, -2), Vector3(-28, 6.5, -18), Vector3(-24, 6.5, -10)]:
		light(p, Color(1.0, 0.78, 0.55), 1.6, 14.0, false)


# -------------------------------------------------------------------- crypt
func _crypt() -> void:
	floor_area(Rect2(16, -20, 16, 20), ["floor_tile_large", "floor_tile_large_rocks"])
	wall_line(Vector3(16, 0, -20), 4, "x", 1, ["wall", "wall_cracked"])
	wall_line(Vector3(16, 0, 0), 4, "x", 1, ["wall", "wall_broken"])
	wall_line(Vector3(32, 0, -20), 5, "z", 1, ["wall", "wall_cracked", "wall_pillar"])
	collider(Vector3(24, 4.25, -10), Vector3(16, 0.5, 20))
	mesh_box(Vector3(16, 0.5, 20), Vector3(24, 4.25, -10), mat("crypt_ceiling", Color(0.08, 0.07, 0.10)))
	for z in [-4.0, -16.0]:
		for x in [21.0, 27.0]:
			piece("pillar_decorated", Vector3(x, 0, z), 0, null, 0.9)
			collider(Vector3(x, 2, z), Vector3(1.4, 4, 1.4))
	var tomb := mat("tomb", Color(0.25, 0.24, 0.28))
	for p in [Vector3(30, 0, -3.5), Vector3(30, 0, -16.5)]:
		mesh_box(Vector3(2.4, 0.9, 1.2), p + Vector3(0, 0.45, 0), tomb)
		mesh_box(Vector3(2.5, 0.15, 1.3), p + Vector3(0, 0.95, 0), mat("tomb_lid", Color(0.32, 0.3, 0.35)))
		collider(p + Vector3(0, 0.5, 0), Vector3(2.5, 1.0, 1.3))
		piece("candle_triple", p + Vector3(1.0, 1.0, 0), 0)
	var rune_mat := mat("crypt_runes", Color(0.55, 0.25, 0.95), 2.5, 0.85)
	for r in [3.2, 2.2]:
		var ring := MeshInstance3D.new()
		var torus := TorusMesh.new()
		torus.inner_radius = r - 0.08
		torus.outer_radius = r
		torus.rings = 48
		ring.mesh = torus
		ring.material_override = rune_mat
		ring.position = Vector3(26, 0.06, -10)
		ring.scale = Vector3(1, 0.15, 1)
		root.add_child(ring)
	for p in [Vector3(22, 2.5, -10), Vector3(29, 2.2, -10), Vector3(25, 2.2, -3), Vector3(25, 2.2, -17)]:
		light(p, Color(0.55, 0.3, 1.0), 1.6, 8.0, true)
	light(Vector3(17.5, 2.6, -10), Color(1.0, 0.6, 0.3), 1.2, 5.0)
	refs["shadow_spawn"] = Vector3(27, 0, -10)


# --------------------------------------------------------------------- NPCs
func _npcs() -> void:
	var aldric := NPC.make("aldric", "Sir Aldric", CHR + "Knight.glb",
		["1H_Sword_Offhand", "Badge_Shield", "Rectangle_Shield", "Spike_Shield", "2H_Sword"], Vector3(3.2, 0, 10.6), 200)
	var tomas := NPC.make("tomas", "Old Tomas", CHR + "Barbarian.glb",
		["1H_Axe_Offhand", "Barbarian_Round_Shield", "1H_Axe", "2H_Axe"], Vector3(5.0, 0, -2.5), 210, 0.8)
	var elowen := NPC.make("elowen", "Archivist Elowen", CHR + "Mage.glb",
		["Spellbook_open", "1H_Wand"], Vector3(-19.6, 0, -6.0), 110, 0.82)
	var shadow := NPC.make("shadow", "The Shadow", CHR + "Skeleton_Mage.glb", [], Vector3(27, 0.3, -10), -90, 1.15)
	for n in [aldric, tomas, elowen, shadow]:
		root.add_child(n)
		refs["npc_" + n.npc_id] = n
		if n.npc_id != "shadow":  # soft key light so faces read in the night lighting
			light(n.position + Vector3(0.0, 3.2, 0.0) + Vector3(sin(n.visual.rotation.y), 0, cos(n.visual.rotation.y)) * 1.4,
				Color(1.0, 0.86, 0.68), 0.9, 4.5, false)
		var radius := 5.5 if n.npc_id == "shadow" else 3.0
		interactables.append(Interactable.make("npc_" + n.npc_id, "npc", "Talk to " + n.display_name, n.position + Vector3(0, 1.0, 0), radius, {"npc": n.npc_id}))
	_make_shadowy(shadow)
	tomas.visual.play("Idle")
	elowen.visual.play("Idle")
	interactables.append(Interactable.make("door_courtyard_gate", "door", "Portcullis", Vector3(0, 1.0, 8), 3.2, {"door": "courtyard_gate"}))
	interactables.append(Interactable.make("door_library_door", "door", "Library door", Vector3(-16, 1.0, -10), 3.2, {"door": "library_door"}))
	interactables.append(Interactable.make("door_crypt_seal", "door", "Crypt seal", Vector3(16, 1.0, -10), 3.2, {"door": "crypt_seal"}))
	interactables.append(Interactable.make("chest", "object", "Old chest", Vector3(-13.6, 0.8, 2.5), 2.6))
	interactables.append(Interactable.make("fountain", "object", "Broken fountain", Vector3(0, 0.8, -6), 3.6))


func _make_shadowy(shadow: NPC) -> void:
	var dark := StandardMaterial3D.new()
	dark.albedo_color = Color(0.05, 0.02, 0.09, 0.88)
	dark.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dark.rim_enabled = true
	dark.rim = 1.0
	dark.rim_tint = 0.2
	dark.emission_enabled = true
	dark.emission = Color(0.25, 0.08, 0.45)
	dark.emission_energy_multiplier = 0.7
	var eyes := StandardMaterial3D.new()
	eyes.albedo_color = Color(0.85, 0.5, 1.0)
	eyes.emission_enabled = true
	eyes.emission = Color(0.8, 0.4, 1.0)
	eyes.emission_energy_multiplier = 8.0
	for m in shadow.visual.meshes():
		m.material_override = eyes if m.name.contains("Eyes") else dark
	var smoke := CPUParticles3D.new()
	smoke.amount = 60
	smoke.lifetime = 2.2
	smoke.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	smoke.emission_sphere_radius = 0.9
	smoke.direction = Vector3.UP
	smoke.spread = 25
	smoke.initial_velocity_min = 0.2
	smoke.initial_velocity_max = 0.6
	smoke.gravity = Vector3(0, 0.3, 0)
	smoke.scale_amount_min = 0.3
	smoke.scale_amount_max = 0.8
	var qm := QuadMesh.new()
	qm.size = Vector2(0.6, 0.6)
	var sm := StandardMaterial3D.new()
	sm.albedo_color = Color(0.12, 0.04, 0.2, 0.35)
	sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	sm.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	sm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	qm.material = sm
	smoke.mesh = qm
	smoke.position = Vector3(0, 1.0, 0)
	shadow.add_child(smoke)
	shadow.set_tag_color(UITheme.VIOLET)
	shadow.visual.play("Idle_Combat")
	var glow := OmniLight3D.new()
	glow.light_color = Color(0.6, 0.3, 1.0)
	glow.light_energy = 2.0
	glow.omni_range = 6.0
	glow.position = Vector3(0, 2.0, 0)
	shadow.add_child(glow)
	shadow.set_meta("smoke", smoke)
	shadow.set_meta("glow", glow)
