extends Node
## Flicker as a driver sees it: the view goes down the road at 50 km/h, 60 pictures a second, turning a little, and the
## world is loaded round it. The picture is averaged in patches of 16 x 16 pixels, so the grain that passes is gone;
## a patch that jumps and comes straight back is flicker. The three pictures of the worst jump are saved.
##   xvfb-run godot --fixed-fps 60 --path godot/game res://tests/road_run.tscn -- --packages=<f> --places=a,b [--frames=30]
##       [--off=layers|shadows|ssr|ssil|ssao|normals|sky] [--turn=0.15] [--speed=14] [--out=<folder>]

const W := 960
const H := 540


func _ready() -> void:
	get_window().size = Vector2i(W, H)
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	for n in Game.option("places", "magliaso_paese").split(","):
		var found := g.world.index.spawns.filter(func(s: Dictionary) -> bool: return n in str(s.name))
		if found.is_empty():
			print("no place ", n)
			continue
		g.daylight.env.background_mode = Environment.BG_COLOR
		get_viewport().disable_3d = true
		g.set_process(true)
		if g.world.focus.distance_to(WorldOrigin.to_scene(found[0].tile, found[0].p)) > 5.0:
			g.jump_to(found[0])
			await g.ready_to_drive
		get_viewport().disable_3d = true
		await g.world.load_now(float(Game.option("near", "1500")))
		g.car.freeze = true
		g.set_process(false)
		g.body.visible = false
		g.hud.visible = false
		g.menu.close()
		_off(g, Game.option("off"))
		get_viewport().disable_3d = false
		if Game.option("off") != "sky":
			g.daylight.env.background_mode = Environment.BG_SKY
		await _run(g, n)
	get_tree().quit()


func _off(g: Game, what: String) -> void:
	match what:
		"shadows": g.daylight.sun.shadow_enabled = false
		"ssr": g.daylight.env.ssr_enabled = false
		"ssil": g.daylight.env.ssil_enabled = false
		"ssao": g.daylight.env.ssao_enabled = false
		"layers", "normals":
			for n: MeshInstance3D in g.world.find_children("*", "MeshInstance3D", true, false):
				for i in n.mesh.get_surface_count() if n.mesh else 0:
					var m := n.mesh.surface_get_material(i) as ShaderMaterial
					if m and what == "normals":
						m.set_shader_parameter("has_normal", false)
					elif m and "blend" in m.shader.resource_path:
						n.visible = false


func _run(g: Game, name: String) -> void:
	var step := float(Game.option("speed", "14")) / 60.0
	var turn := deg_to_rad(float(Game.option("turn", "0.15")))
	var fwd := -g.car.global_basis.z
	var start := g.car.global_transform * Vector3(0, 2.3, 4.0)
	var pics: Array[Image] = []
	var small: Array[PackedByteArray] = []
	var flick := 0
	var strong := 0
	var worst := 0
	var at := Vector2i.ZERO
	var keep: Array[Image] = []
	var frame := 0
	for f in int(Game.option("frames", "30")) + 2:
		var p := start + fwd * step * f
		g.world.focus = g.car.global_position + fwd * step * f
		g.camera.look_at_from_position(p, p + fwd.rotated(Vector3.UP, sin(f * 0.1) * 10.0 * turn) * 20 - Vector3(0, 2.2, 0))
		await get_tree().process_frame
		await RenderingServer.frame_post_draw
		if f < 2:
			continue
		var img := get_viewport().get_texture().get_image()
		pics.append(img)
		var grey: Image = img.duplicate()
		grey.convert(Image.FORMAT_L8)
		grey.resize(960, 512)
		grey.generate_mipmaps()
		var from := grey.get_mipmap_offset(4)
		small.append(grey.get_data().slice(from, from + 60 * 32))
		if small.size() > 3:
			small.pop_front()
			pics.pop_front()
		if small.size() < 3:
			continue
		for i in range(60 * 16, 60 * 32):
			var up := small[1][i] - small[0][i]
			var back := small[1][i] - small[2][i]
			if up * back > 0:
				var j := mini(absi(up), absi(back))
				flick += 1 if j >= 2 else 0
				strong += 1 if j >= 5 else 0
				if j > worst:
					worst = j
					at = Vector2i(i % 60, i / 60)
					keep = pics.duplicate()
					frame = f
	var all := 60 * 16 * (int(Game.option("frames", "30")) - 2)
	print("%-20s %-8s patches that jump: %.3f %%, strongly %.3f %%, worst %d levels at patch %s, picture %d" % [name,
			Game.option("off"), 100.0 * flick / all, 100.0 * strong / all, worst, at, frame])
	for i in keep.size():
		keep[i].save_png("%s/%s%s_%d.png" % [Game.option("out", "/tmp/shots"), name, Game.option("off"), i])
