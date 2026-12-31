extends Node
## How long the picture stands still when a vehicle, and then the pieces and the dust of a house, are seen for the first time.
## Needs a display and empty shader caches; no map.
##   MESA_SHADER_CACHE_DISABLE=1 XDG_DATA_HOME=$(mktemp -d) xvfb-run -a godot --resolution 160x90 --path godot/game \
##     res://tests/draw_ahead_test.tscn -- [--cold=1: without DrawAhead]

func _ready() -> void:
	TrafficModels.load_all()
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, -140, 0)
	sun.shadow_enabled = true
	add_child(sun)
	var cam := Camera3D.new()
	add_child(cam)
	cam.look_at_from_position(Vector3(4, 2, 7), Vector3.ZERO)
	var r := Rubble.new(null)
	r.set_physics_process(false)
	add_child(r)
	if Game.option("cold") == "":
		add_child(DrawAhead.new(DrawAhead.traffic))
		add_child(DrawAhead.new(DrawAhead.rubble.bind(r)))
	await _longest("loading", 26)
	var usual := await _longest("usual", 10)
	var bad := 0
	for k in [["vehicle", DrawAhead.traffic()], ["house", DrawAhead.rubble(r)]]:
		for n: Node3D in k[1]:
			add_child(n)
		bad += 1 if await _longest(k[0], 6) > usual * 4.0 + 100.0 else 0
	print("all passed" if bad == 0 else "FAILED: %d" % bad)
	get_tree().quit(bad)


func _longest(what: String, n: int) -> float:
	var out := 0.0
	var t := Time.get_ticks_usec()
	for i in n:
		await RenderingServer.frame_post_draw
		out = maxf(out, (Time.get_ticks_usec() - t) / 1000.0)
		t = Time.get_ticks_usec()
	print("%s: longest picture %.0f ms" % [what, out])
	return out
