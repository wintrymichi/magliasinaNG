extends Node
## The detail levels that come and go (world/levels.gd), headless, along a recorded road or straight on:
##   godot --headless --fixed-fps 60 --path godot/game res://tests/levels_test.tscn -- --packages=<f> --spawn=lugano_lungolago
##       [--speed=40] [--metres=1500] [--levels=all: without them, to compare the sizes]
## At every step each thing must be drawn by some level from where the camera is, and never by a stand-in for longer than a moment.

var bad := 0
var late := 0
var looked := 0
var stood := 0                            # pieces that the mesh of their tile stood in for, near
var _last := 0


func _ready() -> void:
	_run.call_deferred()


func _sizes(w: TicinoWorld) -> String:
	var seen := {}
	var bytes := 0
	var buffers := 0
	var steps := 0
	var by := {}
	for k: String in w.loaded:
		for c in w.loaded[k].get_children():
			if c is MeshInstance3D and c.mesh is ArrayMesh and not seen.has(c.mesh):
				seen[c.mesh] = true
				for s: Dictionary in c.mesh.get("_surfaces"):
					for p in ["vertex_data", "attribute_data", "index_data"]:
						var n: int = s.get(p, PackedByteArray()).size()
						bytes += n
						steps += (n + 65535) / 65536
						var f: PackedStringArray = c.mesh.resource_path.get_file().split(".")
						var kind := "%s level %s" % [".".join(f.slice(1, 3)) if f.size() > 3 and f[1] == "buildings" else f[1] if f.size() > 1 else "", c.mesh.resource_path.get_basename().right(1)]
						by[kind] = by.get(kind, 0) + (n + 65535) / 65536
						buffers += 1
	if "--kinds" in OS.get_cmdline_user_args():
		var ks := by.keys()
		ks.sort_custom(func(a: String, b: String) -> bool: return by[a] > by[b])
		for k: String in ks.slice(0, 14):
			print("   ", k, "  %.0f MB" % (by[k] / 16.0))
	return "%d meshes, %d buffers, %.0f MB, %.0f MB in steps of 64 KB" % [seen.size(), buffers, bytes / 1048576.0, steps / 16.0]


## Every chain: which levels are drawn at the camera's distance?
func _look(w: TicinoWorld) -> void:
	for k: String in w.loaded:
		var tile: Node3D = w.loaded[k]
		for chain: Array in tile.get_meta("levels", []):
			var last: MeshInstance3D = chain[-1].node
			var d: float = (tile.position + chain[0].mid).distance_to(w.focus)
			if last.visibility_range_end > 0.0 and d >= last.visibility_range_end:
				continue
			looked += 1
			var drawn := 0
			for l: Dictionary in chain:
				var n: MeshInstance3D = l.node
				if n.mesh and d >= n.visibility_range_begin and (n.visibility_range_end <= 0.0 or d < n.visibility_range_end):
					drawn += 1
				if l.there != (n.mesh != null):
					bad += 1
				elif n.mesh == null and (tile.position + l.mid).distance_to(w.focus) < n.visibility_range_end and d >= l.own.x:
					late += 1
			var far: Variant = chain[-1].far
			if is_instance_valid(far):           # its last level is in the tile's mesh, and stands in when none of its own is there
				var bits: Vector4i = far.get_meta("stand_in", Vector4i.ZERO)
				var stands: bool = bits[chain[-1].cell >> 5] >> (chain[-1].cell & 31) & 1 != 0
				if stands and drawn > 0 or stands != chain.all(func(l: Dictionary) -> bool: return not l.there) or far.visibility_range_begin > 0.0:
					bad += 1
				if stands and far.mesh != null:
					drawn = 1
					stood += 1
			if drawn == 0:
				bad += 1
				if bad < 8:
					print("nothing drawn: ", chain[0].path.get_file(), " at %.0f m " % d, chain.map(func(l: Dictionary) -> Array: return [l.there, l.node.visibility_range_begin, l.node.visibility_range_end]))


func _run() -> void:
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	var w := g.world
	g.set_process(false)
	g.set_physics_process(false)
	g.car.freeze = true
	await w.load_now(1e9)
	print("all there after ", Time.get_ticks_msec(), " ms: ", _sizes(w), ", RAM %.0f MB" % (OS.get_static_memory_usage() / 1048576.0))
	_look(w)
	print("at the start: %d looked at, %d wrong, %d late" % [looked, bad, late])
	var speed := float(Game.option("speed", "40"))
	var gone := 0.0
	var late0 := late
	var i := 0
	_last = Time.get_ticks_usec()
	var dir := Vector3.FORWARD.rotated(Vector3.UP, deg_to_rad(float(Game.option("heading", "0"))))
	var frames_looked := 0
	while gone < float(Game.option("metres", "1500")):
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		var by := speed / 60.0 if "--fixed-fps" in OS.get_cmdline_args() else speed * (now - _last) / 1e6      # real time, or the loading has too little of it
		_last = now
		gone += by
		WorldOrigin.follow(w.focus)
		w.focus += dir * by
		w.velocity = dir * speed
		i += 1
		if i % 20 == 0:
			_look(w)
			frames_looked += 1
	print("after %.0f m at %.0f m/s: %d looked at, %d wrong, %d late in %d looks" % [gone, speed, looked, bad, late - late0, frames_looked])
	print("then ", _sizes(w), ", stood in for: ", stood)
	print("all passed" if bad == 0 else "FAILED: %d" % bad)
	get_tree().quit(mini(bad, 1))
