extends SceneTree
## Headless tests of the castle's three storeys (no backend, no model), run from the repository root:
##   godot --headless --fixed-fps 60 --path godot -s tests/test_levels.gd
## Checks the geometry against LEVEL_DESIGN.md and the rules contract (docs/expansion_rules.md, content/world.json):
##  - the eighteen regions, their storeys and floors, and region_at by height (stacked rooms never mix);
##  - the door table (game.DOOR_FLAGS) and the seven Door nodes against world.json's doors;
##  - every physical crossing between two regions is a neighbour pair of world.json (with the right door): the
##    builder's openings, and every walk along the navigation mesh between any two locations;
##  - no path through a closed door on any storey, and the reachable set with every door closed;
##  - the three stairs, walked up and down by the player's body and along navigation paths; the trapdoor;
##  - the galleries' balustrade, solid floors between the storeys, the fall guard, the navigation bake time,
##    the light budget, the refs of the state-driven visuals and the title screen's Level I build;
##  - review fixes: no light of another storey reaches the player (GEO-3); a door's rebake does not stall a frame,
##    and no trusted path leads through a door while its mesh is rebuilt (GEO-4).

## The neighbour pairs of docs/expansion_rules.md (door id or ""), used when content/world.json is not yet v3.
const CONTRACT := {
	"castle_gate|courtyard": "courtyard_gate", "barracks|castle_gate": "", "courtyard|library": "library_door",
	"chapel|courtyard": "", "courtyard|east_stair": "stair_seal", "catacombs|chapel": "chapel_trapdoor",
	"east_stair|royal_gallery": "", "royal_gallery|royal_hall": "", "alchemy_lab|royal_gallery": "",
	"hall_of_memories|royal_gallery": "", "royal_gallery|throne_room": "", "bedchamber|royal_hall": "",
	"hidden_stair|throne_room": "hidden_door", "catacombs|hidden_stair": "", "catacombs|lost_souls": "",
	"catacombs|guardians_hall": "", "crypt|guardians_hall": "prison_gate", "crypt|heart_chamber": "heart_door",
}
const STYLES := {"courtyard_gate": "portcullis", "library_door": "hinged", "stair_seal": "slab", "hidden_door": "hinged",
	"chapel_trapdoor": "trapdoor", "prison_gate": "portcullis", "heart_door": "slab"}
## refs the client animates from state (castle_builder.gd, level_two.gd, level_three.gd, castle_stairs.gd).
const ANIMATED_REFS := ["fountain_key", "fountain_glint", "chest_lid", "braziers", "reliquary_lid", "rune", "seals", "crystal",
	"crystal_light", "guardians", "heart", "heart_core", "heart_light", "heart_circle", "heart_motes", "ghosts_memory",
	"ghosts_throne", "ghosts_souls", "hidden_tapestry", "trapdoor", "trapdoor_lever_handle", "desk_drawer", "decree_scroll",
	"shelf_potion", "memory_basin", "vials", "altar_flames", "altar_light", "oath_lines", "oath_glow_material",
	"shadow_chains", "crypt_runes", "catacomb_runes", "moon", "atmosphere"]

var passed := 0
var failed := 0
var game
var world: Dictionary = {}
var pairs: Dictionary = {}   # "a|b" (sorted) -> door id or ""


func _init() -> void:
	process_frame.connect(_run, CONNECT_ONE_SHOT)


func check(cond: bool, what: String) -> void:
	if OS.get_environment("CLIENT_TEST_VERBOSE") != "":
		print("  ", "ok   " if cond else "FAIL ", what)
	if cond:
		passed += 1
	else:
		failed += 1
		printerr("FAIL: ", what)


func frames(n: int) -> void:
	for i in n:
		await physics_frame


func wait_for(cond: Callable, max_frames: int) -> bool:
	for i in max_frames:
		if cond.call():
			return true
		await physics_frame
	return cond.call()


static func pair(a: String, b: String) -> String:
	return a + "|" + b if a < b else b + "|" + a


## The state with every door open (or closed), except the doors in `flip`, which get the other value.
func state(open: bool, flip: Array = []) -> Dictionary:
	var f := {}
	for d in game.DOOR_FLAGS:
		f[game.DOOR_FLAGS[d]] = open != (d in flip)
	return {"location": "castle_gate", "location_name": "Castle Entrance", "health": 100, "max_health": 100, "inventory": [],
		"flags": f, "shadow_hp": 60, "shadow_max_hp": 60, "braziers_lit": [], "ending": null, "turn": 0, "objective": "",
		"journal": [], "notes": [], "history": [], "player_name": "Tester"}


func apply_and_sync(s: Dictionary) -> bool:
	game.apply_state(s, false)
	await frames(2)
	return await wait_for(func() -> bool: return game.nav_synced(), 200)


func teleport(pos: Vector3, region: String, yaw: float = 0.0) -> void:
	game.current_region = region
	game.player.global_position = pos
	game.player.velocity = Vector3.ZERO
	game.last_safe_position = pos
	game.player.face_direction(yaw)
	await frames(4)


## The regions a walk along `path` passes through, in order (neutral bands left out).
func region_sequence(path: PackedVector3Array) -> Array:
	var seq: Array = []
	for i in range(1, path.size()):
		var a: Vector3 = path[i - 1]
		var b: Vector3 = path[i]
		var n := int(a.distance_to(b) / 0.2) + 1
		for k in n + 1:
			var r: String = game.region_at(a.lerp(b, float(k) / n) + Vector3(0, 0.1, 0))
			if r != "" and (seq.is_empty() or seq[-1] != r):
				seq.append(r)
	return seq


func map_path(from: Vector3, to: Vector3) -> PackedVector3Array:
	return NavigationServer3D.map_get_path(game.get_world_3d().navigation_map, from, to, true)


func ends_at(path: PackedVector3Array, to: Vector3) -> bool:
	return not path.is_empty() and Vector2(path[-1].x, path[-1].z).distance_to(Vector2(to.x, to.z)) < 0.8 and absf(path[-1].y - to.y) < 1.0


func _run() -> void:
	var f := FileAccess.open(ProjectSettings.globalize_path("res://").path_join("../content/world.json"), FileAccess.READ)
	if f != null:
		world = JSON.parse_string(f.get_as_text())
	game = load("res://scripts/game.gd").new()
	game.test_mode = true
	root.add_child(game)
	await process_frame
	var v3: bool = int(world.get("version", 0)) >= 3 and world.get("locations", {}).has("heart_chamber")
	if v3:
		for a in world["locations"]:
			for b in world["locations"][a]["neighbors"]:
				pairs[pair(a, b)] = ""
		for d in world["doors"]:
			var bt: Array = world["doors"][d]["between"]
			pairs[pair(bt[0], bt[1])] = d
		check(pairs == CONTRACT, "content/world.json's neighbours and doors are the rules contract's (%d pairs)" % pairs.size())
	else:
		print("NOTE: content/world.json is not v3 yet; checking against the contract's neighbour table")
		pairs = CONTRACT.duplicate()
	game.started = true
	game.region_request = "test"   # no enter_area requests while bodies cross borders (there is no backend here)
	game._update_controls()

	await region_tests(v3)
	await door_table_tests(v3)
	crossing_tests()
	await navigation_crossing_tests()
	await closed_door_tests()
	await stair_body_tests()
	await stair_path_tests()
	await trapdoor_tests()
	await balustrade_tests()
	await floor_tests()
	await fall_guard_tests()
	await storey_light_tests()
	await navigation_stall_tests()
	budget_tests()
	await title_build_tests()

	print("level tests: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


# ------------------------------------------------------------------ regions
func region_tests(v3: bool) -> void:
	var regions: Dictionary = game.builder.regions
	check(regions.size() == 18, "eighteen regions")
	if v3:
		check(regions.keys().all(func(r) -> bool: return world["locations"].has(r)) and world["locations"].size() == 18,
			"the regions are world.json's locations")
		var wrong: Array = []
		for r in regions:
			var level := int(regions[r]["level"])
			var loc: Dictionary = world["locations"][r]
			var floor_y := float(world["levels"][str(level)]["floor_y"])
			var lo := float(regions[r]["floor"])
			if int(loc.get("level", 0)) != level or floor_y < lo - 0.01 or floor_y > lo + float(regions[r]["height"]) - 0.5:
				wrong.append(r)
		check(wrong.is_empty(), "every region is on its world.json level, its floor at the level's floor_y %s" % str(wrong))
	# Rooms stacked on the three storeys at the same x, z are told apart by height.
	var stacks := [[Vector3(0, 0.1, -28), "chapel", Vector3(0, 9.1, -28), "throne_room", Vector3(0, -8.9, -28), "catacombs"],
		[Vector3(-24, 0.1, -10), "library", Vector3(-24, 9.1, -10), "alchemy_lab", Vector3(-24, -8.9, -10), ""],
		[Vector3(0, 0.1, 18), "castle_gate", Vector3(0, 9.1, 18), "royal_hall", Vector3(0, -8.9, 18), "heart_chamber"],
		[Vector3(-12, 0.1, -6), "courtyard", Vector3(-12, 9.1, -6), "royal_gallery", Vector3(-12, -8.9, -6), "lost_souls"],
		[Vector3(-20, 0.1, 16), "barracks", Vector3(-20, 9.1, 16), "bedchamber", Vector3(-20, -8.9, 16), ""],
		[Vector3(24, 0.1, -10), "", Vector3(24, 9.1, -10), "hall_of_memories", Vector3(4, -8.9, -10), "guardians_hall"],
		[Vector3(14, 0.1, 10), "east_stair", Vector3(14, 9.1, 10), "east_stair", Vector3(0, -8.9, 4), "crypt"],
		[Vector3(16, 0.1, -34), "hidden_stair", Vector3(14, 9.1, -34), "hidden_stair", Vector3(16, -8.9, -34), "hidden_stair"]]
	for st in stacks:
		for i in [0, 2, 4]:
			check(game.region_at(st[i]) == st[i + 1], "region_at %s is '%s' (%s)" % [str(st[i]), st[i + 1], game.region_at(st[i])])
	for p in [Vector3(0, 0, 8), Vector3(14, 0, 8), Vector3(0, 0, -20), Vector3(-12, 0, 14), Vector3(14, 9, 8), Vector3(-10, 9, -20),
			Vector3(12, 9, -34), Vector3(12, -9, -34), Vector3(-6, -9, -20), Vector3(6, -9, -4), Vector3(0, -9, 12)]:
		check(game.region_at(p) == "", "doorway %s is a neutral band" % str(p))
	check(game.region_at(Vector3(0, 30, 0)) == "" and game.region_at(Vector3(0, -20, 0)) == "", "above the roofs and under the castle: no region")
	var outside := 0
	for loc in game.SPAWNS:
		var sp: Vector3 = game.SPAWNS[loc]
		var hit: Dictionary = game.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(sp + Vector3.UP, sp + Vector3.DOWN * 2.0, 1))
		if game.region_at(sp) != loc or hit.is_empty() or absf(hit["position"].y - (sp.y - 0.1)) > 0.3:
			outside += 1
	check(outside == 0, "every spawn point stands on the floor of its own region (%d do not)" % outside)


# ---------------------------------------------------------------- the doors
func door_table_tests(v3: bool) -> void:
	if v3:
		var flags := {}
		for d in world["doors"]:
			flags[d] = world["doors"][d]["flag"]
		check(game.DOOR_FLAGS == flags, "game.DOOR_FLAGS is world.json's door table %s" % str(game.DOOR_FLAGS))
	check(game.DOOR_FLAGS.size() == 7, "seven doors")
	for d in STYLES:
		var door = game.refs.get("door_" + d)
		check(door != null and door.style == STYLES[d] and door.door_id == d, "door %s is a %s" % [d, STYLES[d]])
		var it = game.interactable("door_" + d)
		check(it != null and it.kind == "door" and it.data.get("door") == d, "door %s has its interactable" % d)
	check(game.refs["door_hidden_door"].cover == game.refs["hidden_tapestry"], "the hidden door hides behind the tapestry (Door.cover)")
	var lever = game.interactable("trapdoor_lever")
	check(lever != null and lever.data.get("door") == "chapel_trapdoor" and lever.global_position.y < -6.0, "the trapdoor's lever is in the catacombs")
	# Closed doors block a body; open doors let it through (all seven, on every storey).
	await apply_and_sync(state(false))
	var blocked := 0
	for d in STYLES:
		blocked += 1 if door_blocks(d) else 0
	check(blocked == 7, "every closed door blocks a body (%d of 7)" % blocked)
	await apply_and_sync(state(true))
	var free := 0
	for d in STYLES:
		free += 0 if door_blocks(d) else 1
	check(free == 7, "every open door lets a body through (%d of 7)" % free)


## A capsule swept through the doorway is stopped by the leaf (tests/test_client.gd has the same probe); a trapdoor
## is probed by a ball rising through the hatch.
func door_blocks(door_id: String) -> bool:
	var door = game.refs["door_" + door_id]
	var q := PhysicsShapeQueryParameters3D.new()
	var basis: Basis = door.global_transform.basis
	if door.style == "trapdoor":
		var ball := SphereShape3D.new()
		ball.radius = 0.3
		q.shape = ball
		q.transform = Transform3D(Basis(), door.global_position + Vector3(0, -0.62, 0.5))
		q.motion = Vector3(0, 2.0, 0)
	else:
		var cap := CapsuleShape3D.new()
		cap.radius = 0.4
		cap.height = 1.8
		q.shape = cap
		q.transform = Transform3D(Basis(), door.global_position + Vector3(0, 1.0, 0) + basis.z * 1.5)
		q.motion = -basis.z * 3.0
	q.collision_mask = 1
	var space = game.get_world_3d().direct_space_state
	var fractions: PackedFloat32Array = space.cast_motion(q)
	if fractions[0] >= 1.0:
		return false
	q.transform.origin += q.motion * fractions[1]
	q.motion = Vector3.ZERO
	for hit in space.intersect_shape(q, 8):
		if hit["collider"] == door.leaf_body:
			return true
	return false


# ------------------------------------------------------- crossings (builder)
func crossing_tests() -> void:
	var crossings: Array = game.builder.crossings
	var wrong: Array = []
	var seen := {}
	var sides_wrong: Array = []
	for c in crossings:
		var key := pair(c["between"][0], c["between"][1])
		seen[key] = true
		if not pairs.has(key) or pairs[key] != c["door"]:
			wrong.append("%s door '%s'" % [key, c["door"]])
		var at: Vector3 = c["at"]
		var want := [c["between"][0], c["between"][1]]
		want.sort()
		var found := false
		var probes: Array = [[Vector3(1.5, 0.1, 0), Vector3(-1.5, 0.1, 0)], [Vector3(0, 0.1, 1.5), Vector3(0, 0.1, -1.5)]]
		if c["door"] == "chapel_trapdoor":
			probes = [[Vector3(3.0, 0.1, 0), Vector3(-3.0, -3.0, 0)]]   # the chapel floor beside the hatch, the stair below
		for pr in probes:
			var got := [game.region_at(at + pr[0]), game.region_at(at + pr[1])]
			got.sort()
			if got == want:
				found = true
		if not found:
			sides_wrong.append(key + " at " + str(at))
	check(wrong.is_empty(), "every opening the builder makes joins a neighbour pair of world.json, through its door %s" % str(wrong))
	var missing: Array = pairs.keys().filter(func(k) -> bool: return not seen.has(k))
	check(missing.is_empty(), "every neighbour pair has a physical opening %s" % str(missing))
	check(sides_wrong.is_empty(), "each opening has its two regions on its two sides %s" % str(sides_wrong))
	var doors_built := {}
	for c in crossings:
		if c["door"] != "":
			doors_built[c["door"]] = true
	check(doors_built.size() == 7, "the seven doors stand in openings (%d)" % doors_built.size())


# ---------------------------------------------- crossings (navigation mesh)
## With every door open, walks along the navigation mesh between every two locations pass only from a region to a
## neighbour of it; every location is reached.
func navigation_crossing_tests() -> void:
	var synced: bool = await apply_and_sync(state(true))
	check(synced, "the navigation mesh is rebuilt with every door open")
	var spawns: Dictionary = game.SPAWNS
	var locs: Array = spawns.keys()
	var bad: Array = []
	var unreached: Array = []
	var walks := 0
	for i in locs.size():
		for j in range(i + 1, locs.size()):
			var path := map_path(spawns[locs[i]], spawns[locs[j]])
			walks += 1
			if not ends_at(path, spawns[locs[j]]):
				unreached.append(locs[i] + "->" + locs[j])
				continue
			var seq := region_sequence(path)
			for k in range(1, seq.size()):
				if not pairs.has(pair(seq[k - 1], seq[k])):
					bad.append("%s->%s crosses %s|%s" % [locs[i], locs[j], seq[k - 1], seq[k]])
	check(unreached.is_empty(), "with every door open, every location reaches every other (%d walks) %s" % [walks, str(unreached.slice(0, 4))])
	check(bad.is_empty(), "no walk crosses between two regions that are not neighbours %s" % str(bad.slice(0, 4)))


# ------------------------------------------------------------- closed doors
## No path through a closed door, on any storey: with one door closed (all others open), no walk between the two
## regions it joins passes straight from one to the other; with every door closed, only the gate and the barracks
## can be reached from the castle gate.
func closed_door_tests() -> void:
	for d in game.DOOR_FLAGS:
		var synced: bool = await apply_and_sync(state(true, [d]))
		var bt: Array = []
		for k in pairs:
			if pairs[k] == d:
				bt = k.split("|")
		var a: Vector3 = game.SPAWNS[bt[0]]
		var b: Vector3 = game.SPAWNS[bt[1]]
		var through := false
		for path in [map_path(a, b), map_path(b, a)]:
			var seq := region_sequence(path)
			for k in range(1, seq.size()):
				if pair(seq[k - 1], seq[k]) == pair(bt[0], bt[1]):
					through = true
		check(synced and not through, "%s closed: no path leads through it (%s | %s)" % [d, bt[0], bt[1]])
	await apply_and_sync(state(false))
	var reached: Array = []
	for loc in game.SPAWNS:
		if ends_at(map_path(game.SPAWNS["castle_gate"], game.SPAWNS[loc]), game.SPAWNS[loc]):
			reached.append(loc)
	reached.sort()
	check(reached == ["barracks", "castle_gate"], "every door closed: from the gate only the gate and the barracks are reached %s" % str(reached))


# ------------------------------------------------------------------ stairs
## Each flight, walked up and then down by the body (the forward key), with every door open: the player reaches
## the top's height and comes back down to the bottom's. The flights are at most 30 degrees.
func stair_body_tests() -> void:
	await apply_and_sync(state(true))
	var p = game.player
	check(game.builder.ramps.size() == 7, "seven flights: two in the eastern staircase, four in the hidden one, one under the chapel")
	for ramp in game.builder.ramps:
		check(float(ramp["angle"]) <= 30.0, "flight %s climbs %.1f degrees (at most 30)" % [ramp["name"], ramp["angle"]])
		var bottom: Vector3 = ramp["bottom"]
		var top: Vector3 = ramp["top"]
		var d := Vector3(top.x - bottom.x, 0, top.z - bottom.z).normalized()
		var run := Vector2(top.x - bottom.x, top.z - bottom.z).length()
		var n := int((run + 3.0) / p.WALK_SPEED * 60.0 * 1.4)
		var start := bottom - d * 1.0 + Vector3(0, 0.1, 0)
		await teleport(start, game.region_at(start), atan2(-d.x, -d.z))
		Input.action_press("move_forward")
		var highest := -100.0
		for i in n:
			await physics_frame
			highest = maxf(highest, p.global_position.y)
		Input.action_release("move_forward")
		await frames(10)
		check(p.global_position.y > top.y - 0.3 and p.is_on_floor(), "%s: walked up to %.2f m (top %.2f)" % [ramp["name"], p.global_position.y, top.y])
		start = top + d * 0.8 + Vector3(0, 0.1, 0)
		await teleport(start, game.region_at(start), atan2(d.x, d.z))
		Input.action_press("move_forward")
		for i in n:
			await physics_frame
		Input.action_release("move_forward")
		await frames(10)
		check(p.global_position.y < bottom.y + 0.3 and p.is_on_floor(), "%s: walked down to %.2f m (bottom %.2f)" % [ramp["name"], p.global_position.y, bottom.y])


## The stairs on navigation paths: the player follows a click-to-walk path from each staircase's foot to its head and
## back (Level I to II, II to III, III to I).
func stair_path_tests() -> void:
	await apply_and_sync(state(true))
	var p = game.player
	var routes := [["eastern staircase", Vector3(14, 0.1, 10), Vector3(14, 9.1, 9.8)],
		["hidden staircase", Vector3(14, 9.1, -34), Vector3(17, -8.9, -34.5)],
		["chapel stair", Vector3(-9.5, -8.9, -30), Vector3(10, 0.1, -34)]]
	for route in routes:
		for leg in [[route[1], route[2]], [route[2], route[1]]]:
			var from: Vector3 = leg[0]
			var to: Vector3 = leg[1]
			await teleport(from, game.region_at(from))
			var path: PackedVector3Array = game.path_to(to, 0.5)
			check(not path.is_empty(), "%s: a navigation path from %s to %s" % [route[0], str(from), str(to)])
			if path.is_empty():
				continue
			p.follow_path(path, func() -> bool: return p.global_position.distance_to(to) < 0.9)
			var done: bool = await wait_for(func() -> bool: return not p.is_following_path(), 2400)
			check(done and p.global_position.distance_to(to) < 1.2, "%s: the player walked the path to %s (at %s)" % [route[0], str(to), str(p.global_position)])
			p.stop_path("cancelled")


# ---------------------------------------------------------------- trapdoor
## The trapdoor closes the chapel stair: shut, the climb from the catacombs ends under the hatch; open, it comes
## out on the chapel floor.
func trapdoor_tests() -> void:
	var p = game.player
	for open in [false, true]:
		await apply_and_sync(state(true, [] if open else ["chapel_trapdoor"]))
		await teleport(Vector3(-9.5, -8.9, -33.75), "catacombs", -PI / 2.0)   # facing +X, up the stair
		Input.action_press("move_forward")
		for i in 6:
			Input.action_press("jump")
			await frames(1)
			Input.action_release("jump")
			await frames(44)
		Input.action_release("move_forward")
		await frames(20)
		if open:
			check(p.global_position.y > -0.2 and p.global_position.x > 8.0, "trapdoor open: the stair leads up into the chapel (%s)" % str(p.global_position))
		else:
			check(p.global_position.y < -1.5 and game.region_at(p.global_position) == "catacombs", "trapdoor shut: the climb ends under the hatch (%s)" % str(p.global_position))


# --------------------------------------------------------------- balustrade
## Nobody drops from a gallery into the courtyard: the balustrade stands above head height, and a player running
## and jumping at it stays on the gallery.
func balustrade_tests() -> void:
	var p = game.player
	var space = game.get_world_3d().direct_space_state
	var low := 0
	var rays := 0
	for x in [-8.0, 8.0]:
		var z := -19.0
		while z < 7.6:
			var from := Vector3(x, 12.8, z)
			var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + Vector3.DOWN * 6.0, 1))
			rays += 1
			if hit.is_empty() or hit["position"].y < 9.0 + 2.2:
				low += 1
			z += 0.5
	check(rays > 100 and low == 0, "the balustrade is blocked above head height all along both galleries (%d of %d points lower)" % [low, rays])
	for spot in [[Vector3(-10.5, 9.1, -10), -PI / 2.0, -1.0], [Vector3(10.5, 9.1, 0), PI / 2.0, 1.0]]:
		await teleport(spot[0], "royal_gallery", spot[1])
		Input.action_press("move_forward")
		for i in 6:
			Input.action_press("jump")
			await frames(1)
			Input.action_release("jump")
			await frames(29)
		Input.action_release("move_forward")
		await frames(20)
		var side: float = spot[2]
		check(p.global_position.x * side > 8.2 and p.global_position.y > 8.8, "running and jumping at the balustrade keeps the player on the gallery (%s)" % str(p.global_position))


# ------------------------------------------------------------------ floors
## The storeys are separated by solid floors (M6): straight down from every point of every room on Levels II and I
## there is the room's own floor (the stairwells under the trapdoor and in the towers excepted).
func floor_tests() -> void:
	await apply_and_sync(state(false))
	var space = game.get_world_3d().direct_space_state
	var holes: Array = []
	var rays := 0
	var pq := PhysicsPointQueryParameters3D.new()
	pq.collision_mask = 1
	for r in game.builder.regions:
		var reg: Dictionary = game.builder.regions[r]
		if r in ["east_stair", "hidden_stair"]:
			continue
		var floor_y: float = reg["floor"]
		for rect0: Rect2 in reg["rects"]:
			var rect := rect0.grow(-0.7)
			var x := rect.position.x
			while x <= rect.end.x + 0.01:
				var z := rect.position.y
				while z <= rect.end.y + 0.01:
					var from := Vector3(x, floor_y + 0.5, z)
					pq.position = from
					if space.intersect_point(pq, 1).is_empty():
						rays += 1
						var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + Vector3.DOWN * 3.0, 1))
						if hit.is_empty() or hit["position"].y < floor_y - 0.3:
							holes.append("%s %s" % [r, str(from)])
					z += 1.0
				x += 1.0
	check(rays > 2000 and holes.is_empty(), "every room stands on a solid floor (%d points, %d over a hole) %s" % [rays, holes.size(), str(holes.slice(0, 3))])


# --------------------------------------------------------------- fall guard
func fall_guard_tests() -> void:
	var p = game.player
	var safe := Vector3(0, 0.1, 4)
	for case in [[Vector3(0, 0.1, 60), "outside the castle's footprint"], [Vector3(0, -16, -6), "under the lowest floor"],
			[Vector3(20, -3.6, 4), "in no room, below the floor of the current one"], [Vector3(0, 40, -6), "above the roofs"]]:
		await teleport(safe, "courtyard")
		await frames(3)
		p.global_position = case[0]
		await frames(2)
		check(p.global_position.distance_to(safe) < 0.6, "the fall guard brings a player %s back to the last safe position (%s)" % [case[1], str(p.global_position)])
	# Going down the chapel stair into the catacombs is not a fall.
	await teleport(Vector3(10, 0.1, -34), "chapel")
	p.global_position = Vector3(-4, -6.6, -33.75)
	await frames(3)
	check(p.global_position.y < -6.0, "walking down a stair into the storey below does not trigger the fall guard")
	await teleport(safe, "courtyard")


# ------------------------------------------------------- lights per storey
## Review GEO-3: a light lights its storey's meshes, and the player only while the player is on that storey (shadows
## are not cast between the storeys, so nothing else stops it). At the castle gate the player stood in the violet light
## of the Heart chamber, 7.7 m below through the floor; in the alchemy lab, in six lights of Level I.
func storey_light_tests() -> void:
	var p = game.player
	# The player's own fill light (player.gd) lights the player alone, on every storey: it is not a storey's light.
	var fill: OmniLight3D = p.get("fill_light")
	var fill_energy: Dictionary = (p.get_script() as Script).get_script_constant_map().get("FILL_ENERGY", {})
	var lights: Array = game.find_children("*", "Light3D", true, false).filter(func(l: Node) -> bool: return not (l is DirectionalLight3D) and l != fill)
	var wrong: Array = []
	var lit := 0
	var fill_wrong: Array = []
	for loc in game.SPAWNS:
		await teleport(game.SPAWNS[loc], loc)
		var chest: Vector3 = p.global_position + Vector3(0, 1.0, 0)
		var storey := LevelAtmosphere.storey_of(chest.y)
		var bit: int = CastleBuilder.LEVEL_LAYERS[storey]
		if fill == null or not fill.is_visible_in_tree() or fill.global_position.distance_to(chest) >= fill.omni_range \
				or not is_equal_approx(fill.light_energy, float(fill_energy.get(storey, -1.0))):
			fill_wrong.append("%s: %s" % [loc, "none" if fill == null else "energy %.2f, %.1f m" % [fill.light_energy, fill.global_position.distance_to(chest)]])
		var own := 0
		for l: Light3D in lights:
			var reach: float = (l as OmniLight3D).omni_range if l is OmniLight3D else (l as SpotLight3D).spot_range if l is SpotLight3D else 0.0
			if not l.is_visible_in_tree() or l.light_energy <= 0.0 or l.global_position.distance_to(chest) >= reach:
				continue
			if l.light_cull_mask & CastleBuilder.PLAYER_LAYER == 0:
				continue
			if l.light_cull_mask & bit == 0:
				wrong.append("%s: %s at %s" % [loc, l.get_path().get_concatenated_names().get_slice("/", 2), str(l.global_position)])
			else:
				own += 1
		if own > 0:
			lit += 1
	check(wrong.is_empty(), "no light of another storey reaches the player at the %d spawn points (%d) %s" % [game.SPAWNS.size(), wrong.size(), str(wrong.slice(0, 4))])
	check(lit >= 14, "the player is still lit by its own storey's lights (%d of %d spawn points)" % [lit, game.SPAWNS.size()])
	# Polish (final runs): on Level III the player was a dark shape seen from behind. A soft fill light on the camera's
	# side lights the player's meshes only (so each storey keeps its own light and Level III its dark), stronger there.
	check(fill != null and fill.light_cull_mask == CastleBuilder.PLAYER_LAYER and not fill.shadow_enabled and fill.light_specular < 0.5,
		"the player's fill light lights the player alone, without a shadow")
	check(fill_wrong.is_empty(), "it reaches the player at every spawn point with its storey's energy %s" % str(fill_wrong.slice(0, 4)))
	check(fill_energy.size() == 3 and fill_energy[3] > fill_energy[1] and fill_energy[3] > fill_energy[2] and fill_energy[3] <= 1.0,
		"a touch of it on Levels I and II, more in the dark of Level III %s" % str(fill_energy))


# ------------------------------------------------- navigation rebake stall
## Review GEO-4: every door that settles has the navigation mesh rebuilt; the whole bake of the three storeys ran on
## the main thread and froze a frame (28-32 ms) each time. Only the parse of the colliders may stay on it. At a 60 fps
## pace, no frame of a door's opening may take half as long as the bake itself. And while a rebuilt mesh is not yet in
## the map, paths are not trusted (clicks wait), so no path is ever taken through a door that has just closed.
func navigation_stall_tests() -> void:
	await apply_and_sync(state(false))
	# The portcullis opens (animated, as from a backend reply); frames paced at 60 fps by a 16 ms sleep each.
	var s := state(false, ["courtyard_gate"])
	game.apply_state(s, true)
	var longest := 0.0
	var prev := Time.get_ticks_usec()
	var synced := false
	for i in 400:
		await physics_frame
		longest = maxf(longest, (Time.get_ticks_usec() - prev) / 1000.0)   # the frame's own work (the sleep is not in it)
		OS.delay_usec(16000)
		prev = Time.get_ticks_usec()
		if i > 10 and not game.doors_moving() and game.nav_synced():
			synced = true
			break
	# The reference: the same bake, all of it on this thread, timed as those frames were: right after them and a 16 ms
	# sleep. Timed before them, it took 21 ms, but after two seconds of paced frames the CPU ran the parse and the bake
	# 2-3 times slower (parse 3.4 -> 9-14 ms), so the check failed in 5 of 8 runs with the bake on a worker (final runs).
	var nm: NavigationMesh = game.nav_region.navigation_mesh.duplicate()
	var source := NavigationMeshSourceGeometryData3D.new()
	var t0 := Time.get_ticks_usec()
	NavigationServer3D.parse_source_geometry_data(nm, source, game)
	NavigationServer3D.bake_from_source_geometry_data(nm, source)
	var full_ms := (Time.get_ticks_usec() - t0) / 1000.0
	print("navigation rebake: full bake %.1f ms on one thread; longest frame of the portcullis opening %.1f ms; main-thread part of the game's bake %s ms"
		% [full_ms, longest, str(game.get("nav_bake_main_ms"))])
	check(synced and ends_at(map_path(game.SPAWNS["castle_gate"], game.SPAWNS["courtyard"]), game.SPAWNS["courtyard"]),
		"the portcullis open: the rebuilt mesh leads through it")
	check(longest < full_ms * 0.5, "no frame of the opening stalls for the bake (longest %.1f ms, the bake %.1f ms)" % [longest, full_ms])
	# Closing it again: on every frame on which paths are trusted, none leads through it.
	game.apply_state(state(false), false)
	var through := 0
	var trusted := 0
	for i in 120:
		await physics_frame
		if game.nav_synced():
			trusted += 1
			var seq := region_sequence(map_path(game.SPAWNS["castle_gate"], game.SPAWNS["courtyard"]))
			if "courtyard" in seq:
				through += 1
	check(trusted > 0 and through == 0, "the portcullis closed: no trusted path through it while the mesh is rebuilt (%d trusted frames, %d through)" % [trusted, through])


# ---------------------------------------------------------- budgets and refs
func budget_tests() -> void:
	print("navigation bake: %.1f ms" % game.nav_bake_ms)
	check(game.nav_bake_ms < 400.0, "a full navigation bake of the three storeys is fast (%.1f ms)" % game.nav_bake_ms)
	var per := {}
	var shadows := 0
	for l in game.find_children("*", "Light3D", true, false):
		if (l as Light3D).shadow_enabled:
			shadows += 1
		var n: Node = l
		while n.get_parent() != game and n.get_parent() != null:
			n = n.get_parent()
		per[str(n.name)] = per.get(str(n.name), 0) + 1
	print("lights per storey: ", per, ", casting shadows: ", shadows)
	check(per.get("Level1", 0) <= 40 and per.get("Level2", 0) <= 32 and per.get("Level3", 0) <= 32 and shadows <= 3,
		"the light budget: at most 40 / 32 / 32 lights on Levels I / II / III, three casting shadows %s, %d" % [str(per), shadows])
	var missing := ANIMATED_REFS.filter(func(k) -> bool: return not game.refs.has(k) or game.refs[k] == null)
	check(missing.is_empty(), "the refs of every state-driven visual exist %s" % str(missing))
	check(game.refs["seals"].size() == 3 and game.refs["seals"].values().all(func(s) -> bool: return not s["glow"].visible and not s["light"].visible),
		"three seals, dark until activated")
	# Integration run: the prompt read "[E]  Touch the Truth" (the altar's carved word).
	var seal_prompts := {}
	var talk_prompts := {}
	for it in game.refs["interactables"]:
		if str(it.id).begins_with("seal_"):
			seal_prompts[it.id] = it.prompt
		elif it.id in ["npc_hollow_knight", "npc_shadow", "npc_aldric"]:
			talk_prompts[it.id] = it.prompt
	# ... and "[E]  Talk to The Hollow Knight": a title inside a sentence takes a small "the".
	check(talk_prompts == {"npc_hollow_knight": "Talk to the Hollow Knight", "npc_shadow": "Talk to the Shadow", "npc_aldric": "Talk to Sir Aldric"},
		"the characters' prompts read as sentences %s" % str(talk_prompts))
	check(seal_prompts == {"seal_truth": "Touch the Seal of Truth", "seal_courage": "Touch the Seal of Courage", "seal_mercy": "Touch the Seal of Mercy"},
		"the seals' prompts name the Seal of Truth, Courage and Mercy %s" % str(seal_prompts))
	var no_visual: Array = []
	for it in game.refs["interactables"]:
		if it.kind != "npc" and it.kind != "door" and not game.refs.has("visual_" + it.id):
			no_visual.append(it.id)
	check(no_visual.is_empty(), "every object has a hover visual (refs visual_<id>) %s" % str(no_visual))
	var unpickable: Array = []
	var ids := {}
	for body in game.find_children("*", "StaticBody3D", true, false):
		if body.has_meta("interactable_id"):
			ids[body.get_meta("interactable_id")] = true
	for it in game.refs["interactables"]:
		if it.kind != "npc" and it.kind != "door" and not ids.has(it.id):
			unpickable.append(it.id)
	check(unpickable.is_empty(), "every object has a collider a mouse ray resolves to it %s" % str(unpickable))


func title_build_tests() -> void:
	var holder := Node3D.new()
	root.add_child(holder)
	var t0 := Time.get_ticks_usec()
	var b := CastleBuilder.new()
	var refs: Dictionary = b.build(holder, true, [1])
	var ms := (Time.get_ticks_usec() - t0) / 1000.0
	print("title-screen build (Level I): %.1f ms" % ms)
	check(holder.get_node_or_null("Level1") != null and holder.get_node_or_null("Level2") == null and holder.get_node_or_null("Level3") == null,
		"the title screen builds Level I only")
	check(refs.has("npc_aldric") and not refs.has("npc_shadow") and refs.has("door_courtyard_gate"), "with Level I's characters and doors")
	for it: Node in refs["interactables"]:   # as the title screen does: never added to the tree
		it.free()
	holder.queue_free()
	await process_frame
