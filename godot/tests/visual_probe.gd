extends SceneTree
## Windowed visual probe (needs a real window and GPU; no backend, no model):
##   godot --path godot -s tests/visual_probe.gd -- --out=<dir> [--label=<name>]
## Builds the world in test mode, puts the camera at fixed poses in every area and records per pose:
##   - a screenshot (<dir>/<label>_<pose>.png) with the HUD hidden,
##   - mean brightness (Rec. 709 luma, 0..1) and the share of near-black pixels,
##   - gap pixels: the same view rendered again with a pure magenta background, no fog and a linear
##     tonemapper, counting magenta pixels, i.e. places where the view escapes the castle geometry,
##   - GPU and CPU render time and draw calls, averaged over 90 frames with V-Sync off.
## Results go to <dir>/<label>_probe.json. Used before and after the ceiling work to compare
## lighting, gaps and performance on the same poses. Not exported with the app (tests/ is excluded).

var out_dir := ""
var label := "probe"
var game
var results: Array = []

# name, player position, camera yaw (deg, 0 = looking north / -Z), camera pitch (deg, + = up), arm length, state flags.
# Three storeys (LEVEL_DESIGN.md): Level I at 0 m, Level II at 9 m, Level III at -9 m. Poses whose view takes in
# the courtyard's open centre or a window in the castle's outer wall (SKY_POSES) are meant to show the sky there,
# so their gap pixels are sky (see the <pose>_gaps.png images), not holes.
const POSES := [
	# Level I
	["gate_spawn", Vector3(0, 0.1, 20), 0.0, -16.0, 4.6, {}],
	["gate_up", Vector3(0, 0.1, 18), 0.0, 28.0, 4.6, {}],
	["gate_corner_up", Vector3(-9, 0.1, 11), 45.0, 25.0, 6.0, {}],
	["barracks", Vector3(-20, 0.1, 16), 90.0, -12.0, 4.6, {}],
	["barracks_up", Vector3(-22, 0.1, 12), 135.0, 25.0, 5.0, {}],
	["courtyard_library_door", Vector3(-12.0, 0.1, -10), 90.0, -12.0, 4.6, {}],
	["courtyard_center", Vector3(0, 0.1, 5), 0.0, -10.0, 4.6, {"gate_open": true}],
	["courtyard_up", Vector3(0, 0.1, 1), 0.0, 28.0, 6.0, {"gate_open": true}],
	["courtyard_east_wall", Vector3(11, 0.1, -12), -70.0, 18.0, 5.0, {"gate_open": true}],
	["courtyard_stair_seal", Vector3(10, 0.1, 0), -150.0, -6.0, 4.6, {"gate_open": true}],
	["courtyard_door_open", Vector3(-12.5, 0.1, -7.5), 55.0, -8.0, 4.0, {"gate_open": true, "library_open": true}],
	["library", Vector3(-19.5, 0.1, -10), 90.0, -12.0, 4.6, {"library_open": true}],
	["library_up", Vector3(-22, 0.1, -6), 60.0, 28.0, 5.0, {"library_open": true}],
	["library_door_inside", Vector3(-20.5, 0.1, -12.5), -119.0, -6.0, 4.0, {"library_open": true}],
	["chapel", Vector3(0, 0.1, -25), 0.0, -10.0, 4.6, {"gate_open": true}],
	["chapel_up", Vector3(0, 0.1, -25), 0.0, 25.0, 4.6, {"gate_open": true}],
	["east_stair_foot", Vector3(20, 0.1, 10), -90.0, 8.0, 4.6, {"stair_open": true}],
	["east_stair_landing", Vector3(20, 4.6, 22), 90.0, 6.0, 4.6, {"stair_open": true}],
	["east_stair_top", Vector3(14, 9.1, 10), 180.0, -22.0, 4.6, {"stair_open": true}],
	# Level II
	["gallery_east", Vector3(12, 9.1, 2), 0.0, -6.0, 4.6, {}],
	["gallery_balustrade", Vector3(-12, 9.1, -6), -90.0, -14.0, 4.6, {}],
	["royal_hall", Vector3(0, 9.1, 18), 0.0, -8.0, 4.6, {}],
	["royal_hall_up", Vector3(0, 9.1, 15), 0.0, 25.0, 5.0, {}],
	["bedchamber", Vector3(-20, 9.1, 16), 90.0, -10.0, 4.6, {}],
	["alchemy_lab", Vector3(-22, 9.1, -5), 30.0, -10.0, 4.6, {}],
	["hall_of_memories", Vector3(22, 9.1, -4), -20.0, -10.0, 4.6, {}],
	["throne_room", Vector3(0, 9.1, -25), 0.0, -5.0, 4.0, {}],
	["throne_room_up", Vector3(-4, 9.1, -26), 20.0, 25.0, 4.6, {}],
	["hidden_stair_top", Vector3(14, 9.1, -34), 180.0, -15.0, 4.6, {"hidden_open": true}],
	["hidden_stair_mid", Vector3(16, 0.1, -33), 180.0, -28.0, 3.0, {"hidden_open": true}],
	# Level III
	["hidden_stair_bottom", Vector3(18, -8.9, -33), 180.0, -28.0, 3.0, {"hidden_open": true}],
	["catacombs", Vector3(-4, -8.9, -24), 0.0, -8.0, 4.6, {}],
	["catacombs_up", Vector3(-6, -8.9, -27), 0.0, 22.0, 5.0, {}],
	["chapel_stair_foot", Vector3(-2, -5.5, -33.75), -90.0, 15.0, 3.0, {"shortcut_open": true}],
	["lost_souls", Vector3(-6, -8.9, -12), 90.0, -10.0, 4.6, {}],
	["guardians_hall", Vector3(6, -8.9, -16), 180.0, -5.0, 4.6, {}],
	["crypt", Vector3(4, -8.9, -1.5), 180.0, -5.0, 4.6, {"prison_open": true}],
	["crypt_up", Vector3(0, -8.9, 0), 180.0, 25.0, 5.0, {"prison_open": true}],
	["heart_chamber", Vector3(-5, -8.9, 15), -125.0, 0.0, 3.5, {"prison_open": true, "heart_open": true}],
]
const SKY_POSES := ["barracks", "barracks_up", "courtyard_center", "courtyard_up", "courtyard_east_wall", "courtyard_stair_seal",
	"courtyard_door_open", "gallery_east", "gallery_balustrade", "bedchamber", "alchemy_lab"]

# Doors stopped part-way through their animation (screenshots and gap pixels only): as POSES, then the door and
# how far open it is (0..1). These show the leaf staying in its frame while it moves.
const DOOR_POSES := [
	["door_library_half_courtyard", Vector3(-12.5, 0.1, -7.5), 55.0, -8.0, 4.0, {"gate_open": true}, "library_door", 0.5],
	["door_library_quarter_inside", Vector3(-20.5, 0.1, -12.5), -119.0, -6.0, 4.0, {"gate_open": true}, "library_door", 0.25],
	["door_library_open_inside", Vector3(-20.5, 0.1, -12.5), -119.0, -6.0, 4.0, {"gate_open": true}, "library_door", 1.0],
	["door_portcullis_half", Vector3(0, 0.1, 13.5), 0.0, -4.0, 4.6, {}, "courtyard_gate", 0.5],
	["door_stair_seal_half", Vector3(14, 0.1, 4), 180.0, -6.0, 4.0, {"gate_open": true}, "stair_seal", 0.5],
	["door_hidden_half", Vector3(8, 9.1, -32), -90.0, -6.0, 4.0, {}, "hidden_door", 0.5],
	["door_trapdoor_half", Vector3(6, 0.1, -27), 0.0, -25.0, 4.6, {"gate_open": true}, "chapel_trapdoor", 0.5],
	["door_trapdoor_half_below", Vector3(-2, -5.5, -33.75), -90.0, 15.0, 3.0, {}, "chapel_trapdoor", 0.5],
	["door_prison_half", Vector3(6, -8.9, -10), 180.0, -4.0, 4.6, {}, "prison_gate", 0.5],
	["door_heart_half", Vector3(2, -8.9, 8.5), 180.0, -4.0, 4.0, {"prison_open": true}, "heart_door", 0.5],
]


func _init() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			out_dir = a.trim_prefix("--out=")
		elif a.begins_with("--label="):
			label = a.trim_prefix("--label=")
	if out_dir == "":
		out_dir = ProjectSettings.globalize_path("user://probe")
	DirAccess.make_dir_recursive_absolute(out_dir)
	process_frame.connect(_run, CONNECT_ONE_SHOT)


func frames(n: int) -> void:
	for i in n:
		await process_frame


func state_with(flags: Dictionary) -> Dictionary:
	var f := {}
	for d in game.DOOR_FLAGS:   # every door closed unless the pose opens it
		f[game.DOOR_FLAGS[d]] = false
	for k in flags:
		f[k] = flags[k]
	return {"location": "castle_gate", "health": 100, "max_health": 100, "inventory": [], "flags": f,
		"shadow_hp": 60, "shadow_max_hp": 60, "braziers_lit": [], "ending": null, "turn": 0,
		"objective": "", "journal": [], "notes": [], "history": [], "player_name": "Traveler"}


func place(pose: Array) -> void:
	var p = game.player
	game.current_region = game.region_at(pose[1])  # no area-change request (there is no backend here)
	p.global_position = pose[1]
	p.velocity = Vector3.ZERO
	p.face_direction(deg_to_rad(pose[2]))
	p.camera_pitch.rotation.x = deg_to_rad(pose[3])
	p.spring.spring_length = pose[4]
	var atmo = game.refs.get("atmosphere")
	if atmo:  # the storey's ambient and fog at once (the blend would still be running at the measurement)
		atmo.apply(LevelAtmosphere.storey_of(pose[1].y + 1.75), false)


func measure_image(img: Image) -> Dictionary:
	var w := img.get_width()
	var h := img.get_height()
	var step := 2
	var total := 0.0
	var dark := 0
	var n := 0
	for y in range(0, h, step):
		for x in range(0, w, step):
			var c := img.get_pixel(x, y)
			var l := 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b
			total += l
			if l < 0.04:
				dark += 1
			n += 1
	return {"mean_luma": total / n, "dark_share": float(dark) / n}


func magenta_pixels(img: Image) -> int:
	var count := 0
	for y in range(0, img.get_height(), 2):
		for x in range(0, img.get_width(), 2):
			var c := img.get_pixel(x, y)
			if c.r > 0.85 and c.b > 0.85 and c.g < 0.15:
				count += 1
	return count * 4


func grab() -> Image:
	await RenderingServer.frame_post_draw
	return root.get_texture().get_image()


func _run() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	game = load("res://scripts/game.gd").new()
	game.test_mode = true
	root.add_child(game)
	await frames(5)
	game.started = true
	game.ui.visible = false
	var env: Environment = game.refs["environment"]
	var vp_rid := root.get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(vp_rid, true)
	var saved := {"bg": env.background_mode, "color": env.background_color, "fog": env.fog_enabled,
		"vfog": env.volumetric_fog_enabled, "glow": env.glow_enabled, "tonemap": env.tonemap_mode, "exposure": env.tonemap_exposure}
	for pose in POSES:
		game.apply_state(state_with(pose[5]), false)
		place(pose)
		await frames(30)
		place(pose)
		await frames(20)
		var gpu := 0.0
		var cpu := 0.0
		var draws := 0.0
		var frames_n := 90
		var t0 := Time.get_ticks_usec()
		for i in frames_n:
			await process_frame
			gpu += RenderingServer.viewport_get_measured_render_time_gpu(vp_rid)
			cpu += RenderingServer.viewport_get_measured_render_time_cpu(vp_rid)
			draws += Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
		var wall_ms := (Time.get_ticks_usec() - t0) / 1000.0 / frames_n
		var img: Image = await grab()
		img.save_png(out_dir.path_join("%s_%s.png" % [label, pose[0]]))
		var m := measure_image(img)
		# Gap pass: magenta background, nothing that would tint it.
		env.background_mode = Environment.BG_COLOR
		env.background_color = Color(1, 0, 1)
		env.fog_enabled = false
		env.volumetric_fog_enabled = false
		env.glow_enabled = false
		env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
		env.tonemap_exposure = 1.0
		await frames(4)
		var gap_img: Image = await grab()
		var gaps := magenta_pixels(gap_img)
		if gaps > 0:
			gap_img.save_png(out_dir.path_join("%s_%s_gaps.png" % [label, pose[0]]))
		env.background_mode = saved["bg"]
		env.background_color = saved["color"]
		env.fog_enabled = saved["fog"]
		env.volumetric_fog_enabled = saved["vfog"]
		env.glow_enabled = saved["glow"]
		env.tonemap_mode = saved["tonemap"]
		env.tonemap_exposure = saved["exposure"]
		var r := {"pose": pose[0], "level": LevelAtmosphere.storey_of(pose[1].y + 1.0), "sky_expected": pose[0] in SKY_POSES, "mean_luma": snappedf(m["mean_luma"], 0.0001), "dark_share": snappedf(m["dark_share"], 0.0001),
			"gap_pixels": gaps, "pixels": img.get_width() * img.get_height(),
			"gpu_ms": snappedf(gpu / frames_n, 0.001), "cpu_ms": snappedf(cpu / frames_n, 0.001),
			"frame_ms": snappedf(wall_ms, 0.001), "draw_calls": int(draws / frames_n)}
		results.append(r)
		print("PROBE ", JSON.stringify(r))
	var door_results: Array = []
	for pose in DOOR_POSES:
		game.apply_state(state_with(pose[5]), false)
		place(pose)
		var d = game.refs["door_" + pose[6]]
		d.pivot.set_indexed(d._property(), d.open_value(true) * float(pose[7]))
		if d.cover:  # the tapestry rolls up with the leaf
			d.cover.scale.y = lerpf(1.0, d.cover_rolled, float(pose[7]))
		await frames(30)
		place(pose)
		await frames(10)
		var img: Image = await grab()
		img.save_png(out_dir.path_join("%s_%s.png" % [label, pose[0]]))
		env.background_mode = Environment.BG_COLOR
		env.background_color = Color(1, 0, 1)
		env.fog_enabled = false
		env.volumetric_fog_enabled = false
		env.glow_enabled = false
		env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
		await frames(4)
		var gaps := magenta_pixels(await grab())
		env.background_mode = saved["bg"]
		env.background_color = saved["color"]
		env.fog_enabled = saved["fog"]
		env.volumetric_fog_enabled = saved["vfog"]
		env.glow_enabled = saved["glow"]
		env.tonemap_mode = saved["tonemap"]
		var r := {"pose": pose[0], "door": pose[6], "open": pose[7], "progress": snappedf(d.progress(), 0.001), "gap_pixels": gaps}
		door_results.append(r)
		print("PROBE_DOOR ", JSON.stringify(r))
		d.pivot.set_indexed(d._property(), d.open_value(d.is_open))   # back to where the state puts it
		if d.cover:
			d.cover.scale.y = d.cover_rolled if d.is_open else 1.0
	var f := FileAccess.open(out_dir.path_join("%s_probe.json" % label), FileAccess.WRITE)
	f.store_string(JSON.stringify({"label": label, "window": [root.size.x, root.size.y],
		"adapter": RenderingServer.get_video_adapter_name(), "results": results, "doors": door_results}, "  "))
	f.close()
	print("PROBE_DONE ", results.size())
	quit(0)
