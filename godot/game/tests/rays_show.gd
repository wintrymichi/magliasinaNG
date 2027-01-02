extends Node
## The rays to look at, one and a half minutes in a window: two places of Lugano by day and one in the evening, each without rays, then with; the frames a second stand in
## the picture. Esc ends it.
##   godot --path godot/game res://tests/rays_show.tscn -- --packages=<folder> --spawn=35,16,258,274.5,-280.5,48 --size=2560x1440 [--each=9]

const PLACES := [
	# name, tile, car, yaw, camera from, camera to, what it looks at, hour
	["Pensilina, ore 14:30", [35, 16, 258, 274.5, -280.5, 48], Vector3(267, 277.6, -287), Vector3(272, 277.2, -281), Vector2(122, -7), 14.5],
	["Centro di Lugano, ore 14:30", [36, 16, 76, 274, -221, 0], Vector3.INF, Vector3.INF, Vector2.ZERO, 14.5],
	["Pensilina, ore 21:30", [35, 16, 258, 274.5, -280.5, 48], Vector3(267, 277.6, -287), Vector3(272, 277.2, -281), Vector2(122, -7), 21.5],
]

var _text := Label.new()
var _say := ""
var _frames := 0
var _since := 0


func _ready() -> void:
	_run.call_deferred()


func _input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and e.keycode == KEY_ESCAPE:
		get_tree().quit()


func _process(_dt: float) -> void:
	_frames += 1
	var now := Time.get_ticks_msec()
	if now - _since >= 500:
		_text.text = "%s\n%d fps" % [_say, roundi(_frames * 1000.0 / (now - _since))] if _say != "" else ""
		_frames = 0
		_since = now


func _run() -> void:
	var wh := Game.option("size", "1920x1080").split("x")
	get_window().size = Vector2i(int(wh[0]), int(wh[1]))
	var g: Game = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	var layer := CanvasLayer.new()
	layer.layer = 100
	add_child(layer)
	layer.add_child(_text)
	_text.position = Vector2(40, 30)
	_text.add_theme_font_size_override("font_size", int(float(wh[1]) / 26.0))
	_text.add_theme_color_override("font_outline_color", Color.BLACK)
	_text.add_theme_constant_override("outline_size", 14)
	await g.ready_to_drive
	var cam := Camera3D.new()
	cam.far = 30000
	cam.fov = 62
	add_child(cam)
	var each := float(Game.option("each", "9"))
	var last := []
	for p: Array in PLACES:
		_say = "Carico: %s" % p[0]
		Graphics.set_option("rays", 0, false)
		g.daylight.hour = p[5]
		if last != p[1] and (not last.is_empty() or Game.option("spawn") == ""):
			var a: Array = p[1]
			await g.jump_to({"name": "place", "tile": Vector2i(a[0], a[1]), "p": Vector3(a[2], a[3], a[4]), "yaw": deg_to_rad(a[5])})
			await g.world.load_now(float(Game.option("reach", "400")))
		last = p[1]
		g.hud.visible = false
		for rays: int in [0, 1]:
			Graphics.set_option("rays", rays, false)
			_say = "%s\n%s" % [p[0], ["SENZA raggi", "RAY TRACING"][rays]]
			var sum := 0.0
			var n := 0
			var t := 0.0
			# what the rays need comes in the first seconds: seen, not counted
			var wait := 3.0 if rays == 1 else 1.0
			while t < each + wait:
				await get_tree().process_frame
				var dt := get_process_delta_time()
				t += dt
				if p[2] == Vector3.INF:
					g.camera.make_current()
				else:
					var f := clampf(t / (each + wait), 0.0, 1.0)
					cam.position = WorldOrigin.to_scene(Vector2i(p[1][0], p[1][1]), (p[2] as Vector3).lerp(p[3], smoothstep(0.0, 1.0, f)))
					cam.rotation_degrees = Vector3(p[4].y, p[4].x, 0)
					cam.make_current()
				if t > wait:
					sum += dt
					n += 1
			print("show: %s, %s: %.1f fps" % [p[0], "rays" if rays else "no rays", n / maxf(sum, 0.001)])
	_say = "Fine"
	await get_tree().create_timer(2.0).timeout
	get_tree().quit()
