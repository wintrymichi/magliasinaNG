extends Node
## Frame times on a real graphics card, along a road that is always the same.
##   first the road, once:  godot --headless --fixed-fps 120 --path godot/game res://tests/bench.tscn -- --packages=<f> \
##       --spawn=magliaso --record=<path.json> [--seconds=70] [--speed=16]
##   then the measure:      godot --path godot/game --disable-vsync res://tests/bench.tscn -- --packages=<f> --spawn=magliaso \
##       --road=<path.json> [--size=2560x1440] [--speed=16] [--mute=1]
##   --turn: the camera looks once round on the way (with a short road and --speed=1.2: a place, not a drive)
##   --where: means every 40 m; --slow: what happened in each frame over 13 ms
##   or a film:             godot ... --write-movie <a.avi> --fixed-fps 60 --resolution 1280x720 ... --road=<path.json> --film=20 --from=100
##   or pictures (--still: only the world follows the drive, the camera does not) every some metres:  ... --road=<path.json> --every=0.5 --count=80 --from=100 --out=<folder> --tag=x
## The camera drives along the recorded road at a fixed speed whatever the frame rate, the car stands still at the start.

## The last node of the frame to be processed.
class Tail extends Node:
	var clock: Dictionary
	var what := ""
	func _process(_dt: float) -> void:
		var now := Time.get_ticks_usec()
		if now - clock.done > 1000 and what != "" and clock.done > clock.post:
			clock.who = clock.get("who", "") + "%s %.1f, " % [what, (now - clock.done) / 1000.0]
		clock.done = now


var road: Array = []           # [tile x, tile y, x, y, z] every half metre


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var wh := Game.option("size", "2560x1440").split("x")
	if DisplayServer.get_name() != "headless":
		get_window().mode = Window.MODE_WINDOWED
		get_window().borderless = true
		get_window().size = Vector2i(int(wh[0]), int(wh[1]))
		get_window().position = DisplayServer.screen_get_position(get_window().current_screen)
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	if Game.option("record") != "":
		await _record(g)
		return
	road = JSON.parse_string(FileAccess.get_file_as_string(Game.option("road")))
	g.hud.visible = false
	g.set_process(false)
	g.set_physics_process(false)
	g.car.freeze = true
	var cam := Camera3D.new()
	cam.far = g.camera.far
	cam.near = g.camera.near
	cam.fov = 65
	add_child(cam)
	cam.make_current()
	_put(g, cam, float(Game.option("from", "0")))
	await g.world.load_now(1e9)
	for i in 90:
		await get_tree().process_frame
	if "--no-sun-shadow" in OS.get_cmdline_user_args():
		for l: DirectionalLight3D in g.find_children("*", "DirectionalLight3D", true, false):
			l.shadow_enabled = false
	if Game.option("jitter") != "":
		await _jitter(g, cam)
		return
	if Game.option("every") != "":
		await _pictures(g, cam)
		return
	var speed := float(Game.option("speed", "16"))
	if Game.option("film") != "":          # with --write-movie: so many seconds, 60 frames each
		for i in int(float(Game.option("film")) * 60.0):
			_put(g, cam, float(Game.option("from", "0")) + i / 60.0 * speed)
			await get_tree().process_frame
		get_tree().quit()
		return
	var long := (road.size() - 60) * 0.5
	var times := PackedFloat32Array()
	var gpu := PackedFloat32Array()
	var vp := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(vp, true)
	var t0 := Time.get_ticks_usec()
	var last := t0
	var draws := 0.0
	var tris := 0.0
	var most := 0.0
	var slow_ones := PackedStringArray()
	var clock := {"done": 0, "pre": 0, "post": 0}
	RenderingServer.frame_pre_draw.connect(func() -> void: clock.pre = Time.get_ticks_usec())
	RenderingServer.frame_post_draw.connect(func() -> void: clock.post = Time.get_ticks_usec())
	var tail := Tail.new()
	tail.clock = clock
	tail.process_priority = 1 << 20
	add_child(tail)
	if "--slow" in OS.get_cmdline_user_args():          # who takes the time: a clock behind each part of the game
		for c in g.get_children():
			var t := Tail.new()
			t.clock = clock
			t.what = c.name if not c.get_script() else (c.get_script() as Script).resource_path.get_file()
			g.add_child(t)
			g.move_child(t, c.get_index() + 1)
	var had := 0
	var mem := Vector2.ZERO
	var pipes := 0
	var nodes := 0
	var seen := 0.0
	while true:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		times.append((now - last) / 1000.0)
		var last_was := last
		last = now
		gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(vp))
		if "--slow" in OS.get_cmdline_user_args() and times[-1] > 13.0:
			slow_ones.append("   parts of it: scripts %.1f, to the drawing %.1f, drawing %.1f, rest with physics %.1f ms" % [(clock.done - last_was) / 1000.0,
					(clock.pre - clock.done) / 1000.0, (clock.post - clock.pre) / 1000.0, (now - clock.post) / 1000.0] + "; " + str(clock.get("who", "")))
			slow_ones.append("BENCH slow at %.1f m: %.1f ms, GPU %.1f, draw %.1f + setup %.1f; new buffers %.1f MB, textures %.1f MB, nodes %d, pipelines %d; added %d %s, trees %s" % [seen, times[-1], gpu[-1],
					RenderingServer.viewport_get_measured_render_time_cpu(vp), RenderingServer.get_frame_setup_time_cpu(),
					(Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED) - mem.x) / 1e6, (Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) - mem.y) / 1e6,
					int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)) - nodes, _pipelines() - pipes, g.world.stats.added - had, g.world.stats.worst_kind, g.world.trees._task])
		clock.who = ""
		had = g.world.stats.added
		mem = Vector2(Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED), Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED))
		pipes = _pipelines()
		nodes = int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
		draws += Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
		tris += Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)
		most = maxf(most, Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED))
		var at := float(Game.option("from", "0")) + (now - t0) / 1e6 * speed
		if at > long:
			break
		seen = at
		_put(g, cam, at)
	for x in slow_ones:
		print(x)
	var n := times.size()
	var sum := 0.0
	if "--where" in OS.get_cmdline_user_args():
		var by := {}
		var way := 0.0
		for i in n:
			way += times[i] / 1000.0 * speed
			var e: Array = by.get_or_add(int(way / 40.0) * 40, [0, 0.0, 0.0, 0.0])
			e[0] += 1
			e[1] += times[i]
			e[2] += gpu[i]
			e[3] = maxf(e[3], times[i])
		for k in by:
			print("BENCH at %d m: %.1f ms, GPU %.1f ms, longest %.1f ms" % [k, by[k][1] / by[k][0], by[k][2] / by[k][0], by[k][3]])
	for t in times:
		sum += t
	var worst := times.duplicate()
	worst.sort()
	var slow := worst.slice(n - maxi(1, n / 100))
	var s := 0.0
	for t in slow:
		s += t
	gpu.sort()
	var gs := 0.0
	for t in gpu:
		gs += t
	print("BENCH %s %s %s: %d frames in %.1f s, mean %.1f fps, 1%% worst %.1f fps, longest %.1f ms, GPU mean %.2f ms, GPU 99%% %.2f ms, draws %d, triangles %.2f M, video memory %.0f MB" % [
			Game.option("tag", "-"), Game.option("spawn"), Game.option("size", "2560x1440"), n, sum / 1000.0, 1000.0 * n / sum, 1000.0 * slow.size() / s, worst[-1], gs / n, gpu[int(n * 0.99)],
			draws / n, tris / n / 1e6, most / 1e6])
	get_tree().quit()


static func _pipelines() -> int:
	return int(Performance.get_monitor(Performance.PIPELINE_COMPILATIONS_DRAW) + Performance.get_monitor(Performance.PIPELINE_COMPILATIONS_SURFACE) + Performance.get_monitor(Performance.PIPELINE_COMPILATIONS_MESH) + Performance.get_monitor(Performance.PIPELINE_COMPILATIONS_SPECIALIZATION))


## The camera `at` metres along the road, 1.5 m up, looking along it.
func _put(g: Game, cam: Camera3D, at: float) -> void:
	var p := _point(at)
	var q := _point(at + 14.0)
	WorldOrigin.follow(p)
	p = _point(at)
	q = _point(at + 14.0)
	cam.look_at_from_position(p + Vector3(0, 1.5, 0), q + Vector3(0, 1.4, 0))
	if "--turn" in OS.get_cmdline_user_args():             # once round on the way: all that stands at this place
		cam.rotate_y(TAU * at / maxf((road.size() - 60) * 0.5, 1.0))
	g.world.focus = p
	g.world.velocity = (q - p).normalized() * float(Game.option("speed", "16"))      # as in a drive: standing, it loads more at once


func _point(at: float) -> Vector3:
	var i := clampi(int(at * 2.0), 0, road.size() - 2)
	var a := _scene(road[i])
	return a.lerp(_scene(road[i + 1]), clampf(at * 2.0 - i, 0.0, 1.0))


func _scene(r: Array) -> Vector3:
	return WorldOrigin.to_scene(Vector2i(int(r[0]), int(r[1])), Vector3(r[2], r[3], r[4]))


func _pictures(g: Game, cam: Camera3D) -> void:
	var from := float(Game.option("from", "0"))
	for i in int(Game.option("count", "10")):
		if i == 0 or not "--still" in OS.get_cmdline_user_args():
			_put(g, cam, from + i * float(Game.option("every")))
		else:                            # the world follows the drive, the camera does not: every change in the picture is a jump
			g.world.focus = _point(from + i * float(Game.option("every")))
		if float(Game.option("every")) > 5.0:
			await g.world.load_now(1e9)
		for f in 3:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s_%03d.png" % [Game.option("out"), Game.option("tag", "road"), i])
	print("pictures done; %d drawn nodes, room for the numbers of %d" % [g.world.find_children("*", "GeometryInstance3D", true, false).size(),
			int(ProjectSettings.get_setting("rendering/limits/global_shader_variables/buffer_size")) / 16])
	get_tree().quit()


## Flicker: at every spot (--every, --count) 12 frames, each --jitter metres further on, grey, one after the other in one raw file.
## A pixel that goes up and straight back flickers: tests/flicker.py counts them and draws where.
func _jitter(g: Game, cam: Camera3D) -> void:
	for i in int(Game.option("count", "8")):
		var at := float(Game.option("from", "0")) + i * float(Game.option("every", "80"))
		_put(g, cam, at)
		await g.world.load_now(1e9)
		var p := cam.position
		var ahead := -cam.basis.z
		for k in 20:
			await RenderingServer.frame_post_draw
		var f := FileAccess.open("%s/%s_%02d.raw" % [Game.option("out"), Game.option("tag", "jitter"), i], FileAccess.WRITE)
		for k in 12:
			if k == 6 and "--ranges" in OS.get_cmdline_user_args():      # the road wear without its detail distances: what jumps there?
				for n: GeometryInstance3D in g.world.find_children("*", "MeshInstance3D", true, false):
					if n.mesh and n.mesh.get_surface_count() and "world_blend" in str(n.mesh.surface_get_material(0).get("shader").resource_path if n.mesh.surface_get_material(0) is ShaderMaterial else ""):
						n.visibility_range_begin = 0.0
						n.visibility_range_end = 0.0
			cam.position = p + ahead * k * float(Game.option("jitter"))
			await get_tree().process_frame
			await RenderingServer.frame_post_draw
			var img := get_viewport().get_texture().get_image()
			img.convert(Image.FORMAT_L8)
			f.store_buffer(img.get_data())
	print("jitter done")
	get_tree().quit()


func _record(g: Game) -> void:
	var drv := SelfDriver.new()
	drv.top_speed = float(Game.option("speed", "16"))
	var last := Vector3.INF
	for i in int(float(Game.option("seconds", "70")) * 120):
		drv.drive(g.car, g.world)
		await get_tree().physics_frame
		var p := g.car.global_position
		if not road.is_empty():
			last = _scene(road[-1])
		while road.is_empty() or p.distance_to(last) >= 0.5:
			var at: Vector3 = p if road.is_empty() else last + (p - last).normalized() * 0.5
			var l := WorldOrigin.local_at(at)
			var t := WorldOrigin.tile_at(at)
			road.append([t.x, t.y, l.x, l.y, l.z])
			last = _scene(road[-1])
	FileAccess.open(Game.option("record"), FileAccess.WRITE).store_string(JSON.stringify(road))
	print("road of %.0f m, at the end %d km/h" % [road.size() * 0.5, g.car.speed * 3.6])
	get_tree().quit()
