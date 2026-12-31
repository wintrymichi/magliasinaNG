extends Node
## Pictures of what is only seen while driving: motion blur, tyre smoke, dust, spray.
##   xvfb-run godot --fixed-fps 30 --path godot/game res://tests/effects.tscn -- --packages=<f> --spawn=magliaso --out=/tmp/shots \
##       --list="fast,40,0;slide,60,1;dust,50,0,GRAVEL;wet,80,0,ASPHALT,road=2"
## Each: name, km/h, handbrake and full lock (1) or wheels spinning on the spot (2), kind of ground, then options of Graphics joined by "/".


func _ready() -> void:
	_run.call_deferred()


func _list() -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--list="):
			return a.substr(7)
	return "fast,60,0"


func _run() -> void:
	get_window().size = Vector2i(1280, 720) / int(Game.option("small", "1"))
	get_viewport().disable_3d = true
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	get_viewport().disable_3d = true
	await g.world.load_now(float(Game.option("reach", "200")))
	for i in 60:
		await get_tree().physics_frame
	var start := g.car.global_transform
	for item in _list().split(";"):
		var v := item.split(",")
		if v.size() > 4:
			for o in v[4].split("/"):
				Graphics.set_option(o.get_slice("=", 0), int(o.get_slice("=", 1)), false)
		var kind := v[3] if v.size() > 3 else ""
		g.car.ground_of = g.world.ground_name if kind == "" else func(_b: Object, _p: Vector3) -> String: return kind
		g.car.handbrake = 0.0
		g.car.steer = 0.0
		g.car.gas = 0.0
		g.car.place(start.origin + Vector3.UP * 0.3, start.basis.get_euler().y)
		get_viewport().disable_3d = true
		for i in 60:
			await get_tree().physics_frame
		var ms := float(v[1]) / 3.6
		g.car.linear_velocity = -g.car.global_basis.z * ms
		for w in g.car.wheels:
			w.spin = ms / w.radius
		g.camera.snap(g.car.global_transform)
		g.car.gas = 0.5
		if v[2] == "1":
			g.car.handbrake = 1.0
			g.car.steer = 0.8
			g.car.gas = 0.0
		if Game.option("from") != "":             # --from=<degrees round the car, 180 is its front>
			var eye := Camera3D.new()
			add_child(eye)
			var way := g.car.global_basis.z.rotated(Vector3.UP, deg_to_rad(float(Game.option("from"))))
			eye.look_at_from_position(g.car.global_position + way * 6.5 + Vector3.UP * 1.7, g.car.global_position + Vector3.UP * 0.6)
			eye.make_current()
		var spin := func() -> void:               # the wheels spin and the car stands
			g.car.linear_velocity = Vector3.ZERO
			g.car.angular_velocity = Vector3.ZERO
			for w in g.car.wheels.slice(2):
				w.spin = 70.0
		if v[2] == "2":
			get_tree().physics_frame.connect(spin)
		get_viewport().disable_3d = false
		for i in int(Game.option("frames", "24")):
			get_viewport().disable_3d = i < int(Game.option("blind", "0"))      # frames that nobody needs to see
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		if v[2] == "2":
			get_tree().physics_frame.disconnect(spin)
		get_window().get_texture().get_image().save_png("%s/%s_%s.png" % [Game.option("out", "/tmp/shots"), Game.option("tag", "fx"), v[0]])
		var smoke: TyreSmoke = g.get_children().filter(func(n: Node) -> bool: return n is TyreSmoke)[0]
		print("fx_%s: %.0f km/h, wheels %s %s, slide %.1f" % [v[0], g.car.speed * 3.6, smoke.kinds, smoke.amounts, g.car.wheels[2].slide.length()])
	get_tree().quit()
