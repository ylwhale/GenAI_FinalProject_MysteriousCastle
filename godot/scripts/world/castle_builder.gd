class_name CastleBuilder
extends RefCounted
## Assembles Castle Morvane from modular CC0 KayKit pieces (4 m grid).
##
## Layout (top view, -Z is north):
##   Library  [-32..-16] x [-20..0]   | Courtyard [-16..16] x [-20..8] | Crypt [16..32] x [-20..0]
##                                      Castle Gate [-12..12] x [8..24]  (player spawn at z=20)
## Colliders are explicit boxes so physics never depends on mesh import settings.
## Every area is roofed at the 8 m wall top (ceiling()); doorways are Door nodes built by doorway().

const DUN := "res://assets/kaykit/dungeon/"
const CHR := "res://assets/kaykit/characters/"
const WALL_TOP := 8.0
## Physics layer 3: ceilings, beams and arches. The player's body and the camera's spring arm collide with
## it; the navigation mesh (layer 1 only) and the mouse rays ignore it, so roofs never become walkable
## islands or block a click.
const CEILING_LAYER := 4
# Palette texels of the KayKit atlas (measured: wall face, wall top, floor boards), used with the pieces' own
# materials so procedural arches and beams have exactly the colours of the modular walls and door.
const UV_STONE := Vector2(0.2068, 0.1119)
const UV_STONE_DARK := Vector2(0.2068, 0.1596)
const UV_WOOD := Vector2(0.5808, 0.1762)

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
	_roofs()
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


func collider(center: Vector3, size: Vector3, parent: Node3D = null, rot_deg: float = 0.0, layer: int = 1) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.collision_layer = layer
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


## A doorway in a wall line: the KayKit wall_doorway frame (plus plain wall above it), colliders that follow
## the frame's opening, and a Door leaf of the given style whose collider moves with it (door.gd).
## Every door of the castle is built here, so frames, hinges and collision are consistent.
func doorway(door_id: String, center: Vector3, rot_deg: float, style: String, stacks: int = 2) -> Door:
	var door := Door.new()
	door.name = "Door_" + door_id
	door.position = center
	door.rotation_degrees.y = rot_deg
	root.add_child(door)
	door.setup(door_id, style)
	var dw := piece("wall_doorway", Vector3.ZERO, 0.0, door)
	for s in range(1, stacks):
		piece("wall", Vector3(0, 4.0 * s, 0), 0.0, door)
	var top := 4.0 * stacks
	collider(Vector3(-1.5, top / 2.0, 0), Vector3(1.0, top, 1.0), door)   # jambs: |x| in [1, 2]
	collider(Vector3(1.5, top / 2.0, 0), Vector3(1.0, top, 1.0), door)
	collider(Vector3(0, Door.OPENING_H + (top - Door.OPENING_H) / 2.0, 0), Vector3(2.0, top - Door.OPENING_H, 1.0), door)
	for side in [-1.0, 1.0]:  # the arch's corners (it springs at 2.1 m), so the camera cannot slip into the wall there
		collider(Vector3(side * 0.9, 2.425, 0), Vector3(0.2, 0.65, 1.0), door)
		collider(Vector3(side * 0.7, 2.675, 0), Vector3(0.2, 0.15, 1.0), door)
	var leaf_mesh := dw.find_child("wall_doorway_door", true, false) as MeshInstance3D
	if style == "hinged":
		door.attach_leaf(leaf_mesh)
	elif leaf_mesh:
		leaf_mesh.visible = false  # the portcullis and the seal bring their own leaf (built under door.pivot)
	refs["door_" + door_id] = door
	return door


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
	# No moon light: every area is roofed now (_roofs), so a moon would light nothing inside and only cost a
	# shadow pass. The cool ambient stands for the night through the windows; torches, braziers and the
	# chandeliers give the warm light (visual probe: brightness kept, GPU time lower - TEST_REPORT).


# --------------------------------------------------------------- castle gate
func _gate_area() -> void:
	floor_area(Rect2(-12, 8, 24, 16), ["floor_dirt_large", "floor_dirt_large_rocky", "floor_dirt_large"])
	wall_line(Vector3(-12, 0, 24), 2, "x", 2, ["wall", "wall_cracked"])
	wall_line(Vector3(4, 0, 24), 2, "x", 2, ["wall_window_open", "wall"])
	for x in [-2.0, 2.0]:  # the outer gate, closed behind the player: gate pieces in the wall line, wall above
		piece("wall_gated", Vector3(x, 0, 24), 0)
		piece("wall", Vector3(x, 4, 24), 0)
	collider(Vector3(0, 4, 24), Vector3(8, 8, 1))
	var bridge := mat("drawbridge", Color(0.24, 0.16, 0.10))  # raised drawbridge outside the bars
	mesh_box(Vector3(8.2, 4.2, 0.3), Vector3(0, 2.1, 24.75), bridge)
	for i in 5:
		mesh_box(Vector3(0.12, 4.2, 0.12), Vector3(-3.2 + i * 1.6, 2.1, 24.55), mat("iron", Color(0.16, 0.16, 0.18), 0.0, 1.0, 0.5))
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
	var gate := doorway("courtyard_gate", Vector3(0, 0, 8), 0, "portcullis")
	var bars := Node3D.new()
	bars.name = "Portcullis"
	gate.pivot.add_child(bars)
	var iron := mat("iron", Color(0.16, 0.16, 0.18), 0.0, 1.0, 0.5)
	for i in 7:  # 2.8 m bars in the 2.75 m arch: the tops run into the slot in the lintel
		mesh_box(Vector3(0.09, 2.8, 0.09), Vector3(-0.9 + i * 0.3, 1.4, 0), iron, bars)
	for j in 4:
		mesh_box(Vector3(2.0, 0.08, 0.08), Vector3(0, 0.4 + j * 0.7, 0), iron, bars)
	gate.set_meta("visual", bars)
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
	doorway("library_door", Vector3(-16, 0, -10), 90, "hinged")
	wall_line(Vector3(-16, 0, -8), 4, "z", 2, ["wall", "wall_cracked", "wall"])
	wall_line(Vector3(16, 0, -20), 2, "z", 2)
	doorway("crypt_seal", Vector3(16, 0, -10), 90, "slab")
	wall_line(Vector3(16, 0, -8), 4, "z", 2, ["wall", "wall_cracked", "wall"])
	wall_line(Vector3(-16, 0, -20), 8, "x", 2, ["wall", "wall_window_open", "wall", "wall_cracked"])
	for p in [Vector3(-16, 0, -20), Vector3(16, 0, -20), Vector3(-16, 0, 8), Vector3(16, 0, 8)]:
		piece("pillar_decorated", p, 0)
		piece("pillar", p + Vector3(0, 4, 0), 0)
	# Library door: the KayKit wooden leaf, hinged on its left jamb (doorway() keeps it where the piece draws
	# it); it swings 90 degrees into the library. Crypt seal: a stone slab with a glowing sun sigil.
	var lib: Door = refs["door_library_door"]
	lib.set_meta("visual", lib.pivot)
	var seal: Door = refs["door_crypt_seal"]
	var slab := Node3D.new()
	slab.name = "Seal"
	seal.pivot.add_child(slab)
	mesh_box(Vector3(2.0, 2.75, 0.4), Vector3(0, 1.375, 0), mat("seal_stone", Color(0.30, 0.29, 0.33)), slab)
	var sigil := mesh_cyl(0.45, 0.45, 0.06, Vector3(0, 1.6, -0.23), mat("sun_sigil", Color(1.0, 0.75, 0.3), 3.0), slab)
	sigil.rotation_degrees.x = 90
	var sigil2 := mesh_cyl(0.45, 0.45, 0.06, Vector3(0, 1.6, 0.23), mat("sun_sigil", Color(1.0, 0.75, 0.3), 3.0), slab)
	sigil2.rotation_degrees.x = 90
	seal.set_meta("visual", slab)
	seal.light = light(Vector3(15.2, 1.8, -10), Color(1.0, 0.7, 0.3), 1.5, 5.0, false)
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
	body.set_meta("interactable_id", "fountain")
	f.add_child(body)
	f.set_meta("interactable_id", "fountain")
	refs["visual_fountain"] = f
	var key := piece("key", Vector3(0.9, 0.7, 0.6), 30, f)
	key.rotation_degrees.x = 90
	refs["fountain_key"] = key
	refs["fountain_glint"] = light(Vector3(0.9, 1.0, -5.4), Color(1.0, 0.85, 0.4), 0.8, 2.5, true)
	# Chest with an animated lid.
	var chest := piece("chest", Vector3(-13.6, 0, 2.5), 90)
	refs["chest_lid"] = chest.find_child("chest_lid", true, false)
	collider(Vector3(-13.6, 0.65, 2.5), Vector3(1.5, 1.3, 1.8)).set_meta("interactable_id", "chest")
	refs["visual_chest"] = chest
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
	for p in [Vector3(-32, 0, -20), Vector3(-32, 0, 0)]:
		piece("pillar", p, 0)
		piece("pillar", p + Vector3(0, 4, 0), 0)
	# Books on three tables.
	var books := {"chronicle": [Vector3(-29.5, 0, -4.5), Color(0.55, 0.15, 0.12)],
		"hollow_night": [Vector3(-29.5, 0, -15.5), Color(0.15, 0.18, 0.40)],
		"vigil_verse": [Vector3(-18.8, 0, -16.5), Color(0.75, 0.62, 0.25)]}
	for book_id in books:
		var at: Vector3 = books[book_id][0]
		var table := piece("table_medium", at, 0)
		collider(at + Vector3(0, 0.5, 0), Vector3(2, 1, 2)).set_meta("interactable_id", "book_" + book_id)
		var b := mesh_box(Vector3(0.55, 0.12, 0.4), at + Vector3(0.1, 1.06, 0), mat("book_" + book_id, books[book_id][1], 0.25), null)
		b.rotation_degrees.y = 18
		b.reparent(table)
		refs["visual_book_" + book_id] = table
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
	collider(Vector3(-24, 0.6, -11), Vector3(1.4, 1.2, 1.4)).set_meta("interactable_id", "reliquary")
	refs["visual_reliquary"] = rel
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
		collider(at + Vector3(0, 0.6, 0), Vector3(0.9, 1.2, 0.9)).set_meta("interactable_id", "brazier_" + bid)
		refs["visual_brazier_" + bid] = node
		braziers[bid] = {"flame": flame, "light": fl}
		interactables.append(Interactable.make("brazier_" + bid, "brazier", "Light the %s brazier" % brazier_defs[bid][2].capitalize(), at + Vector3(0, 1.0, 0), 2.3, {"brazier": bid}))
	refs["braziers"] = braziers
	for p in [Vector3(-20, 6.5, -2), Vector3(-28, 6.5, -18), Vector3(-24, 6.5, -10)]:
		light(p, Color(1.0, 0.78, 0.55), 1.6, 14.0, false)


# -------------------------------------------------------------------- crypt
func _crypt() -> void:
	floor_area(Rect2(16, -20, 16, 20), ["floor_tile_large", "floor_tile_large_rocks"])
	wall_line(Vector3(16, 0, -20), 4, "x", 2, ["wall", "wall_cracked"])
	wall_line(Vector3(16, 0, 0), 4, "x", 2, ["wall", "wall_cracked"])
	wall_line(Vector3(32, 0, -20), 5, "z", 2, ["wall", "wall_cracked", "wall_pillar"])
	for p in [Vector3(32, 0, -20), Vector3(32, 0, 0)]:  # the outer corners had no pillar (gap at the corner)
		piece("pillar", p, 0)
		piece("pillar", p + Vector3(0, 4, 0), 0)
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


# -------------------------------------------------------------------- roofs
## Ceilings, arches, beams and pillars for every area. All of it meets the walls at their 8 m top:
## the ceiling slab reaches the walls' outer faces, beam ends run 0.5 m into the walls, and arcades
## stand on stacked KayKit pillars, so there is no seam to see the sky through (tests/visual_probe.gd).
func _roofs() -> void:
	var stone := _piece_material("wall")
	var wood := _piece_material("floor_wood_large")
	# Castle gate: a gatehouse hall, an arcade across it at z = 16 on two pillars, beams from the arcade to the walls.
	ceiling(Rect2(-12, 8, 24, 16), "floor_tile_large", Color(0.10, 0.10, 0.13))
	for x in [-6.0, 6.0]:
		pillar_stack(Vector3(x, 0, 16))
	arcade_line(Vector3(-12, 0, 16), Vector3(12, 0, 16), [-6.0, 6.0], stone)
	for x in [-10.0, -2.0, 2.0, 10.0]:
		beam(Vector3(x, 0, 8), Vector3(x, 0, 24), wood, stone)
	for x in [-6.0, 6.0]:
		beam(Vector3(x, 0, 8), Vector3(x, 0, 24), wood, stone)
	# Courtyard: a hall with arcades on x = +-8 (pillars at z = -14, -6, 2) and tie beams across.
	ceiling(Rect2(-16, -20, 32, 28), "floor_tile_large", Color(0.10, 0.10, 0.13))
	for x in [-8.0, 8.0]:
		for z in [-14.0, -6.0, 2.0]:
			pillar_stack(Vector3(x, 0, z))
		arcade_line(Vector3(x, 0, -20), Vector3(x, 0, 8), [-14.0, -6.0, 2.0], stone)
	for z in [-18.0, -14.0, -10.0, -6.0, -2.0, 2.0, 6.0]:
		beam(Vector3(-16, 0, z), Vector3(16, 0, z), wood, stone)
	# Great Library: a timber ceiling (the library's own wooden floor boards) on beams across the room.
	ceiling(Rect2(-32, -20, 16, 20), "floor_wood_large", Color(0.12, 0.08, 0.06))
	for z in [-18.0, -14.0, -10.0, -6.0, -2.0]:
		beam(Vector3(-32, 0, z), Vector3(-16, 0, z), wood, stone)
	# Crypt: a vault on four pillars - arcades along both axes through the pillars, a dark stone ceiling.
	ceiling(Rect2(16, -20, 16, 20), "floor_tile_large", Color(0.06, 0.05, 0.08))
	for z in [-4.0, -16.0]:
		for x in [21.0, 27.0]:
			pillar_stack(Vector3(x, 0, z))
	for z in [-4.0, -16.0]:
		arcade_line(Vector3(16, 0, z), Vector3(32, 0, z), [21.0, 27.0], stone, 6.4)
	for x in [21.0, 27.0]:
		arcade_line(Vector3(x, 0, -20), Vector3(x, 0, 0), [-16.0, -4.0], stone, 6.4)
	# Hanging light where the roofs took the moonlight away.
	for p in [Vector3(0, 5.6, 13.5), Vector3(0, 5.6, 20.5), Vector3(0, 5.6, -14), Vector3(0, 5.8, 2),
			Vector3(-12, 5.6, -6), Vector3(12, 5.6, -6), Vector3(-24, 5.6, -5), Vector3(-24, 5.6, -15)]:
		chandelier(p)


func _piece_mesh(file: String) -> Mesh:
	var inst := (load(DUN + file + ".glb") as PackedScene).instantiate()
	var mi := inst.find_children("*", "MeshInstance3D", true, false)[0] as MeshInstance3D
	var mesh := mi.mesh
	inst.free()
	return mesh


func _piece_material(file: String) -> Material:
	return _piece_mesh(file).surface_get_material(0)


## The ceiling of one area at the wall top: the area's floor tiles turned face-down (KayKit has no ceiling
## pieces), a backing slab over the wall tops out to the walls' outer faces, and a collider for the camera.
func ceiling(rect: Rect2, tile: String, backing: Color) -> void:
	var cols := int(rect.size.x / 4.0)
	var rows := int(rect.size.y / 4.0)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = _piece_mesh(tile)
	mm.instance_count = cols * rows
	var flip := Basis(Vector3.RIGHT, PI)  # a rotation (not a mirror), so the faces keep their winding
	for cx in cols:
		for rz in rows:
			var b := Basis(Vector3.UP, PI / 2.0 * ((cx * 3 + rz) % 4)) * flip
			var at := Vector3(rect.position.x + 2 + 4 * cx, WALL_TOP + 0.05, rect.position.y + 2 + 4 * rz)
			mm.set_instance_transform(cx * rows + rz, Transform3D(b, at))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "Ceiling"
	mmi.multimesh = mm
	root.add_child(mmi)
	var center := Vector3(rect.position.x + rect.size.x / 2.0, 0, rect.position.y + rect.size.y / 2.0)
	mesh_box(Vector3(rect.size.x + 1.0, 0.5, rect.size.y + 1.0), center + Vector3(0, WALL_TOP + 0.35, 0), mat("ceiling_back_%s" % tile, backing))
	collider(center + Vector3(0, WALL_TOP + 0.25, 0), Vector3(rect.size.x + 1.0, 0.5, rect.size.y + 1.0), null, 0.0, CEILING_LAYER)


## Two KayKit pillars stacked to the wall top (decorated base), with a collider for the whole height.
func pillar_stack(at: Vector3) -> void:
	piece("pillar_decorated", at, 0)
	piece("pillar", at + Vector3(0, 4, 0), 0)
	collider(at + Vector3(0, WALL_TOP / 2.0, 0), Vector3(1.5, WALL_TOP, 1.5))


## A wooden beam just under the ceiling from wall to wall (ends 0.5 m inside the walls), on stone corbels.
func beam(a: Vector3, b: Vector3, wood: Material, stone: Material) -> void:
	var dir := (b - a).normalized()
	var length := a.distance_to(b)
	var mid := (a + b) / 2.0
	var yaw := atan2(-dir.z, dir.x)
	var h := 0.5
	var y := WALL_TOP - h / 2.0
	var bm := _solid_box(Vector3(length, h, 0.42), wood, UV_WOOD)
	bm.position = Vector3(mid.x, y, mid.z)
	bm.rotation.y = yaw
	root.add_child(bm)
	collider(Vector3(mid.x, y, mid.z), Vector3(length, h, 0.42), null, rad_to_deg(yaw), CEILING_LAYER)
	for end in [a + dir * 0.5, b - dir * 0.5]:  # the walls' inner faces
		var c := _solid_box(Vector3(0.9, 0.42, 0.56), stone, UV_STONE)
		c.position = Vector3(end.x, WALL_TOP - h - 0.21, end.z) + dir * (0.45 if end == a + dir * 0.5 else -0.45)
		c.rotation.y = yaw
		root.add_child(c)


## Arcade along a line from wall face to wall face through pillars at the given positions along the line:
## an arched stone wall between each pair of supports, from the arch up to the ceiling.
func arcade_line(a: Vector3, b: Vector3, pillars: Array, stone: Material, crown: float = 6.9) -> void:
	var along_x := absf(b.x - a.x) > absf(b.z - a.z)
	var start := (a.x if along_x else a.z) + 0.5
	var stops: Array = []
	# The arches end inside the pillar's shaft, not at its 1.5 m base: the KayKit shaft is only +-0.55 (chamfered to
	# x + z = 0.83) between the base and the capital, so stopping at +-0.75 left a 0.2 m slit beside every pillar
	# (found in review). At +-0.42 the 0.8 m deep arch end lies inside the shaft.
	for p in pillars:
		stops.append([float(p) - 0.42, float(p) + 0.42])
	var cursor := start
	var ends: Array = []
	for st in stops:
		ends.append([cursor, st[0]])
		cursor = st[1]
	ends.append([cursor, (b.x if along_x else b.z) - 0.5])
	for e in ends:
		var p0 := Vector3(e[0], 0, a.z) if along_x else Vector3(a.x, 0, e[0])
		var p1 := Vector3(e[1], 0, a.z) if along_x else Vector3(a.x, 0, e[1])
		arch_wall(p0, p1, crown, stone)


## One arched wall between two support faces p0 and p1 (on the floor plane): a segmental arch whose crown
## is at `crown`, filled up to the ceiling, 0.8 m deep, flat-shaded like the KayKit pieces.
func arch_wall(p0: Vector3, p1: Vector3, crown: float, stone: Material) -> void:
	var span := Vector2(p0.x, p0.z).distance_to(Vector2(p1.x, p1.z))
	var dir := Vector3(p1.x - p0.x, 0, p1.z - p0.z) / span
	var across := Vector3(-dir.z, 0, dir.x)
	var depth := 0.8
	var rise := minf(span * 0.42, 2.8)
	var half := span / 2.0
	var r := (rise * rise + half * half) / (2.0 * rise)
	var cy := crown - r
	var phi := asin(clampf(half / r, -1.0, 1.0))
	var n := 12
	var mid := (p0 + p1) / 2.0
	var pts: Array[Vector2] = []
	for i in n + 1:
		var t := -phi + 2.0 * phi * i / n
		pts.append(Vector2(r * sin(t), cy + r * cos(t)))
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var top := WALL_TOP + 0.05
	for i in n:
		var q0 := pts[i]
		var q1 := pts[i + 1]
		for side in [-1.0, 1.0]:
			var off: Vector3 = across * side * depth / 2.0
			_quad(st, mid + dir * q0.x + Vector3(0, q0.y, 0) + off, mid + dir * q1.x + Vector3(0, q1.y, 0) + off,
				mid + dir * q1.x + Vector3(0, top, 0) + off, mid + dir * q0.x + Vector3(0, top, 0) + off, across * side, UV_STONE)
		var lo := -across * depth / 2.0
		var hi := across * depth / 2.0
		var a0 := mid + dir * q0.x + Vector3(0, q0.y, 0)
		var a1 := mid + dir * q1.x + Vector3(0, q1.y, 0)
		var soffit_n := (Vector3(0, cy, 0) - Vector3(0, (q0.y + q1.y) / 2.0, 0) - dir * (q0.x + q1.x) / 2.0).normalized()
		_quad(st, a0 + lo, a1 + lo, a1 + hi, a0 + hi, soffit_n, UV_STONE_DARK)
		var seg_mid := mid + dir * (q0.x + q1.x) / 2.0
		var bottom := minf(q0.y, q1.y)
		collider(Vector3(seg_mid.x, (bottom + WALL_TOP) / 2.0, seg_mid.z), Vector3(absf(q1.x - q0.x) + 0.02, WALL_TOP - bottom, depth),
			null, rad_to_deg(atan2(-dir.z, dir.x)), CEILING_LAYER)
	# End caps, so the arch's hollow is never open where it meets a pillar or a wall.
	for e in [[0, -1.0], [n, 1.0]]:
		var q: Vector2 = pts[e[0]]
		var base := mid + dir * q.x
		_quad(st, base + Vector3(0, q.y, 0) - across * depth / 2.0, base + Vector3(0, q.y, 0) + across * depth / 2.0,
			base + Vector3(0, top, 0) + across * depth / 2.0, base + Vector3(0, top, 0) - across * depth / 2.0, dir * e[1], UV_STONE)
	var mi := MeshInstance3D.new()
	mi.name = "Arch"
	mi.mesh = st.commit()
	mi.material_override = stone
	root.add_child(mi)


## Adds a quad whose front face looks along `outward` (Godot's front faces are clockwise).
func _quad(st: SurfaceTool, v0: Vector3, v1: Vector3, v2: Vector3, v3: Vector3, outward: Vector3, uv: Vector2) -> void:
	var tri := [[v0, v1, v2], [v0, v2, v3]]
	for t in tri:
		if (t[1] - t[0]).cross(t[2] - t[0]).dot(outward) > 0.0:
			t = [t[0], t[2], t[1]]
		for v in t:
			st.set_normal(outward)
			st.set_uv(uv)
			st.add_vertex(v)


## A box mesh that samples one palette texel of a KayKit material (flat colour, the pieces' own shading).
func _solid_box(size: Vector3, material: Material, uv: Vector2) -> MeshInstance3D:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var h := size / 2.0
	for axis in 3:
		for sgn in [-1.0, 1.0]:
			var n := Vector3.ZERO
			n[axis] = sgn
			var u := Vector3.ZERO
			u[(axis + 1) % 3] = 1.0
			var w := n.cross(u)
			var c := n * h
			var du := u * h
			var dw := w * h
			_quad(st, c - du - dw, c + du - dw, c + du + dw, c - du + dw, n, uv)
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = material
	return mi


## An iron ring of candles on a chain from the ceiling, with a warm light.
func chandelier(at: Vector3) -> void:
	var iron := mat("iron", Color(0.16, 0.16, 0.18), 0.0, 1.0, 0.5)
	var node := Node3D.new()
	node.name = "Chandelier"
	node.position = at
	root.add_child(node)
	var chain := WALL_TOP - at.y
	mesh_cyl(0.035, 0.035, chain, Vector3(0, chain / 2.0, 0), iron, node, 6)
	var ring := MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.72
	torus.outer_radius = 0.82
	torus.rings = 24
	torus.ring_segments = 6
	ring.mesh = torus
	ring.material_override = iron
	node.add_child(ring)
	for i in 6:
		var t := TAU * i / 6.0
		piece("candle_lit", Vector3(cos(t) * 0.77, 0.04, sin(t) * 0.77), 0, node, 0.75)
	var l := OmniLight3D.new()
	l.position = at + Vector3(0, -0.3, 0)
	l.light_color = Color(1.0, 0.74, 0.46)
	l.light_energy = 2.2
	l.omni_range = 13.0
	l.omni_attenuation = 1.2
	l.set_script(load("res://scripts/world/flicker_light.gd"))
	root.add_child(l)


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
		n.set_meta("interactable_id", "npc_" + n.npc_id)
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
