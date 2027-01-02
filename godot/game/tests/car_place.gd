extends Node
## Pictures of the cars in the real map, and what drawing them costs (GPU ms with the car and without). Needs a display.
##   godot --path godot/game res://tests/car_place.tscn -- --packages=<f> --spawn=magliaso_paese --out=<folder> --cars=0,1,2 (or names: Fuoristrada) \
##       --hours=16.5,23 --size=1920x1080

const VIEWS := {"front": [Vector3(-3.6, 1.15, -4.9), Vector3(0, 0.62, -0.1), 36.0], "rear": [Vector3(3.6, 1.5, 4.9), Vector3(0, 0.66, 0.1), 36.0],
	"side": [Vector3(-6.4, 0.95, 0), Vector3(0, 0.68, 0), 32.0],
	"high": [Vector3(4.6, 2.5, 4.0), Vector3(0, 0.55, 0.0), 46.0], "lamp": [Vector3(2.0, 1.25, 3.6), Vector3(0.45, 0.72, 1.7), 34.0]}


func _ready() -> void:
	_run.call_deferred()


func _gpu(frames: int) -> float:
	var v := get_viewport().get_viewport_rid()
	var all := []
	for i in frames + 12:
		await RenderingServer.frame_post_draw
		if i >= 12:
			all.append(RenderingServer.viewport_get_measured_render_time_gpu(v))
	all.sort()
	return all[all.size() / 2]


func _run() -> void:
	var wh := Game.option("size", "1920x1080").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	await g.world.load_now(float(Game.option("reach", "600")))
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	g.hud.offset.x = 9999                    # the game shows it again by itself
	var cam := Camera3D.new()
	cam.far = 30000
	add_child(cam)
	for h in Game.option("hours", "16.5").split(","):
		g.daylight.hour = float(h)
		for i in Game.option("cars", "0").split(","):
			var s: CarSpec = Garage.cars()[int(i)] if i.is_valid_int() else Garage.find(i.replace("_", " "))
			g.use_car(s, s.paint)
			for k in 90:
				await get_tree().physics_frame
			for v: String in Game.option("views", "front,rear,side,chase,driver").split(","):
				if VIEWS.has(v):
					var at: Transform3D = g.body.global_transform
					cam.fov = VIEWS[v][2]
					var far := s.circle.x / 6.6
					cam.look_at_from_position(at * (VIEWS[v][0] * far), at * (VIEWS[v][1] * far))
					cam.make_current()
				else:
					g.camera.mode = {"chase": 0, "bonnet": 1, "driver": 2}[v]
					g.camera.make_current()
				var with := await _gpu(30)
				get_viewport().get_texture().get_image().save_png("%s/%s_%s_%s.png" % [Game.option("out"), g.body.file, v, h])
				g.body.visible = false
				var without := await _gpu(30)
				g.body.visible = true
				print("%s %s %s h: GPU %.2f ms, without the car %.2f" % [s.name, v, h, with, without])
	get_tree().quit()
