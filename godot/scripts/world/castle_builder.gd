class_name CastleBuilder
extends RefCounted
## Assembles Castle Morvane from modular CC0 KayKit pieces (4 m grid) on three storeys (LEVEL_DESIGN.md).
##
## Level I, the ground floor (floor y = 0), top view, -Z is north:
##                                Chapel [-12..12] x [-36..-20]  | hidden stair tower [12..20] x [-36..-20]
##   Library [-32..-16] x [-20..0] | Courtyard [-16..16] x [-20..8] (its centre x -8..8 open to the sky)
##   Barracks [-28..-12] x [8..24] | Castle Gate [-12..12] x [8..24] | Eastern Staircase [12..28] x [8..24]
## Level II (floor 9) stands on the ring of buildings around the courtyard (level_two.gd); Level III (floor -9)
## lies under the chapel, the courtyard and the gate (level_three.gd); the three stairs are castle_stairs.gd.
## Colliders are explicit boxes (and convex wedges for the stairs) so physics never depends on mesh import
## settings. Every room is roofed (ceiling()); doorways are Door nodes built by doorway(), open crossings
## archway(). Each storey is built under its own node, whose meshes are on that storey's render layer and whose
## lights light only that layer (and the player), so no light shines through a floor slab.

const DUN := "res://assets/kaykit/dungeon/"
const CHR := "res://assets/kaykit/characters/"
const WALL_TOP := 8.0
## Floor-to-floor height: 8 m of walls, then the 1 m floor slab of the storey above (8 -> 9).
const STOREY := 9.0
const FLOORS := {1: 0.0, 2: 9.0, 3: -9.0}
## Render layers of the storeys (bit values; the player's meshes are on layer 2, value 2).
const LEVEL_LAYERS := {1: 1, 2: 4, 3: 8}
const PLAYER_LAYER := 2
## The castle's footprint (every region) with a 1 m margin; the fall guard sends a player outside it back.
const BOUNDS := Rect2(-33, -37, 66, 62)
const LOWEST_FLOOR := -9.0
const HIGHEST_FLOOR := 9.0
## Physics layer 3: ceilings, beams and arches. The player's body and the camera's spring arm collide with
## it; the navigation mesh (layer 1 only) and the mouse rays ignore it, so roofs never become walkable
## islands or block a click.
const CEILING_LAYER := 4
# Palette texels of the KayKit atlas (measured: wall face, wall top, floor boards), used with the pieces' own
# materials so procedural arches and beams have exactly the colours of the modular walls and door.
const UV_STONE := Vector2(0.2068, 0.1119)
const UV_STONE_DARK := Vector2(0.2068, 0.1596)
const UV_WOOD := Vector2(0.5808, 0.1762)

## Regions (location ids of content/world.json): storey, x/z rectangles, floor height and the height of the
## y range [floor - 0.5, floor + height - 0.5) that belongs to them. Stair towers span two or three storeys.
const REGION_TABLE := {
	# Level I (floor 0)
	"castle_gate": [1, [Rect2(-12, 8, 24, 16)], 0.0, 9.0],
	"barracks": [1, [Rect2(-28, 8, 16, 16)], 0.0, 9.0],
	"courtyard": [1, [Rect2(-16, -20, 32, 28)], 0.0, 9.0],
	"library": [1, [Rect2(-32, -20, 16, 20)], 0.0, 9.0],
	"chapel": [1, [Rect2(-12, -36, 24, 16)], 0.0, 9.0],
	"east_stair": [1, [Rect2(12, 8, 16, 16)], 0.0, 18.0],
	# Level II (floor 9)
	"royal_gallery": [2, [Rect2(-16, -20, 8, 28), Rect2(8, -20, 8, 28)], 9.0, 9.0],
	"royal_hall": [2, [Rect2(-12, 8, 24, 16)], 9.0, 9.0],
	"bedchamber": [2, [Rect2(-28, 8, 16, 16)], 9.0, 9.0],
	"alchemy_lab": [2, [Rect2(-32, -20, 16, 20)], 9.0, 9.0],
	"hall_of_memories": [2, [Rect2(16, -20, 16, 20)], 9.0, 9.0],
	"throne_room": [2, [Rect2(-12, -36, 24, 16)], 9.0, 9.0],
	"hidden_stair": [2, [Rect2(12, -36, 8, 16)], -9.0, 27.0],
	# Level III (floor -9)
	"catacombs": [3, [Rect2(-12, -36, 24, 16)], -9.0, 9.0],
	"lost_souls": [3, [Rect2(-16, -20, 16, 16)], -9.0, 9.0],
	"guardians_hall": [3, [Rect2(0, -20, 16, 16)], -9.0, 9.0],
	"crypt": [3, [Rect2(-8, -4, 16, 16)], -9.0, 9.0],
	"heart_chamber": [3, [Rect2(-8, 12, 16, 12)], -9.0, 9.0],
}

## Characters: id, display name, model, model nodes to hide, position, yaw (0 faces +Z), scale, storey.
## The two stone guardians share one id (one engine target, one hit-point pool; both nodes in refs["guardians"]).
const NPC_TABLE := [
	["aldric", "Sir Aldric", "Knight.glb", ["1H_Sword_Offhand", "Badge_Shield", "Rectangle_Shield", "Spike_Shield", "2H_Sword"], Vector3(3.2, 0, 10.6), 200.0, 0.85, 1],
	["tomas", "Old Tomas", "Barbarian.glb", ["1H_Axe_Offhand", "Barbarian_Round_Shield", "1H_Axe", "2H_Axe"], Vector3(5.0, 0, -2.5), 210.0, 0.8, 1],
	["elowen", "Archivist Elowen", "Mage.glb", ["Spellbook_open", "1H_Wand"], Vector3(-19.6, 0, -6.0), 110.0, 0.82, 1],
	["hollow_knight", "The Hollow Knight", "Skeleton_Warrior.glb", [], Vector3(0, 9, -28.5), 0.0, 1.0, 2],
	["shadow", "The Shadow", "Skeleton_Mage.glb", [], Vector3(0, -8.7, 4.5), 180.0, 1.15, 3],
	["guardians", "Stone Guardians", "Knight.glb", ["1H_Sword_Offhand", "Badge_Shield", "Rectangle_Shield", "Round_Shield", "Spike_Shield", "1H_Sword"], Vector3(4.3, -9, -5.8), 180.0, 1.0, 3],
	["guardians", "Stone Guardians", "Knight.glb", ["1H_Sword_Offhand", "Badge_Shield", "Rectangle_Shield", "Round_Shield", "Spike_Shield", "1H_Sword"], Vector3(7.7, -9, -5.8), 180.0, 1.0, 3],
]
const NPC_RADIUS := {"shadow": 5.5, "hollow_knight": 4.0, "guardians": 3.4}

var castle: Node3D                # the node the castle is built under (the game or the title screen)
var root: Node3D                  # where helpers add nodes: the storey being built
var refs: Dictionary = {}
var interactables: Array[Interactable] = []
var regions: Dictionary = {}      # id -> {"level", "rects": Array[Rect2], "floor", "height"}
var levels: Array = [1, 2, 3]     # storeys built (the title screen builds Level I only)
## Every opening between two regions: {"between": [a, b], "at": Vector3 (doorway centre on its floor), "door": id or ""}.
var crossings: Array = []
## Every stair flight: {"name", "bottom", "top" (ends of the walking surface), "width", "angle" (degrees)}.
var ramps: Array = []
var _scenes: Dictionary = {}
var _mats: Dictionary = {}
var _piece_mats: Dictionary = {}
var _layer_mask: int = 1
var level_roots: Dictionary = {}  # node name ("Level1", "EastStair", ...) -> the node it was built under


func build(p_root: Node3D, with_npcs: bool = true, p_levels: Array = [1, 2, 3]) -> Dictionary:
	castle = p_root
	root = castle
	levels = p_levels
	for id in REGION_TABLE:
		var r: Array = REGION_TABLE[id]
		regions[id] = {"level": r[0], "rects": r[1], "floor": r[2], "height": r[3]}
	_environment()
	if 1 in levels:
		_begin_level("Level1", LEVEL_LAYERS[1])
		_gate_area()
		_barracks()
		_courtyard()
		_library()
		_chapel()
		_roofs()
		_end_level()
	if 2 in levels:
		_begin_level("Level2", LEVEL_LAYERS[2])
		LevelTwo.build(self)
		_end_level()
	if 3 in levels:
		_begin_level("Level3", LEVEL_LAYERS[3])
		LevelThree.build(self)
		_end_level()
	if 1 in levels and 2 in levels:
		_begin_level("EastStair", LEVEL_LAYERS[1] | LEVEL_LAYERS[2])
		CastleStairs.east_stair(self)
		_end_level()
	if 2 in levels and 3 in levels:
		_begin_level("HiddenStair", LEVEL_LAYERS[1] | LEVEL_LAYERS[2] | LEVEL_LAYERS[3])
		CastleStairs.hidden_stair(self)
		_end_level()
	if 1 in levels and 3 in levels:
		_begin_level("ChapelStair", LEVEL_LAYERS[1] | LEVEL_LAYERS[3])
		CastleStairs.chapel_stair(self)
		_end_level()
	if with_npcs:
		_npcs()
		_door_interactables()
	refs["regions"] = regions
	refs["interactables"] = interactables
	refs["crossings"] = crossings
	refs["ramps"] = ramps
	refs["levels"] = level_roots
	refs["spawn"] = Vector3(0, 0.1, 20)
	return refs


func _begin_level(level_name: String, mask: int) -> void:
	var n := Node3D.new()
	n.name = level_name
	castle.add_child(n)
	root = n
	_layer_mask = mask
	level_roots[level_name] = n


## Puts every mesh of the storey on its render layer and makes its lights light only that layer and the player.
func _end_level() -> void:
	set_layers(root, _layer_mask)
	root = castle


func set_layers(node: Node, mask: int) -> void:
	var all := node.find_children("*", "", true, false)
	all.append(node)
	for n in all:
		if n is DirectionalLight3D:
			continue
		if n is Light3D:
			(n as Light3D).light_cull_mask = mask | PLAYER_LAYER
		elif n is GeometryInstance3D:
			(n as GeometryInstance3D).layers = mask


# ------------------------------------------------------------------ regions
## The region (location id) containing `p`, or "" in the 1.2 m neutral band along every region border (in
## doorways) and outside the castle. Regions are told apart by height too, so rooms stacked on the three
## storeys never mix.
func region_at(p: Vector3) -> String:
	for id in regions:
		var r: Dictionary = regions[id]
		if p.y < float(r["floor"]) - 0.5 or p.y >= float(r["floor"]) + float(r["height"]) - 0.5:
			continue
		for rect: Rect2 in r["rects"]:
			if rect.grow(-0.6).has_point(Vector2(p.x, p.z)):
				return id
	return ""


## The floor height of a region (the lowest floor of a stair tower).
func floor_of(id: String) -> float:
	return float(regions[id]["floor"]) if regions.has(id) else 0.0


## The floor of the storey a point at height y is on (0, 9 or -9).
static func storey_floor(y: float) -> float:
	if y >= HIGHEST_FLOOR - 0.5:
		return HIGHEST_FLOOR
	if y >= -0.5:
		return 0.0
	return LOWEST_FLOOR


## True for a point no player can stand on: outside the castle's footprint, below the lowest floor or above the roofs.
static func out_of_bounds(p: Vector3) -> bool:
	return p.y < LOWEST_FLOOR - 3.0 or p.y > HIGHEST_FLOOR + 10.0 or not BOUNDS.has_point(Vector2(p.x, p.z))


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


## A wall torch facing `rot_deg` (0 = +Z, 90 = +X) with its warm flickering light.
func torch(p: Vector3, rot_deg: float, energy: float = 2.6, rng: float = 9.0, shadows: bool = false) -> OmniLight3D:
	piece("torch_mounted", p, rot_deg)
	var facing := Vector3(sin(deg_to_rad(rot_deg)), 0, cos(deg_to_rad(rot_deg)))
	return light(p + Vector3(0, 0.5, 0) + facing * 0.42, Color(1.0, 0.56, 0.24), energy, rng, true, shadows)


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


## A straight wall of `count` 4 m pieces starting at `start` (its base height is start.y), running along +X
## (axis "x") or +Z (axis "z").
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


## A wall line through several storeys (FLOORS keys): the 8 m walls of each and the 1 m stone string course
## between consecutive storeys, so a stair tower's walls have no slit at the floor slabs.
func storey_walls(start: Vector3, count: int, axis: String, storeys: Array, variants: Array = ["wall"]) -> void:
	var dir := Vector3.RIGHT if axis == "x" else Vector3.BACK
	var ys: Array = []
	for s in storeys:
		ys.append(float(FLOORS[s]))
	ys.sort()
	for i in ys.size():
		var y: float = ys[i]
		wall_line(Vector3(start.x, y, start.z), count, axis, 2, variants)
		if i + 1 < ys.size() and is_equal_approx(float(ys[i + 1]), y + STOREY):
			var a := Vector3(start.x, y + WALL_TOP, start.z)
			band(a, a + dir * 4.0 * count)


## A 1 m stone string course along a wall line from a to b (on the line, base at a.y), with a collider.
func band(a: Vector3, b: Vector3) -> void:
	var along_x := absf(b.x - a.x) > absf(b.z - a.z)
	var length := absf(b.x - a.x) if along_x else absf(b.z - a.z)
	var size := Vector3(length, 1.0, 1.0) if along_x else Vector3(1.0, 1.0, length)
	var c := (a + b) / 2.0 + Vector3(0, 0.5, 0)
	var box := _solid_box(size, stone(), UV_STONE_DARK)
	box.name = "StringCourse"
	box.position = c
	root.add_child(box)
	collider(c, size)


## The floor of one room: 4 m tiles at height y and a 1 m collider below it. `holes` lists the cells (column,
## row from the rectangle's north-west corner) that stay open, e.g. over a stair.
func floor_area(rect: Rect2, tiles: Array, y: float = 0.0, holes: Array = []) -> void:
	var cols := int(rect.size.x / 4.0)
	var rows := int(rect.size.y / 4.0)
	for cx in cols:
		for rz in rows:
			if Vector2i(cx, rz) in holes:
				continue
			var f: String = tiles[(cx * 7 + rz * 3) % tiles.size()]
			piece(f, Vector3(rect.position.x + 2 + 4 * cx, y, rect.position.y + 2 + 4 * rz), 90.0 * ((cx + rz) % 4))
	if holes.is_empty():
		collider(Vector3(rect.position.x + rect.size.x / 2, y - 0.5, rect.position.y + rect.size.y / 2), Vector3(rect.size.x, 1.0, rect.size.y))
		return
	for rz in rows:  # one collider per run of floor cells in each row
		var cx := 0
		while cx < cols:
			if Vector2i(cx, rz) in holes:
				cx += 1
				continue
			var first := cx
			while cx < cols and not (Vector2i(cx, rz) in holes):
				cx += 1
			var w := 4.0 * (cx - first)
			collider(Vector3(rect.position.x + 4 * first + w / 2, y - 0.5, rect.position.y + 4 * rz + 2), Vector3(w, 1.0, 4.0))


## The KayKit wall_doorway frame (plus plain wall above it) under `parent`, with colliders that follow the
## frame's opening; returns the piece. Shared by doors and open archways.
func _door_frame(parent: Node3D, stacks: int) -> Node3D:
	var dw := piece("wall_doorway", Vector3.ZERO, 0.0, parent)
	for s in range(1, stacks):
		piece("wall", Vector3(0, 4.0 * s, 0), 0.0, parent)
	var top := 4.0 * stacks
	collider(Vector3(-1.5, top / 2.0, 0), Vector3(1.0, top, 1.0), parent)   # jambs: |x| in [1, 2]
	collider(Vector3(1.5, top / 2.0, 0), Vector3(1.0, top, 1.0), parent)
	collider(Vector3(0, Door.OPENING_H + (top - Door.OPENING_H) / 2.0, 0), Vector3(2.0, top - Door.OPENING_H, 1.0), parent)
	for side in [-1.0, 1.0]:  # the arch's corners (it springs at 2.1 m), so the camera cannot slip into the wall there
		collider(Vector3(side * 0.9, 2.425, 0), Vector3(0.2, 0.65, 1.0), parent)
		collider(Vector3(side * 0.7, 2.675, 0), Vector3(0.2, 0.15, 1.0), parent)
	return dw


## A doorway in a wall line: the KayKit wall_doorway frame (plus plain wall above it), colliders that follow
## the frame's opening, and a Door leaf of the given style whose collider moves with it (door.gd).
## Every door of the castle is built here, so frames, hinges and collision are consistent. A "trapdoor" is a
## hatch in a floor (centre of the hatch on the floor, no frame).
func doorway(door_id: String, center: Vector3, rot_deg: float, style: String, stacks: int = 2) -> Door:
	var door := Door.new()
	door.name = "Door_" + door_id
	door.position = center
	door.rotation_degrees.y = rot_deg
	root.add_child(door)
	door.setup(door_id, style)
	refs["door_" + door_id] = door
	if style == "trapdoor":
		return door
	var dw := _door_frame(door, stacks)
	var leaf_mesh := dw.find_child("wall_doorway_door", true, false) as MeshInstance3D
	if style == "hinged":
		door.attach_leaf(leaf_mesh)
	elif leaf_mesh:
		leaf_mesh.visible = false  # the portcullis and the seal bring their own leaf (built under door.pivot)
	return door


## An open crossing in a wall line: the same frame as a door, without a leaf.
func archway(center: Vector3, rot_deg: float, stacks: int = 2) -> Node3D:
	var arch := Node3D.new()
	arch.name = "Archway"
	arch.position = center
	arch.rotation_degrees.y = rot_deg
	root.add_child(arch)
	var dw := _door_frame(arch, stacks)
	var leaf := dw.find_child("wall_doorway_door", true, false)
	if leaf:
		leaf.get_parent().remove_child(leaf)
		leaf.free()
	return arch


## Records a crossing between two regions (tests check them against the neighbours in content/world.json).
func cross(a: String, b: String, at: Vector3, door: String = "") -> void:
	crossings.append({"between": [a, b], "at": at, "door": door})


## The leaf of a portcullis door: iron bars under the door's pivot.
func portcullis_bars(door: Door) -> void:
	var bars := Node3D.new()
	bars.name = "Portcullis"
	door.pivot.add_child(bars)
	var iron := mat("iron", Color(0.16, 0.16, 0.18), 0.0, 1.0, 0.5)
	for i in 7:  # 2.8 m bars in the 2.75 m arch: the tops run into the slot in the lintel
		mesh_box(Vector3(0.09, 2.8, 0.09), Vector3(-0.9 + i * 0.3, 1.4, 0), iron, bars)
	for j in 4:
		mesh_box(Vector3(2.0, 0.08, 0.08), Vector3(0, 0.4 + j * 0.7, 0), iron, bars)
	door.set_meta("visual", bars)


## The leaf of a slab door: a stone slab with a glowing sigil on both faces (the sun seal, the heart door).
func seal_slab(door: Door, key: String, color: Color) -> Node3D:
	var slab := Node3D.new()
	slab.name = "Seal"
	door.pivot.add_child(slab)
	mesh_box(Vector3(2.0, 2.75, 0.4), Vector3(0, 1.375, 0), mat("seal_stone", Color(0.30, 0.29, 0.33)), slab)
	for z in [-0.23, 0.23]:
		var sigil := mesh_cyl(0.45, 0.45, 0.06, Vector3(0, 1.6, z), mat(key, color, 3.0), slab)
		sigil.rotation_degrees.x = 90
	door.set_meta("visual", slab)
	return slab


## Stained glass in a wall_archedwindow_open piece standing at `at` (measured opening: x +-1, sill 1.05 m,
## crown 2.75 m): four emissive strips of coloured glass and a lead bar.
func stained_glass(at: Vector3, rot_deg: float, colors: Array) -> Node3D:
	var n := Node3D.new()
	n.name = "StainedGlass"
	n.position = at
	n.rotation_degrees.y = rot_deg
	root.add_child(n)
	for i in 4:
		var c: Color = colors[i % colors.size()]
		var strip := mesh_box(Vector3(0.5, 1.75, 0.05), Vector3(-0.75 + 0.5 * i, 1.9, 0), mat("glass_" + c.to_html(false), c, 1.6, 0.9, 0.2), n)
		strip.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mesh_box(Vector3(2.0, 0.05, 0.07), Vector3(0, 2.05, 0), mat("lead", Color(0.08, 0.08, 0.09)), n)
	return n


## A static body with a box collider on layer 1 that a mouse ray resolves to an interactable.
func click_box(id: String, center: Vector3, size: Vector3, rot_deg: float = 0.0) -> StaticBody3D:
	var body := collider(center, size, null, rot_deg)
	body.set_meta("interactable_id", id)
	return body


## Registers an interactable with its visual (for the hover glow) at `at`.
func add_interactable(id: String, kind: String, prompt: String, at: Vector3, radius: float, data: Dictionary, visual: Node3D) -> Interactable:
	var it := Interactable.make(id, kind, prompt, at, radius, data)
	interactables.append(it)
	if visual:
		refs["visual_" + id] = visual
	return it


## A reading stand with a book on it (books, logs, notes; `with_book` false for a stand that holds something
## else, e.g. the decree); returns the stand.
func lectern(at: Vector3, rot_deg: float, book_color: Color, key: String, with_book: bool = true) -> Node3D:
	var n := Node3D.new()
	n.name = "Lectern"
	n.position = at
	n.rotation_degrees.y = rot_deg
	root.add_child(n)
	var wood := mat("lectern_wood", Color(0.30, 0.19, 0.11))
	mesh_box(Vector3(0.6, 0.08, 0.5), Vector3(0, 0.04, 0), wood, n)
	mesh_box(Vector3(0.18, 1.0, 0.18), Vector3(0, 0.55, 0), wood, n)
	var top := mesh_box(Vector3(0.75, 0.06, 0.55), Vector3(0, 1.1, 0.02), wood, n)
	top.rotation_degrees.x = 22
	if with_book:
		var book := mesh_box(Vector3(0.6, 0.06, 0.42), Vector3(0, 1.16, 0.0), mat("book_" + key, book_color, 0.25), n)
		book.rotation_degrees.x = 22
	return n


## A book (closed, flat) with an optional candle on a table top.
func table_book(table_top: Vector3, color: Color, key: String, yaw: float = 18.0) -> MeshInstance3D:
	var b := mesh_box(Vector3(0.55, 0.12, 0.4), table_top + Vector3(0.1, 0.06, 0), mat("book_" + key, color, 0.25))
	b.rotation_degrees.y = yaw
	return b


func stone() -> Material:
	return _piece_material("wall")


func wood() -> Material:
	return _piece_material("floor_wood_large")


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
	castle.add_child(we)
	refs["environment"] = env
	# The moon over the open courtyard: the only directional light, with two shadow splits. It lights Levels I
	# and II (the galleries look onto the courtyard); the roofs and slabs shadow every room, and Level III is
	# not on its cull mask at all.
	var moon := DirectionalLight3D.new()
	moon.name = "Moon"
	moon.light_color = Color(0.62, 0.70, 1.0)
	moon.light_energy = 0.6
	moon.rotation_degrees = Vector3(-56, 28, 0)
	moon.shadow_enabled = true
	moon.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	moon.directional_shadow_max_distance = 70.0
	moon.light_cull_mask = LEVEL_LAYERS[1] | LEVEL_LAYERS[2] | PLAYER_LAYER
	castle.add_child(moon)
	refs["moon"] = moon
	# Ambient and fog follow the camera's storey (blue moonlight, warm gold, violet dark).
	var atmo := LevelAtmosphere.new()
	atmo.name = "Atmosphere"
	atmo.environment = env
	castle.add_child(atmo)
	refs["atmosphere"] = atmo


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
	# West wall: the open archway into the guard barracks at z = 14. East wall: the Eastern Staircase behind it.
	wall_line(Vector3(-12, 0, 8), 1, "z", 2, ["wall"])
	archway(Vector3(-12, 0, 14), 90)
	cross("castle_gate", "barracks", Vector3(-12, 0, 14))
	wall_line(Vector3(-12, 0, 16), 2, "z", 2, ["wall_cracked", "wall"])
	wall_line(Vector3(12, 0, 8), 4, "z", 2, ["wall", "wall_cracked"])
	# Shared wall between gate and courtyard, with the portcullis at x=0.
	wall_line(Vector3(-16, 0, 8), 3, "x", 2)
	piece("wall_half", Vector3(-4, 0, 8), 0)
	piece("wall_half", Vector3(-4, 4, 8), 0)
	piece("wall_half", Vector3(2, 0, 8), 0)
	piece("wall_half", Vector3(2, 4, 8), 0)
	collider(Vector3(-3, 4, 8), Vector3(2, 8, 1))
	collider(Vector3(3, 4, 8), Vector3(2, 8, 1))
	wall_line(Vector3(4, 0, 8), 2, "x", 2)
	var gate := doorway("courtyard_gate", Vector3(0, 0, 8), 0, "portcullis")
	portcullis_bars(gate)
	cross("castle_gate", "courtyard", Vector3(0, 0, 8), "courtyard_gate")
	for p in [Vector3(-12, 0, 24), Vector3(12, 0, 24), Vector3(-12, 0, 8), Vector3(12, 0, 8)]:
		piece("pillar", p, 0)
		piece("pillar", p + Vector3(0, 4, 0), 0)
	for p in [Vector3(-2.6, 2.6, 8.6), Vector3(2.6, 2.6, 8.6)]:
		torch(p, 0, 3.0, 9.0, true)
	torch(Vector3(-11.4, 2.6, 20), 90, 2.5, 8.0)
	torch(Vector3(11.4, 2.6, 16), -90, 2.5, 8.0)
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
	sign_label("BARRACKS", Vector3(-11.4, 3.55, 14), 90, UITheme.GOLD, 40)


# ------------------------------------------------------------------ barracks
func _barracks() -> void:
	floor_area(Rect2(-28, 8, 16, 16), ["floor_wood_large_dark", "floor_wood_large"])
	wall_line(Vector3(-28, 0, 8), 3, "x", 2, ["wall", "wall_window_open", "wall"])   # x -28..-16; the courtyard's wall goes on
	wall_line(Vector3(-28, 0, 24), 4, "x", 2, ["wall", "wall_window_open", "wall_cracked", "wall"])
	wall_line(Vector3(-28, 0, 8), 4, "z", 2, ["wall", "wall_cracked"])
	for p in [Vector3(-28, 0, 8), Vector3(-28, 0, 24)]:
		piece("pillar", p, 0)
		piece("pillar", p + Vector3(0, 4, 0), 0)
	# Bunks along the south wall, each with a trunk at its foot.
	for x in [-26.0, -23.0, -20.0]:
		piece("bed_floor", Vector3(x, 0, 22.0), 0)
		collider(Vector3(x, 0.3, 22.0), Vector3(1.5, 0.6, 3.0))
		piece("trunk_medium_A", Vector3(x, 0, 19.8), 180)
		collider(Vector3(x, 0.36, 19.8), Vector3(1.0, 0.72, 0.9))
	# The long mess table with stools; weapons on the west wall.
	piece("table_long", Vector3(-19.5, 0, 14.0), 90)
	collider(Vector3(-19.5, 0.5, 14.0), Vector3(4, 1, 2))
	for p in [Vector3(-21, 0, 12.6), Vector3(-18, 0, 12.6), Vector3(-21, 0, 15.4), Vector3(-18, 0, 15.4)]:
		piece("stool", p, 0)
	for z in [12.0, 16.0]:
		piece("sword_shield", Vector3(-27.45, 2.4, z), 90)
	piece("barrel_large", Vector3(-26.5, 0, 9.6), 0)
	collider(Vector3(-26.5, 1, 9.6), Vector3(1.8, 2, 1.8))
	# Roll of the Morvane Guard on a lectern; the Oath on a bronze plaque on the north wall; Sir Aldric's watch log on
	# the duty desk by the door.
	var roll := lectern(Vector3(-24.0, 0, 11.6), 180, Color(0.45, 0.12, 0.10), "guard_roll")
	click_box("book_guard_roll", Vector3(-24.0, 0.7, 11.6), Vector3(0.9, 1.4, 0.8))
	add_interactable("book_guard_roll", "book", "Read the roll", Vector3(-24.0, 1.0, 11.6), 2.4, {"book": "guard_roll"}, roll)
	var plaque := Node3D.new()
	plaque.name = "OathPlaque"
	plaque.position = Vector3(-18, 1.8, 8.56)
	root.add_child(plaque)
	mesh_box(Vector3(1.5, 1.1, 0.08), Vector3.ZERO, mat("plaque_stone", Color(0.36, 0.34, 0.38)), plaque)
	mesh_box(Vector3(1.25, 0.85, 0.04), Vector3(0, 0, 0.05), mat("bronze", Color(0.62, 0.42, 0.18), 0.15, 1.0, 0.4), plaque)
	var oath_text := sign_label("OATH OF\nTHE GUARD", Vector3(-18, 1.85, 8.65), 0, Color(0.25, 0.14, 0.05), 28)
	oath_text.outline_size = 0
	click_box("book_guard_oath", Vector3(-18, 1.8, 8.7), Vector3(1.6, 1.2, 0.4))
	add_interactable("book_guard_oath", "book", "Read the plaque", Vector3(-18, 1.5, 9.4), 2.4, {"book": "guard_oath"}, plaque)
	var desk := piece("table_small", Vector3(-14.4, 0, 21.0), 0)
	piece("chair", Vector3(-14.4, 0, 22.0), 180)
	var log_book := table_book(Vector3(-14.4, 1.0, 21.0), Color(0.22, 0.30, 0.18), "watch_log")
	log_book.reparent(desk)
	piece("candle_lit", Vector3(-14.0, 1.0, 20.7), 0, null, 0.7)
	click_box("book_watch_log", Vector3(-14.4, 0.5, 21.0), Vector3(1.0, 1.0, 1.0))
	add_interactable("book_watch_log", "book", "Read the watch log", Vector3(-14.4, 1.0, 21.0), 2.4, {"book": "watch_log"}, desk)
	torch(Vector3(-27.4, 2.6, 20), 90)
	torch(Vector3(-16, 2.6, 23.4), 180, 2.2, 8.0)


# ---------------------------------------------------------------- courtyard
func _courtyard() -> void:
	floor_area(Rect2(-16, -20, 32, 28), ["floor_tile_large", "floor_tile_large", "floor_tile_large_rocks", "floor_tile_large", "floor_dirt_large"])
	# West wall (library door at z=-10); east wall (the walled store behind it).
	wall_line(Vector3(-16, 0, -20), 2, "z", 2)
	doorway("library_door", Vector3(-16, 0, -10), 90, "hinged")
	cross("courtyard", "library", Vector3(-16, 0, -10), "library_door")
	wall_line(Vector3(-16, 0, -8), 4, "z", 2, ["wall", "wall_cracked", "wall"])
	wall_line(Vector3(16, 0, -20), 7, "z", 2, ["wall", "wall_cracked", "wall"])
	# North wall: the open arch to the chapel at x = 0, between half walls.
	wall_line(Vector3(-16, 0, -20), 3, "x", 2, ["wall_window_open", "wall_cracked", "wall"])
	piece("wall_half", Vector3(-4, 0, -20), 0)
	piece("wall_half", Vector3(-4, 4, -20), 0)
	piece("wall_half", Vector3(2, 0, -20), 0)
	piece("wall_half", Vector3(2, 4, -20), 0)
	collider(Vector3(-3, 4, -20), Vector3(2, 8, 1))
	collider(Vector3(3, 4, -20), Vector3(2, 8, 1))
	archway(Vector3(0, 0, -20), 0)
	cross("courtyard", "chapel", Vector3(0, 0, -20))
	wall_line(Vector3(4, 0, -20), 3, "x", 2, ["wall", "wall_cracked", "wall"])
	for p in [Vector3(-16, 0, -20), Vector3(16, 0, -20), Vector3(-16, 0, 8), Vector3(16, 0, 8)]:
		piece("pillar_decorated", p, 0)
		piece("pillar", p + Vector3(0, 4, 0), 0)
	# Library door: the KayKit wooden leaf, hinged on its left jamb (doorway() keeps it where the piece draws
	# it); it swings 90 degrees into the library. Stair seal (south wall, x 12..16): a stone slab with a glowing
	# sun sigil that sinks into the floor when the Rune of Dawn is used on it.
	var lib: Door = refs["door_library_door"]
	lib.set_meta("visual", lib.pivot)
	var seal := doorway("stair_seal", Vector3(14, 0, 8), 0, "slab")
	seal_slab(seal, "sun_sigil", Color(1.0, 0.75, 0.3))
	seal.light = light(Vector3(14, 1.8, 7.2), Color(1.0, 0.7, 0.3), 1.5, 5.0, false)
	cross("courtyard", "east_stair", Vector3(14, 0, 8), "stair_seal")
	sign_label("GREAT LIBRARY", Vector3(-15.4, 3.55, -10), 90, UITheme.GOLD, 48)
	sign_label("EASTERN STAIRCASE", Vector3(14, 3.55, 7.4), 180, UITheme.GOLD, 40)
	sign_label("CHAPEL", Vector3(0, 3.55, -19.4), 0, UITheme.GOLD, 48)
	# Fountain (procedural; KayKit has none).
	var fstone := mat("fountain_stone", Color(0.42, 0.41, 0.45))
	var f := Node3D.new()
	f.name = "Fountain"
	f.position = Vector3(0, 0, -6)
	root.add_child(f)
	mesh_cyl(2.5, 2.7, 0.8, Vector3(0, 0.4, 0), fstone, f)
	mesh_cyl(2.15, 2.15, 0.05, Vector3(0, 0.62, 0), mat("water", Color(0.18, 0.35, 0.55), 0.6, 0.85, 0.05), f)
	mesh_cyl(0.45, 0.6, 1.6, Vector3(0, 1.4, 0), fstone, f)
	mesh_cyl(1.1, 0.5, 0.35, Vector3(0, 2.3, 0), fstone, f)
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
	piece("barrel_large", Vector3(13.8, 0, -2.0), 0)
	collider(Vector3(13.8, 1, -2.0), Vector3(1.8, 2, 1.8))
	piece("rubble_large", Vector3(-9, 0, -18.6), 0, null, 0.55)
	piece("floor_tile_small_weeds_A", Vector3(-6, 0.02, 2), 0)
	piece("floor_tile_small_weeds_B", Vector3(7, 0.02, -12), 45)
	piece("floor_tile_small_weeds_A", Vector3(-8, 0.02, -13), 10)
	for p in [Vector3(-15.4, 2.6, -4), Vector3(-15.4, 2.6, -16), Vector3(15.4, 2.6, -4), Vector3(15.4, 2.6, -16)]:
		torch(p, 90 if p.x < 0 else -90, 2.8, 9.0)
	for x in [-3.0, 3.0]:
		torch(Vector3(x, 2.6, -19.4), 0, 2.2, 8.0)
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
		var b := table_book(at + Vector3(0, 1.0, 0), books[book_id][1], book_id)
		b.reparent(table)
		refs["visual_book_" + book_id] = table
		piece("candle_lit", at + Vector3(-0.6, 1.0, 0.5), 0, null, 0.8)
		light(at + Vector3(-0.6, 1.9, 0.5), Color(1.0, 0.7, 0.4), 1.4, 5.0)
		interactables.append(Interactable.make("book_" + book_id, "book", "Read the book", at + Vector3(0, 1.0, 0), 2.6, {"book": book_id}))
	piece("table_long_decorated_A", Vector3(-28.5, 0, -10), 0)
	collider(Vector3(-28.5, 0.5, -10), Vector3(2, 1, 4))
	piece("shelf_small_candles", Vector3(-31.3, 1.8, -10), 90)
	# Reliquary and braziers (procedural).
	var rstone := mat("reliquary_stone", Color(0.45, 0.43, 0.48))
	var rel := Node3D.new()
	rel.name = "Reliquary"
	rel.position = Vector3(-24, 0, -11)
	root.add_child(rel)
	mesh_box(Vector3(1.3, 1.0, 1.3), Vector3(0, 0.5, 0), rstone, rel)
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
		mesh_cyl(0.32, 0.42, 1.0, Vector3(0, 0.5, 0), rstone, node, 12)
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


# ------------------------------------------------------------------- chapel
## The abandoned chapel north of the courtyard. Its floor is open over the catacombs' stair (cells x 0..8,
## z -36..-32): the altar's dais roofs the west half, the trapdoor (chapel_trapdoor, opened from below) the east.
func _chapel() -> void:
	floor_area(Rect2(-12, -36, 24, 16), ["floor_tile_large", "floor_tile_large_rocks", "floor_tile_large"], 0.0, [Vector2i(3, 0), Vector2i(4, 0)])
	wall_line(Vector3(-12, 0, -36), 6, "x", 2, ["wall_archedwindow_open", "wall", "wall_cracked", "wall", "wall", "wall_archedwindow_open"])
	wall_line(Vector3(-12, 0, -36), 4, "z", 2, ["wall", "wall_cracked"])
	wall_line(Vector3(12, 0, -36), 4, "z", 2, ["wall", "wall_cracked", "wall"])
	for p in [Vector3(-12, 0, -36), Vector3(12, 0, -36), Vector3(-12, 0, -20), Vector3(12, 0, -20)]:
		piece("pillar", p, 0)
		piece("pillar", p + Vector3(0, 4, 0), 0)
	var glass := [Color(0.85, 0.18, 0.15), Color(1.0, 0.75, 0.25), Color(0.30, 0.35, 0.95), Color(0.65, 0.30, 0.90)]
	for x in [-10.0, 10.0]:
		stained_glass(Vector3(x, 0, -36), 0, glass)
		light(Vector3(x, 2.2, -34.6), Color(0.75, 0.55, 0.95), 1.1, 6.0, false)
	# The dais under the altar (its stone floor is the ceiling over the stair below) with one step in front.
	var dstone := mat("dais_stone", Color(0.40, 0.38, 0.43))
	mesh_box(Vector3(8, 0.6, 5), Vector3(0, 0.3, -33.5), dstone)
	collider(Vector3(0, 0.3, -33.5), Vector3(8, 0.6, 5))
	mesh_box(Vector3(6, 0.3, 0.6), Vector3(0, 0.15, -30.7), dstone)
	collider(Vector3(0, 0.15, -30.7), Vector3(6, 0.3, 0.6))
	mesh_box(Vector3(2.6, 1.0, 1.1), Vector3(0, 1.1, -34.3), mat("altar_stone", Color(0.48, 0.46, 0.50)))
	mesh_box(Vector3(2.7, 0.04, 1.2), Vector3(0, 1.62, -34.3), mat("altar_cloth", Color(0.55, 0.10, 0.12)))
	collider(Vector3(0, 1.1, -34.3), Vector3(2.6, 1.0, 1.1))
	for x in [-0.9, 0.9]:
		piece("candle_triple", Vector3(x, 1.64, -34.3), 0)
	for p in [Vector3(-3.4, 0.6, -35.2), Vector3(3.4, 0.6, -35.2)]:
		piece("candle_thin_lit", p, 0)
	light(Vector3(0, 2.6, -33.0), Color(1.0, 0.72, 0.42), 1.8, 8.0)
	# Pews in two blocks either side of the aisle; one has fallen over.
	var pew_wood := mat("pew_wood", Color(0.28, 0.18, 0.11))
	for x in [-6.0, 6.0]:
		for z in [-23.5, -26.5, -29.5]:
			var pew := Node3D.new()
			pew.name = "Pew"
			pew.position = Vector3(x, 0, z)
			root.add_child(pew)
			mesh_box(Vector3(3.6, 0.1, 0.55), Vector3(0, 0.45, 0), pew_wood, pew)
			mesh_box(Vector3(3.6, 0.6, 0.1), Vector3(0, 0.8, 0.3), pew_wood, pew)
			for sx in [-1.7, 1.7]:
				mesh_box(Vector3(0.1, 0.45, 0.5), Vector3(sx, 0.22, 0), pew_wood, pew)
			if x > 0 and z == -26.5:
				pew.rotation_degrees = Vector3(-8, 14, 0)
			collider(Vector3(x, 0.55, z + 0.05), Vector3(3.6, 1.1, 0.7))
	for p in [Vector3(-9.5, 0, -22.5), Vector3(9.5, 0, -28.5)]:
		piece("candle_triple", p, 0)
	piece("rubble_half", Vector3(-10.2, 0, -31), 40, null, 0.5)
	# The Book of the Lost on a lectern left of the dais.
	var lost := lectern(Vector3(-6.0, 0, -32.6), 0, Color(0.20, 0.20, 0.26), "book_of_the_lost")
	click_box("book_book_of_the_lost", Vector3(-6.0, 0.7, -32.6), Vector3(0.9, 1.4, 0.8))
	add_interactable("book_book_of_the_lost", "book", "Read the Book of the Lost", Vector3(-6.0, 1.0, -32.6), 2.4, {"book": "book_of_the_lost"}, lost)
	# The trapdoor over the stair (x 4..8, z -35.5..-32), hinged on its north edge; it swings up against the wall.
	var trap := doorway("chapel_trapdoor", Vector3(6, 0, -33.75), 0, "trapdoor")
	var hatch := Node3D.new()
	hatch.name = "Hatch"
	trap.pivot.add_child(hatch)
	var boards := _solid_box(Vector3(Door.TRAPDOOR_W, Door.LEAF_T, Door.TRAPDOOR_D), wood(), UV_WOOD)
	boards.position = Vector3(0, -Door.LEAF_T / 2.0, Door.TRAPDOOR_D / 2.0)
	hatch.add_child(boards)
	var iron := mat("iron", Color(0.16, 0.16, 0.18), 0.0, 1.0, 0.5)
	for z in [0.5, Door.TRAPDOOR_D - 0.5]:
		mesh_box(Vector3(Door.TRAPDOOR_W - 0.2, 0.03, 0.14), Vector3(0, 0.015, z), iron, hatch)
	var ring := MeshInstance3D.new()
	var tor := TorusMesh.new()
	tor.inner_radius = 0.12
	tor.outer_radius = 0.16
	ring.mesh = tor
	ring.material_override = iron
	ring.position = Vector3(0, 0.02, Door.TRAPDOOR_D - 0.35)
	hatch.add_child(ring)
	trap.set_meta("visual", hatch)
	refs["trapdoor"] = trap
	cross("chapel", "catacombs", Vector3(6, 0, -33.75), "chapel_trapdoor")


# -------------------------------------------------------------------- roofs
## Ceilings, arches, beams and pillars for Level I. All of it meets the walls at their 8 m top:
## the ceiling slab reaches the walls' outer faces, beam ends run 0.5 m into the walls, and arcades
## stand on stacked KayKit pillars, so there is no seam to see the sky through (tests/visual_probe.gd).
## The courtyard's centre (x -8..8) has no roof: the moon shines in.
func _roofs() -> void:
	var st := stone()
	var wd := wood()
	# Castle gate: a gatehouse hall, an arcade across it at z = 16 on two pillars, beams from the arcade to the walls.
	ceiling(Rect2(-12, 8, 24, 16), "floor_tile_large", Color(0.10, 0.10, 0.13))
	for x in [-6.0, 6.0]:
		pillar_stack(Vector3(x, 0, 16))
	arcade_line(Vector3(-12, 0, 16), Vector3(12, 0, 16), [-6.0, 6.0], st)
	for x in [-10.0, -2.0, 2.0, 10.0]:
		beam(Vector3(x, 0, 8), Vector3(x, 0, 24), wd, st)
	for x in [-6.0, 6.0]:
		beam(Vector3(x, 0, 8), Vector3(x, 0, 24), wd, st)
	# Courtyard: roofed cloister walks along the west and east walls (under the Level II galleries), arcades on
	# x = +-8 (pillars at z = -14, -6, 2) towards the open centre, and beams across each walk.
	for x in [-8.0, 8.0]:
		var rect := Rect2(-16, -20, 8, 28) if x < 0 else Rect2(8, -20, 8, 28)
		ceiling(rect, "floor_tile_large", Color(0.10, 0.10, 0.13))
		for z in [-14.0, -6.0, 2.0]:
			pillar_stack(Vector3(x, 0, z))
		arcade_line(Vector3(x, 0, -20), Vector3(x, 0, 8), [-14.0, -6.0, 2.0], st)
		for z in [-18.0, -10.0, -2.0, 6.0]:
			beam(Vector3(-16.0 if x < 0 else 16.0, 0, z), Vector3(x, 0, z), wd, st)
	# Great Library: a timber ceiling (the library's own wooden floor boards) on beams across the room.
	ceiling(Rect2(-32, -20, 16, 20), "floor_wood_large", Color(0.12, 0.08, 0.06))
	for z in [-18.0, -14.0, -10.0, -6.0, -2.0]:
		beam(Vector3(-32, 0, z), Vector3(-16, 0, z), wd, st)
	# Barracks: timber ceiling on beams.
	ceiling(Rect2(-28, 8, 16, 16), "floor_wood_large", Color(0.12, 0.08, 0.06))
	for x in [-26.0, -22.0, -18.0, -14.0]:
		beam(Vector3(x, 0, 8), Vector3(x, 0, 24), wd, st)
	# Chapel: a stone vault on two arcades along the nave.
	ceiling(Rect2(-12, -36, 24, 16), "floor_tile_large", Color(0.09, 0.09, 0.12))
	for z in [-32.0, -28.0, -24.0]:
		beam(Vector3(-12, 0, z), Vector3(12, 0, z), wd, st)
	# Hanging light where the roofs took the moonlight away.
	for p in [Vector3(0, 5.6, 13.5), Vector3(0, 5.6, 20.5), Vector3(-12, 5.6, -6), Vector3(12, 5.6, -6),
			Vector3(-24, 5.6, -5), Vector3(-24, 5.6, -15), Vector3(-20, 5.6, 16), Vector3(0, 5.8, -26)]:
		chandelier(p)


func _piece_mesh(file: String) -> Mesh:
	var inst := (load(DUN + file + ".glb") as PackedScene).instantiate()
	var mi := inst.find_children("*", "MeshInstance3D", true, false)[0] as MeshInstance3D
	var mesh := mi.mesh
	inst.free()
	return mesh


func _piece_material(file: String) -> Material:
	if not _piece_mats.has(file):
		_piece_mats[file] = _piece_mesh(file).surface_get_material(0)
	return _piece_mats[file]


## The ceiling of one room at the wall top of the storey whose floor is `base`: the room's floor tiles turned
## face-down (KayKit has no ceiling pieces), a backing slab over the wall tops out to the walls' outer faces,
## and a collider for the camera. `grow` is how far the slab reaches past the room on each side (west, east,
## north, south), 0 where it must not cover an opening (the catacombs' stair).
func ceiling(rect: Rect2, tile: String, backing: Color, base: float = 0.0, grow: Vector4 = Vector4(0.5, 0.5, 0.5, 0.5)) -> void:
	var cols := int(rect.size.x / 4.0)
	var rows := int(rect.size.y / 4.0)
	var top := base + WALL_TOP
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = _piece_mesh(tile)
	mm.instance_count = cols * rows
	var flip := Basis(Vector3.RIGHT, PI)  # a rotation (not a mirror), so the faces keep their winding
	for cx in cols:
		for rz in rows:
			var b := Basis(Vector3.UP, PI / 2.0 * ((cx * 3 + rz) % 4)) * flip
			var at := Vector3(rect.position.x + 2 + 4 * cx, top + 0.05, rect.position.y + 2 + 4 * rz)
			mm.set_instance_transform(cx * rows + rz, Transform3D(b, at))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "Ceiling"
	mmi.multimesh = mm
	root.add_child(mmi)
	var x0 := rect.position.x - grow.x
	var x1 := rect.end.x + grow.y
	var z0 := rect.position.y - grow.z
	var z1 := rect.end.y + grow.w
	var center := Vector3((x0 + x1) / 2.0, 0, (z0 + z1) / 2.0)
	var size := Vector3(x1 - x0, 0.5, z1 - z0)
	mesh_box(size, center + Vector3(0, top + 0.35, 0), mat("ceiling_back_%s" % tile, backing))
	collider(center + Vector3(0, top + 0.25, 0), size, null, 0.0, CEILING_LAYER)


## Two KayKit pillars stacked to the wall top (decorated base), with a collider for the whole height.
func pillar_stack(at: Vector3) -> void:
	piece("pillar_decorated", at, 0)
	piece("pillar", at + Vector3(0, 4, 0), 0)
	collider(at + Vector3(0, WALL_TOP / 2.0, 0), Vector3(1.5, WALL_TOP, 1.5))


## KayKit pillars from at.y up to `top` (corner pillars of the towers; the walls carry the collision).
func tall_pillar(at: Vector3, top: float) -> void:
	var y := at.y
	while y + 4.0 <= top + 0.01:
		piece("pillar", Vector3(at.x, y, at.z), 0)
		y += 4.0
	if top - y > 0.01:
		var cap := _solid_box(Vector3(1.5, top - y, 1.5), stone(), UV_STONE_DARK)
		cap.position = Vector3(at.x, (y + top) / 2.0, at.z)
		root.add_child(cap)


## A wooden beam just under the ceiling from wall to wall (ends 0.5 m inside the walls), on stone corbels;
## a.y is the floor of the storey.
func beam(a: Vector3, b: Vector3, wood_mat: Material, stone_mat: Material) -> void:
	var dir := (b - a).normalized()
	var length := a.distance_to(b)
	var mid := (a + b) / 2.0
	var yaw := atan2(-dir.z, dir.x)
	var h := 0.5
	var y := a.y + WALL_TOP - h / 2.0
	var bm := _solid_box(Vector3(length, h, 0.42), wood_mat, UV_WOOD)
	bm.position = Vector3(mid.x, y, mid.z)
	bm.rotation.y = yaw
	root.add_child(bm)
	collider(Vector3(mid.x, y, mid.z), Vector3(length, h, 0.42), null, rad_to_deg(yaw), CEILING_LAYER)
	for end in [a + dir * 0.5, b - dir * 0.5]:  # the walls' inner faces
		var c := _solid_box(Vector3(0.9, 0.42, 0.56), stone_mat, UV_STONE)
		c.position = Vector3(end.x, a.y + WALL_TOP - h - 0.21, end.z) + dir * (0.45 if end == a + dir * 0.5 else -0.45)
		c.rotation.y = yaw
		root.add_child(c)


## Arcade along a line from wall face to wall face through pillars at the given positions along the line:
## an arched stone wall between each pair of supports, from the arch up to the ceiling (a.y is the floor).
func arcade_line(a: Vector3, b: Vector3, pillars: Array, stone_mat: Material, crown: float = 6.9) -> void:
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
		var p0 := Vector3(e[0], a.y, a.z) if along_x else Vector3(a.x, a.y, e[0])
		var p1 := Vector3(e[1], a.y, a.z) if along_x else Vector3(a.x, a.y, e[1])
		arch_wall(p0, p1, crown, stone_mat)


## One arched wall between two support faces p0 and p1 (on the floor plane, p0.y): a segmental arch whose crown
## is `crown` above the floor, filled up to the ceiling, 0.8 m deep, flat-shaded like the KayKit pieces.
func arch_wall(p0: Vector3, p1: Vector3, crown: float, stone_mat: Material) -> void:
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
		collider(Vector3(seg_mid.x, mid.y + (bottom + WALL_TOP) / 2.0, seg_mid.z), Vector3(absf(q1.x - q0.x) + 0.02, WALL_TOP - bottom, depth),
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
	mi.material_override = stone_mat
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


## An iron ring of candles on a chain from the ceiling of the storey whose floor is `base`, with a warm light.
func chandelier(at: Vector3, base: float = 0.0) -> void:
	var iron := mat("iron", Color(0.16, 0.16, 0.18), 0.0, 1.0, 0.5)
	var node := Node3D.new()
	node.name = "Chandelier"
	node.position = at
	root.add_child(node)
	var chain := base + WALL_TOP - at.y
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
## The characters of NPC_TABLE on the storeys that were built, each with its interactable.
func _npcs() -> void:
	var guardians: Array = []
	for row in NPC_TABLE:
		var level: int = row[7]
		if not (level in levels):
			continue
		root = level_roots["Level%d" % level]
		var n := NPC.make(row[0], row[1], CHR + str(row[2]), row[3], row[4], row[5], row[6])
		if n.npc_id == "guardians":
			guardians.append(n)
			if guardians.size() > 1:
				n.name = "NPC_guardians_%d" % guardians.size()
		root.add_child(n)
		n.set_meta("interactable_id", "npc_" + n.npc_id)
		if not refs.has("npc_" + n.npc_id):
			refs["npc_" + n.npc_id] = n
			if n.npc_id != "guardians":
				var radius: float = NPC_RADIUS.get(n.npc_id, 3.0)
				interactables.append(Interactable.make("npc_" + n.npc_id, "npc", "Talk to " + n.name_in_sentence(), n.position + Vector3(0, 1.0, 0), radius, {"npc": n.npc_id}))
		if n.npc_id in ["aldric", "tomas", "elowen"]:  # soft key light so faces read in the night lighting
			light(n.position + Vector3(0.0, 3.2, 0.0) + Vector3(sin(n.visual.rotation.y), 0, cos(n.visual.rotation.y)) * 1.4,
				Color(1.0, 0.86, 0.68), 0.9, 4.5, false)
		match n.npc_id:
			"shadow":
				_make_shadowy(n)
			"hollow_knight":
				_make_hollow_knight(n)
			"guardians":
				_make_stone(n, guardians.size() > 1)
			"tomas", "elowen":
				n.visual.play("Idle")
		set_layers(n, LEVEL_LAYERS[level])
	root = castle
	if not guardians.is_empty():
		refs["guardians"] = guardians
		var mid := Vector3.ZERO
		for g in guardians:
			mid += (g as NPC).position
		mid /= guardians.size()
		interactables.append(Interactable.make("npc_guardians", "npc", "Face the stone guardians", mid + Vector3(0, 1.0, 0), NPC_RADIUS["guardians"], {"npc": "guardians"}))


## One interactable per door, at the doorway (the trapdoor's lever has its own, level_three.gd), plus the
## chest and the fountain of the courtyard.
func _door_interactables() -> void:
	var names := {"courtyard_gate": "Portcullis", "library_door": "Library door", "stair_seal": "Sun seal",
		"hidden_door": "Tapestry", "chapel_trapdoor": "Trapdoor", "prison_gate": "Prison gate", "heart_door": "Heart door"}
	for door_id in names:
		var door: Door = refs.get("door_" + door_id)
		if door == null:
			continue
		var at := door.position + (Vector3(0, 1.0, 0) if door.style != "trapdoor" else Vector3(0, 0.6, 0))
		if door_id == "hidden_door":
			at = Vector3(11.4, 10.2, -34)
		interactables.append(Interactable.make("door_" + door_id, "door", names[door_id], at, 3.2, {"door": door_id}))
	if 1 in levels:
		interactables.append(Interactable.make("chest", "object", "Old chest", Vector3(-13.6, 0.8, 2.5), 2.6))
		# Reach 4.0: the walkable floor begins 3.15 m from the basin's centre (collider 2.65 + agent 0.5), and a click's
		# path ended up to 3.47 m out, past the old click reach of 3.1 (radius - 0.5; review RC-4 / GEO-2).
		interactables.append(Interactable.make("fountain", "object", "Broken fountain", Vector3(0, 0.8, -6), 4.0))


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


## The Hollow Knight: the KayKit skeleton warrior with the skeleton pack's blade in his right hand, cold blue eyes
## and a cold light, in a guard stance before the broken throne.
func _make_hollow_knight(knight: NPC) -> void:
	var skel := knight.visual.model.find_children("*", "Skeleton3D", true, false)
	if not skel.is_empty():
		var hand := BoneAttachment3D.new()
		hand.name = "BladeHand"
		hand.bone_name = "handslot.r"
		(skel[0] as Node).add_child(hand)
		var blade_scene := load(CHR + "Skeleton_Blade.gltf") as PackedScene
		if blade_scene:
			hand.add_child(blade_scene.instantiate())
	var eyes := StandardMaterial3D.new()
	eyes.albedo_color = Color(0.55, 0.8, 1.0)
	eyes.emission_enabled = true
	eyes.emission = Color(0.45, 0.75, 1.0)
	eyes.emission_energy_multiplier = 7.0
	for m in knight.visual.meshes():
		if m.name.contains("Eyes"):
			m.material_override = eyes
	knight.set_tag_color(Color(0.62, 0.80, 1.0))
	knight.visual.play("Idle_Combat")
	var cold := OmniLight3D.new()
	cold.light_color = Color(0.55, 0.72, 1.0)
	cold.light_energy = 1.4
	cold.omni_range = 6.0
	cold.position = Vector3(0, 2.6, 1.2)
	knight.add_child(cold)
	knight.set_meta("glow", cold)


## A stone guardian: a knight in grey stone holding a two-handed sword, frozen in its stance until it is fought.
func _make_stone(g: NPC, second: bool) -> void:
	var rock := mat("guardian_stone", Color(0.50, 0.49, 0.52), 0.0, 1.0, 0.95)
	for m in g.visual.meshes():
		m.material_override = rock
	g.set_tag_color(Color(0.78, 0.76, 0.72))
	if second:
		g.tag.visible = false  # one name above the pair
	var anim := g.visual.anim
	if anim and anim.has_animation("2H_Melee_Idle"):
		g.visual.current = "2H_Melee_Idle"
		anim.play("2H_Melee_Idle", 0.0)
		anim.seek(0.4, true)
		anim.pause()
	var eyes := OmniLight3D.new()
	eyes.light_color = Color(0.55, 0.35, 1.0)
	eyes.light_energy = 0.5
	eyes.omni_range = 2.5
	eyes.position = Vector3(0, 2.1, 0.5)
	g.add_child(eyes)


## A translucent blue figure (a memory, a soul): a KayKit character without a collider.
func ghost(glb: String, hide: Array, at: Vector3, yaw_deg: float, scale_f: float = 0.85, anim_name: String = "Idle") -> CharacterModel:
	var c := CharacterModel.new()
	c.name = "Ghost"
	root.add_child(c)
	c.setup(CHR + glb, hide)
	c.position = at
	c.rotation_degrees.y = yaw_deg
	c.scale = Vector3.ONE * scale_f
	var m := mat("ghost", Color(0.45, 0.68, 1.0), 1.1, 0.38, 0.6)
	for mi in c.meshes():
		mi.material_override = m
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	c.play(anim_name)
	return c
