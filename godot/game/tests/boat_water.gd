extends Node3D
## Pictures of a boat on an endless lake, with the game's sky and water but without the map: waves, wake and spray are judged here quickly.
##   xvfb-run godot --fixed-fps 30 --path godot/game res://tests/boat_water.tscn -- --out=/tmp/shots \
##       --list="side,classica,secs=6/side=7/back=2;turn,offshore,secs=9/wheel=0.7/back=14/up=4" [--hour=17] [--size=960x540] [--frames=3]
## Each: name, boat, then: secs, gas, wheel (last 3 s), side, back, up, aim (m, the camera from the boat), eye=1 (the helmsman's view), dt=1
## prints how long the card's step takes.

class Body extends RigidBody3D:
	var p: BoatPhysics
	func _physics_process(dt: float) -> void:
		Lake.clock = fposmod(Lake.clock + dt, 384.0)
		p.push(self, dt)


func _ready() -> void:
	var size := Game.option("size", "960x540").split("x")
	get_window().size = Vector2i(160, 90)
	get_viewport().disable_3d = true
	for o in Game.option("set", "aa:1/ao:0/reflections:1/bounce:0/shadows:1/clouds:1/exposure:0/film:0/glow:0/mist:0").split("/", false):
		Graphics.set_option(o.get_slice(":", 0), int(o.get_slice(":", 1)), false)
	var day := Daylight.new()
	add_child(day)
	day.hour = float(Game.option("hour", "16.5"))
	RenderingServer.global_shader_parameter_set("view_m", 3840.0)
	# a bed, and a far shore that the water can mirror
	var bed := MeshInstance3D.new()
	bed.mesh = PlaneMesh.new()
	bed.mesh.size = Vector2(6000, 6000)
	bed.position.y = -7.0
	var mud := StandardMaterial3D.new()
	mud.albedo_color = Color(0.25, 0.24, 0.18)
	bed.material_override = mud
	add_child(bed)
	for i in 24:
		var hill := MeshInstance3D.new()
		hill.mesh = SphereMesh.new()
		hill.mesh.radius = 420.0
		hill.mesh.height = 500.0 + 260.0 * sin(i * 2.3)
		var green := StandardMaterial3D.new()
		green.albedo_color = Color(0.10, 0.16, 0.07)
		hill.material_override = green
		hill.position = Vector3(sin(i * TAU / 24), 0, cos(i * TAU / 24)) * 2200.0
		add_child(hill)
	# --ridge=900: a mountain of so many metres, 6 km away, before the sun, with triangles as long as the far ground's
	if Game.option("ridge") != "":
		_ridge(float(Game.option("ridge")), Daylight.sun_at(day.hour, day.day), day)
	var cam := Camera3D.new()
	cam.fov = 50.0
	cam.far = 8000.0
	add_child(cam)
	var list := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--list="):
			list = a.substr(7)
	for item in list.split(";"):
		var v := item.split(",")
		var how := {"secs": 6.0}
		if v.size() > 2:
			for o in v[2].split("/"):
				how[o.get_slice("=", 0)] = float(o.get_slice("=", 1))
		await _draw_one(v[0], v[1], how, cam, day, Vector2i(int(size[0]), int(size[1])))
	get_tree().quit()


func _ridge(high: float, sun: Vector3, day: Daylight) -> void:
	var to := Vector3(sun.x, 0, sun.z).normalized()
	var side := to.cross(Vector3.UP)
	var v := PackedVector3Array()
	var index := PackedInt32Array()
	for i in 33:                                        # across
		for j in 9:                                     # up one side and down the other
			var h := (1.0 - absf(j - 4.0) / 4.0) * high * smoothstep(16.0, 11.0, absf(i - 16.0))
			v.append(to * (4000.0 + 500.0 * j) + side * (i - 16.0) * 500.0 + Vector3.UP * (h - 5.0))
	for i in 32:
		for j in 8:
			var a := i * 9 + j
			index.append_array([a, a + 1, a + 9, a + 1, a + 10, a + 9])
	var s := []
	s.resize(Mesh.ARRAY_MAX)
	s[Mesh.ARRAY_VERTEX] = v
	s[Mesh.ARRAY_INDEX] = index
	var t := SurfaceTool.new()
	t.create_from_arrays(s)
	t.generate_normals()
	var m := MeshInstance3D.new()
	m.mesh = t.commit()
	var green := StandardMaterial3D.new()
	green.albedo_color = Color(0.10, 0.16, 0.07)
	green.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.material_override = green
	add_child(m)
	if Game.option("horizon", "1") == "0":
		return
	day.horizon = Horizon.new()
	day.horizon.still = true
	var line := PackedFloat32Array()
	for i in Horizon.ROUND:
		var d := Vector3(sin(TAU * i / Horizon.ROUND), 0, -cos(TAU * i / Horizon.ROUND))
		var f := d.dot(to)
		line.append(maxf(0.15, high / 6000.0 * f * smoothstep(1.35, 0.9, absf(d.dot(side) / f))) if f > 0.3 else 0.15)
	day.horizon.take(line)


func _draw_one(title: String, id: String, how: Dictionary, cam: Camera3D, day: Daylight, size: Vector2i) -> void:
	get_viewport().disable_3d = true
	get_window().size = Vector2i(160, 90)
	var l := Lake.new()
	l.flat = 0.0
	l._rects = [[Rect2(-5000, -5000, 10000, 10000), 0.0]]
	var b := Body.new()
	b.p = BoatPhysics.new(BoatKind.named(id), l)
	b.mass = b.p.mass
	b.center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	b.center_of_mass = b.p.com
	b.inertia = b.p.inertia
	b.linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	b.angular_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	b.linear_damp = 0.0
	b.angular_damp = 0.0
	b.can_sleep = false
	add_child(b)
	var body := BoatBody.new(id, load(BoatBody.file(id)))
	body.repaint(b.p.kind.paint)
	body.set_lamps(day.night > 0.5)
	add_child(body)
	var waves := LakeWaves.new()
	waves.set_hull(b.p.line)
	add_child(waves)
	var spray := BoatSpray.new()
	add_child(spray)
	b.p.gas = how.get("gas", 1.0)
	var n := int(how.secs * 30)
	for i in n + 1:
		if i > n - 90:
			b.p.wheel = how.get("wheel", 0.0)
		await get_tree().process_frame
		if i < n - 240:                      # waves older than 8 s are far behind
			continue
		get_viewport().disable_3d = i < n - 40          # the drops move only where a picture is drawn
		var t := b.global_transform
		body.global_transform = t
		body.pose(b.p, 1.0 / 30)
		waves.update(l, b.p, t, b.linear_velocity, 0.0, 1.0 / 30)
		spray.update(b.p, t, b.linear_velocity, 0.0, 1.0 / 30)
		# one particle step per picture needs the emitters in view
		cam.global_transform = Transform3D(Basis(), t.origin + Vector3(0, 3, 9))
	var t := b.global_transform
	if how.get("eye", 0.0) > 0.0:
		cam.global_transform = t * Transform3D(Basis(Vector3.RIGHT, -0.10), Vector3(b.p.line.eye))
	else:
		cam.global_position = t * Vector3(how.get("side", 0.0), 0, how.get("back", 0.0))
		cam.global_position.y = how.get("up", 1.8)
		cam.look_at(t * Vector3(0, 0.3, how.get("aim", 0.0)))
	process_mode = Node.PROCESS_MODE_DISABLED
	day.set_process(false)
	RenderingServer.global_shader_parameter_set("wave_clock", Lake.clock)
	get_viewport().disable_3d = false
	get_window().size = size
	for i in int(Game.option("frames", "3")):
		await RenderingServer.frame_post_draw
	get_window().get_texture().get_image().save_png("%s/water_%s.png" % [Game.option("out", "/tmp/shots"), title])
	if Game.option("wake") != "" and waves.wake.ready:       # the wake's own picture: height in red, foam in green
		var im := waves.wake.picture.get_image()
		var low := 0.0
		var high := 0.0
		var look := Image.create_empty(im.get_width(), im.get_height(), false, Image.FORMAT_RGB8)
		for y in im.get_height():
			for x in im.get_width():
				var c := im.get_pixel(x, y)
				low = minf(low, c.b)
				high = maxf(high, c.b)
				look.set_pixel(x, y, Color(0.5 + c.b * 2.0, c.a, 0.5 - c.b * 2.0))
		look.save_png("%s/wake_%s.png" % [Game.option("out", "/tmp/shots"), title])
		print("     the wake goes from %.2f to %.2f m" % [low, high])
	print("water_%s: %.0f km/h, nose %.1f, bow in the water at z %.1f, height %.2f, at %d s" % [title, b.p.speed * 3.6, rad_to_deg(asin(-t.basis.z.y)), b.p.wet_bow, t.origin.y, Time.get_ticks_msec() / 1000])
	process_mode = Node.PROCESS_MODE_INHERIT
	for x: Node in [b, body, waves, spray]:
		x.queue_free()
