extends Node
## Launches, supervises and talks to the local Python backend (127.0.0.1 only).
## All requests are asynchronous HTTPRequest nodes, so the frame loop never blocks.

signal backend_ready
signal backend_failed(message: String)
signal status_changed(info: Dictionary)

const STARTUP_TIMEOUT_MS := 60000

var base_url: String = ""
var token: String = ""
var pid: int = -1
var is_ready: bool = false
var failed: bool = false
var model_status: String = "unknown"
var model_name: String = ""
var health: Dictionary = {}
var _owns_process: bool = false
var _start_ms: int = 0
var _poll: Timer
var _health_in_flight: bool = false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_poll = Timer.new()
	_poll.one_shot = false
	_poll.timeout.connect(_poll_health)
	add_child(_poll)


func start_backend() -> void:
	if is_ready or pid > 0 or _poll.time_left > 0.0:
		return
	failed = false
	_start_ms = Time.get_ticks_msec()
	var external := OS.get_environment("MC_BACKEND_URL")
	if external != "":
		base_url = external
		token = OS.get_environment("MC_TOKEN")
		_poll.start(0.3)
		return
	var cmd := _backend_command()
	if cmd.is_empty():
		_fail("The AI backend executable was not found. See README > Troubleshooting.")
		return
	var port := _find_free_port()
	token = Crypto.new().generate_random_bytes(16).hex_encode()
	base_url = "http://127.0.0.1:%d" % port
	var args := PackedStringArray(cmd.slice(1))
	args.append_array(["--port", str(port), "--parent-pid", str(OS.get_process_id()),
		"--data-dir", ProjectSettings.globalize_path("user://")])
	# The token is passed through the environment, not argv, so `ps` does not show it.
	OS.set_environment("MC_TOKEN", token)
	pid = OS.create_process(cmd[0], args)
	OS.unset_environment("MC_TOKEN")
	if pid <= 0:
		_fail("Could not start the AI backend process.")
		return
	_owns_process = true
	_poll.start(0.3)


func _backend_command() -> Array:
	if OS.has_feature("editor"):
		var repo := ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
		var py := repo.path_join(".venv/bin/python")
		var script := repo.path_join("backend/server.py")
		if FileAccess.file_exists(py) and FileAccess.file_exists(script):
			return [py, script]
	var exe_dir := OS.get_executable_path().get_base_dir()
	for candidate in [exe_dir.path_join("../Resources/backend/castle_backend"), exe_dir.path_join("backend/castle_backend")]:
		var path: String = (candidate as String).simplify_path()
		if FileAccess.file_exists(path):
			return [path]
	return []


func _find_free_port() -> int:
	for i in 64:
		var port := 47000 + randi() % 2500
		var probe := TCPServer.new()
		if probe.listen(port, "127.0.0.1") == OK:
			probe.stop()
			return port
	return 47817


func _poll_health() -> void:
	if _health_in_flight:
		return
	if not is_ready and Time.get_ticks_msec() - _start_ms > STARTUP_TIMEOUT_MS:
		_poll.stop()
		_fail("The AI backend did not start in time.")
		return
	_health_in_flight = true
	request_json(HTTPClient.METHOD_GET, "/health", {}, _on_health, 3.0)


func _on_health(ok: bool, data: Dictionary) -> void:
	_health_in_flight = false
	if not ok:
		return
	health = data
	var model: Dictionary = data.get("model", {})
	model_status = str(model.get("status", "unknown"))
	model_name = str(model.get("model", ""))
	if not is_ready:
		is_ready = true
		backend_ready.emit()
	status_changed.emit(data)
	# Poll quickly while the model loads, then slowly.
	_poll.wait_time = 0.5 if model_status in ["loading", "idle"] else 5.0


func _fail(message: String) -> void:
	failed = true
	push_error(message)
	backend_failed.emit(message)


func request_json(method: int, path: String, body: Dictionary, callback: Callable, timeout: float = 15.0) -> void:
	var http := HTTPRequest.new()
	http.timeout = timeout
	http.use_threads = true
	add_child(http)
	# Taken now: after the Main Menu's change_scene_to_file a lambda of the freed game can still report is_valid().
	var owner_id := callback.get_object_id()
	http.request_completed.connect(func(result: int, code: int, _headers: PackedStringArray, data: PackedByteArray) -> void:
		http.queue_free()
		if not is_instance_id_valid(owner_id) or not callback.is_valid():   # its object is gone (the player left the game before the answer; review RC-5)
			return
		var parsed: Variant = null
		if result == HTTPRequest.RESULT_SUCCESS:
			parsed = JSON.parse_string(data.get_string_from_utf8())
		if parsed is Dictionary:
			callback.call(code == 200, parsed)
		else:
			callback.call(false, {"ok": false, "reason": "network", "message": "The castle's spirits are silent (backend unreachable: %d/%d)." % [result, code]})
	)
	var headers := PackedStringArray(["Content-Type: application/json", "X-Session-Token: " + token])
	var payload := JSON.stringify(body) if method == HTTPClient.METHOD_POST else ""
	var err := http.request(base_url + path, headers, method, payload)
	if err != OK:
		http.queue_free()
		callback.call(false, {"ok": false, "reason": "request_error", "message": "Request failed (%d)." % err})


func post(path: String, body: Dictionary, callback: Callable, timeout: float = 15.0) -> void:
	request_json(HTTPClient.METHOD_POST, path, body, callback, timeout)


func get_json(path: String, callback: Callable, timeout: float = 10.0) -> void:
	request_json(HTTPClient.METHOD_GET, path, {}, callback, timeout)


func status_text() -> String:
	if failed:
		return "AI backend unavailable"
	if not is_ready:
		return "Waking the castle..."
	if not Settings.ai_enabled:
		return "Scripted dialogue (AI off)"
	match model_status:
		"ready":
			return "Local AI ready - %s" % model_name.get_basename()
		"loading", "idle":
			return "Loading local model..."
		"missing":
			return "No model installed - scripted dialogue"
		_:
			return "Model unavailable - scripted dialogue"


func shutdown() -> void:
	_poll.stop()
	if _owns_process and pid > 0:
		OS.kill(pid)
	pid = -1
	is_ready = false


func _exit_tree() -> void:
	shutdown()
