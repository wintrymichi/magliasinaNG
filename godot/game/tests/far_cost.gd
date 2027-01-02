extends Node
## What the far woods cost on a real card: the same ways again and again in one start, each time with other parts of them switched off.
##   godot --path godot/game --disable-vsync res://tests/far_cost.tscn -- --packages=<f> --spawn=<name> --quality=3 --traffic=0 --time=3 \\
##       "--ways=<flight.json>,89,2800,all|old|all;<motorway.json>,33.3,900,all|old"
## A way: file as bench.gd records it (a point every half metre), metres a second, metres, sets (all|old|...). The sets are turned about, so a drift of the card shows. "none" only with --far_trees=0: the index is built for it.
# single trees, shadows, thinned, keep, shade_keep, shadow_end
const A := Vector3(2300, 5600, 0.42)
const S := Vector3(1700, 3600, 0.35)
const SETS := {"now": [true, true, true, Vector3(1700, 4600, 0.34), Vector3(1536, 2300, 0.12), 3300.0], "none": [false, false, true, A, S, 3300.0],
		"all": [true, true, true, A, S, 4600.0], "old": [true, true, false, A, A, 4600.0], "first": [true, true, true, A, A, 4600.0], "noshade": [true, false, true, A, S, 4600.0],
		"end": [true, true, true, A, S, 3300.0], "tight": [true, true, true, Vector3(1700, 4600, 0.34), Vector3(1500, 2900, 0.3), 3300.0]}

var g: Game
var cam := Camera3D.new()
var road: Array = []


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var wh := Game.option("size", "2560x1440").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	g.hud.visible = false
	g.set_process(false)
	g.set_physics_process(false)
	g.car.freeze = true
	cam.far = g.camera.far
	cam.near = g.camera.near
	cam.fov = 65
	add_child(cam)
	cam.make_current()
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	var ways := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--ways="):
			ways = a.substr(7)
	for way in ways.split(";", false):
		var v := way.split(",")
		road = JSON.parse_string(FileAccess.get_file_as_string(v[0]))
		for s in v[3].split("|"):
			FarWood.singles = SETS[s][0]
			FarWood.shaded = SETS[s][1]
			FarWood.thinned = SETS[s][2]
			FarWood.keep = SETS[s][3]
			FarWood.shade_keep = SETS[s][4]
			FarWood.shadow_end = SETS[s][5]
			FarWood._near_shade.set_shader_parameter("shadow_end", FarWood.shadow_end)
			await _drive("%s %s" % [v[0].get_file().get_basename(), s], float(v[1]), float(v[2]))
	get_tree().quit()


func _drive(what: String, speed: float, metres: float) -> void:
	g.world.clear()
	_put(0.0, speed)
	await g.world.load_now(1e9)
	var since := Time.get_ticks_msec()
	while FarWood.waiting() > 0 and Time.get_ticks_msec() - since < 20000:
		await get_tree().process_frame
	for i in 60:
		await get_tree().process_frame
	var all := PackedFloat32Array()
	var card := 0.0
	var tris := 0.0
	var draws := 0.0
	var t0 := Time.get_ticks_usec()
	var last := t0
	var worst := [0.0, 0.0, ""]
	while true:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		all.append((now - last) / 1000.0)
		last = now
		var at := (now - t0) / 1e6 * speed
		if all[-1] > worst[0]:
			worst = [all[-1], at, str(g.world.took) + " " + str(g.world.stats.worst_kind)]
		card += RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid())
		tris += Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)
		draws += Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
		if at > metres:
			break
		_put(at, speed)
	var n := all.size()
	var sum := 0.0
	for t in all:
		sum += t
	all.sort()
	var slow := 0.0
	for t in all.slice(n - maxi(1, n / 100)):
		slow += t
	print("COST %-20s mean %.1f fps, 1 %% worst %.1f, longest %.1f ms at %d m (%s); card %.2f ms, %.2f M triangles, %d draws, %d frames" % [what, 1000.0 * n / sum,
			1000.0 * maxi(1, n / 100) / slow, worst[0], worst[1], worst[2], card / n, tris / n / 1e6, draws / n, n])


func _put(at: float, speed: float) -> void:
	WorldOrigin.follow(_point(at))
	var p := _point(at)
	var q := _point(at + 14.0)
	cam.look_at_from_position(p + Vector3(0, 1.5, 0), q + Vector3(0, 1.4, 0))
	g.world.focus = p
	g.world.velocity = (q - p).normalized() * speed


func _point(at: float) -> Vector3:
	var i := clampi(int(at * 2.0), 0, road.size() - 2)
	return _scene(road[i]).lerp(_scene(road[i + 1]), clampf(at * 2.0 - i, 0.0, 1.0))


func _scene(r: Array) -> Vector3:
	return WorldOrigin.to_scene(Vector2i(int(r[0]), int(r[1])), Vector3(r[2], r[3], r[4]))
