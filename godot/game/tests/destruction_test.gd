extends Node
## Drives into things and tells what breaks and what it costs; with --out=<folder> also takes pictures (needs a window).
##   godot --fixed-fps 60 --path godot/game res://tests/destruction_test.tscn -- --packages=<f> --spawn=magliaso_paese \
##       --what=house [--kmh=60] [--nth=0] [--angle=0] [--out=<folder>] [--mute=1]
## --what: house, inner (on through the house), rail, tree, light, electric, sign, hedge, island (the post of a traffic island), or a part of a mesh's name.
## --twice=5: a second blow at the 5th place after it. --room=20: only where that many metres behind it are free. --film=1 saves every second frame. --wav=<file> records what is heard (without --fixed-fps). --real=1 without --fixed-fps measures frame times.

var g: Game
var fails := 0
var cam := Camera3D.new()
var out := Game.option("out")
var _n := 0
var second := false


func _ready() -> void:
	var px := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(int(px[0]), int(px[1]))
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	if out != "":
		await g.world.load_now(float(Game.option("reach", "700")))
	g.hud.visible = false
	cam.far = 30000
	cam.fov = 55
	add_child(cam)
	for i in 60:
		await get_tree().physics_frame
	seed(int(Game.option("seed", "3")))
	var what := Game.option("what", "house")
	var spot := await _find(what, int(Game.option("nth", "0")))
	if spot.is_empty():
		printerr("FAIL nothing to hit: ", what)
		get_tree().quit(1)
		return
	var rec := AudioEffectRecord.new()
	if Game.option("wav") != "":
		AudioServer.add_bus_effect(0, rec)
		rec.set_recording_active(true)
	await _run(spot, what)
	print("sounds ", g.car_sound.blows.stats)
	if Game.option("wav") != "":
		await get_tree().create_timer(2.5).timeout
		rec.set_recording_active(false)
		rec.get_recording().save_to_wav(Game.option("wav"))
	if Game.option("twice") != "":
		# the second blow of the session, at another place
		g.car.linear_velocity = Vector3.ZERO
		g.damage.repair()
		second = true
		spot = await _find(what, int(Game.option("nth", "0")) + int(Game.option("twice")))
		if spot.is_empty():
			fails += 1
			printerr("FAIL no second place")
		else:
			await _run(spot, what)
	print("FAILED: %d" % fails if fails else "all passed")
	get_tree().quit(1 if fails else 0)


func _ray(a: Vector3, b: Vector3, mask := 1) -> Dictionary:
	return g.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, mask, [g.car.get_rid()]))


## {at, n (towards the car), from, yaw} of the nearest thing with free ground in front.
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
	elif what in ["sign", "island"]:
		for t: Node3D in g.destruction._holders:
			for h: MeshCut.Holder in g.destruction._holders[t]:
				if h.split and h.ready and (what == "sign" or ".roads.islands_" in h.path):
					for part in h.parts:
						var p: Vector3 = part.box.get_center() + h.node.global_position
						if part.box.size.y > (1.6 if what == "sign" else 0.8):
							list.append([p.distance_to(home), p, Vector3.ZERO])
	else:
		var part: String = {"rail": "guardrail_0", "tree": "tree_", "hedge": "cypress_hedge"}.get(what, what)
		for t: Variant in g.solids._tiles:
			for e: Dictionary in g.solids._tiles[t]:
				if part in e.chunk.mesh.resource_path:
					for i in e.chunk.xf.size() / 12:
						var x := NearSolids._xf(e.chunk, i)
						var p: Vector3 = t.position + e.chunk.position + x.origin
						list.append([p.distance_to(home), p, x.basis.z.normalized() if "rail" in what else Vector3.ZERO])
	list.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	print("%d of %s" % [list.size(), what])
	var taken: Array[Vector3] = []
	var run := float(Game.option("run", "16"))
	var skew := deg_to_rad(float(Game.option("angle", "0")))
	for l: Array in list.slice(0, 1500):
		for a in 1 if l[2] != Vector3.ZERO else 12:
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
			var room := float(Game.option("room", "0"))
			ok = ok and (room == 0.0 or _ray(Vector3(p.x, eye.y - 1.0, p.z) - dir * 1.2, eye).is_empty())
			for x: float in [-0.5, 0.0, 0.5] if room > 0.0 else []:
				var o := Vector3(p.x, down.position.y + 1.6, p.z) + dir * 1.2
				ok = ok and _ray(o, o + dir.rotated(Vector3.UP, x) * room).is_empty()
			if not ok:
				continue
			# --apart=30: each spot so many metres from those before it, so that it is another house
			var apart := float(Game.option("apart", "0"))
			if apart > 0.0 and taken.any(func(o: Vector3) -> bool: return o.distance_to(p) < apart):
				continue
			taken.append(p)
			nth -= 1
			if nth < 0:
				return {"at": p, "dir": dir, "from": down.position}
	return {}


func _shot(name: String) -> void:
	if out == "" or DisplayServer.get_name() == "headless":
		return
	await RenderingServer.frame_post_draw
	get_window().get_texture().get_image().save_jpg("%s/%s_%s.jpg" % [out, Game.option("tag", "d"), name], 0.92)


func _look(from: Vector3, to: Vector3) -> void:
	cam.make_current()
	cam.look_at_from_position(from, to)


func _run(s: Dictionary, what: String) -> void:
	var kmh := float(Game.option("kmh", "60"))
	var dir: Vector3 = s.dir
	var side := dir.cross(Vector3.UP)
	print("at %s tile %s, from %s" % [s.at, WorldOrigin.tile_at(s.at), s.from])
	var solid := []
	g.destruction.broke.connect(func(w: String, _at: Vector3, lost: float) -> void: solid.append("%s -%.1f m/s" % [w, lost]))
	g.car.place(s.from + Vector3(0, 0.03, 0), atan2(-dir.x, -dir.z))
	# the ground there may still have to come
	for i in 600:
		await get_tree().physics_frame
		g.car.place(s.from + Vector3(0, 0.03, 0), atan2(-dir.x, -dir.z))
		if i > 40 and g.world._near_queue.is_empty() and not g.world._jobs.values().any(func(j: Dictionary) -> bool: return j.kind in ["cell", "ground"]) \
				and g.destruction._tasks.is_empty() and TreeParts.idle():
			break
	g.solids._scan(s.at, s.at)
	for i in 20:
		await get_tree().physics_frame
	var ground: float = s.from.y
	var eye: Vector3 = s.at - dir * float(Game.option("back", "7")) + side * float(Game.option("aside", "6"))
	eye.y = ground + float(Game.option("up", "2.6"))
	var aim := Vector3(s.at.x, ground + 1.2, s.at.z)
	_look(eye, aim)
	for i in 6:
		await get_tree().process_frame
	await _shot("0_before")
	var real := Game.option("real") != ""
	if real:
		out = ""
		for i in 0 if second or Game.option("twice") != "" else 2:
			g.destruction.on = false
			await _frames("standing, destruction off", 3.0)
			g.destruction.on = true
			await _frames("standing, destruction on ", 3.0)
	for i in 60:
		await get_tree().process_frame
	if Game.option("damage") == "0":
		g.damage.set_mode(CarDamage.OFF)
	g.destruction.on = Game.option("breaking") != "0"
	g.car.linear_velocity = dir * kmh / 3.6
	g.car._last_v = g.car.linear_velocity          # setting off is no blow
	for w in g.car.wheels:
		w.spin = kmh / 3.6 / w.radius
	g.destruction.stats.worst_ms = 0.0
	var lowest := kmh / 3.6
	var said := [0.0]
	var tell := func() -> void:
		if g.car.hit > said[0] + 0.5 and g.car.hit_on:
			said[0] = g.car.hit
			said.append("   touches %s %s, %.1f m/s, at %.1f m" % [g.car.hit_on.get_meta("stuff", g.car.hit_on.get_meta_list()), g.car.hit_on.get_meta("e").chunk.mesh.resource_path.get_file() if g.car.hit_on.has_meta("e") else "", g.car.hit, (g.car.global_position - s.from).dot(dir)])
	get_tree().physics_frame.connect(tell)
	if Game.option("trace") != "":
		var k := [0]
		get_tree().physics_frame.connect(func() -> void:
			k[0] += 1
			if (g.destruction.rails.held > 0.0 or Game.option("trace") == "2") and k[0] % int(Game.option("each", "3")) == 0:
				var c := g.car
				var deep := 0.0
				for p: Rails.Piece in g.destruction.rails.pieces.values():
					for b in p.bend:
						deep = maxf(deep, absf(b))
				print("  %.1f m, speed %s, force %.0f kN, bent %.2f, up %.2f, turn %s" % [(c.global_position - s.from).dot(dir), (c.linear_velocity).snapped(Vector3.ONE * 0.1), g.destruction.rails.held / 1000.0, deep, c.global_basis.y.y, c.angular_velocity.snapped(Vector3.ONE * 0.1)]))
	# printed at the end: writing to a busy disk holds the picture for up to 60 ms
	var film := Game.option("film") != ""
	var t0 := Time.get_ticks_usec()
	var frames: Array[float] = []
	var secs := float(Game.option("seconds", "4"))
	var gas := float(Game.option("gas", "0"))
	if real:
		await _frames("the crash, 3 s           ", 3.0)
		await _frames("after it, rubble lying   ", 3.0)
		secs = 0.0
		frames = [0.0]
	for i in int(secs * 60):
		g.car.gas = gas
		await get_tree().process_frame
		var t1 := Time.get_ticks_usec()
		frames.append((t1 - t0) / 1000.0)
		t0 = t1
		lowest = minf(lowest, g.car.linear_velocity.length())
		if film and i % 2 == 0 or i in [int(16 / (kmh / 3.6) * 60) + 4, int(16 / (kmh / 3.6) * 60) + 24]:
			await _shot("%04d" % i if film else "hit_%d" % i)
			t0 = Time.get_ticks_usec()
	for i in 60:
		await get_tree().process_frame
	await _shot("9_after")
	_look(aim - dir * 3.0 + side * 1.2 + Vector3(0, 0.9, 0), aim + dir * 3.0 - Vector3(0, 0.3, 0))
	for i in 4:
		await get_tree().process_frame
	await _shot("9_near")
	frames.sort()
	get_tree().physics_frame.disconnect(tell)
	for l: String in said.slice(1):
		print(l)
	var d := g.destruction
	print("%s at %.0f km/h: broke %s; car now %.1f m/s, %.1f m on, height %.2f, upright %.2f; hit %.1f" % [what, kmh, solid, g.car.linear_velocity.length(),
			(g.car.global_position - s.from).dot(dir), g.car.global_position.y - ground, g.car.global_basis.y.y, said[0]])
	print("last wall, microseconds: ", d.stats.get("last"), " slowest mesh ", d.stats.get("slowest"), " not ready ", d.stats.get("late"), "; held by ", d.stats.get("held"), "; worst step in parts ", d.stats.get("worst"))
	if what == "island":                     # does the post lie, or does it hang in the air?
		for b: Node in d.rubble.find_children("*", "PhysicsBody3D", true, false):
			for c in b.get_children():
				if b.get_meta("stuff", "") == "metal" and c is CollisionShape3D and c.shape is BoxShape3D and c.shape.size.y > 0.5 and c.global_position.distance_to(s.at) < 40.0:
					var t: Transform3D = c.global_transform
					var low := INF
					for k in 8:
						low = minf(low, (t * (c.shape.size * (Vector3(k & 1, k >> 1 & 1, k >> 2) - Vector3.ONE * 0.5))).y)
					var q := PhysicsRayQueryParameters3D.create(t.origin, t.origin + Vector3.DOWN * 5.0, Car.GROUND | Car.FIXED)
					var under := get_viewport().world_3d.direct_space_state.intersect_ray(q)
					var air: float = low - under.position.y if under else INF
					print("the post (%s, %s): upright %.2f, its lowest point %.2f m over the ground, %.1f m from its place" % [b.get_meta("stuff", "?"), c.shape.size, absf(t.basis.y.y), air, t.origin.distance_to(s.at)])
					if air > 0.3 or absf(t.basis.y.y) > 0.9 and c.shape.size.y > 1.0:      # a short stump may stand
						fails += 1
						printerr("FAIL the post hangs")
	print("our step: mean %.2f, worst %.2f ms; frame median %.1f, 99%% %.1f, longest %.1f ms; pieces moving %d, lying %d, rooms %d, rails bent %d, fallen %d" % [d.stats.step_ms, d.stats.worst_ms,
			frames[frames.size() / 2], frames[int(frames.size() * 0.99)], frames[-1], d.rubble.live.size(), d.rubble.kept.size(), d._rooms.size(), d.rails.pieces.size(), d.breaking.fallen])
	for k: String in d.stats.get("parts", {}):
		if d.stats.parts[k][2] > 2.5:
			print("   %-28s %4d times, %6.1f ms in all, longest %5.1f" % ([k] + d.stats.parts[k]))
	if solid.is_empty() != (Game.option("holds") != ""):
		fails += 1
	if Game.option("again") != "":
		await _again(s, eye, aim)


## Frame times over some seconds; needs a run without --fixed-fps and with --disable-vsync.
func _frames(what: String, secs: float) -> void:
	var f: Array[float] = []
	var end := Time.get_ticks_usec() + int(secs * 1e6)
	var t0 := Time.get_ticks_usec()
	while t0 < end:
		await get_tree().process_frame
		var t1 := Time.get_ticks_usec()
		f.append((t1 - t0) / 1000.0)
		t0 = t1
	var late := []
	var sum := 0.0
	for x in f:
		sum += x
		if x > 25.0:
			late.append("%.0f at %.2f s" % [x, sum / 1000.0])
	if late:
		print("   long ones, ms: ", ", ".join(late))
	f.sort()
	var all := 0.0
	for x in f:
		all += x
	print("   %s: %.0f fps, median %.1f ms, 99%% %.1f ms, longest %.1f ms" % [what, 1000.0 * f.size() / all, f[f.size() / 2], f[int(f.size() * 0.99)], f[-1]])


## Drives far away and comes back: the damage must still be there.
func _again(s: Dictionary, eye: Vector3, aim: Vector3) -> void:
	var before := _state(s.from, s.dir)
	var t := WorldOrigin.tile_at(s.from)
	var keep := [WorldOrigin.local_at(s.from), WorldOrigin.local_at(eye), WorldOrigin.local_at(aim), WorldOrigin.tile_at(eye), WorldOrigin.tile_at(aim)]
	await g.jump_to({"tile": t + Vector2i(0, 4), "p": Vector3(190, s.from.y, -190), "yaw": 0.0, "name": "far"})
	print("   far away: %d tiles watched" % g.destruction._holders.size())
	await g.jump_to({"tile": t, "p": keep[0], "yaw": 0.0, "name": "back"})
	var from := WorldOrigin.to_scene(t, keep[0])
	var after := _state(from, s.dir)
	var steps := 0
	while steps < 900 and before.keys().any(func(k: String) -> bool: return absf(float(before[k]) - float(after[k])) > 0.3):
		for i in 20:
			await get_tree().physics_frame
		steps += 20
		after = _state(from, s.dir)
	print("   as before %d steps after coming back" % steps)
	print("   before %s, after %s" % [before, after])
	for k: String in before:
		if absf(float(before[k]) - float(after[k])) > 0.3:
			fails += 1
			printerr("FAIL %s did not stay" % k)
	g.car.place(from - s.dir * 6.0, 0.0)
	_look(WorldOrigin.to_scene(keep[3], keep[1]), WorldOrigin.to_scene(keep[4], keep[2]))
	for i in 20:
		await get_tree().process_frame
	await _shot("9_z_again")


## How far one can see through the place, and how many trees, poles and rails near it are gone.
func _state(from: Vector3, dir: Vector3) -> Dictionary:
	var out := {"gone": 0}
	for h: float in [0.6, 1.0, 1.4]:
		var a := from + Vector3(0, h, 0)
		var q := _ray(a, a + dir * 40.0)
		out["free_%.1f" % h] = snappedf(a.distance_to(q.position), 0.01) if q else 40.0
	for t: Variant in g.solids._tiles:
		for e: Dictionary in g.solids._tiles[t]:
			for i: int in g.solids.broken.get(e.key, {}):
				var p: Vector3 = t.position + e.chunk.position + NearSolids._xf(e.chunk, i).origin
				if p.distance_to(from) < 60.0 and (e.chunk.get_meta("hidden", {}).has(i) \
						or e.chunk.get("silent") and g.solids._row_of(e.chunk, i).is_empty()):
					out.gone += 1
		# the game's own trees: as many in the flat pictures as in the lists
		if t.has_meta("trees"):
			var near := 0
			var far := 0
			for k: Vector2i in t.get_meta("trees"):
				near += t.get_meta("trees")[k][0].size() / int(NearSolids.library().FLOATS)
			for f: Array in t.get_meta("fill", {}).values():                # crowns only for afar: no list has them
				near += f[0].size() / int(NearSolids.library().FLOATS)
			for c: Node in t.get_children():
				if c is MultiMeshInstance3D and c.material_override == NearSolids.library().far_material:
					far += c.multimesh.instance_count
			if near != far:
				fails += 1
				printerr("FAIL %d trees near, %d far at %s" % [near, far, t.position])
	return out
