class_name LevelThree
extends RefCounted
## Level III, "The Heart of Darkness" (floor -9), under the chapel, the courtyard and the gate (LEVEL_DESIGN.md):
##   Catacombs [-12..12] x [-36..-20] (the chapel stair along its north wall, the hidden stair's door in its east wall)
##   Chamber of Lost Souls [-16..0] x [-20..-4] | Hall of Guardians [0..16] x [-20..-4]
##   Corvin's Prison (crypt) [-8..8] x [-4..12] (prison gate at x 4..8 in its north wall)
##   Heart of Dawn Chamber [-8..8] x [12..24] (heart door in the prison's south wall)
## Dark stone, violet and cold blue light, crystals, floor runes, the ritual circle and the Heart. Built by
## CastleBuilder.build() under the "Level3" node (its render layer and light mask).

const Y := -9.0
const VIOLET := Color(0.60, 0.34, 1.0)
const COLD := Color(0.45, 0.62, 1.0)
const WARM := Color(1.0, 0.66, 0.38)
const SEAL_COLORS := {"truth": Color(1.0, 0.84, 0.45), "courage": Color(1.0, 0.42, 0.25), "mercy": Color(0.45, 0.95, 0.80)}
const BARBARIAN_HIDE := ["1H_Axe_Offhand", "Barbarian_Round_Shield", "1H_Axe", "2H_Axe", "Mug"]
const MAGE_HIDE := ["Spellbook_open", "Spellbook", "1H_Wand", "2H_Staff"]
const ROGUE_HIDE := ["1H_Crossbow", "2H_Crossbow", "Throwable", "Knife_Offhand", "Knife"]


static func build(b: CastleBuilder) -> void:
	b.refs["seals"] = {}
	_catacombs(b)
	_lost_souls(b)
	_guardians_hall(b)
	_crypt(b)
	_heart_chamber(b)
	_roofs(b)


# ----------------------------------------------------------------- helpers
## A chest tomb with its foot centre at `at`, the long side along X (rot 0) or Z (rot 90).
static func tomb(b: CastleBuilder, at: Vector3, rot_deg: float, candles: bool = true) -> Node3D:
	var n := Node3D.new()
	n.name = "Tomb"
	n.position = at
	n.rotation_degrees.y = rot_deg
	b.root.add_child(n)
	b.mesh_box(Vector3(2.4, 0.9, 1.2), Vector3(0, 0.45, 0), b.mat("tomb", Color(0.25, 0.24, 0.28)), n)
	b.mesh_box(Vector3(2.5, 0.15, 1.3), Vector3(0, 0.95, 0), b.mat("tomb_lid", Color(0.32, 0.30, 0.35)), n)
	b.collider(at + Vector3(0, 0.5, 0), Vector3(2.5, 1.0, 1.3), null, rot_deg)
	if candles:
		b.piece("candle_triple", Vector3(0.85, 1.02, 0), 0, n)
	return n


## A seal altar (truth, courage, mercy): a stone plinth carrying a standing disc with the seal's sigil. The sigil
## and its light are dark until the seal is activated; the game shows refs["seals"][id]["glow"] and ["light"].
static func seal_altar(b: CastleBuilder, seal_id: String, at: Vector3, yaw_deg: float, title: String) -> void:
	var color: Color = SEAL_COLORS[seal_id]
	var n := Node3D.new()
	n.name = "Seal_" + seal_id
	n.position = at
	n.rotation_degrees.y = yaw_deg
	b.root.add_child(n)
	var st := b.mat("seal_altar_stone", Color(0.34, 0.33, 0.38))
	b.mesh_box(Vector3(1.7, 0.3, 1.7), Vector3(0, 0.15, 0), st, n)
	b.mesh_box(Vector3(1.1, 0.9, 1.1), Vector3(0, 0.75, 0), st, n)
	var disc := b.mesh_cyl(0.78, 0.78, 0.2, Vector3(0, 2.0, 0), st, n, 24)
	disc.rotation_degrees.x = 90
	var dark := b.mat("seal_dark", Color(0.13, 0.12, 0.17))
	for z in [-0.11, 0.11]:
		var face := b.mesh_cyl(0.5, 0.5, 0.02, Vector3(0, 2.0, z), dark, n, 20)
		face.rotation_degrees.x = 90
	var glow := Node3D.new()
	glow.name = "Glow"
	n.add_child(glow)
	var lit := b.mat("seal_" + seal_id, color, 4.0)
	for z in [-0.125, 0.125]:
		var sigil := b.mesh_cyl(0.46, 0.46, 0.02, Vector3(0, 2.0, z), lit, glow, 20)
		sigil.rotation_degrees.x = 90
	var ring := MeshInstance3D.new()
	var tor := TorusMesh.new()
	tor.inner_radius = 0.74
	tor.outer_radius = 0.84
	ring.mesh = tor
	ring.material_override = lit
	ring.position = Vector3(0, 2.0, 0)
	ring.rotation_degrees.x = 90
	glow.add_child(ring)
	glow.visible = false
	var l := OmniLight3D.new()
	l.name = "SealLight"
	l.light_color = color
	l.light_energy = 2.6
	l.omni_range = 8.0
	l.omni_attenuation = 1.4
	l.position = Vector3(0, 2.2, 0.9)
	l.visible = false
	n.add_child(l)
	var word := b.sign_label(title, Vector3(0, 0.75, 0.57), 0, color.darkened(0.35), 30)
	word.reparent(n, false)
	word.position = Vector3(0, 0.75, 0.57)
	word.rotation_degrees = Vector3.ZERO
	b.click_box("seal_" + seal_id, at + Vector3(0, 1.3, 0), Vector3(1.6, 2.6, 1.6), yaw_deg)
	b.add_interactable("seal_" + seal_id, "object", "Touch the Seal of %s" % title.capitalize(), at + Vector3(0, 1.2, 0), 2.7, {"seal": seal_id}, n)
	b.refs["seals"][seal_id] = {"node": n, "glow": glow, "light": l}


## A cluster of glowing violet crystals (procedural bipyramids) standing on the floor at `at`, with a collider.
static func crystals(b: CastleBuilder, at: Vector3, scale_f: float = 1.0, color: Color = VIOLET) -> Node3D:
	var n := Node3D.new()
	n.name = "Crystals"
	n.position = at
	b.root.add_child(n)
	var m := b.mat("crystal_" + color.to_html(false), color, 2.2, 0.88, 0.15)
	var parts := [[Vector3(0, 0.55, 0), 0.20, 0.55, Vector3(0, 0, 8)], [Vector3(0.32, 0.38, 0.12), 0.14, 0.38, Vector3(10, 0, -24)],
		[Vector3(-0.26, 0.32, 0.2), 0.13, 0.32, Vector3(-14, 0, 20)], [Vector3(0.05, 0.28, -0.3), 0.12, 0.28, Vector3(18, 0, 6)]]
	for p in parts:
		var c := LevelTwo.crystal_shape(b, Vector3.ZERO, float(p[1]) * scale_f, float(p[2]) * scale_f, m)
		c.reparent(n, false)
		c.position = (p[0] as Vector3) * scale_f
		c.rotation_degrees = p[3]
		for mi in c.find_children("*", "MeshInstance3D", true, false):
			(mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	b.collider(at + Vector3(0, 0.6 * scale_f, 0), Vector3(0.9, 1.2, 0.9) * scale_f)
	return n


## A ring of glowing runes flat on the floor at `at` (radius r), returned as one node.
static func rune_ring(b: CastleBuilder, at: Vector3, radii: Array, color: Color, glyphs: int = 8) -> Node3D:
	var n := Node3D.new()
	n.name = "Runes"
	n.position = at + Vector3(0, 0.06, 0)
	b.root.add_child(n)
	var m := b.mat("runes_" + color.to_html(false), color, 2.5, 0.85)
	for r: float in radii:
		var ring := MeshInstance3D.new()
		var torus := TorusMesh.new()
		torus.inner_radius = r - 0.08
		torus.outer_radius = r
		torus.rings = 48
		ring.mesh = torus
		ring.material_override = m
		ring.scale = Vector3(1, 0.15, 1)
		ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		n.add_child(ring)
	if radii.size() >= 2:
		var mid := (float(radii[0]) + float(radii[1])) / 2.0
		for i in glyphs:
			var t := TAU * i / glyphs
			var g := b.mesh_box(Vector3(0.36, 0.02, 0.12), Vector3(cos(t) * mid, 0.0, sin(t) * mid), m, n)
			g.rotation.y = -t + (0.6 if i % 2 == 0 else -0.4)
			g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return n


## Rising motes of light (souls, the Heart): a small particle system at `at`.
static func motes(b: CastleBuilder, at: Vector3, color: Color, amount: int = 14, radius: float = 0.5) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.name = "Motes"
	p.amount = amount
	p.lifetime = 3.0
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = radius
	p.direction = Vector3.UP
	p.spread = 15
	p.initial_velocity_min = 0.25
	p.initial_velocity_max = 0.5
	p.gravity = Vector3(0, 0.1, 0)
	p.scale_amount_min = 0.5
	p.scale_amount_max = 1.0
	var qm := QuadMesh.new()
	qm.size = Vector2(0.08, 0.08)
	var sm := StandardMaterial3D.new()
	sm.albedo_color = Color(color.r, color.g, color.b, 0.85)
	sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	sm.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	sm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sm.emission_enabled = true
	sm.emission = color
	qm.material = sm
	p.mesh = qm
	p.position = at
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	b.root.add_child(p)
	return p


## A straight glowing chain of violet light from a to c (a thin emissive cylinder).
static func light_chain(b: CastleBuilder, a: Vector3, c: Vector3, parent: Node3D) -> void:
	var d := c - a
	var mi := b.mesh_cyl(0.035, 0.035, d.length(), Vector3.ZERO, b.mat("chain_light", VIOLET, 3.0, 0.8), parent, 6)
	mi.transform = Transform3D(Basis(Quaternion(Vector3.UP, d.normalized())), (a + c) / 2.0)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for i in int(d.length() / 0.45):  # links
		var link := MeshInstance3D.new()
		var tor := TorusMesh.new()
		tor.inner_radius = 0.05
		tor.outer_radius = 0.09
		tor.rings = 8
		tor.ring_segments = 6
		link.mesh = tor
		link.material_override = b.mat("chain_light", VIOLET, 3.0, 0.8)
		var basis := Basis(Quaternion(Vector3.UP, d.normalized())) * Basis(Vector3.UP, PI / 2.0 * (i % 2))
		link.transform = Transform3D(basis * Basis(Vector3.RIGHT, PI / 2.0), a + d.normalized() * (0.25 + 0.45 * i))
		link.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(link)


static func corner_pillars(b: CastleBuilder, points: Array) -> void:
	for p: Vector3 in points:
		b.piece("pillar", p, 0)
		b.piece("pillar", p + Vector3(0, 4, 0), 0)


# --------------------------------------------------------------- catacombs
static func _catacombs(b: CastleBuilder) -> void:
	b.floor_area(Rect2(-12, -36, 24, 16), ["floor_tile_large", "floor_tile_large_rocks", "floor_dirt_large_rocky", "floor_tile_large"], Y)
	b.wall_line(Vector3(-12, Y, -36), 6, "x", 2, ["wall", "wall_cracked", "wall"])   # behind the chapel stair
	b.wall_line(Vector3(-12, Y, -36), 4, "z", 2, ["wall", "wall_arched", "wall_arched", "wall_arched"])   # burial niches
	# East wall: the archway into the hidden stair's foot (x 12..20) at its north end.
	b.archway(Vector3(12, Y, -34), 90)
	b.cross("catacombs", "hidden_stair", Vector3(12, Y, -34))
	b.wall_line(Vector3(12, Y, -32), 3, "z", 2, ["wall_arched", "wall_arched", "wall"])
	# South wall: archways into the Chamber of Lost Souls (x -8..-4) and the Hall of Guardians (x 4..8).
	b.wall_line(Vector3(-12, Y, -20), 1, "x", 2)
	b.archway(Vector3(-6, Y, -20), 0)
	b.cross("catacombs", "lost_souls", Vector3(-6, Y, -20))
	b.wall_line(Vector3(-4, Y, -20), 2, "x", 2, ["wall_cracked", "wall"])
	b.archway(Vector3(6, Y, -20), 0)
	b.cross("catacombs", "guardians_hall", Vector3(6, Y, -20))
	b.wall_line(Vector3(8, Y, -20), 1, "x", 2)
	corner_pillars(b, [Vector3(-12, Y, -36), Vector3(12, Y, -36), Vector3(-12, Y, -20), Vector3(12, Y, -20)])
	# Tombs in the niches of the west and east walls and one between the south archways.
	for z in [-30.0, -26.0, -22.0]:
		tomb(b, Vector3(-10.4, Y, z), 90)
	for z in [-27.0, -23.0]:
		tomb(b, Vector3(10.4, Y, z), 90)
	tomb(b, Vector3(0, Y, -21.3), 0, false)
	for p in [Vector3(-2.2, Y, -21.0), Vector3(2.2, Y, -21.0)]:
		b.piece("candle_thin_lit", p, 0)
	# The Seal of Truth on its altar in the middle of the vault, inside a ring of pale runes.
	seal_altar(b, "truth", Vector3(0, Y, -26.5), 0.0, "TRUTH")
	b.refs["catacomb_runes"] = rune_ring(b, Vector3(0, Y, -26.5), [2.4, 1.8], Color(0.85, 0.75, 0.45))
	crystals(b, Vector3(-10.6, Y, -21.0), 0.9)
	crystals(b, Vector3(8.9, Y, -21.2), 0.8, COLD)
	b.piece("rubble_half", Vector3(-7.5, Y, -30.6), 30, null, 0.5)
	b.light(Vector3(0, Y + 3.4, -26.5), Color(0.75, 0.62, 1.0), 1.6, 10.0, false)
	b.light(Vector3(-8.5, Y + 2.4, -24.5), COLD, 1.2, 8.0, false)
	b.light(Vector3(8.5, Y + 2.2, -24.5), WARM, 1.0, 7.0)
	b.sign_label("CATACOMBS", Vector3(0, Y + 3.55, -20.6), 180, UITheme.GOLD, 40)


# ------------------------------------------------------------- lost souls
static func _lost_souls(b: CastleBuilder) -> void:
	b.floor_area(Rect2(-16, -20, 16, 16), ["floor_tile_large", "floor_dirt_large", "floor_tile_large_rocks"], Y)
	b.wall_line(Vector3(-16, Y, -20), 1, "x", 2)                      # x -16..-12 (the catacombs' wall goes on)
	b.wall_line(Vector3(-16, Y, -20), 4, "z", 2, ["wall_arched", "wall", "wall_arched", "wall"])
	b.wall_line(Vector3(-16, Y, -4), 4, "x", 2, ["wall", "wall_cracked"])  # x -8..0 is also the prison's wall
	b.wall_line(Vector3(0, Y, -20), 4, "z", 2, ["wall", "wall_cracked", "wall"])  # shared with the Hall of Guardians
	corner_pillars(b, [Vector3(-16, Y, -20), Vector3(-16, Y, -4), Vector3(0, Y, -20), Vector3(0, Y, -4)])
	# Three tombs along the west wall, and over each a soul: Bran the mason, Maelis the healer, Edwin the page.
	var souls := [["Barbarian.glb", BARBARIAN_HIDE, -16.0, 0.78], ["Mage.glb", MAGE_HIDE, -12.0, 0.8], ["Rogue_Hooded.glb", ROGUE_HIDE, -8.0, 0.66]]
	var ghosts: Array = []
	for s in souls:
		var z: float = s[2]
		tomb(b, Vector3(-14.4, Y, z), 90)
		var g := b.ghost(s[0], s[1], Vector3(-12.7, Y + 0.25, z), 90.0, s[3])
		ghosts.append(g)
		motes(b, Vector3(-13.4, Y + 0.8, z), Color(0.6, 0.8, 1.0), 10, 0.6)
	b.refs["ghosts_souls"] = ghosts
	# The remembrance altar: a low stone table with three candles that are lit when the souls are remembered.
	var altar := Node3D.new()
	altar.name = "RemembranceAltar"
	altar.position = Vector3(-7.0, Y, -12.0)
	b.root.add_child(altar)
	var st := b.mat("altar_stone", Color(0.48, 0.46, 0.50))
	b.mesh_box(Vector3(1.0, 0.9, 2.6), Vector3(0, 0.45, 0), st, altar)
	b.mesh_box(Vector3(1.15, 0.08, 2.75), Vector3(0, 0.94, 0), b.mat("tomb_lid", Color(0.32, 0.30, 0.35)), altar)
	var wax := b.mat("wax", Color(0.88, 0.84, 0.74))
	var flames: Array = []
	for z in [-0.8, 0.0, 0.8]:
		b.mesh_cyl(0.06, 0.06, 0.32, Vector3(0, 1.14, z), wax, altar, 8)
		var fl := b.mesh_cyl(0.0, 0.05, 0.14, Vector3(0, 1.37, z), b.mat("altar_flame", Color(1.0, 0.78, 0.40), 6.0, 0.9), altar, 8)
		fl.visible = false
		flames.append(fl)
	var al := OmniLight3D.new()
	al.name = "AltarLight"
	al.light_color = Color(1.0, 0.78, 0.48)
	al.light_energy = 1.6
	al.omni_range = 6.0
	al.position = Vector3(0, 1.9, 0)
	al.visible = false
	altar.add_child(al)
	b.refs["altar_flames"] = flames
	b.refs["altar_light"] = al
	b.click_box("remembrance_altar", Vector3(-7.0, Y + 0.5, -12.0), Vector3(1.2, 1.0, 2.8))
	b.add_interactable("remembrance_altar", "object", "Kneel at the altar", Vector3(-7.0, Y + 1.0, -12.0), 2.6, {}, altar)
	seal_altar(b, "mercy", Vector3(-3.5, Y, -7.2), 180.0, "MERCY")
	crystals(b, Vector3(-14.8, Y, -5.3), 0.9, COLD)
	b.light(Vector3(-11.5, Y + 2.8, -12.0), COLD, 1.6, 10.0, false)
	b.light(Vector3(-4.0, Y + 3.0, -10.0), VIOLET, 1.1, 8.0)
	b.sign_label("LOST SOULS", Vector3(-6, Y + 3.55, -19.4), 0, UITheme.GOLD, 36)


# -------------------------------------------------------- hall of guardians
static func _guardians_hall(b: CastleBuilder) -> void:
	b.floor_area(Rect2(0, -20, 16, 16), ["floor_tile_large", "floor_tile_large_rocks"], Y)
	b.wall_line(Vector3(16, Y, -20), 4, "z", 2, ["wall", "wall_pillar", "wall"])
	# South wall: the prison gate (x 4..8) into Corvin's Prison. x 12..16 of the north wall is the hidden stair's.
	b.wall_line(Vector3(0, Y, -4), 1, "x", 2)
	var gate := b.doorway("prison_gate", Vector3(6, Y, -4), 0, "portcullis")
	b.portcullis_bars(gate)
	b.cross("guardians_hall", "crypt", Vector3(6, Y, -4), "prison_gate")
	b.wall_line(Vector3(8, Y, -4), 2, "x", 2, ["wall_cracked", "wall"])
	corner_pillars(b, [Vector3(16, Y, -20), Vector3(16, Y, -4)])
	# The Oath Stone: a standing stone with the guard's oath cut into it; its words glow once the oath is spoken.
	var stone := Node3D.new()
	stone.name = "OathStone"
	stone.position = Vector3(9.0, Y, -12.5)
	b.root.add_child(stone)
	var rock := b.mat("oath_rock", Color(0.42, 0.41, 0.45))
	b.mesh_box(Vector3(1.9, 0.3, 1.0), Vector3(0, 0.15, 0), rock, stone)
	var slab := b.mesh_box(Vector3(1.4, 2.4, 0.5), Vector3(0, 1.5, 0), rock, stone)
	slab.rotation_degrees.z = 2.0
	var words := Node3D.new()
	words.name = "OathWords"
	stone.add_child(words)
	var dim := b.mat("oath_dim", Color(0.20, 0.19, 0.24))
	var bright := b.mat("oath_glow", Color(0.72, 0.62, 1.0), 3.0)
	var lines: Array = []
	for i in 6:
		var w := 1.0 - 0.1 * (i % 3)
		var cut := b.mesh_box(Vector3(w, 0.06, 0.03), Vector3(0, 2.3 - 0.26 * i, 0.26), dim, words)
		lines.append(cut)
	b.refs["oath_lines"] = lines
	b.refs["oath_glow_material"] = bright
	var oath_label := b.sign_label("THE OATH", Vector3(0, 2.65, 0.27), 0, Color(0.55, 0.52, 0.62), 26)
	oath_label.reparent(stone, false)
	oath_label.position = Vector3(0, 2.62, 0.27)
	oath_label.rotation_degrees = Vector3.ZERO
	b.collider(Vector3(9.0, Y + 1.35, -12.5), Vector3(1.9, 2.7, 1.0)).set_meta("interactable_id", "oath_stone")
	b.add_interactable("oath_stone", "object", "Speak the oath", Vector3(9.0, Y + 1.2, -11.9), 2.6, {}, stone)
	seal_altar(b, "courage", Vector3(13.2, Y, -9.0), -90.0, "COURAGE")
	# Weapons of the old guard on the walls; rubble.
	for z in [-16.0, -12.0]:
		b.piece("sword_shield", Vector3(15.45, Y + 2.4, z), -90)
	b.piece("rubble_large", Vector3(2.2, Y, -17.8), 60, null, 0.5)
	crystals(b, Vector3(14.6, Y, -18.6), 0.8)
	b.light(Vector3(8.0, Y + 3.4, -11.0), VIOLET, 1.4, 10.0, false)
	b.light(Vector3(3.5, Y + 2.6, -16.5), COLD, 1.1, 8.0, false)
	b.light(Vector3(6.0, Y + 2.6, -6.2), WARM, 1.0, 6.0)
	b.sign_label("HALL OF GUARDIANS", Vector3(6, Y + 3.55, -19.4), 0, UITheme.GOLD, 34)


# ---------------------------------------------------------- Corvin's prison
static func _crypt(b: CastleBuilder) -> void:
	b.floor_area(Rect2(-8, -4, 16, 16), ["floor_tile_large", "floor_tile_large_rocks", "floor_dirt_large_rocky"], Y)
	b.wall_line(Vector3(-8, Y, -4), 4, "z", 2, ["wall", "wall_cracked", "wall_pillar", "wall"])
	b.wall_line(Vector3(8, Y, -4), 4, "z", 2, ["wall_cracked", "wall", "wall", "wall_pillar"])
	# South wall: the heart door in the middle, between half walls (as the portcullis of the gate).
	b.wall_line(Vector3(-8, Y, 12), 1, "x", 2)
	b.wall_line(Vector3(4, Y, 12), 1, "x", 2)
	for x in [-4.0, 2.0]:
		b.piece("wall_half", Vector3(x, Y, 12), 0)
		b.piece("wall_half", Vector3(x, Y + 4, 12), 0)
	b.collider(Vector3(-3, Y + 4, 12), Vector3(2, 8, 1))
	b.collider(Vector3(3, Y + 4, 12), Vector3(2, 8, 1))
	var heart_door := b.doorway("heart_door", Vector3(0, Y, 12), 0, "slab")
	b.seal_slab(heart_door, "heart_sigil", Color(0.85, 0.45, 1.0))
	heart_door.light = b.light(Vector3(0, Y + 1.8, 11.2), Color(0.8, 0.45, 1.0), 1.5, 5.0, false)
	b.cross("crypt", "heart_chamber", Vector3(0, Y, 12), "heart_door")
	corner_pillars(b, [Vector3(-8, Y, -4), Vector3(8, Y, -4), Vector3(-8, Y, 12), Vector3(8, Y, 12)])
	# Broken pillars round the Shadow: two whole, one broken off at 4 m, one fallen.
	for p in [Vector3(-5, Y, 0), Vector3(-5, Y, 9)]:
		b.pillar_stack(p)
	b.piece("pillar_decorated", Vector3(5, Y, 9), 0)
	b.piece("rubble_half", Vector3(5.2, Y + 4.0, 9.1), 15, null, 0.45)
	b.collider(Vector3(5, Y + 2.0, 9), Vector3(1.5, 4.0, 1.5))
	var fallen := b.piece("pillar", Vector3(-5.6, Y + 0.7, 2.6), 0)   # lying along +Z from its base
	fallen.rotation_degrees = Vector3(90, -10, 0)
	b.collider(Vector3(-5.95, Y + 0.6, 4.57), Vector3(1.4, 1.2, 3.8), null, -10.0)
	b.piece("rubble_large", Vector3(6.2, Y, 3.4), 120, null, 0.45)
	# Chains of violet light from the pillars to the Shadow, and the runes of the binding on the floor.
	var shadow_at := Vector3(0, Y, 4.5)
	var chains := Node3D.new()
	chains.name = "Chains"
	b.root.add_child(chains)
	for a in [Vector3(-4.3, Y + 3.6, 0.6), Vector3(-4.3, Y + 3.6, 8.4), Vector3(4.4, Y + 3.2, 8.4), Vector3(0, Y + 7.6, 4.5)]:
		light_chain(b, a, shadow_at + Vector3(0, 1.7, 0) + (a - shadow_at - Vector3(0, 1.7, 0)).normalized() * 0.7, chains)
	b.refs["shadow_chains"] = chains
	b.refs["crypt_runes"] = rune_ring(b, shadow_at, [3.2, 2.2], Color(0.55, 0.25, 0.95))
	b.refs["shadow_spawn"] = shadow_at + Vector3(0, 0.3, 0)
	crystals(b, Vector3(-6.8, Y, -2.8), 1.0)
	crystals(b, Vector3(6.8, Y, 10.8), 0.9)
	for p in [Vector3(-5.0, Y + 2.6, 4.5), Vector3(5.0, Y + 2.6, 4.5), Vector3(0, Y + 2.8, 10.0)]:
		b.light(p, Color(0.55, 0.3, 1.0), 1.6, 8.0, true)
	b.light(Vector3(5.5, Y + 2.4, -2.6), COLD, 1.0, 6.0, false)
	b.sign_label("CORVIN'S PRISON", Vector3(6, Y + 3.55, -3.4), 0, Color(0.75, 0.6, 1.0), 34)


# ------------------------------------------------------ heart of dawn chamber
static func _heart_chamber(b: CastleBuilder) -> void:
	b.floor_area(Rect2(-8, 12, 16, 12), ["floor_tile_large", "floor_tile_large_rocks", "floor_tile_large"], Y)
	b.wall_line(Vector3(-8, Y, 12), 3, "z", 2, ["wall", "wall_pillar", "wall"])
	b.wall_line(Vector3(8, Y, 12), 3, "z", 2, ["wall", "wall_pillar", "wall"])
	b.wall_line(Vector3(-8, Y, 24), 4, "x", 2, ["wall", "wall_cracked", "wall_arched", "wall"])
	corner_pillars(b, [Vector3(-8, Y, 24), Vector3(8, Y, 24)])
	var at := Vector3(0, Y, 18.5)
	# The stepped dais: two drawn steps, one collider in the shape of a low cone (20 degrees), so the body and the
	# navigation mesh can walk up it.
	var dstone := b.mat("dais_stone", Color(0.40, 0.38, 0.43))
	b.mesh_cyl(2.7, 2.8, 0.2, at + Vector3(0, 0.1, 0), dstone, null, 24)
	b.mesh_cyl(1.75, 1.85, 0.2, at + Vector3(0, 0.3, 0), dstone, null, 24)
	var pts := PackedVector3Array()
	for i in 16:
		var t := TAU * i / 16.0
		pts.append(at + Vector3(cos(t) * 2.85, 0.0, sin(t) * 2.85))
		pts.append(at + Vector3(cos(t) * 1.75, 0.4, sin(t) * 1.75))
	var body := StaticBody3D.new()
	body.name = "Dais"
	var cs := CollisionShape3D.new()
	var shape := ConvexPolygonShape3D.new()
	shape.points = pts
	cs.shape = shape
	body.add_child(cs)
	b.root.add_child(body)
	# The ritual circle round the dais.
	var circle := rune_ring(b, at, [4.3, 3.6], Color(0.85, 0.40, 1.0), 12)
	for i in 6:
		var t := TAU * i / 6.0 + PI / 6.0
		b.piece("candle_thin_lit", at + Vector3(cos(t) * 3.95, 0, sin(t) * 3.95), 0)
	b.refs["heart_circle"] = circle
	# The Heart of Dawn: a rose-gold crystal round a violet core, floating over the dais.
	var heart := Node3D.new()
	heart.name = "HeartOfDawn"
	heart.position = at + Vector3(0, 2.1, 0)
	b.root.add_child(heart)
	var outer := LevelTwo.crystal_shape(b, Vector3.ZERO, 0.55, 0.95, b.mat("heart_crystal", Color(1.0, 0.62, 0.48), 2.4, 0.72, 0.1))
	outer.reparent(heart, false)
	outer.position = Vector3.ZERO
	var core := LevelTwo.crystal_shape(b, Vector3.ZERO, 0.24, 0.48, b.mat("heart_core", Color(0.62, 0.22, 1.0), 6.0))
	core.reparent(heart, false)
	core.position = Vector3.ZERO
	var shards := Node3D.new()
	shards.name = "Shards"
	heart.add_child(shards)
	for i in 4:
		var t := TAU * i / 4.0
		var s := LevelTwo.crystal_shape(b, Vector3.ZERO, 0.08, 0.18, b.mat("heart_crystal", Color(1.0, 0.62, 0.48), 2.4, 0.72, 0.1))
		s.reparent(shards, false)
		s.position = Vector3(cos(t) * 1.05, 0.15 * sin(t * 2.0), sin(t) * 1.05)
	for mi in heart.find_children("*", "MeshInstance3D", true, false):
		(mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	b.refs["heart"] = heart
	b.refs["heart_core"] = core
	b.refs["heart_light"] = b.light(at + Vector3(0, 2.4, 0), Color(0.95, 0.55, 1.0), 3.0, 12.0, false)
	b.refs["heart_motes"] = motes(b, at + Vector3(0, 1.2, 0), Color(1.0, 0.75, 0.6), 18, 1.0)
	b.click_box("heart", at + Vector3(0, 2.1, 0), Vector3(1.3, 2.1, 1.3))
	b.add_interactable("heart", "object", "Approach the Heart of Dawn", at + Vector3(0, 1.6, 0), 3.6, {}, heart)
	for p in [Vector3(-6.6, Y, 13.6), Vector3(6.6, Y, 13.6), Vector3(-6.6, Y, 22.4), Vector3(6.6, Y, 22.4)]:
		crystals(b, p, 1.1)
	for p in [Vector3(-5.5, Y + 3.0, 21.5), Vector3(5.5, Y + 3.0, 21.5)]:
		b.light(p, VIOLET, 1.3, 8.0)
	b.light(Vector3(0, Y + 2.6, 13.2), COLD, 0.9, 6.0, false)


# --------------------------------------------------------------------- roofs
## Stone vaults at -1 m (under the ground floor's slab). Over the catacombs' stair (x 0..8, z -36..-32) the
## ceiling stays open: there the stair climbs through the floor of the chapel, under its dais and the trapdoor.
static func _roofs(b: CastleBuilder) -> void:
	var st := b.stone()
	var wd := b.wood()
	var dark := Color(0.07, 0.06, 0.09)
	b.ceiling(Rect2(-12, -32, 24, 12), "floor_tile_large", dark, Y, Vector4(0.5, 0.5, 0.0, 0.5))
	b.ceiling(Rect2(-12, -36, 12, 4), "floor_tile_large", dark, Y, Vector4(0.5, 0.0, 0.5, 0.0))
	b.ceiling(Rect2(8, -36, 4, 4), "floor_tile_large", dark, Y, Vector4(0.0, 0.5, 0.5, 0.0))
	for z in [-28.0, -24.0]:
		b.beam(Vector3(-12, Y, z), Vector3(12, Y, z), wd, st)
	b.ceiling(Rect2(-16, -20, 16, 16), "floor_tile_large", dark, Y)
	b.ceiling(Rect2(0, -20, 16, 16), "floor_tile_large", dark, Y)
	for z in [-16.0, -8.0]:
		b.beam(Vector3(-16, Y, z), Vector3(0, Y, z), wd, st)
		b.beam(Vector3(0, Y, z), Vector3(16, Y, z), wd, st)
	b.ceiling(Rect2(-8, -4, 16, 16), "floor_tile_large", dark, Y)
	b.ceiling(Rect2(-8, 12, 16, 12), "floor_tile_large", dark, Y)
	for z in [15.0, 22.0]:
		b.beam(Vector3(-8, Y, z), Vector3(8, Y, z), wd, st)
