extends Node
## Looks for flicker: the camera glides along the road by a few centimetres a frame, and a pixel that jumps to
## another colour and straight back is counted. Saves the picture and where it flickers.
## With --order it asks another question: how much of the picture changes when the see-through surfaces (road wear)
## come to the renderer in another order, as they do while the car turns and drives? It must be nothing.
## With --causes it measures the road again with one effect after the other switched off, and standing still.
##   xvfb-run godot --path godot/game res://tests/flicker.tscn -- --packages=<f> --out=/tmp/shots --tag=x


func _ready() -> void:
	get_window().size = Vector2i(960, 540)
	var g: Game = load("res://scenes/main.tscn").instantiate()
	add_child(g)
	await g.ready_to_drive
	g.daylight.env.background_mode = Environment.BG_COLOR      # the software renderer needs seconds for the sky
	get_viewport().disable_3d = true
	if Game.option("places") == "":
		await g.world.load_now(float(Game.option("near", "1e9")))
	get_viewport().disable_3d = false
	g.daylight.env.background_mode = Environment.BG_SKY
	g.car.freeze = true
	g.set_process(false)
	g.body.visible = false
	g.hud.visible = false
	var step := float(Game.option("step", "0.04"))
	var start := g.car.global_transform * Vector3(0, float(Game.option("height", "1.6")), -2)
	var fwd := -g.car.global_basis.z
	g.camera.look_at_from_position(start, start + fwd * 20 - Vector3(0, float(Game.option("down", "2.0")), 0))
	if "--order" in OS.get_cmdline_user_args():
		await _order(g)
		return
	if Game.option("places") != "":
		await _places(g)
		return
	if "--causes" in OS.get_cmdline_user_args():
		await _causes(g, start, fwd, step)
		return
	var before: Array[PackedByteArray] = []
	var img: Image
	var worst := PackedByteArray()
	worst.resize(960 * 540)
	for f in 4:
		await RenderingServer.frame_post_draw
	for f in int(Game.option("frames", "14")):
		g.camera.position = start + fwd * step * f
		await get_tree().process_frame
		await RenderingServer.frame_post_draw
		img = get_viewport().get_texture().get_image()
		img.convert(Image.FORMAT_L8)
		before.append(img.get_data())
		if before.size() > 2:
			var a := before[-3]
			var b := before[-2]
			var c := before[-1]
			for i in worst.size():
				var up := b[i] - a[i]
				var back := b[i] - c[i]
				if up * back > 0:
					worst[i] = maxi(worst[i], mini(absi(up), absi(back)))
	var n := 0
	var strong := 0
	for v in worst:
		n += 1 if v > 6 else 0
		strong += 1 if v > 15 else 0
	print("flickering pixels: %.3f %% over 6 levels, %.3f %% over 15" % [100.0 * n / worst.size(), 100.0 * strong / worst.size()])
	var out := "%s/%s" % [Game.option("out", "/tmp/shots"), Game.option("tag", "flicker")]
	for i in worst.size():
		worst[i] = mini(255, worst[i] * 8)
	Image.create_from_data(960, 540, false, Image.FORMAT_L8, worst).save_png(out + "_where.png")
	img.save_png(out + "_last.png")
	get_tree().quit()


func _causes(g: Game, start: Vector3, fwd: Vector3, step: float) -> void:
	var env := g.daylight.env
	var sun := g.daylight.sun
	var blend := g.world.find_children("*", "GeometryInstance3D", true, false).filter(func(n: GeometryInstance3D) -> bool:
		var m: Material = n.mesh.surface_get_material(0) if n is MeshInstance3D and n.mesh and n.mesh.get_surface_count() > 0 else null
		return m is ShaderMaterial and "blend" in (m as ShaderMaterial).shader.resource_path)
	var layers := func(on: bool) -> void:
		for n: Node3D in blend:
			n.visible = on
	var msaa := get_viewport().msaa_3d
	var tries := {
		"all on": [func() -> void: pass, func() -> void: pass],
		"standing still": [func() -> void: pass, func() -> void: pass],
		"no screen reflections": [func() -> void: env.ssr_enabled = false, func() -> void: env.ssr_enabled = true],
		"no bounced light": [func() -> void: env.ssil_enabled = false, func() -> void: env.ssil_enabled = true],
		"no occlusion": [func() -> void: env.ssao_enabled = false, func() -> void: env.ssao_enabled = true],
		"none of the three": [func() -> void: _three(env, false), func() -> void: _three(env, true)],
		"no shadows": [func() -> void: sun.shadow_enabled = false, func() -> void: sun.shadow_enabled = true],
		"no thin layers": [layers.bind(false), layers.bind(true)],
		"msaa 8x": [func() -> void: get_viewport().msaa_3d = Viewport.MSAA_8X, func() -> void: get_viewport().msaa_3d = msaa],
	}
	var only := Game.option("only")
	for t: String in tries:
		if only != "" and not t in only.split(","):
			continue
		tries[t][0].call()
		var r := await _road(g, start, fwd, 0.0 if t == "standing still" else step)
		tries[t][1].call()
		print("%-24s %6.3f %% of the road over 6 levels, %6.3f %% over 15" % [t, r[0], r[1]])
		(r[2] as Image).save_png("%s/%s_%s.png" % [Game.option("out", "/tmp/shots"), Game.option("tag", "flicker"), t.replace(" ", "_")])
	get_tree().quit()


## Each place near by and through a long lens down the road (as many pixels a metre as a 1440p screen has far off), with
## steps so small that nothing on the road may jump.
func _places(g: Game) -> void:
	for n in Game.option("places").split(","):
		var found := g.world.index.spawns.filter(func(s: Dictionary) -> bool: return n in str(s.name))
		if found.is_empty():
			print("no place ", n)
			continue
		g.daylight.env.background_mode = Environment.BG_COLOR
		g.jump_to(found[0])
		await g.ready_to_drive
		get_viewport().disable_3d = true
		await g.world.load_now(float(Game.option("near", "1e9")))
		get_viewport().disable_3d = false
		g.daylight.env.background_mode = Environment.BG_SKY
		g.car.freeze = true
		g.body.visible = false
		g.hud.visible = false
		g.menu.close()
		var lenses: Array = [["near", 65.0, 0.10, 0.01, 1.6], ["far", 14.0, 0.028, 0.02, 1.6]]
		if "--above" in OS.get_cmdline_user_args():
			# from high up, 2 mm a step: only surfaces that lie in one another can jump
			lenses = [["above", 60.0, 0.5, 0.002, 18.0]]
			g.daylight.env.background_mode = Environment.BG_COLOR
		for lens: Array in lenses:
			var start := g.car.global_transform * Vector3(0, lens[4], -2)
			var fwd := -g.car.global_basis.z
			g.camera.look_at_from_position(start, start + fwd * 20 - Vector3(0, 20.0 * lens[2], 0))
			g.camera.fov = lens[1]
			var r := await _road(g, start, fwd, lens[3])
			print("%-22s %-5s %6.3f %% over 6 levels, %6.3f %% over 15" % [n, lens[0], r[0], r[1]])
			var base := "%s/%s_%s" % [Game.option("out", "/tmp/shots"), n, lens[0]]
			(r[2] as Image).save_png(base + "_where.png")
			get_viewport().get_texture().get_image().save_png(base + ".png")
	get_tree().quit()


func _three(env: Environment, on: bool) -> void:
	env.ssr_enabled = on
	env.ssil_enabled = on
	env.ssao_enabled = on


## Over the lower half of the picture: pixels that go up and straight back, or down and back.
func _road(g: Game, start: Vector3, fwd: Vector3, step: float) -> Array:
	var got: Array[PackedByteArray] = []
	var worst := PackedByteArray()
	worst.resize(960 * 270)
	for f in int(Game.option("frames", "8")) + 2:
		g.camera.position = start + fwd * step * f
		await get_tree().process_frame
		await RenderingServer.frame_post_draw
		if f < 2:
			continue
		var img := get_viewport().get_texture().get_image()
		img.convert(Image.FORMAT_L8)
		got.append(img.get_data().slice(960 * 270))
		if got.size() > 2:
			for i in worst.size():
				var up := got[-2][i] - got[-3][i]
				var back := got[-2][i] - got[-1][i]
				if up * back > 0:
					worst[i] = maxi(worst[i], mini(absi(up), absi(back)))
	var n := 0
	var strong := 0
	for i in worst.size():
		n += 1 if worst[i] > 6 else 0
		strong += 1 if worst[i] > 15 else 0
		worst[i] = mini(255, worst[i] * 8)
	return [100.0 * n / worst.size(), 100.0 * strong / worst.size(), Image.create_from_data(960, 270, false, Image.FORMAT_L8, worst)]


func _shot() -> Image:
	for i in 3:
		await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	img.convert(Image.FORMAT_L8)
	return img


func _order(g: Game) -> void:
	var list: Array[MeshInstance3D] = []
	for n: MeshInstance3D in g.world.find_children("*", "MeshInstance3D", true, false):
		var m: Material = n.mesh.surface_get_material(0) if n.mesh and n.mesh.get_surface_count() > 0 else null
		if m is ShaderMaterial and "blend" in (m as ShaderMaterial).shader.resource_path:
			list.append(n)
			if "--same-order" in OS.get_cmdline_user_args():      # as it was: nothing says what comes first
				m.render_priority = 1
	var a := (await _shot()).get_data()
	seed(1)
	var changed := 0
	var most := 0
	for turn in 4:
		for n in list:
			n.sorting_offset = randf_range(-500, 500)
		var b := (await _shot()).get_data()
		var c := 0
		for i in b.size():
			var d := absi(a[i] - b[i])
			c += 1 if d > 2 else 0
			most = maxi(most, d)
		changed = maxi(changed, c)
	print("order: %d see-through meshes; up to %.3f %% of the pixels change, by at most %d levels" %
			[list.size(), 100.0 * changed / a.size(), most])
	get_tree().quit()
