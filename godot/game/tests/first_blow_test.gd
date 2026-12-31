extends Node
## How long the first hard blow of a session holds the picture, against the second one: what is made or compiled only then
## shows here. Needs a display; about a minute.
##   MESA_SHADER_CACHE_DISABLE=1 XDG_DATA_HOME=$(mktemp -d) xvfb-run -a godot --resolution 160x90 --path godot/game \
##     res://tests/first_blow_test.tscn -- [--cold=1: without CarDamage.draw_ahead]

var car := Car.new()
var body := CarBody.new()
var damage: CarDamage


func _ready() -> void:
	var g := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = WorldBoundaryShape3D.new()
	g.add_child(cs)
	add_child(g)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, -140, 0)
	sun.shadow_enabled = true
	add_child(sun)
	var cam := Camera3D.new()
	add_child(cam)
	cam.make_current()
	car.spec = CarSpec.all()[int(Game.option("car", "0"))]
	add_child(car)
	add_child(body)
	if body.has_method("fit"):
		body.call("fit", car.spec)
	var s := CarSound.new(car)
	body.add_child(s)
	damage = CarDamage.new(car, body, s)
	add_child(damage)
	car.freeze = true
	car.set_physics_process(false)
	cam.look_at_from_position(Vector3(-4.6, 1.9, -5.6), Vector3(0, 0.6, 0))
	if Game.option("cold") != "":
		for n in damage._ahead:
			n.free()
		damage._ahead.clear()
	for i in 30:
		await RenderingServer.frame_post_draw
	print("parts %d" % damage._parts.size())
	for n in 3:
		var usual := await _frames(20)
		var t0 := Time.get_ticks_usec()
		damage._on_blow(Vector3(-0.7, 0.5, -2.0), Vector3(0.7, 0.5, -2.0), Vector3(0, 0, 16.0))
		damage._on_blow(Vector3(-0.9, 0.7, 0.0), Vector3(-0.9, 0.7, 0.0), Vector3(13.0, 0, 0))
		var t1 := Time.get_ticks_usec()
		var after := await _frames(20)
		print("blow %d: script %.1f ms, longest picture after it %.1f ms (2nd %.1f), before it %.1f ms, usual %.1f; broken %d" % [n + 1, (t1 - t0) / 1000.0,
				after[-1], after[-2], usual[-1], usual[10], damage.broken.size()])
		damage.repair()
	get_tree().quit()


## The times of `n` pictures (ms), sorted.
func _frames(n: int) -> PackedFloat32Array:
	var out := PackedFloat32Array()
	var t := Time.get_ticks_usec()
	for i in n:
		await RenderingServer.frame_post_draw
		var u := Time.get_ticks_usec()
		out.append((u - t) / 1000.0)
		t = u
	out.sort()
	return out


func _process(dt: float) -> void:
	if damage:
		body.pose(car)
		damage.update(dt)
