extends Node
## Flies over a map with a far view and checks in every frame that every tile has its ground, and once all is loaded
## that it has it only once (the same for woods and houses).
##   godot --headless --fixed-fps 60 --path godot/game res://tests/far_test.tscn -- --packages=<f>
## --spawn=<name> --to=<m east>,<m north>: one leg, for example from one zone into the next. --step: metres a frame.

var w := TicinoWorld.new()
var bad := 0


func _ready() -> void:
	add_child(w)
	w.index.load_from([Game.option("packages")])
	var s: Dictionary = w.index.spawns[0]
	for q in w.index.spawns:
		if Game.option("spawn", "-") in str(q.name):
			s = q
	var legs: Array = [Vector2(5000, 0), Vector2(5000, 4000), Vector2(-3000, 4000), Vector2(0, 0)].slice(0, int(Game.option("legs", "4")))
	if Game.option("to"):
		var v := Game.option("to").split_floats(",")
		legs = [Vector2(v[0], v[1])]
	var no_ground := 0
	WorldOrigin.reset(s.tile)
	w.focus = s.p
	await w.load_now(1e9)
	_check("start", true)
	var frames := 0
	var holes := 0
	var worst := 0.0
	# away from the real tiles, along them and back, 100 m a frame at most
	var slow := {}
	for to: Vector2 in legs:
		var goal := WorldOrigin.to_scene(s.tile, Vector3(to.x, 0, -to.y))
		while Vector2(goal.x - w.focus.x, goal.z - w.focus.z).length() > 1.0:
			w.focus = w.focus.move_toward(Vector3(goal.x, w.focus.y, goal.z), float(Game.option("step", "15")))
			var before := WorldOrigin.tile
			if WorldOrigin.follow(w.focus):
				goal += Vector3((before.x - WorldOrigin.tile.x) * 384.0, 0, -(before.y - WorldOrigin.tile.y) * 384.0)
			var t0 := Time.get_ticks_usec()
			await get_tree().process_frame
			worst = maxf(worst, (Time.get_ticks_usec() - t0) / 1000.0)
			frames += 1
			no_ground += 0 if w.ready_at(w.focus) else 1
			if w.stats.worst_add_ms > 8.0:
				slow[w.stats.worst_kind] = snappedf(w.stats.worst_add_ms, 0.1)
				w.stats.worst_add_ms = 0.0
			if frames % 5 == 0:
				holes += _count("ground").x
		await w.load_now(1e9)
		for i in 120:                       # the last cell may still be changing over; what stays double is a fault
			if not w.index.far.thinking() and w.index.far._old.is_empty():
				break
			await get_tree().process_frame
		_check(str(to), true)
	print("from tile %s to %s, zones %s; %d frames without collision under the point" % [s.tile, WorldOrigin.tile_at(w.focus),
			w._shaders.keys(), no_ground])
	print("slowest to add: %s" % [slow])
	print("%d frames, longest %.1f ms, %d tiles without ground on the way" % [frames, worst, holes])
	print("all passed" if bad == 0 and holes == 0 else "FAILED")
	get_tree().quit(0 if bad == 0 and holes == 0 else 1)


## (tiles without it, tiles that have it twice)
func _count(kind: String) -> Vector2i:
	var n := {}
	var who := {}
	for k: String in w.index.far.nodes:
		var j: Dictionary = w.index.far.nodes[k].get_meta("job")
		if j.far == kind and w.index.far.nodes[k].visible:
			for y in 1 << int(j.level):
				for x in 1 << int(j.level):
					var t: Vector2i = j.at + Vector2i(x, y)
					var cut: Variant = w.index.far.nodes[k].get_instance_shader_parameter("covered")
					if j.level == 2 and cut != null and int(cut) >> (x + 4 * y) & 1:
						continue
					n[t] = n.get(t, 0) + 1
					who.get_or_add(t, []).append([k, w.index.far._want.has(k), w.index.far._old.get(k), cut])
	for t: Vector2i in w.index.tiles:
		var r := w._real(kind, t)
		if r != "" and w.loaded.has(r):
			# on the last ring both are there and change over in the shaders
			var d := FarView._dist(WorldOrigin.tile_at(w.focus), t, 1)
			if n.has(t) and d >= int(w.index.far.near[kind]) - 1 and w.index.far._both.has(FarView._key(kind, 0, t)):
				continue
			n[t] = n.get(t, 0) + 1
	var out := Vector2i.ZERO
	var k: Dictionary = w.index.far._kinds[kind]
	# what is too small for a coarser level (a lone hut) is drawn only where the real tile is
	var has: Array = k.has[0].keys().filter(func(t: Vector2i) -> bool:
		return k.levels.all(func(l: int) -> bool: return k.has[l].has(FarView._above(t, l))))
	for t: Vector2i in has:
		out.x += 1 if not n.has(t) else 0
		if not n.has(t) and "--dbg" in OS.get_cmdline_user_args() and out.x < 3:
			var f := w.index.far
			var k0 := FarView._key(kind, 0, t)
			var k2 := FarView._key(kind, 2, FarView._above(t, 2))
			print("hole ", t, " from ", WorldOrigin.tile_at(w.focus), "/", f._tile, " L0 want ", f._want.has(k0), " there ", f.nodes.has(k0),
					" behind ", f._behind.get(k0, 0), " asked ", f._asked.has(k0), " | L2 want ", f._want.has(k2), " there ", f.nodes.has(k2), " seen ", f.nodes[k2].visible if f.nodes.has(k2) else null, " behind ", f._behind.get(k2, 0), " ", f._old.keys().filter(func(o: String) -> bool: return f._old[o].has(k2)).map(func(o: String) -> String: return o + str(f._old[o])), " old ", f._old.get(k2),
					" cut ", f.nodes[k2].get_instance_shader_parameter("covered") if f.nodes.has(k2) else null, " L3 ", f.nodes.has(FarView._key(kind, 3, FarView._above(t, 3))), " thinking ", f.thinking(), " queue ", f.queue.size(), " real ", w.loaded.has(w._real(kind, t)))
	for t: Vector2i in n:
		out.y += 1 if n[t] > 1 else 0
		if n[t] > 1 and out.y < 4 and who.has(t) and "--dbg" in OS.get_cmdline_user_args():
			print("double ", t, WorldOrigin.tile_at(w.focus), w.index.far._tile, who[t], w.loaded.has(w._real(kind, t)))
	return out


func _check(where: String, _all: bool) -> void:
	for kind in ["ground", "trees", "houses"]:
		var c := _count(kind)
		if c != Vector2i.ZERO:
			bad += 1
		print("%s %s: %d tiles without, %d twice; %d nodes" % [where, kind, c.x, c.y, w.loaded.size() + w.index.far.nodes.size()])
