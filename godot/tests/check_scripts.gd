extends SceneTree
## Loads every project and test script so parse errors fail fast: godot --headless --path . -s tests/check_scripts.gd


func _init() -> void:
	# Autoload singletons are registered after _init; check on the first frame.
	process_frame.connect(_check, CONNECT_ONE_SHOT)


func _check() -> void:
	var bad := 0
	var files := _collect("res://scripts")
	files.append_array(_collect("res://tests"))  # the test scripts too (a parse error once hid a windowed test)
	for f in files:
		var s: Script = load(f)
		if s == null or not s.can_instantiate():
			bad += 1
			printerr("FAILED: ", f)
	print("checked %d scripts, %d failed" % [files.size(), bad])
	quit(1 if bad > 0 else 0)


func _collect(dir: String) -> PackedStringArray:
	var out := PackedStringArray()
	for f in DirAccess.get_files_at(dir):
		if f.ends_with(".gd"):
			out.append(dir.path_join(f))
	for d in DirAccess.get_directories_at(dir):
		out.append_array(_collect(dir.path_join(d)))
	return out
