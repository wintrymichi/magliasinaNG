extends Node
## Exhaust bangs and tyre marks in the whole game, on a real road: pictures, and what they cost. About 40 s after loading.
##   godot --path godot/game res://tests/exhaust_drive.tscn -- --packages=<f> --spawn=magliaso_paese --car=1 --out=<folder> [--pictures=1] [--blind=1] [--only=marks]
## Measured: the car stands; bangs in a row; wheels that spin and smoke; the car stands among its marks. With --pictures=1 no measure.

var g: Game
var marks: SkidMarks
var exhaust: Exhaust
var _ms := PackedFloat32Array()
var _blind := Game.option("blind") == "1"      # without a graphics card: draw only what is saved (no tyre smoke then)
var _shots := Game.option("pictures") == "1"


func _ready() -> void:
	_run.call_deferred()


func _process(dt: float) -> void:
	_ms.append(dt * 1000.0)


func _for(s: float) -> void:
	for i in int(s * Engine.physics_ticks_per_second):
		await get_tree().physics_frame


func _shot(name: String) -> void:
	if _shots and (Game.option("only") == "" or name.begins_with(Game.option("only"))):
		get_viewport().disable_3d = false
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		get_window().get_texture().get_image().save_png("%s/%s_%s.png" % [Game.option("out", "/tmp"), Game.option("tag", "ex"), name])
		print("shot ", name)
		get_viewport().disable_3d = _blind


func _tell(what: String) -> void:
	var a := _ms.duplicate()
	a.sort()
	var sum := 0.0
	for v in a:
		sum += v
	print("%-34s %6.2f ms mean  %6.2f worst 1 %%  %6.2f longest  %d pieces" % [what, sum / a.size(), a[int(a.size() * 0.99)], a[-1], marks.pieces.size()])


func _run() -> void:
	get_viewport().disable_3d = true
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	await g.ready_to_drive
	await g.world.load_now(float(Game.option("reach", "600")))
	marks = g.get_children().filter(func(n: Node) -> bool: return n is SkidMarks)[0]
	exhaust = g.get_children().filter(func(n: Node) -> bool: return n is Exhaust)[0]
	var s := CarSpec.all()[int(Game.option("car", "1"))]
	await g.use_car(s, s.paint)
	g.hud.visible = false
	g.car.assists = false
	if Game.option("hour") != "":
		g.daylight.hour = float(Game.option("hour"))
	get_viewport().disable_3d = _blind
	await _for(3.0)
	var start := g.car.global_transform
	var secs := 0.2 if _shots else 4.0
	_ms.clear()
	await _for(secs)
	_tell("standing")
	# one big bang every 0.12 s: far more than a drive gives
	_ms.clear()
	for k in int(secs / 0.12) + 1:
		exhaust.pop(1.0)
		await _for(0.04)
		if k < 2:
			await _shot("pop_%d" % k)
		await _for(0.08)
	_tell("bangs")
	if _shots:
		await _for(0.05)
		await _shot("pop_smoke")
	# away with spinning wheels, then the handbrake
	_ms.clear()
	g.car.gas = 1.0
	await _for(1.6)
	await _shot("start")
	g.car.gas = 0.0
	g.car.handbrake = 1.0
	g.car.steer = 0.35
	await _for(0.5)
	await _shot("slide")
	g.car.steer = 0.0
	g.car.handbrake = 0.0
	g.car.brake = 1.0
	await _for(1.5)
	_tell("wheelspin, slide, braking")
	g.car.brake = 0.0
	g.car.handbrake = 1.0
	# back to the start: the marks must be there
	await _for(4.0)
	g.car.place(start.origin + Vector3.UP * 0.1, start.basis.get_euler().y)
	await _for(1.0)
	_ms.clear()
	await _for(secs)
	_tell("standing among the marks")
	var eye := Camera3D.new()
	add_child(eye)
	eye.fov = 62
	eye.far = 30000
	eye.look_at_from_position(start * Vector3(1.6, 2.3, -3.5), start * Vector3(0, 0, -13.0))
	eye.make_current()
	await _for(0.3)
	await _shot("marks")
	eye.look_at_from_position(start * Vector3(1.4, 1.1, -5.5), start * Vector3(0.7, 0, -7.5))
	await _for(0.2)
	await _shot("marks_near")
	get_tree().quit()
