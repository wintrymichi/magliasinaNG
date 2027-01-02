extends Node
## Several pictures of one place in one run, to judge light and quality.
##   xvfb-run godot --path godot/game res://tests/look.tscn -- --packages=<f> --spawn=magliaso --out=/tmp/shots \
##       --size=1280x720 --list="day;hour=20.8;hour=23;cam=100,280,-50,180,-5,60"
## Each picture: name or hour=20.5 or option=index of Graphics, or a property of the daylight as env:glow_intensity=1, joined by "/" ; cam as in shots.gd, ball=x,y,z a mirror ball, cards=x,y,z grey cards in the sun and in the shade,
## --more=<file>: afterwards it waits for that file, whose first line is a further list, draws it and waits again ("quit" ends): the map stays loaded.
## A file <out>/<tag>.list takes the place of --list: a start that waits in a queue can still be given another list.
## shader=sky and script=daylight take the changed file of shaders/ or world/ on the way.
## debug=N a Viewport.DebugDraw view, debug=rt the traced light alone, shift=x,y moves the origin. place=tx,ty,x,y,z,yaw goes to another place on the way (as --place), body=0 hides the car. eye=2 the driver's seat, high=1 the high beam. `car` goes back to the car's camera.


func _ready() -> void:
	_run.call_deferred()


func _list() -> String:
	var late := "%s/%s.list" % [Game.option("out", "/tmp/shots"), Game.option("tag", "look")]
	if FileAccess.file_exists(late):
		return FileAccess.get_file_as_string(late).strip_edges()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--list="):
			return a.substr(7)
	return "day"


func _place(text: String) -> Dictionary:
	var at := text.split_floats(",")
	return {"name": "place", "tile": Vector2i(int(at[0]), int(at[1])), "p": Vector3(at[2], at[3], at[4]), "yaw": deg_to_rad(at[5])}


func _run() -> void:
	var wh := Game.option("size", "1280x720").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	get_viewport().disable_3d = true          # nothing to look at while the map loads
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	g.light_field.steps_a_frame = 0       # without a graphics card each step takes long
	if Game.option("place") != "":
		# tile x, tile y, x, y, z, yaw in degrees: the car stands there, and cam= counts from that tile. It takes the place of the start
		# before that has loaded: the map would load twice
		while g._jump == 0:
			await get_tree().process_frame
		g.jump_to(_place(Game.option("place")), true)
	await g.ready_to_drive
	RenderingServer.render_loop_enabled = false      # nothing is drawn while things only load or need time
	g.daylight.env.background_mode = Environment.BG_COLOR
	get_viewport().disable_3d = true          # a jump that is drawn here waits for the software renderer and never ends
	g.daylight.env.background_mode = Environment.BG_COLOR      # the software renderer needs seconds for the sky
	get_viewport().disable_3d = true          # the loading screen has switched it on again
	await g.world.load_now(float(Game.option("reach", "1500")))
	print("   loaded at %d s" % (Time.get_ticks_msec() / 1000))
	if Game.option("lamps") != "":
		_more_lamps(g, JSON.parse_string(FileAccess.get_file_as_string(Game.option("lamps")))["lamps"])
	if Game.option("car") != "":
		for s: CarSpec in CarSpec.all():
			if s.name.to_lower() == Game.option("car"):
				await g.use_car(s, s.paint)
	if Game.option("hold") != "":                    # nothing more comes: without a graphics card every frame that loads takes seconds
		g.world._queue.clear()
		g.world.index.far.queue.clear()
	for i in 60:
		await get_tree().physics_frame
	RenderingServer.render_loop_enabled = true
	g.hud.offset.y = 1e5              # out of the picture: the game makes it visible again in every frame
	g.hud.visible = false
	get_viewport().disable_3d = false
	g.daylight.env.background_mode = Environment.BG_SKY
	var cam := Camera3D.new()
	cam.far = 30000
	add_child(cam)
	var n := 0
	var items := Array(_list().split(";"))
	while true:
		if items.is_empty():
			var more := Game.option("more")
			if more == "":
				break
			RenderingServer.render_loop_enabled = false
			while not FileAccess.file_exists(more):
				await get_tree().create_timer(0.5).timeout
			items = Array(FileAccess.get_file_as_string(more).strip_edges().split(";"))
			DirAccess.remove_absolute(more)
			if items[0] in ["", "quit"]:
				break
		var item: String = items.pop_front()
		var name := "%s_%d" % [Game.option("tag", "look"), n]
		n += 1
		var at_once := false
		var clock := -1.0                     # clock=: seconds of the traffic, to choose what its lights show
		for part in item.split("/"):
			if part == "car":
				g.camera.make_current()
			elif part.begins_with("place="):
				var t := Time.get_ticks_msec()
				RenderingServer.render_loop_enabled = false
				await g.jump_to(_place(part.substr(6)))
				await g.world.load_now(float(Game.option("reach", "1500")))
				for i in 60:
					await get_tree().physics_frame
				get_viewport().disable_3d = false
				RenderingServer.render_loop_enabled = true
				print("   %s placed and loaded in %d s, car at %s, tile %s" % [part, (Time.get_ticks_msec() - t) / 1000, g.car.global_position, WorldOrigin.tile])
			elif part.begins_with("tune="):       # light_tune of the indirect light: thrown back, least sky, mirrors, lift
				var l := part.substr(5).split_floats(",")
				RenderingServer.global_shader_parameter_set("light_tune", Vector4(l[0], l[1], l[2], l[3]))
			elif part.begins_with("raytune="):    # of the sky, of what things throw back
				var l := part.substr(8).split_floats(",")
				RayLight.sky_gain = l[0]
				RayLight.bounce_gain = l[1]
			elif part.begins_with("raydump="):    # the triangles and places of the rays' trees into a folder, to try other trees on them outside
				var rt: RayTracing = g.ray_tracing
				var rd := RenderingServer.get_rendering_device()
				for w: Array in [["tris", rt.builder.tris, rt.builder.used * 64], ["nodes", rt.builder.nodes, rt.builder.used * 64], ["things", rt.builder.things, int(rt.stats.things) * 64], ["tops", rt.builder.tops, int(rt.stats.things) * 64]]:
					FileAccess.open("%s/%s.bin" % [part.substr(8).replace("|", "/"), w[0]], FileAccess.WRITE).store_buffer(rd.buffer_get_data(w[1], 0, w[2]))
				FileAccess.open("%s/eye.bin" % part.substr(8).replace("|", "/"), FileAccess.WRITE).store_buffer(PackedFloat32Array([g.car.global_position.x, g.car.global_position.y, g.car.global_position.z, g.daylight._light.sun_dir.x, g.daylight._light.sun_dir.y, g.daylight._light.sun_dir.z]).to_byte_array())
			elif part == "probe":                 # how many nodes light's rays visit here: from 1.5 m round the car, upwards and to the sun
				var eye: Vector3 = g.car.global_position
				seed(3)
				for most: float in [260.0, 120.0, 60.0]:
					var rays := PackedFloat32Array()
					for i in 4096:
						var at := eye + Vector3(randf_range(-40, 40), 1.5, randf_range(-40, 40))
						var d := Vector3(randfn(0, 1), absf(randfn(0, 1)) * 1.3, randfn(0, 1)).normalized()
						if most < 100.0:
							d = g.daylight._light.sun_dir
						rays.append_array([at.x, at.y, at.z, most if most > 100.0 else 400.0, d.x, d.y, d.z, 0.0])
					var rt: RayTracing = g.ray_tracing
					var got := (load("res://tests/rays_test.gd") as GDScript).call("probe", RenderingServer.get_rendering_device(), rt.builder, rays, rt._surfaces, rt._pictures, rt._sampler, rt._ground_repeats) as PackedFloat32Array
					var nodes := 0.0
					var top := 0.0
					var hit := 0
					for i in 4096:
						nodes += got[i * 8 + 1]
						top = maxf(top, got[i * 8 + 1])
						hit += int(got[i * 8] >= 0.0)
					print("rays up to %s: %.0f nodes each, at most %.0f, %d %% hit" % ["the sun" if most < 100.0 else str(most), nodes / 4096, top, hit * 100 / 4096])
			elif part.begins_with("body="):
				g.body.visible = part != "body=0"
			elif part.begins_with("eye="):        # 0 behind, 1 bonnet, 2 driver
				g.camera.mode = int(part.substr(4))
				g.camera.make_current()
			elif part.begins_with("high="):
				g.night_lights.high = part == "high=1"
			elif part.begins_with("shift="):
				# the floating origin moves by x,y tiles; the picture is the first one after it
				var by := part.substr(6).split_floats(",")
				WorldOrigin.pinned = true
				WorldOrigin.tile += Vector2i(int(by[0]), int(by[1]))
				var d := Vector3(-by[0] * WorldOrigin.TILE_M, 0, by[1] * WorldOrigin.TILE_M)
				cam.position += d
				WorldOrigin.shifted.emit(d)
				at_once = true
			elif part.begins_with("debug="):
				# a Viewport.DebugDraw number; rt: only the traced light
				var only := part.substr(6)
				get_viewport().debug_draw = (int(only) if only != "rt" else 0) as Viewport.DebugDraw
				if _flat:
					_flat.queue_free()
					_flat = null
				if only == "rt":
					_flat = TextureRect.new()
					_flat.texture = g.ray_tracing.light._picture
					_flat.size = get_viewport().get_visible_rect().size
					_flat.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
					add_child(_flat)
			elif part.begins_with("ball="):
				# a perfect mirror, to check reflections
				var b := part.substr(5).split_floats(",")
				var mi := MeshInstance3D.new()
				mi.mesh = SphereMesh.new()
				mi.mesh.material = StandardMaterial3D.new()
				mi.mesh.material.metallic = 1.0
				mi.mesh.material.roughness = 0.0
				mi.position = WorldOrigin.to_scene(g._safe.tile, Vector3(b[0], b[1], b[2]))
				add_child(mi)
			elif part.begins_with("cards="):
				# grey cards of 0.05, 0.12, 0.25 and 0.5 (linear), 0.5 m wide, lying at x,y,z; behind them the same in the shadow of a board
				var c := part.substr(6).split_floats(",")
				for row in 2:
					for i in 4:
						_plate(g, Vector3(c[0] + 0.6 * i, c[1], c[2] - 1.6 * row), Vector3(0.5, 0.02, 0.5), [0.05, 0.12, 0.25, 0.5][i])
				_plate(g, Vector3(c[0] + 0.9 - 1.1 * g.daylight.sun.basis.z.x / g.daylight.sun.basis.z.y * -1.0, c[1] + 1.1,
						c[2] - 1.6 + 1.1 * g.daylight.sun.basis.z.z / g.daylight.sun.basis.z.y), Vector3(2.6, 0.02, 0.8), 0.12)
			elif part.begins_with("cam="):
				var v := part.substr(4).split_floats(",")
				cam.fov = v[5] if v.size() > 5 else 60.0
				cam.position = WorldOrigin.to_scene(g._safe.tile, Vector3(v[0], v[1], v[2]))
				cam.rotation_degrees = Vector3(v[4], v[3], 0)
				cam.make_current()
			elif part.begins_with("shader="):
				var sh: Shader = load("res://shaders/%s.gdshader" % part.substr(7))
				sh.code = FileAccess.get_file_as_string("res://shaders/%s.gdshader" % part.substr(7))
			elif part.begins_with("script="):
				var sc: GDScript = load("res://world/%s.gd" % part.substr(7))
				sc.source_code = FileAccess.get_file_as_string("res://world/%s.gd" % part.substr(7))
				print("   script again: ", error_string(sc.reload(true)))
				for k: String in ["shadows", "film", "time_flow"]:
					g.daylight._on_option(k)
				g.daylight.set_indexed("_dirty", true)
			elif part.begins_with("shaders="):
				_take_shaders(part.substr(8).replace("|", "/"))
			elif part.begins_with("clock="):
				clock = float(part.substr(6))
			elif "=" in part:
				var k := part.get_slice("=", 0)
				if Graphics.OPTIONS.has(k):
					Graphics.set_option(k, int(part.get_slice("=", 1)), false)
				else:
					g.daylight.set_indexed(k, str_to_var(part.get_slice("=", 1)))
			else:
				name = "%s_%s" % [Game.option("tag", "look"), part]
		g.hud.visible = false
		# a drawn frame takes seconds without a graphics card: what only needs time gets it without the map
		if not at_once:
			RenderingServer.render_loop_enabled = false
			for f in 40:
				await get_tree().process_frame
			RenderingServer.render_loop_enabled = true
		if g.light_field.on and not at_once:
			var t0 := Time.get_ticks_msec()
			g.light_field.steps_a_frame = 8
			g.light_field.hurry = true
			get_viewport().disable_3d = true          # the steps need frames, not the map in them
			while not g.light_field.done():
				await get_tree().process_frame
			get_viewport().disable_3d = false
			g.light_field.hurry = false
			print("   light of the place after %d s" % ((Time.get_ticks_msec() - t0) / 1000))
		if g.ray_tracing and not at_once:
			var t1 := Time.get_ticks_msec()
			g.ray_tracing.hurry = true
			get_viewport().disable_3d = true
			for f in 40:
				await get_tree().process_frame
			while not g.ray_tracing.done() and Time.get_ticks_msec() - t1 < 120000:
				await get_tree().process_frame
			get_viewport().disable_3d = false
			print("   things for the rays after %.1f s: %s" % [(Time.get_ticks_msec() - t1) / 1000.0, g.ray_tracing.stats])
			for f in int(Game.option("ray_frames", "8")):       # more than one picture goes into the traced light
				await get_tree().process_frame
		if clock >= 0.0:
			g.traffic.sim.time = clock
		for f in 1 if at_once else int(Game.option("frames", "4")):
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var vp := get_viewport().get_viewport_rid()
		print("%s: triangles %.2f M seen, %.2f M in shadows; draws %d, %d" % [name,
				RenderingServer.viewport_get_render_info(vp, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME) / 1e6,
				RenderingServer.viewport_get_render_info(vp, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME) / 1e6,
				RenderingServer.viewport_get_render_info(vp, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME),
				RenderingServer.viewport_get_render_info(vp, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME)])
		get_window().get_texture().get_image().save_png("%s/%s.png" % [Game.option("out", "/tmp/shots"), name])
		if g.ray_tracing:
			print(name, "  rays: ", g.ray_tracing.stats)
		print(name, " ", item, "  draws %d" % Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
	get_tree().quit()


## shaders=<folder>, with | for /: the world's shaders as the .gdshaderinc files of that folder have them, without loading the map again.
func _take_shaders(folder: String) -> void:
	for a in ["opaque", "scissor", "blend"]:
		for b in ["", "_2s", "_many", "_many_2s"]:
			var sh: Shader = load("res://shaders/world_%s%s.gdshader" % [a, b])
			if not sh.has_meta("first"):
				sh.set_meta("first", sh.code)
			var code: String = sh.get_meta("first")
			for f in ["world", "house"]:
				code = code.replace("#include \"res://shaders/%s.gdshaderinc\"" % f, FileAccess.get_file_as_string("%s/%s.gdshaderinc" % [folder, f]))
			sh.code = code


## Lamps of the report of the map's step road_lamps, [x, y, z, heading] in metres of the level, for packs that came before it.
func _more_lamps(g: Game, lamps: Array) -> void:
	var mast := CylinderMesh.new()
	mast.height = 10.4
	mast.top_radius = 0.06
	mast.bottom_radius = 0.11
	mast.material = StandardMaterial3D.new()
	mast.material.albedo_color = Color(0.42, 0.43, 0.42)
	for k: String in g.world.loaded:
		var n: Node3D = g.world.loaded[k]
		if not n.has_meta("lights"):
			continue
		var tile := Vector2i(int(k.get_slice("_", 1)), int(k.get_slice("_", 2)))
		var a: PackedFloat32Array = n.get_meta("lights")
		for l: Array in lamps:
			var at := Vector3(l[0] + 7230.0 - tile.x * 384.0, l[2], -(l[1] + 4731.0 - tile.y * 384.0))
			if at.x < 0 or at.x >= 384 or at.z > 0 or at.z <= -384:
				continue
			var turn := deg_to_rad(l[3])
			var head := at + Vector3(cos(turn) * 1.44, 10.15, -sin(turn) * 1.44)
			# Madonna del Piano has sodium lamps (beamng/dati/lamp_places.json); the step writes the colours, this is only its picture.
			var c := Color(1.0, 0.615, 0.344) if l[0] < -2000.0 else Color(1.0, 0.87, 0.70)
			a.append_array([head.x, head.y, head.z, c.r, c.g, c.b, 40.0])
			var mi := MeshInstance3D.new()
			mi.mesh = mast
			mi.position = at + Vector3.UP * 5.2
			n.add_child(mi)
		n.set_meta("lights", a)
		if n.has_node("Halos"):
			n.get_node("Halos").free()


func _plate(g: Game, at: Vector3, size: Vector3, grey: float) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = BoxMesh.new()
	mi.mesh.size = size
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(grey, grey, grey).linear_to_srgb()
	m.roughness = 1.0
	m.metallic_specular = 0.2
	mi.mesh.material = m
	mi.position = WorldOrigin.to_scene(g._safe.tile, at)
	add_child(mi)


var _t := 0
var _flat: TextureRect


## Says every 5 s how far the loading is.
func _process(_dt: float) -> void:
	if Time.get_ticks_msec() - _t > 5000:
		_t = Time.get_ticks_msec()
		var w: TicinoWorld = get_child(0).world if get_child_count() else null
		if w:
			print("   %d s, frame %d: queue %d, jobs %d, loaded %d" % [_t / 1000, Engine.get_frames_drawn(), w._queue.size(), w._jobs.size(), w.loaded.size()])
