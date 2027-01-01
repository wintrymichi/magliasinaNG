extends Node
## Inside the exported build: --plan=blows --kinds=vehicle,house,tree_,lamp : every kind twice; --plan=drive : along the road with traffic.
var g: Game
var _t := PackedFloat32Array()
var _keep := false
var _last := 0
var _at := 0
var _touch := ""
var run_m := 16.0
var room_m := 0.0
var _tried := {}
var _fps := Vector2.ZERO

func _ready() -> void:
	_go.call_deferred()

func _process(_dt: float) -> void:
	var now := Time.get_ticks_usec()
	if _keep:
		_t.append((now - _last) / 1000.0)
		if _watch.is_valid() and now - _last > 60000:
			_note.append("%.0f ms: gpu %.1f, draw cpu %.1f, physics %.1f, script %.1f, contacts %d, active %d, objects %d, prims %d" % [(now - _last) / 1000.0, RenderingServer.viewport_get_measured_render_time_gpu(_watch),
					RenderingServer.viewport_get_measured_render_time_cpu(_watch), Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0, Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0,
					Performance.get_monitor(Performance.PHYSICS_3D_COLLISION_PAIRS), Performance.get_monitor(Performance.PHYSICS_3D_ACTIVE_OBJECTS),
					Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME), Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)])
	_last = now

func _go() -> void:
	while not get_tree().current_scene is Game:
		await get_tree().process_frame
	g = get_tree().current_scene
	if Game.option("plan") == "first":
		await _first("start", false)
		await get_tree().create_timer(2.0).timeout
		for s: Dictionary in g.world.index.spawns:
			if s.name in ["ti_0_0_spawn_magliaso_paese", "ti_1_0_spawn_paradiso"]:
				g.menu.jump.emit(s)
				await _first(s.name, true)
				await get_tree().create_timer(2.0).timeout
		print("PROBE end")
		get_tree().quit()
		return
	await g.ready_to_drive
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await _travel(Game.option("place", "ti_0_0_spawn_magliaso_paese"))
	await get_tree().create_timer(4.0).timeout
	print("PROBE ready ", Time.get_ticks_msec() / 1000.0, " s; quality ", Graphics.get_option("quality"), " window ", get_window().size)
	if Game.option("plan") == "many":
		await _many()
	elif Game.option("plan") == "drive":
		await _drive()
	else:
		var out := []
		g.car.struck.connect(func(what: Object, _i: Vector3, _p: Vector3) -> void: _touch = str(what.get_meta_list()))
		for n in 2:
			for k: String in Game.option("kinds", "vehicle,house,tree_,light_single").split(","):
				# until the right thing broke; a try that missed is told too
				for i in 6:
					var r: Array = await _blow(k, _tried.get(k, 0))
					_tried[k] = _tried.get(k, 0) + 4
					out.append("PROBE %s %d%s: %s" % [k, n + 1, "" if r[0] else " (missed)", r[1]])
					if r[0]:
						break
		for l: String in out:
			print(l)
	print("PROBE end")
	get_tree().quit()

## The pictures 1..24 of the world after the loading, and later ones; `bare`: without the fading loading page before them.
func _first(name_: String, bare: bool) -> void:
	while not get_viewport().disable_3d:
		await get_tree().process_frame
	while get_viewport().disable_3d:
		await get_tree().process_frame
	if bare:
		g.menu.close()
	var pics := []
	var t0 := Time.get_ticks_msec()
	for i in 200:
		if bare:
			for c in get_tree().root.find_children("*", "CanvasLayer", true, false):
				c.visible = false
		await RenderingServer.frame_post_draw
		if i in [0, 1, 2, 4, 8, 12, 16, 20, 23, 40, 80, 199]:
			var im := get_viewport().get_texture().get_image()
			im.resize(800, 450)
			im.convert(Image.FORMAT_RGB8)
			pics.append(im)
	print("PROBE first pictures of %s: 200 in %d ms" % [name_, Time.get_ticks_msec() - t0])
	var sheet := Image.create_empty(3200, 1350, false, Image.FORMAT_RGB8)
	for i in pics.size():
		sheet.blit_rect(pics[i], Rect2i(0, 0, 800, 450), Vector2i(i % 4 * 800, i / 4 * 450))
	sheet.save_jpg("TD_ROOT/prova/out/first_%s_%s.jpg" % [Game.option("tag", "x"), name_], 0.9)


func _travel(n: String) -> void:
	for s: Dictionary in g.world.index.spawns:
		if s.name == n:
			g.menu.jump.emit(s)
			await g.ready_to_drive
			g.menu.close()
			return
	print("PROBE no place ", n)

func _times(secs: float) -> String:
	_t.clear()
	_keep = true
	await get_tree().create_timer(secs).timeout
	_keep = false
	return _sum()

## One blow after the other; every frame over 60 ms is told with what the time went into.
func _many() -> void:
	var rid := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(rid, true)
	seed(int(Game.option("seed", "1")))
	var k := Game.option("kinds", "house")
	for i in int(Game.option("times", "20")):
		_note = []
		_watch = rid
		var r: Array = await _blow(k, i * 3)
		_watch = RID()
		print("PROBE many %d %s; pieces moving %d lying %d, card memory %.0f MB; %s" % [i, r[1], g.destruction.rubble.live.size(), g.destruction.rubble.kept.size(),
				Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0, _note.slice(0, 6)])

var _note := []
var _watch := RID()


func _sum() -> String:
	var sum := 0.0
	var late := []
	for x in _t:
		sum += x
		if x > 25.0 and late.size() < 12:
			late.append("%.0f at %.2f s" % [x, sum / 1000.0])
	var a := _t.duplicate()
	a.sort()
	var k := maxi(1, a.size() / 100)
	var bad := 0.0
	for i in k:
		bad += a[a.size() - 1 - i]
	return "1 %% worst %.0f fps, longest %.1f ms, median %.1f, 99%% %.1f, over 25 ms %d of %d, %s" % [1000.0 * k / bad, a[-1], a[a.size() / 2], a[int(a.size() * 0.99)],
			Array(a).filter(func(x: float) -> bool: return x > 25.0).size(), a.size(), late]

func _blow(k: String, n: int) -> Array:
	g.damage.repair()
	g.car.linear_velocity = Vector3.ZERO
	var from: Vector3
	var dir: Vector3
	var v := 60.0 / 3.6
	if k == "vehicle":
		await _travel(Game.option("place", "ti_0_0_spawn_magliaso_paese"))
		var best: Array = []
		for i in 3000:
			await get_tree().physics_frame
			for q: Array in g.traffic.near:
				var at: Transform3D = g.traffic.pose(q)
				var d := -at.basis.z
				var back := at.origin - d * 13.0
				if q[0] in g.traffic.bodies.taken or absf(d.y) > 0.06:
					continue
				var alone := true
				for o: Array in g.traffic.near:
					alone = alone and (o == q or g.traffic.pose(o).origin.distance_to(back) > 6.0)
				var h := _ray(back + Vector3(0, 3, 0), back - Vector3(0, 4, 0))
				if alone and not h.is_empty() and h.normal.y > 0.97 and _ray(h.position + Vector3(0, 0.9, 0), at.origin + Vector3(0, 0.9, 0) - d * 3.0).is_empty():
					best = [h.position, d, (q[3] - q[1]).length() / Traffic.STEP]
			if best:
				break
		if best.is_empty():
			return [false, "nothing to hit"]
		from = best[0]
		dir = best[1]
		v += best[2]
	else:
		run_m = 9.0 if k != "house" else 16.0
		room_m = 12.0 if k == "tree_" else 0.0
		var s := await _find(k, n)
		if s.is_empty():
			return [false, "nothing to hit"]
		from = s.from
		dir = s.dir
	dir = Vector3(dir.x, 0, dir.z).normalized()
	g.car.global_transform = Transform3D(Basis.looking_at(dir), from + Vector3(0, 0.55, 0))
	g.car.linear_velocity = dir * v
	g.car.angular_velocity = Vector3.ZERO
	g.car._last_v = g.car.linear_velocity
	for w in g.car.wheels:
		w.spin = v / w.radius
	_touch = ""
	var broken := {}
	var tell := func(what: String, _at_: Vector3, _lost: float) -> void: broken[what] = true
	g.destruction.broke.connect(tell)
	var r := await _times(3.0)
	g.destruction.broke.disconnect(tell)
	var ok: bool = {"vehicle": "traffic" in _touch, "house": broken.has("wall"), "tree_": broken.has("wood"), "light_single": broken.has("metal")}.get(k, false)
	return [ok, "%s; touched %s, broke %s, wrecks %d" % [r, _touch, broken.keys(), g.traffic.bodies.wrecks.size() if g.traffic else 0]]

## The roads of the races 001 (Magliaso) and 102 (Lugano), open, with the traffic of --amount on them; brakes for what is in front.
func _drive() -> void:
	Driving._cfg.set_value("driving", "traffic", int(Game.option("amount", "2")))
	var Racer: GDScript = load("TD_ROOT/prova/race_driver.gd")
	if Game.option("full") != "":
		get_window().mode = Window.MODE_FULLSCREEN
	for id: String in Game.option("lines", "001,102").split(","):
		g.trial.start(g.trial.book.find(id))
		await g.ready_to_drive
		var line: RaceLine = g.trial.line
		g.trial.stop()
		await get_tree().create_timer(6.0).timeout
		g.car.handbrake = 0.0
		var way: RefCounted = Racer.new(line, 50.0 / 3.6, 5.0)
		var far := 0.0
		var hits := 0
		var held := 0
		var end := Time.get_ticks_msec() + 30000
		_t.clear()
		_keep = true
		while Time.get_ticks_msec() < end:
			way.drive(g.car)
			var f := -g.car.global_basis.z
			for q: Array in g.traffic.near:
				var o: Vector3 = g.traffic.pose(q).origin - g.car.global_position
				if o.dot(f) > 0.0 and o.dot(f) < 6.0 + absf(g.car.speed) * 1.2 and absf(o.cross(f).y) < 1.6:
					g.car.gas = 0.0
					g.car.brake = 0.7
					held += 1
					break
			await get_tree().physics_frame
			far += g.car.linear_velocity.length() / 120.0
			hits += 1 if g.car.hit > 0.3 else 0
		_keep = false
		var sum := 0.0
		for x in _t:
			sum += x
		print("PROBE road %s, %s, quality %d, traffic %s: mean %.0f fps, %.0f m, blows %d, braked %d of 3600 steps, cars %s; %s" % [id, get_window().size, Graphics.get_option("quality"), Game.option("amount", "2"), 1000.0 * _t.size() / sum, far, hits, held, g.traffic.stats, _sum()])
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg("TD_ROOT/prova/out/road_%s_%s.jpg" % [id, Game.option("amount", "2")], 0.9)


func _ray(a: Vector3, b: Vector3, mask := 1) -> Dictionary:
	return g.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, mask, [g.car.get_rid()]))


func _find(what: String, nth: int) -> Dictionary:
	var list := []
	var home := g.car.global_position
	# by the clock: without a display 200 frames are over before the workers have read anything
	var t0 := Time.get_ticks_msec()
	var idle := 0
	while idle < 20 and Time.get_ticks_msec() - t0 < 40000:
		g.destruction._watch()
		g.destruction._prepare()
		await get_tree().physics_frame
		idle = idle + 1 if g.destruction._tasks.is_empty() and g.world._queue.is_empty() else 0
	print("waited %d ms for the meshes near the car" % (Time.get_ticks_msec() - t0))
	if what in ["house", "inner", "wall"]:
		for t: Node3D in g.destruction._holders:
			for h: MeshCut.Holder in g.destruction._holders[t]:
				if h.solid or not h.ready or h.split or h.node.is_in_group("g_walls") != (what == "wall"):
					continue
				for s in h.surfaces.size():
					if not ("plaster" in h.kinds[s] or "stone" in h.kinds[s]):
						continue
					for k in h.surfaces[s][Mesh.ARRAY_INDEX].size() / 3:
						var c := h.corners(s << 24 | k)
						var n := (c[2] - c[0]).cross(c[1] - c[0])
						if n.length() < 8.0 or absf(n.normalized().y) > 0.1:
							continue
						var p := (c[0] + c[1] + c[2]) / 3.0 + h.node.global_position
						if p.distance_to(home) < 160.0:
							list.append([p.distance_to(home), p, n.normalized()])
	elif what == "sign":
		for t: Node3D in g.destruction._holders:
			for h: MeshCut.Holder in g.destruction._holders[t]:
				if h.split and h.ready:
					for part in h.parts:
						var p: Vector3 = part.box.get_center() + h.node.global_position
						if part.box.size.y > 1.6:
							list.append([p.distance_to(home), p, Vector3.ZERO])
	else:
		var part: String = {"rail": "guardrails_basic_0", "tree": "tree_", "hedge": "cypress_hedge"}.get(what, what)
		for t: Variant in g.solids._tiles:
			for e: Dictionary in g.solids._tiles[t]:
				if part in e.chunk.mesh.resource_path:
					for i in e.chunk.xf.size() / 12:
						var x := NearSolids._xf(e.chunk, i)
						var p: Vector3 = t.position + e.chunk.position + x.origin
						list.append([p.distance_to(home), p, x.basis.z.normalized() if what == "rail" else Vector3.ZERO])
	list.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	print("%d of %s" % [list.size(), what])
	var run := run_m
	var skew := deg_to_rad(float(Game.option("angle", "0")))
	for l: Array in list.slice(0, 1500):
		for a in 1 if l[2] != Vector3.ZERO and what != "rail" else (1 if what == "rail" else 12):
			var n: Vector3 = l[2] if l[2] != Vector3.ZERO else Vector3(sin(a * TAU / 12), 0, cos(a * TAU / 12))
			var dir := (-Vector3(n.x, 0, n.z).normalized()).rotated(Vector3.UP, skew)
			var p: Vector3 = l[1]
			var ok := true
			var down := _ray(p - dir * run + Vector3(0, 3, 0), p - dir * run - Vector3(0, 6, 0))
			if down.is_empty() or down.normal.y < 0.97:
				continue
			for f: float in [0.75, 0.5, 0.25, 0.1]:
				var q := _ray(p - dir * run * f + Vector3(0, 3, 0), p - dir * run * f - Vector3(0, 6, 0))
				ok = ok and not q.is_empty() and q.normal.y > 0.95 and absf(q.position.y - down.position.y) < 1.0
			# at a rail from the road, not from the bank behind it
			if what == "rail" and absf(down.position.y - _ray(p - dir * 1.6 + Vector3(0, 2, 0), p - dir * 1.6 - Vector3(0, 6, 0)).get("position", Vector3.INF).y) > 0.45:
				ok = false
			if not ok:
				continue
			for x: float in [-0.9, 0.0, 0.9]:
				var side := dir.cross(Vector3.UP) * x
				var from: Vector3 = down.position + Vector3(0, 0.8, 0) + side
				ok = ok and _ray(from, from + dir * (run - 1.5)).is_empty() and _ray(from, from + dir * (run - 2.0), 14).is_empty()
			if ok and what in ["house", "inner", "wall"]:
				ok = not _ray(down.position + Vector3(0, 0.8, 0), down.position + Vector3(0, 0.8, 0) + dir * (run + 1.0)).is_empty()
			var back := dir.cross(Vector3.UP) * float(Game.option("aside", "6"))
			var eye: Vector3 = p - dir * float(Game.option("back", "7")) + back
			eye.y = down.position.y + float(Game.option("up", "2.6"))
			ok = ok and _ray(eye, Vector3(p.x, eye.y - 1.0, p.z) - dir * 0.6).is_empty()        # the picture sees the place
			var room := room_m
			ok = ok and (room == 0.0 or _ray(Vector3(p.x, eye.y - 1.0, p.z) - dir * 1.2, eye).is_empty())
			for x: float in [-0.5, 0.0, 0.5] if room > 0.0 else []:
				var o := Vector3(p.x, down.position.y + 1.6, p.z) + dir * 1.2
				ok = ok and _ray(o, o + dir.rotated(Vector3.UP, x) * room).is_empty()
			if not ok:
				continue
			nth -= 1
			if nth < 0:
				return {"at": p, "dir": dir, "from": down.position}
	return {}


