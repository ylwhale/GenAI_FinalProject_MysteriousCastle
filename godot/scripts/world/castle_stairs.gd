class_name CastleStairs
extends RefCounted
## The three stairs between the storeys (LEVEL_DESIGN.md §3):
##   * the Eastern Staircase tower (x 12..28, z 8..24), Level I -> II: a corridor round a solid core, the first
##     flight up the east side, the south corridor at 4.5 m, the second flight up the west side to a landing at
##     9 m over the entrance, where the archway opens onto the east gallery;
##   * the Hidden Staircase tower (x 12..20, z -36..-20), Level II -> III: two 3 m lanes either side of a divider
##     wall, four flights of 4.5 m switching back at landings at 9, 4.5, 0, -4.5 and -9 m;
##   * the chapel stair in the catacombs (z -35.5..-32), Level III -> I, up to the trapdoor in the chapel floor.
## Every flight is a ramp of at most 30 degrees for the body and the navigation mesh: one convex wedge collider
## from the walking surface down to its base, drawn with KayKit stairs pieces whose step line (half a step above
## the treads' inner corners) is that surface.

const MAX_ANGLE := 30.0
const RAIL_H := 1.1        # railing height above the walking surface
const RAILING_H := 1.4     # collider height of a landing's railing (above a jump's reach of the feet)


## One flight from `bottom` to `top` (the centres of the walking surface's ends), `tread` wide, solid down to
## `base`, drawn with `pieces` KayKit stairs pieces (8 steps each). rail_side 1 / -1 adds a railing on the side
## +across / -across of the climb (across = up-direction x climb-direction, horizontal).
static func flight(b: CastleBuilder, flight_name: String, bottom: Vector3, top: Vector3, tread: float, base: float, pieces: int, rail_side: int = 0) -> void:
	var flat := Vector3(top.x - bottom.x, 0, top.z - bottom.z)
	var run := flat.length()
	var d := flat / run
	var rise := top.y - bottom.y
	var angle := rad_to_deg(atan2(rise, run))
	assert(angle <= MAX_ANGLE + 0.01, "stair %s is %.1f degrees" % [flight_name, angle])
	var across := Vector3(-d.z, 0, d.x)
	var half := tread / 2.0
	var pts := PackedVector3Array()
	for s in [-1.0, 1.0]:
		var o: Vector3 = across * half * s
		pts.append(bottom + o)
		pts.append(top + o)
		pts.append(Vector3(top.x, base, top.z) + o)
		if bottom.y - base > 0.01:
			pts.append(Vector3(bottom.x, base, bottom.z) + o)
	var body := StaticBody3D.new()
	body.name = "Stair_" + flight_name
	body.collision_layer = 1
	var cs := CollisionShape3D.new()
	var shape := ConvexPolygonShape3D.new()
	shape.points = pts
	cs.shape = shape
	body.add_child(cs)
	b.root.add_child(body)
	# Steps: the inner corners of the treads lie half a step below the walking surface, so the pieces start
	# half a step up the flight.
	var g := run / (pieces * 8)
	var piece_run := run / pieces
	var piece_rise := rise / pieces
	var yaw := rad_to_deg(atan2(-d.x, -d.z))   # the pieces climb towards their local -Z
	var sx := tread / 3.5                      # stairs.glb: 3.5 m tread between 0.75 m stringers
	var vis_bottom := Vector3(bottom.x, bottom.y, bottom.z) + d * (g / 2.0)
	for k in pieces:
		var origin := vis_bottom + d * piece_run * (k + 1) + Vector3(0, piece_rise * k, 0)
		var inst := b.piece("stairs", origin, yaw)
		inst.scale = Vector3(sx, piece_rise / 4.0, piece_run / 4.0)
		var fill_top := bottom.y + piece_rise * k
		if fill_top - base > 0.01:  # masonry under the piece, down to the base
			var box := b._solid_box(Vector3(5.0 * sx - 0.02, fill_top - base, piece_run), b.stone(), CastleBuilder.UV_STONE)
			box.position = vis_bottom + d * piece_run * (k + 0.5)
			box.position.y = (fill_top + base) / 2.0
			box.rotation.y = deg_to_rad(yaw)
			b.root.add_child(box)
	if rail_side != 0:  # the open side's stringer is a railing: a collider along the slope
		# A prism with vertical ends (a box tilted along the slope would overhang the foot of the flight, where a
		# body walking round it on a navigation path catches on the overhang), RAIL_H above the walking surface
		# and no higher than the floor the flight climbs to (it does not stick up through that floor).
		var rail_pts := PackedVector3Array()
		var cap := (rise - RAIL_H) / rise   # where the rail's top reaches the upper floor (fraction of the flight)
		for off in [half, half + 0.75 * sx]:
			var o: Vector3 = across * off * rail_side
			rail_pts.append(bottom + o + Vector3(0, -0.3, 0))
			rail_pts.append(bottom + o + Vector3(0, RAIL_H, 0))
			if cap > 0.0:
				rail_pts.append(bottom.lerp(top, cap) + o + Vector3(0, RAIL_H, 0))
			rail_pts.append(top + o + Vector3(0, -0.3, 0))
			rail_pts.append(top + o + Vector3(0, 0.0 if cap > 0.0 else RAIL_H, 0))
		var rail := StaticBody3D.new()
		rail.name = "Railing_" + flight_name
		rail.collision_layer = 1
		var rs := CollisionShape3D.new()
		var prism := ConvexPolygonShape3D.new()
		prism.points = rail_pts
		rs.shape = prism
		rail.add_child(rs)
		b.root.add_child(rail)
	b.ramps.append({"name": flight_name, "bottom": bottom, "top": top, "width": tread, "angle": angle})


## A landing (or a solid block) with its walking surface at top_y over rect: a collider from bottom_y to top_y,
## a stone body and floor tiles fitted to the rectangle.
static func landing(b: CastleBuilder, rect: Rect2, top_y: float, bottom_y: float, tile: String = "floor_tile_large") -> void:
	var c := Vector3(rect.get_center().x, (top_y + bottom_y) / 2.0, rect.get_center().y)
	var size := Vector3(rect.size.x, top_y - bottom_y, rect.size.y)
	b.collider(c, size)
	var box := b._solid_box(size - Vector3(0.02, 0.06, 0.02), b.stone(), CastleBuilder.UV_STONE_DARK)
	box.position = c - Vector3(0, 0.03, 0)
	b.root.add_child(box)
	if rect.size.x < 1.0 or rect.size.y < 1.0:
		return
	var cols := maxi(1, roundi(rect.size.x / 4.0))
	var rows := maxi(1, roundi(rect.size.y / 4.0))
	var cell := Vector2(rect.size.x / cols, rect.size.y / rows)
	for cx in cols:
		for rz in rows:
			var t := b.piece(tile, Vector3(rect.position.x + cell.x * (cx + 0.5), top_y, rect.position.y + cell.y * (rz + 0.5)), 0)
			t.scale = Vector3(cell.x / 4.0, 1.0, cell.y / 4.0)


## A balustrade along the edge of a landing from a to c (on its floor): KayKit barrier pieces fitted to the
## length and a collider of RAILING_H.
static func railing(b: CastleBuilder, a: Vector3, c: Vector3) -> void:
	var along_x := absf(c.x - a.x) > absf(c.z - a.z)
	var length := absf(c.x - a.x) if along_x else absf(c.z - a.z)
	var n := maxi(1, roundi(length / 4.0))
	var dir := (c - a).normalized()
	for i in n:
		var p := b.piece("barrier", a + dir * length * (i + 0.5) / n, 0.0 if along_x else 90.0)
		p.scale = Vector3(length / n / 4.0, 1.0, 1.0)
	var mid := (a + c) / 2.0 + Vector3(0, RAILING_H / 2.0, 0)
	b.collider(mid, Vector3(length, RAILING_H, 0.5) if along_x else Vector3(0.5, RAILING_H, length))


# ------------------------------------------------------------ eastern stair
static func east_stair(b: CastleBuilder) -> void:
	b.floor_area(Rect2(12, 8, 16, 16), ["floor_tile_large", "floor_tile_large_rocks"])
	# Outer walls through both storeys. The west wall is the gate's (Level I) and the royal hall's (Level II); the
	# north wall's slot x 12..16 is the sun seal below and the gallery's archway above.
	b.storey_walls(Vector3(16, 0, 8), 3, "x", [1, 2], ["wall", "wall_window_open", "wall"])
	b.storey_walls(Vector3(12, 0, 24), 4, "x", [1, 2], ["wall", "wall", "wall_window_open", "wall"])
	b.storey_walls(Vector3(28, 0, 8), 4, "z", [1, 2], ["wall", "wall_cracked", "wall_window_open", "wall"])
	b.band(Vector3(12, 8, 8), Vector3(16, 8, 8))
	b.band(Vector3(12, 8, 8), Vector3(12, 8, 24))
	# The solid core (x 16..24, z 12..20) the stair winds round, and the wall between the entrance and the fill
	# under the second flight.
	b.storey_walls(Vector3(16, 0, 12), 2, "x", [1, 2])
	b.storey_walls(Vector3(16, 0, 20), 2, "x", [1, 2])
	b.storey_walls(Vector3(16, 0, 12), 2, "z", [1, 2])
	b.storey_walls(Vector3(24, 0, 12), 2, "z", [1, 2])
	b.collider(Vector3(20, 8.5, 16), Vector3(7, 17, 7))
	for p in [Vector3(16, 0, 12), Vector3(24, 0, 12), Vector3(16, 0, 20), Vector3(24, 0, 20)]:
		corner_post(b, p, 17.0)
	b.wall_line(Vector3(12, 0, 12), 1, "x", 2)
	flight(b, "east_lower", Vector3(26, 0, 11.5), Vector3(26, 4.5, 20.5), 3.0, 0.0, 2)
	flight(b, "east_upper", Vector3(14, 4.5, 20.5), Vector3(14, 9, 11.5), 3.0, 0.0, 2)
	landing(b, Rect2(24, 20.5, 4, 3.5), 4.5, 0.0)    # south-east corner (top of the first flight)
	landing(b, Rect2(16, 20.5, 8, 3.5), 4.5, 0.0)    # south corridor
	landing(b, Rect2(12, 20.0, 4, 4.0), 4.5, 0.0)    # south-west corner, under the foot of the second flight
	landing(b, Rect2(12, 8, 4, 3.5), 9.0, 8.0)       # upper landing over the entrance, at the gallery archway
	railing(b, Vector3(16, 9, 8.5), Vector3(16, 9, 11.5))
	b.torch(Vector3(27.4, 2.6, 10), -90, 2.4, 8.0)
	b.torch(Vector3(20, 7.1, 23.4), 180, 2.4, 8.0)
	b.torch(Vector3(12.6, 11.6, 9.8), 90, 2.4, 8.0)
	b.ceiling(Rect2(12, 8, 16, 16), "floor_tile_large", Color(0.10, 0.10, 0.13), 9.0)


## A 1 m square corner post (a KayKit pillar scaled to the wall's thickness) closing the notch where two walls meet.
static func corner_post(b: CastleBuilder, at: Vector3, top: float) -> void:
	var y := at.y
	while y < top - 0.01:
		var p := b.piece("pillar", Vector3(at.x, y, at.z), 0)
		var h := minf(4.0, top - y)
		p.scale = Vector3(0.667, h / 4.0, 0.667)
		y += 4.0


# ------------------------------------------------------------- hidden stair
static func hidden_stair(b: CastleBuilder) -> void:
	b.floor_area(Rect2(12, -36, 8, 16), ["floor_tile_large_rocks", "floor_tile_large"], -9.0)
	# Walls through all three storeys. The west wall is the catacombs', the chapel's and the throne room's (with
	# the hidden door); the south wall's slot x 12..16 on Level I is the courtyard's north wall.
	b.storey_walls(Vector3(12, 0, -36), 2, "x", [3, 1, 2])
	b.storey_walls(Vector3(20, 0, -36), 4, "z", [3, 1, 2], ["wall", "wall_cracked"])
	b.storey_walls(Vector3(16, 0, -20), 1, "x", [3, 1, 2])
	b.storey_walls(Vector3(12, 0, -20), 1, "x", [3, 2])
	for y in [-1.0, 8.0]:
		b.band(Vector3(12, y, -20), Vector3(16, y, -20))
		b.band(Vector3(12, y, -36), Vector3(12, y, -20))
	b.storey_walls(Vector3(16, 0, -32), 2, "z", [3, 1, 2], ["wall_cracked", "wall"])   # the divider between the lanes
	# Lane A (x 12.5..15.5) and lane B (x 16.5..19.5); landings at the north (z -36..-32) and south (-24..-20) ends.
	landing(b, Rect2(12, -36, 4, 4), 9.0, 8.0)        # behind the hidden door (lane A)
	landing(b, Rect2(12, -24, 8, 4), 4.5, 3.5)
	landing(b, Rect2(12, -24.5, 4, 0.5), 4.5, 3.5)    # under the foot of flight 1
	landing(b, Rect2(12, -36, 8, 4), 0.0, -1.0)
	landing(b, Rect2(16, -32, 4, 0.5), 0.0, -1.0)     # under the foot of flight 2
	landing(b, Rect2(12, -24, 8, 4), -4.5, -9.0)
	landing(b, Rect2(12, -24.5, 4, 0.5), -4.5, -9.0)  # under the foot of flight 3
	flight(b, "hidden_1", Vector3(14, 4.5, -24), Vector3(14, 9, -32), 3.0, 4.5, 2)
	flight(b, "hidden_2", Vector3(18, 0, -32), Vector3(18, 4.5, -24), 3.0, 0.0, 2)
	flight(b, "hidden_3", Vector3(14, -4.5, -24), Vector3(14, 0, -32), 3.0, -9.0, 2)
	flight(b, "hidden_4", Vector3(18, -9, -32), Vector3(18, -4.5, -24), 3.0, -9.0, 2)
	railing(b, Vector3(16, 9, -35.5), Vector3(16, 9, -32))
	var warm := Color(1.0, 0.70, 0.42)
	for p in [Vector3(13.0, 9, -35.0), Vector3(19.0, 4.5, -20.9), Vector3(19.0, 0, -35.0), Vector3(13.0, -4.5, -20.9), Vector3(19.0, -9, -35.0)]:
		b.piece("candle_thin_lit", p, 0)
	b.light(Vector3(14, 11.0, -34.6), warm, 1.2, 7.0)
	b.light(Vector3(16, 6.6, -22), warm, 1.0, 9.0)
	b.light(Vector3(16, -2.4, -22), warm, 0.9, 9.0)
	b.light(Vector3(17, -6.8, -34.6), Color(0.62, 0.45, 1.0), 1.2, 8.0)
	b.ceiling(Rect2(12, -36, 8, 16), "floor_tile_large", Color(0.08, 0.08, 0.10), 9.0)


# ------------------------------------------------------------- chapel stair
## From the catacombs' floor at x = -8 up along the north wall to the chapel's floor at x = 8, under the dais and
## the trapdoor; a railing on its open south side; the lever that opens the trapdoor at its foot.
static func chapel_stair(b: CastleBuilder) -> void:
	flight(b, "chapel", Vector3(-8, -9, -33.75), Vector3(8, 0, -33.75), 3.5, -9.0, 4, 1)
	b.band(Vector3(0, -1, -36), Vector3(8, -1, -36))   # between the catacombs' and the chapel's north walls
	for spec in [[Vector3(0, -0.5, -34), Vector3(0.2, 1, 4)], [Vector3(8.1, -0.5, -34), Vector3(0.2, 1, 4)],
			[Vector3(4, -0.5, -31.85), Vector3(8, 1, 0.2)]]:   # the edges of the opening in the floor slab
		var lining := b._solid_box(spec[1], b.stone(), CastleBuilder.UV_STONE_DARK)
		lining.position = spec[0]
		b.root.add_child(lining)
	# A stone kerb on the chapel floor along the hatch's south edge, over the top of the flight's stringer (which
	# rises 0.6 m above the floor there): seen and solid, instead of a railing poking through the floor.
	var kerb := b._solid_box(Vector3(4.35, 0.72, 0.83), b.stone(), CastleBuilder.UV_STONE_DARK)
	kerb.position = Vector3(6.175, 0.36, -31.615)
	b.root.add_child(kerb)
	b.collider(kerb.position, Vector3(4.35, 0.72, 0.83))
	var iron := b.mat("iron", Color(0.16, 0.16, 0.18), 0.0, 1.0, 0.5)
	var lever := Node3D.new()
	lever.name = "TrapdoorLever"
	lever.position = Vector3(-10, -9, -35.45)
	b.root.add_child(lever)
	b.mesh_box(Vector3(0.6, 0.9, 0.12), Vector3(0, 1.3, 0.06), iron, lever)
	var handle := Node3D.new()
	handle.name = "Handle"
	handle.position = Vector3(0, 1.3, 0.16)
	lever.add_child(handle)
	b.mesh_box(Vector3(0.08, 0.7, 0.08), Vector3(0, 0.35, 0), b.mat("lever_wood", Color(0.30, 0.19, 0.11)), handle)
	b.mesh_cyl(0.07, 0.07, 0.12, Vector3(0, 0.72, 0), iron, handle)
	handle.rotation_degrees.x = 35.0   # up; the game swings it down (to -35) when the trapdoor opens
	b.refs["trapdoor_lever_handle"] = handle
	b.click_box("trapdoor_lever", Vector3(-10, -7.7, -35.2), Vector3(0.8, 1.2, 0.6))
	b.add_interactable("trapdoor_lever", "door", "Pull the lever", Vector3(-10, -7.8, -34.8), 2.6, {"door": "chapel_trapdoor"}, lever)
	b.light(Vector3(-10, -6.6, -34.0), Color(0.62, 0.48, 1.0), 1.0, 6.0)
	b.torch(Vector3(-1, -3.0, -35.4), 0, 1.8, 7.0)   # half-way up, on the north wall: the flight is not climbed in the dark
	var trap: Door = b.refs.get("door_chapel_trapdoor")
	if trap:  # seen from below too: lit by the catacombs' lights
		b.set_layers(trap, CastleBuilder.LEVEL_LAYERS[1] | CastleBuilder.LEVEL_LAYERS[3])
