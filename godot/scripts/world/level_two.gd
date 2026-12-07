class_name LevelTwo
extends RefCounted
## Level II, "The Forgotten Truth" (floor 9), on the ring of buildings around the courtyard (LEVEL_DESIGN.md):
##   Alchemy Lab [-32..-16] x [-20..0] | west gallery [-16..-8] | (open sky) | east gallery [8..16] | Hall of Memories [16..32] x [-20..0]
##   Throne Room [-12..12] x [-36..-20] (hidden door in its east wall)
##   Bedchamber [-28..-12] x [8..24] | Royal Hall [-12..12] x [8..24]
## Red and gold banners, cloth-covered tables, stained glass, translucent blue memories. Built by
## CastleBuilder.build() under the "Level2" node (its render layer and light mask).

const Y := 9.0
const GOLD := Color(0.85, 0.66, 0.26)
const KNIGHT_HIDE := ["1H_Sword_Offhand", "Badge_Shield", "Rectangle_Shield", "Round_Shield", "Spike_Shield", "2H_Sword"]
const MAGE_HIDE := ["Spellbook_open", "1H_Wand"]
const ROGUE_HIDE := ["1H_Crossbow", "2H_Crossbow", "Throwable", "Knife_Offhand"]


static func build(b: CastleBuilder) -> void:
	_galleries(b)
	_royal_hall(b)
	_bedchamber(b)
	_alchemy_lab(b)
	_hall_of_memories(b)
	_throne_room(b)
	_roofs(b)


# ----------------------------------------------------------------- galleries
## Two galleries over the cloister walks, with arcades up to the roof and a balustrade over the open courtyard
## (a 2.8 m collider: nobody jumps down). Archways at their ends and sides.
static func _galleries(b: CastleBuilder) -> void:
	var st := b.stone()
	for side: float in [-1.0, 1.0]:
		var outer := 16.0 * side
		var inner := 8.0 * side
		var rect := Rect2(-16, -20, 8, 28) if side < 0 else Rect2(8, -20, 8, 28)
		b.floor_area(rect, ["floor_tile_large", "floor_tile_large", "floor_tile_large_rocks"], Y)
		b.wall_line(Vector3(outer, Y, -20), 2, "z", 2)
		b.archway(Vector3(outer, Y, -10), 90)
		b.cross("royal_gallery", "alchemy_lab" if side < 0 else "hall_of_memories", Vector3(outer, Y, -10))
		b.wall_line(Vector3(outer, Y, -8), 4, "z", 2, ["wall", "wall", "wall_window_open", "wall_window_open"])
		for z in [-14.0, -6.0, 2.0]:
			b.pillar_stack(Vector3(inner, Y, z))
		b.arcade_line(Vector3(inner, Y, -20), Vector3(inner, Y, 8), [-14.0, -6.0, 2.0], st)
		_balustrade(b, inner, [[-19.5, -14.75], [-13.25, -6.75], [-5.25, 1.25], [2.75, 7.5]])
		b.band(Vector3(inner, 8, -20), Vector3(inner, 8, 8))   # the string course of the courtyard's facades
		for p in [Vector3(outer, Y, -20), Vector3(outer, Y, 8), Vector3(inner, Y, -20), Vector3(inner, Y, 8)]:
			b.piece("pillar", p, 0)
			b.piece("pillar", p + Vector3(0, 4, 0), 0)
		var banner := "banner_patternA_yellow" if side < 0 else "banner_patternB_red"
		for z in [-16.0, -4.0]:
			b.piece(banner, Vector3(outer - side * 0.1, Y + 3.4, z), 90.0 if side < 0 else -90.0)
		for z in [-14.0, 2.0]:
			b.chandelier(Vector3(12.0 * side, Y + 5.6, z), Y)
	b.wall_line(Vector3(-16, Y, 8), 1, "x", 2)        # x -16..-12: the bedchamber behind
	for x in [-10.0, 10.0]:
		b.archway(Vector3(x, Y, 8), 0)
		b.cross("royal_gallery", "royal_hall", Vector3(x, Y, 8))
		b.archway(Vector3(x, Y, -20), 0)
		b.cross("royal_gallery", "throne_room", Vector3(x, Y, -20))
	b.archway(Vector3(14, Y, 8), 0)
	b.cross("royal_gallery", "east_stair", Vector3(14, Y, 8))
	b.wall_line(Vector3(-16, Y, -20), 1, "x", 2)
	b.band(Vector3(-8, 8, -20), Vector3(8, 8, -20))
	b.band(Vector3(-8, 8, 8), Vector3(8, 8, 8))


## The balustrade on the arcade line x between its supports: KayKit barriers, iron bars to 2.6 m, and one
## collider 2.8 m high for the whole line (layer 1, so the navigation mesh keeps clear of the edge too).
static func _balustrade(b: CastleBuilder, x: float, segments: Array) -> void:
	var iron := b.mat("iron", Color(0.16, 0.16, 0.18), 0.0, 1.0, 0.5)
	var bars: Array[Vector3] = []
	for seg in segments:
		var z0: float = seg[0]
		var z1: float = seg[1]
		var length := z1 - z0
		var p := b.piece("barrier", Vector3(x, Y, (z0 + z1) / 2.0), 90)
		p.scale = Vector3(length / 4.0, 1.0, 1.0)
		var n := int(length / 0.3)
		for i in n:
			bars.append(Vector3(x, Y + 1.85, z0 + (i + 0.5) * length / n))
		b.mesh_box(Vector3(0.09, 0.09, length), Vector3(x, Y + 2.64, (z0 + z1) / 2.0), iron)
	var bm := BoxMesh.new()
	bm.size = Vector3(0.05, 1.6, 0.05)
	bm.material = iron
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = bm
	mm.instance_count = bars.size()
	for i in bars.size():
		mm.set_instance_transform(i, Transform3D(Basis.IDENTITY, bars[i]))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "BalustradeBars"
	mmi.multimesh = mm
	b.root.add_child(mmi)
	b.collider(Vector3(x, Y + 1.4, -6), Vector3(0.5, 2.8, 28))


## A framed painting on a wall face: `at` is the centre of the canvas on the face, `rot_deg` the direction it faces.
static func portrait(b: CastleBuilder, at: Vector3, rot_deg: float, size: Vector2, canvas: Color, figure: Color) -> Node3D:
	var n := Node3D.new()
	n.name = "Portrait"
	n.position = at
	n.rotation_degrees.y = rot_deg
	b.root.add_child(n)
	b.mesh_box(Vector3(size.x + 0.24, size.y + 0.24, 0.08), Vector3(0, 0, 0.04), b.mat("frame_gold", GOLD, 0.2, 1.0, 0.35), n)
	b.mesh_box(Vector3(size.x, size.y, 0.04), Vector3(0, 0, 0.09), b.mat("canvas_" + canvas.to_html(false), canvas), n)
	b.mesh_box(Vector3(size.x * 0.5, size.y * 0.45, 0.02), Vector3(0, -size.y * 0.22, 0.115), b.mat("figure_" + figure.to_html(false), figure), n)
	var face := b.mesh_cyl(size.x * 0.13, size.x * 0.13, 0.02, Vector3(0, size.y * 0.16, 0.115), b.mat("face_paint", Color(0.86, 0.74, 0.62)), n, 16)
	face.rotation_degrees.x = 90
	face.scale = Vector3(1.0, 1.0, 1.3)
	return n


# ---------------------------------------------------------------- royal hall
static func _royal_hall(b: CastleBuilder) -> void:
	b.floor_area(Rect2(-12, 8, 24, 16), ["floor_wood_large", "floor_wood_large_dark"], Y)
	b.wall_line(Vector3(-8, Y, 8), 4, "x", 2, ["wall_window_open", "wall", "wall", "wall_window_open"])   # onto the courtyard
	b.wall_line(Vector3(-12, Y, 24), 6, "x", 2, ["wall", "wall_window_open", "wall", "wall", "wall_window_open", "wall"])
	b.wall_line(Vector3(-12, Y, 8), 1, "z", 2)
	b.archway(Vector3(-12, Y, 14), 90)
	b.cross("royal_hall", "bedchamber", Vector3(-12, Y, 14))
	b.wall_line(Vector3(-12, Y, 16), 2, "z", 2)
	b.wall_line(Vector3(12, Y, 8), 4, "z", 2)
	for p in [Vector3(-12, Y, 8), Vector3(12, Y, 8), Vector3(-12, Y, 24), Vector3(12, Y, 24)]:
		b.piece("pillar", p, 0)
		b.piece("pillar", p + Vector3(0, 4, 0), 0)
	# Two long tables with cloths, chairs along them.
	b.piece("table_long_tablecloth", Vector3(-5, Y, 16), 0)
	b.piece("table_long_tablecloth_decorated_A", Vector3(5, Y, 16), 0)
	for x in [-5.0, 5.0]:
		b.collider(Vector3(x, Y + 0.5, 16), Vector3(2, 1, 4))
		for z in [14.6, 16.0, 17.4]:
			b.piece("chair", Vector3(x - 1.35, Y, z), 90)
			b.piece("chair", Vector3(x + 1.35, Y, z), -90)
		b.piece("candle_triple", Vector3(x, Y + 1.0, 16), 0)
	# Banners and the portraits of the house; Lady Isolde's portrait on the south wall, with its inscription.
	for z in [12.0, 20.0]:
		b.piece("banner_patternA_yellow", Vector3(11.9, Y + 3.4, z), -90)
	b.piece("banner_patternB_red", Vector3(-11.9, Y + 3.4, 20), 90)
	b.piece("banner_yellow", Vector3(-6, Y + 3.4, 23.9), 180)
	b.piece("banner_yellow", Vector3(6, Y + 3.4, 23.9), 180)
	portrait(b, Vector3(11.45, Y + 2.6, 16), -90, Vector2(1.2, 1.6), Color(0.18, 0.12, 0.10), Color(0.35, 0.10, 0.10))
	portrait(b, Vector3(-11.45, Y + 2.6, 10.5), 90, Vector2(1.2, 1.6), Color(0.12, 0.14, 0.20), Color(0.20, 0.22, 0.40))
	var isolde := portrait(b, Vector3(0, Y + 2.9, 23.45), 180, Vector2(2.0, 2.6), Color(0.10, 0.10, 0.20), Color(0.55, 0.62, 0.85))
	var inscription := b.sign_label("LADY ISOLDE OF MORVANE", Vector3(0, Y + 1.25, 23.42), 180, GOLD, 30)
	inscription.reparent(isolde)
	b.click_box("book_isolde_portrait", Vector3(0, Y + 2.6, 23.3), Vector3(2.4, 3.4, 0.4))
	b.add_interactable("book_isolde_portrait", "book", "Look at the portrait", Vector3(0, Y + 1.6, 22.6), 2.8, {"book": "isolde_portrait"}, isolde)
	b.light(Vector3(0, Y + 3.4, 21.8), Color(1.0, 0.82, 0.55), 1.2, 5.0, false)
	for x in [-6.0, 6.0]:
		b.chandelier(Vector3(x, Y + 5.6, 16), Y)


# ---------------------------------------------------------------- bedchamber
static func _bedchamber(b: CastleBuilder) -> void:
	b.floor_area(Rect2(-28, 8, 16, 16), ["floor_wood_large_dark"], Y)
	b.wall_line(Vector3(-28, Y, 8), 4, "x", 2, ["wall", "wall_window_open", "wall", "wall"])
	b.wall_line(Vector3(-28, Y, 24), 4, "x", 2, ["wall", "wall_window_open", "wall", "wall"])
	b.wall_line(Vector3(-28, Y, 8), 4, "z", 2)
	for p in [Vector3(-28, Y, 8), Vector3(-28, Y, 24)]:
		b.piece("pillar", p, 0)
		b.piece("pillar", p + Vector3(0, 4, 0), 0)
	# The canopy bed against the south wall: KayKit's decorated bed under a frame of posts, a red canopy and drapes.
	var bed_at := Vector3(-24, Y, 21.9)
	b.piece("bed_decorated", bed_at, 180)
	b.collider(Vector3(-24.55, Y + 0.6, 21.9), Vector3(3.0, 1.2, 3.1))
	var wd := b.mat("canopy_wood", Color(0.26, 0.15, 0.09))
	var cloth := b.mat("canopy_red", Color(0.52, 0.08, 0.10))
	for px in [-24.85, -23.15]:
		for pz in [20.35, 23.4]:
			b.mesh_box(Vector3(0.12, 2.8, 0.12), Vector3(px, Y + 1.4, pz), wd)
	b.mesh_box(Vector3(1.9, 0.08, 3.25), Vector3(-24.0, Y + 2.82, 21.88), cloth)
	b.mesh_box(Vector3(1.94, 0.25, 0.04), Vector3(-24.0, Y + 2.68, 20.3), b.mat("canopy_gold", GOLD, 0.15))
	for px in [-24.9, -23.1]:
		var drape := b.mesh_box(Vector3(0.04, 2.3, 0.7), Vector3(px, Y + 1.6, 20.6), cloth)
		drape.rotation_degrees.y = 8.0 if px < -24 else -8.0
	b.piece("trunk_medium_A", Vector3(-24, Y, 19.7), 0)
	b.collider(Vector3(-24, Y + 0.36, 19.7), Vector3(1.0, 0.72, 0.9))
	b.piece("trunk_large_A", Vector3(-26.6, Y, 10.4), 90)
	b.collider(Vector3(-26.6, Y + 0.5, 10.4), Vector3(1.3, 1.0, 1.5))
	b.mesh_box(Vector3(5.0, 0.03, 3.6), Vector3(-20.5, Y + 0.06, 15.5), b.mat("rug_red", Color(0.42, 0.08, 0.10)))
	# A tall mirror on the west wall.
	var mirror := Node3D.new()
	mirror.name = "Mirror"
	mirror.position = Vector3(-27.45, Y + 2.0, 14.5)
	mirror.rotation_degrees.y = 90
	b.root.add_child(mirror)
	b.mesh_box(Vector3(1.15, 2.1, 0.08), Vector3(0, 0, 0.04), b.mat("frame_gold", GOLD, 0.2, 1.0, 0.35), mirror)
	var glass := StandardMaterial3D.new()
	glass.albedo_color = Color(0.62, 0.68, 0.78)
	glass.metallic = 1.0
	glass.roughness = 0.05
	b.mesh_box(Vector3(0.95, 1.9, 0.02), Vector3(0, 0, 0.09), glass, mirror)
	# Isolde's writing desk (the secret drawer holds her journal), its chair, papers and a candle.
	var desk := b.piece("table_small", Vector3(-15.0, Y, 20.6), 0)
	b.piece("chair", Vector3(-15.0, Y, 19.7), 0)
	var drawer := b.mesh_box(Vector3(0.6, 0.14, 0.06), Vector3(0, 0.78, 0.52), b.mat("drawer_wood", Color(0.32, 0.20, 0.12)), desk)
	b.refs["desk_drawer"] = drawer
	b.mesh_box(Vector3(0.42, 0.01, 0.3), Vector3(-15.1, Y + 1.01, 20.6), b.mat("paper", Color(0.86, 0.82, 0.70)))
	b.piece("candle_lit", Vector3(-14.7, Y + 1.0, 20.85), 0, null, 0.7)
	b.click_box("desk", Vector3(-15.0, Y + 0.5, 20.6), Vector3(1.0, 1.0, 1.0))
	b.add_interactable("desk", "object", "Search the writing desk", Vector3(-15.0, Y + 1.0, 20.6), 2.5, {}, desk)
	b.light(Vector3(-14.7, Y + 2.0, 20.4), Color(1.0, 0.72, 0.42), 1.3, 6.0)
	b.light(Vector3(-23.5, Y + 3.6, 17.5), Color(1.0, 0.70, 0.45), 1.5, 10.0)


# --------------------------------------------------------------- alchemy lab
static func _alchemy_lab(b: CastleBuilder) -> void:
	b.floor_area(Rect2(-32, -20, 16, 20), ["floor_tile_large", "floor_tile_large_rocks"], Y)
	b.wall_line(Vector3(-32, Y, -20), 4, "x", 2, ["wall", "wall_shelves", "wall", "wall_window_open"], 0.0)
	b.wall_line(Vector3(-32, Y, 0), 4, "x", 2, ["wall_shelves", "wall", "wall_window_open", "wall"], 180.0)
	b.wall_line(Vector3(-32, Y, -20), 5, "z", 2, ["wall_shelves", "wall", "wall_shelves", "wall", "wall"], 90.0)
	for p in [Vector3(-32, Y, -20), Vector3(-32, Y, 0)]:
		b.piece("pillar", p, 0)
		b.piece("pillar", p + Vector3(0, 4, 0), 0)
	# The council's apparatus: a long table with glassware and a brass ring holding the dormant Memory Crystal.
	b.piece("table_long", Vector3(-24, Y, -10), 0)
	b.collider(Vector3(-24, Y + 0.5, -10), Vector3(2, 1, 4))
	for p in [Vector3(-24.4, Y + 1.0, -11.4), Vector3(-23.6, Y + 1.0, -8.6)]:
		b.piece("bottle_A_labeled_brown", p, 20)
	b.piece("bottle_C_green", Vector3(-23.5, Y + 1.0, -11.0), 0)
	var brass := b.mat("brass", Color(0.70, 0.52, 0.22), 0.1, 1.0, 0.35)
	for z in [-10.6, -9.4]:
		b.mesh_cyl(0.04, 0.04, 0.9, Vector3(-24, Y + 1.45, z), brass, null, 8)
	var ring := MeshInstance3D.new()
	var tor := TorusMesh.new()
	tor.inner_radius = 0.5
	tor.outer_radius = 0.56
	ring.mesh = tor
	ring.material_override = brass
	ring.position = Vector3(-24, Y + 1.95, -10)
	ring.rotation_degrees = Vector3(0, 90, 90)
	b.root.add_child(ring)
	var crystal := crystal_shape(b, Vector3(-24, Y + 1.95, -10), 0.22, 0.42, b.mat("memory_crystal", Color(0.55, 0.42, 0.85), 0.6, 0.85, 0.15))
	crystal.name = "MemoryCrystal"
	b.refs["crystal"] = crystal
	b.refs["crystal_light"] = b.light(Vector3(-24, Y + 2.3, -10), Color(0.62, 0.45, 1.0), 0.9, 7.0, false)
	# Three vials on a side table: silver, crimson, violet (the notes name the silver one).
	b.piece("table_long", Vector3(-28, Y, -16), 90)
	b.collider(Vector3(-28, Y + 0.5, -16), Vector3(4, 1, 2))
	var vials := {}
	var vial_colors := {"silver": Color(0.80, 0.84, 0.92), "crimson": Color(0.75, 0.06, 0.12), "violet": Color(0.55, 0.20, 0.92)}
	var vx := -29.2
	for v in vial_colors:
		var n := Node3D.new()
		n.name = "Vial_" + v
		n.position = Vector3(vx, Y + 1.0, -16)
		b.root.add_child(n)
		b.mesh_cyl(0.1, 0.12, 0.45, Vector3(0, 0.225, 0), b.mat("vial_glass", Color(0.8, 0.9, 1.0), 0.0, 0.35, 0.05), n, 12)
		b.mesh_cyl(0.09, 0.11, 0.28, Vector3(0, 0.15, 0), b.mat("vial_" + v, vial_colors[v], 0.9, 0.9, 0.2), n, 12)
		b.mesh_cyl(0.05, 0.06, 0.08, Vector3(0, 0.49, 0), b.mat("cork", Color(0.45, 0.32, 0.20)), n, 8)
		b.click_box("vial_" + v, Vector3(vx, Y + 1.3, -16), Vector3(0.5, 0.7, 0.5))
		b.add_interactable("vial_" + v, "object", "Pour the %s reagent" % v, Vector3(vx, Y + 1.2, -16), 2.2, {"vial": v}, n)
		vials[v] = n
		vx += 1.2
	b.refs["vials"] = vials
	# The Alchemist's Notes on a desk; the potion shelf on the north wall.
	var notes_desk := b.piece("table_small", Vector3(-19.5, Y, -16), 0)
	var page := b.mat("paper", Color(0.86, 0.82, 0.70))
	for s in [-1.0, 1.0]:
		var leaf := b.mesh_box(Vector3(0.28, 0.02, 0.38), Vector3(s * 0.14, 1.03, 0), page, notes_desk)
		leaf.rotation_degrees.z = -s * 8.0
	b.piece("candle_lit", Vector3(-19.1, Y + 1.0, -15.7), 0, null, 0.7)
	b.click_box("book_lab_notes", Vector3(-19.5, Y + 0.5, -16), Vector3(1.0, 1.0, 1.0))
	b.add_interactable("book_lab_notes", "book", "Read the notes", Vector3(-19.5, Y + 1.0, -16), 2.4, {"book": "lab_notes"}, notes_desk)
	b.light(Vector3(-19.3, Y + 2.0, -15.4), Color(1.0, 0.72, 0.42), 1.2, 6.0)
	var shelf := b.piece("shelves", Vector3(-22, Y, -19.75), 0)
	for p in [Vector3(-22.6, Y + 0.78, -19.25), Vector3(-21.9, Y + 0.78, -19.3)]:
		b.piece("bottle_A_labeled_brown", p, 0, null, 0.8)
	b.piece("bottle_C_green", Vector3(-22.4, Y + 1.5, -19.25), 0, null, 0.8)
	var potion := Node3D.new()
	potion.name = "ShelfPotion"
	potion.position = Vector3(-21.3, Y + 0.78, -19.25)
	b.root.add_child(potion)
	var red := b.mat("potion_red", Color(0.85, 0.10, 0.12), 1.2, 0.9, 0.2)
	var bulb := MeshInstance3D.new()
	var sph := SphereMesh.new()
	sph.radius = 0.13
	sph.height = 0.26
	bulb.mesh = sph
	bulb.material_override = red
	bulb.position = Vector3(0, 0.13, 0)
	potion.add_child(bulb)
	b.mesh_cyl(0.04, 0.05, 0.14, Vector3(0, 0.3, 0), b.mat("vial_glass", Color(0.8, 0.9, 1.0), 0.0, 0.35, 0.05), potion, 8)
	b.refs["shelf_potion"] = potion
	b.click_box("potion_shelf", Vector3(-22, Y + 1.7, -19.2), Vector3(2.0, 2.0, 0.6))
	b.add_interactable("potion_shelf", "object", "Search the shelf", Vector3(-22, Y + 1.4, -18.8), 2.4, {}, shelf)
	# A cauldron with a faint green glow.
	b.mesh_cyl(0.7, 0.55, 0.8, Vector3(-28.5, Y + 0.4, -5), b.mat("cauldron", Color(0.12, 0.12, 0.13), 0.0, 1.0, 0.5))
	b.mesh_cyl(0.62, 0.62, 0.04, Vector3(-28.5, Y + 0.78, -5), b.mat("brew", Color(0.30, 0.85, 0.40), 1.5, 0.9, 0.1))
	b.collider(Vector3(-28.5, Y + 0.4, -5), Vector3(1.4, 0.8, 1.4))
	b.light(Vector3(-28.5, Y + 1.6, -5), Color(0.50, 0.95, 0.55), 0.8, 5.0)
	b.chandelier(Vector3(-24, Y + 5.6, -4), Y)


# ----------------------------------------------------------- hall of memories
static func _hall_of_memories(b: CastleBuilder) -> void:
	b.floor_area(Rect2(16, -20, 16, 20), ["floor_tile_large"], Y)
	b.wall_line(Vector3(20, Y, -20), 3, "x", 2)
	b.wall_line(Vector3(16, Y, 0), 4, "x", 2, ["wall", "wall_archedwindow_open", "wall_archedwindow_open", "wall"])
	b.wall_line(Vector3(32, Y, -20), 5, "z", 2, ["wall", "wall", "wall_archedwindow_open", "wall", "wall"])
	for p in [Vector3(32, Y, -20), Vector3(32, Y, 0), Vector3(16, Y, 0)]:
		b.piece("pillar", p, 0)
		b.piece("pillar", p + Vector3(0, 4, 0), 0)
	var blue_glass := [Color(0.25, 0.40, 0.95), Color(0.55, 0.30, 0.90), Color(0.95, 0.78, 0.30), Color(0.30, 0.65, 0.95)]
	for x in [22.0, 26.0]:
		b.stained_glass(Vector3(x, Y, 0), 0, blue_glass)
	b.stained_glass(Vector3(32, Y, -10), 90, blue_glass)
	# The memory pedestal: a stone column with a basin of pale light.
	var ped := Node3D.new()
	ped.name = "MemoryPedestal"
	ped.position = Vector3(25, Y, -10)
	b.root.add_child(ped)
	var pstone := b.mat("pedestal_stone", Color(0.46, 0.46, 0.52))
	b.mesh_cyl(0.42, 0.55, 1.0, Vector3(0, 0.5, 0), pstone, ped, 16)
	b.mesh_cyl(0.75, 0.5, 0.2, Vector3(0, 1.1, 0), pstone, ped, 20)
	var basin := b.mesh_cyl(0.64, 0.64, 0.03, Vector3(0, 1.2, 0), b.mat("memory_pool", Color(0.55, 0.80, 1.0), 1.8, 0.85, 0.05), ped, 20)
	b.refs["memory_basin"] = basin
	b.click_box("memory_pedestal", Vector3(25, Y + 0.65, -10), Vector3(1.4, 1.3, 1.4))
	b.add_interactable("memory_pedestal", "object", "Look into the basin", Vector3(25, Y + 1.1, -10), 2.6, {}, ped)
	b.light(Vector3(25, Y + 3.0, -10), Color(0.55, 0.72, 1.0), 1.6, 10.0)
	b.light(Vector3(24, Y + 2.4, -1.4), Color(0.55, 0.45, 1.0), 0.8, 6.0, false)
	# Ghostly blue figures of the night it all went wrong: Corvin, Aldric and Isolde.
	b.refs["ghosts_memory"] = [
		b.ghost("Mage.glb", MAGE_HIDE, Vector3(27.8, Y, -12.6), -50),
		b.ghost("Knight.glb", KNIGHT_HIDE, Vector3(22.0, Y, -13.2), 35),
		b.ghost("Rogue_Hooded.glb", ROGUE_HIDE, Vector3(27.4, Y, -6.6), -130),
	]
	b.chandelier(Vector3(20, Y + 5.6, -16), Y)


# ---------------------------------------------------------------- throne room
static func _throne_room(b: CastleBuilder) -> void:
	b.floor_area(Rect2(-12, -36, 24, 16), ["floor_tile_large", "floor_tile_large_rocks"], Y)
	b.wall_line(Vector3(-12, Y, -36), 6, "x", 2, ["wall", "wall_archedwindow_open", "wall", "wall", "wall_archedwindow_open", "wall"])
	b.wall_line(Vector3(-12, Y, -36), 4, "z", 2, ["wall", "wall_cracked"])
	b.wall_line(Vector3(12, Y, -32), 3, "z", 2)
	b.wall_line(Vector3(-8, Y, -20), 4, "x", 2, ["wall_archedwindow_open"])   # stained glass onto the courtyard
	for p in [Vector3(-12, Y, -36), Vector3(12, Y, -36), Vector3(-12, Y, -20), Vector3(12, Y, -20)]:
		b.piece("pillar", p, 0)
		b.piece("pillar", p + Vector3(0, 4, 0), 0)
	var glass := [Color(0.85, 0.15, 0.12), Color(1.0, 0.75, 0.25), Color(0.60, 0.25, 0.90), Color(1.0, 0.75, 0.25)]
	for x in [-6.0, -2.0, 2.0, 6.0]:
		b.stained_glass(Vector3(x, Y, -20), 0, glass)
	for x in [-6.0, 6.0]:
		b.stained_glass(Vector3(x, Y, -36), 0, glass)
	# The hidden door in the east wall: a wooden door behind a tapestry, swinging into the tower; the tapestry
	# rolls up as it opens (Door.cover).
	var hidden := b.doorway("hidden_door", Vector3(12, Y, -34), -90, "hinged")
	hidden.set_meta("visual", hidden.pivot)
	b.cross("throne_room", "hidden_stair", Vector3(12, Y, -34), "hidden_door")
	var cover := Node3D.new()
	cover.name = "Tapestry"
	cover.position = Vector3(0, 3.75, 0.56)   # door-local: the top of the cloth, on the throne room's face (+Z)
	hidden.add_child(cover)
	b.mesh_box(Vector3(2.7, 3.6, 0.05), Vector3(0, -1.8, 0), b.mat("tapestry", Color(0.46, 0.08, 0.11)), cover)
	var trim := b.mat("canopy_gold", GOLD, 0.15)
	b.mesh_box(Vector3(2.7, 0.14, 0.07), Vector3(0, -0.07, 0), trim, cover)
	b.mesh_box(Vector3(2.7, 0.14, 0.07), Vector3(0, -3.53, 0), trim, cover)
	var emblem := b.mesh_cyl(0.55, 0.55, 0.03, Vector3(0, -1.7, 0.03), trim, cover, 24)
	emblem.rotation_degrees.x = 90
	var rod := b.mesh_cyl(0.05, 0.05, 3.0, Vector3(0, 3.8, 0.56), b.mat("iron", Color(0.16, 0.16, 0.18), 0.0, 1.0, 0.5), hidden, 8)
	rod.rotation_degrees.z = 90
	hidden.cover = cover
	b.refs["hidden_tapestry"] = cover
	b.refs["visual_door_hidden_door"] = cover
	# The dais and the broken throne.
	var dstone := b.mat("dais_stone", Color(0.40, 0.38, 0.43))
	b.mesh_box(Vector3(8, 0.5, 5), Vector3(0, Y + 0.25, -33.5), dstone)
	b.collider(Vector3(0, Y + 0.25, -33.5), Vector3(8, 0.5, 5))
	b.mesh_box(Vector3(6, 0.25, 0.6), Vector3(0, Y + 0.125, -30.7), dstone)
	b.collider(Vector3(0, Y + 0.125, -30.7), Vector3(6, 0.25, 0.6))
	var throne_mat := b.mat("throne", Color(0.30, 0.22, 0.20))
	var gold := b.mat("frame_gold", GOLD, 0.2, 1.0, 0.35)
	b.mesh_box(Vector3(1.5, 0.5, 1.2), Vector3(0, Y + 0.75, -34.6), throne_mat)
	var back := b.mesh_box(Vector3(1.5, 2.6, 0.25), Vector3(0.1, Y + 2.2, -35.15), throne_mat)
	back.rotation_degrees.z = 7.0
	for x in [-0.8, 0.8]:
		b.mesh_box(Vector3(0.2, 0.5, 1.2), Vector3(x, Y + 1.25, -34.6), throne_mat)
	b.mesh_box(Vector3(1.6, 0.12, 0.3), Vector3(0.25, Y + 3.5, -35.15), gold)
	b.mesh_box(Vector3(1.55, 0.08, 1.22), Vector3(0, Y + 1.02, -34.6), b.mat("canopy_red", Color(0.52, 0.08, 0.10)))
	b.piece("rubble_half", Vector3(1.6, Y + 0.5, -33.6), 120, null, 0.4)
	b.collider(Vector3(0, Y + 1.6, -34.8), Vector3(1.8, 2.2, 1.4))
	b.piece("banner_patternB_red", Vector3(0, Y + 3.6, -35.9), 0)
	for z in [-30.0, -24.0]:
		b.piece("banner_patternA_yellow", Vector3(-11.9, Y + 3.4, z), 90)
	# The lectern with the Royal Decree, a scroll with a red seal.
	var lec := b.lectern(Vector3(-7, Y, -31), 90, Color.BLACK, "decree", false)
	var scroll := Node3D.new()
	scroll.name = "Decree"
	scroll.position = Vector3(-7, Y + 1.2, -31)
	b.root.add_child(scroll)
	var parchment := b.mesh_cyl(0.06, 0.06, 0.52, Vector3.ZERO, b.mat("parchment", Color(0.86, 0.78, 0.58)), scroll, 10)
	parchment.rotation_degrees.x = 90
	b.mesh_cyl(0.05, 0.05, 0.02, Vector3(0.07, 0, 0), b.mat("wax_red", Color(0.7, 0.08, 0.08), 0.3), scroll, 10).rotation_degrees.z = 90
	b.refs["decree_scroll"] = scroll
	b.click_box("decree_lectern", Vector3(-7, Y + 0.7, -31), Vector3(0.9, 1.4, 0.9))
	b.add_interactable("decree_lectern", "object", "Take the decree", Vector3(-7, Y + 1.0, -31), 2.4, {}, lec)
	# Two courtiers' ghosts, still waiting for an audience.
	b.refs["ghosts_throne"] = [
		b.ghost("Knight.glb", KNIGHT_HIDE, Vector3(-8.6, Y, -25.4), 120),
		b.ghost("Mage.glb", MAGE_HIDE, Vector3(8.4, Y, -26.0), -115),
	]
	b.light(Vector3(0, Y + 2.4, -21.6), Color(0.95, 0.55, 0.42), 0.9, 8.0, false)
	for x in [-5.0, 5.0]:
		b.chandelier(Vector3(x, Y + 5.6, -27), Y)


# --------------------------------------------------------------------- roofs
static func _roofs(b: CastleBuilder) -> void:
	var st := b.stone()
	var wd := b.wood()
	var dark := Color(0.10, 0.09, 0.11)
	var timber := Color(0.12, 0.08, 0.06)
	for side: float in [-1.0, 1.0]:
		b.ceiling(Rect2(-16, -20, 8, 28) if side < 0 else Rect2(8, -20, 8, 28), "floor_tile_large", dark, Y)
		for z in [-18.0, -10.0, -2.0, 6.0]:
			b.beam(Vector3(16.0 * side, Y, z), Vector3(8.0 * side, Y, z), wd, st)
	b.ceiling(Rect2(-12, 8, 24, 16), "floor_wood_large", timber, Y)
	for x in [-10.0, -2.0, 2.0, 10.0]:
		b.beam(Vector3(x, Y, 8), Vector3(x, Y, 24), wd, st)
	b.ceiling(Rect2(-28, 8, 16, 16), "floor_wood_large", timber, Y)
	for x in [-26.0, -20.0, -14.0]:
		b.beam(Vector3(x, Y, 8), Vector3(x, Y, 24), wd, st)
	b.ceiling(Rect2(-32, -20, 16, 20), "floor_tile_large", dark, Y)
	for z in [-18.0, -14.0, -6.0, -2.0]:
		b.beam(Vector3(-32, Y, z), Vector3(-16, Y, z), wd, st)
	b.ceiling(Rect2(16, -20, 16, 20), "floor_tile_large", dark, Y)
	for z in [-18.0, -2.0]:
		b.beam(Vector3(16, Y, z), Vector3(32, Y, z), wd, st)
	b.ceiling(Rect2(-12, -36, 24, 16), "floor_tile_large", dark, Y)
	for z in [-32.0, -24.0]:
		b.beam(Vector3(-12, Y, z), Vector3(12, Y, z), wd, st)


## A bipyramid crystal (two cones point to point) at `at`: radius r, half-height h.
static func crystal_shape(b: CastleBuilder, at: Vector3, r: float, h: float, material: Material) -> Node3D:
	var n := Node3D.new()
	n.position = at
	b.root.add_child(n)
	b.mesh_cyl(0.0, r, h, Vector3(0, h / 2.0, 0), material, n, 6)
	b.mesh_cyl(r, 0.0, h, Vector3(0, -h / 2.0, 0), material, n, 6)
	return n
