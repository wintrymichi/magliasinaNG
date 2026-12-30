extends Node
## Looks for flicker: the camera glides along the road by a few centimetres a frame, and a pixel that jumps to
## another colour and straight back is counted. Saves the picture and where it flickers.
## With --order it asks another question: how much of the picture changes when the see-through surfaces (road wear)
## come to the renderer in another order, as they do while the car turns and drives? It must be nothing.
##   xvfb-run godot --path godot/game res://tests/flicker.tscn -- --packages=<f> --out=/tmp/shots --tag=x


func _ready() -> void:
	get_window().size = Vector2i(960, 540)
	var g: Game = load("res://scenes/main.tscn").instantiate()
	add_child(g)
	await g.ready_to_drive
	await g.world.load_now(1e9)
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
