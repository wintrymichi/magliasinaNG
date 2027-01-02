extends Node
## What the indirect light (world/light_field.gd) costs on a real card: the same places and the same drive with it and without, turn about in one
## run, and the card's own time for each of its steps.
##   godot --path godot/game res://tests/light_cost.tscn -- --packages=<f> --quality=3 --spawn=36,16,76,274,-221,0 --size=2560x1440 \
##       --places="36,16,76,274,-221,0;36,16,197.5,275.0,-264.2,-82" [--road=<json of bench.gd>] [--speed=20] [--seconds=5] [--turns=2] [--steps=1]

var g: Game
var cam: Camera3D
var bench: Node
var steps := {}                          # step -> its times, ms
var seen := -1
var frames := []                         # of the measure that runs: [ms, second, what light_field did (microseconds), tile being read, what the map did]
var most := {}                           # what -> [its longest, sum, frames] over the measure
var late := {}


## An option; a file <road>.more (JSON) takes the place of what the command line says: a start that waits in a queue can still be given others.
func _opt(k: String, otherwise := "") -> String:
	return str(late[k]) if late.has(k) else Game.option(k, otherwise)


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	if FileAccess.file_exists(Game.option("road") + ".more"):
		late = JSON.parse_string(FileAccess.get_file_as_string(Game.option("road") + ".more"))
	var wh := Game.option("size", "2560x1440").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	g.light_field.steps_a_frame = int(Game.option("steps", "1"))
	g.light_field.clocked = true
	g.hud.offset.x = 9999
	var vp := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(vp, true)
	print("COST card %s, %s, quality %d" % [RenderingServer.get_video_adapter_name(), RenderingServer.get_current_rendering_driver_name(), Graphics.get_option("quality")])
	print("COST ray queries on this driver: %s" % RenderingServer.get_rendering_device().has_feature(RenderingDevice.SUPPORTS_RAY_QUERY))
	for p in _opt("places").split(";", false):
		var at := p.split_floats(",")
		await g.jump_to({"name": "place", "tile": Vector2i(int(at[0]), int(at[1])), "p": Vector3(at[2], at[3], at[4]), "yaw": deg_to_rad(at[5])})
		await g.world.load_now(1e9)
		g.car.freeze = true
		for i in 120:
			await get_tree().process_frame
		for turn in int(_opt("turns", "2")):
			g.light_field.pieces = [2, 1, 4][turn % 3]
			for v in 2:
				Graphics.set_option("indirect", v, false)
				for i in 120:                # a change of the choices makes programs again for a while
					await get_tree().process_frame
				if v == 1:                   # the whole grid is made again
					await _finish()
					if _opt("working", "1") == "1":
						for i in 60:
							await get_tree().process_frame
						g.light_field.clear()
						var work := await _measure(8.0, func(_s: float) -> bool: return not g.light_field.done())
						_tell(p + " 1 WORKING", work)
						await _finish()
				for i in 30:
					await get_tree().process_frame
				_tell("%s %d" % [p, v], await _measure(float(_opt("seconds", "5")), Callable()))
				if _opt("hours") != "":           # the sun goes on by half an hour: all tiles get new light
					await _finish()
					g.daylight.hour += 0.5 if g.daylight.hour < 14.0 else -0.5
					_tell("%s %d OTHER HOUR" % [p, v], await _measure(4.0, Callable()))
	g.light_field.pieces = 2
	if Game.option("road") != "":
		g.car.freeze = true
		bench = load("res://tests/bench.gd").new()     # its road and _put, without its run
		bench.road = JSON.parse_string(FileAccess.get_file_as_string(_opt("path", Game.option("road"))))
		g.set_process(false)
		g.set_physics_process(false)
		cam = Camera3D.new()
		cam.far = g.camera.far
		cam.near = g.camera.near
		cam.fov = 65
		add_child(cam)
		cam.make_current()
		var speed := float(_opt("speed", "20"))
		var far: float = (bench.road.size() - 60) * 0.5
		for turn in range(-1, int(_opt("turns", "2"))):       # the first only warms up, three times as fast
			for v in [1] if turn < 0 else [0, 1]:
				Graphics.set_option("indirect", v, false)
				bench._put(g, cam, 0.0)
				await g.world.load_now(1e9)
				await _finish()
				for i in 60:
					await get_tree().process_frame
				_tell("drive %d%s" % [v, " (warming up)" if turn < 0 else ""], await _measure(far / speed / (3.0 if turn < 0 else 1.0), func(s: float) -> bool:
					bench._put(g, cam, s * speed * (3.0 if turn < 0 else 1.0))
					return true))
		bench.free()
	for k: String in steps:
		var l: Array = steps[k]
		l.sort()
		print("COST step %-8s all %.1f ms, mean %.3f ms, median %.3f, 99 %% %.3f, longest %.3f, of %d" % [k, l.reduce(func(a: float, b: float) -> float: return a + b, 0.0), l.reduce(func(a: float, b: float) -> float: return a + b, 0.0) / l.size(),
				l[l.size() / 2], l[int(l.size() * 0.99)], l[-1], l.size()])
	get_tree().quit()


## The rest of the light, quickly and not measured.
func _finish() -> void:
	var was: int = g.light_field.steps_a_frame
	g.light_field.steps_a_frame = 12
	while not g.light_field.done():
		await get_tree().process_frame
	g.light_field.steps_a_frame = was


## Frame times for so many seconds, or while `goes` says so: [ms of each frame, the card's ms].
func _measure(seconds: float, goes: Callable) -> Array:
	var vp := get_viewport().get_viewport_rid()
	var ms := []
	var gpu := []
	frames = []
	most = {}
	g.light_field.spent = {}
	var t0 := Time.get_ticks_usec()
	var last := t0
	while true:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		ms.append((now - last) / 1000.0)
		var lf: LightField = g.light_field
		for k: String in lf.spent:
			var e: Array = most.get_or_add(k, [0, 0, 0])
			most[k] = [maxi(e[0], lf.spent[k]), e[1] + lf.spent[k], e[2] + 1]
		frames.append([ms[-1], (now - t0) / 1e6, lf.spent, str(lf._doing) if lf._task >= 0 else "-", "queue %d, jobs %d" % [g.world._queue.size(), g.world._jobs.size()]])
		lf.spent = {}
		if ms[-1] > 40.0 and _opt("road", "") == "":
			var f: LightField = g.light_field
			print("COST slow %.0f ms at %.1f s: reading %s, laying %s, standing %d, lit %d, tones %d; scripts %.1f ms, drawing %.1f ms" % [ms[-1], (now - t0) / 1e6, f._doing if f._task >= 0 else "-",
					not f._laying.is_empty(), f._there.size(), f._lit.size(), f._tones.size(), Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0,
					RenderingServer.viewport_get_measured_render_time_cpu(vp) + RenderingServer.get_frame_setup_time_cpu()])
		last = now
		gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(vp))
		_clock()
		var s := (now - t0) / 1e6
		if s > minf(seconds, 90.0) or goes.is_valid() and not goes.call(s):
			break
	return [ms, gpu]


func _clock() -> void:
	var rd := RenderingServer.get_rendering_device()
	if rd.get_captured_timestamps_frame() == seen:
		return
	seen = rd.get_captured_timestamps_frame()
	var from := {}
	for i in rd.get_captured_timestamps_count():
		var n := rd.get_captured_timestamp_name(i)
		if n.begins_with("light<"):
			from[n.substr(6)] = rd.get_captured_timestamp_gpu_time(i)
		elif n.begins_with("light>") and from.has(n.substr(6)):
			var what := n.substr(6) + ("/%d" % g.light_field.pieces if n.ends_with("solid") else "")
			(steps.get_or_add(what, []) as Array).append((rd.get_captured_timestamp_gpu_time(i) - from[n.substr(6)]) / 1e6)


func _tell(what: String, m: Array) -> void:
	var ms: Array = m[0]
	var gpu: Array = m[1]
	var sum: float = ms.reduce(func(a: float, b: float) -> float: return a + b, 0.0)
	ms.sort()
	gpu.sort()
	var n := ms.size()
	var slow := ms.slice(n - maxi(1, n / 100))
	print("COST %-42s %5d frames, mean %.1f fps (%.2f ms), slowest 1 %% %.1f fps, longest %.1f ms, GPU median %.2f ms, memory %.0f MB" % [what, n, 1000.0 * n / sum, sum / n,
			1000.0 * slow.size() / slow.reduce(func(a: float, b: float) -> float: return a + b, 0.0), ms[-1], gpu[n / 2], Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1e6])
	for k: String in most:
		print("COST    main thread %-13s longest %.2f ms, mean %.3f ms, in %d frames" % [k, most[k][0] / 1e3, most[k][1] / 1e3 / most[k][2], most[k][2]])
	frames.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
	for f: Array in frames.slice(0, 10):
		var did := ""
		for k: String in f[2]:
			if f[2][k] > 50:
				did += "%s %.2f  " % [k, f[2][k] / 1e3]
		print("COST    frame %.1f ms at %.1f s: %sreading %s, map %s" % [f[0], f[1], did, f[3], f[4]])
