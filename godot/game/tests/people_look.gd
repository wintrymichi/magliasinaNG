extends Node
## Pictures of the people on the street, from the player on foot beside the car.
##   xvfb-run godot --resolution 960x540 --fixed-fps 30 --path . res://tests/people_look.tscn -- --packages=<zones> --spawn=magliaso_paese --people=1 --out=<folder> [--hour=17]
## --only=<name,name>: of SHOTS. On a graphics card leave --fixed-fps away.

## name: [who stands where (right, ahead, m), gesture or scene, yaw and pitch of the view]
const SHOTS := {
	"saluto": [{"ermes": Vector2(0.9, 2.3)}, "greet", Vector2(0, -0.06)],
	"scena": [{"bernasconi": Vector2(0.55, 3.4), "kevin": Vector2(1.75, 3.6)}, "multa", Vector2(-0.15, -0.05)],
	"gruppo": [{"marisa": Vector2(-1.3, 3.4), "salvatore": Vector2(-0.2, 3.9), "giulia": Vector2(0.9, 3.5), "contessa": Vector2(2.0, 4.0), "fiduciario": Vector2(3.0, 4.4)}, "", Vector2(-0.1, -0.06)],
	"gruppo2": [{"urs": Vector2(-1.3, 3.6), "cantoniere": Vector2(-0.2, 3.9), "ornella": Vector2(0.9, 3.5), "nello": Vector2(2.0, 4.0), "bernasconi": Vector2(3.0, 4.4)}, "", Vector2(-0.1, -0.06)],
}

var g: Game


func _wait(n: int) -> void:
	for i in n:
		await get_tree().process_frame


func _ready() -> void:
	var soft := RenderingServer.get_video_adapter_type() == RenderingDevice.DEVICE_TYPE_CPU
	RenderingServer.render_loop_enabled = not soft       # drawn without a card one picture takes seconds: only those that are kept
	g = load("res://scenes/main.tscn").instantiate()
	g.testing = true
	add_child(g)
	RenderingServer.render_loop_enabled = true
	await g.ready_to_drive
	RenderingServer.render_loop_enabled = not soft
	if Game.option("hour") != "":
		g.daylight.hour = float(Game.option("hour"))
	var p := g.people
	await _wait(60)
	while p._models.size() < Person.NAMES.size():
		await get_tree().process_frame
	await g.step_out()
	await _wait(40)
	var only := Game.option("only").split(",", false)
	for n: String in SHOTS:
		if only and n not in only:
			continue
		for o in p.all.duplicate():
			p._remove(o)
		p.on = false
		var me := g.car.global_position
		var b := Basis(Vector3.UP, g.ride.facing)
		var some := []
		for who: String in SHOTS[n][0]:
			var v: Vector2 = SHOTS[n][0][who]
			var at := me + b * Vector3(v.x, 0, -v.y)
			var hit := p._ground(at)
			var o := p.add(who, {"at": hit.position if hit else at}, false)
			o.home_yaw = p._yaw_to(o.at, me)
			some.append(o)
		g.ride.view_yaw = g.ride.facing + SHOTS[n][2].x
		g.ride.view_pitch = SHOTS[n][2].y
		p.on = true
		p._try_in = 1e9
		if SHOTS[n][1] == "greet":
			p._answer(some[0], "greet", People.GREET, 1.0)
		elif SHOTS[n][1]:
			for i in 2:
				some[i].with_ = some[1 - i]
				some[i].home_yaw = p._yaw_to(some[i].at, some[1 - i].at) + (0.6 if i == 0 else -0.6)
			p._say(some[1], p._scenes.filter(func(s: Dictionary) -> bool: return s.name == SHOTS[n][1])[0].lines[1], People.TALK)
			some[1].person.gesture = "cosa_due"
		await _wait(50)
		RenderingServer.render_loop_enabled = true
		for i in 6:
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s.png" % [Game.option("out"), n])
		print("picture ", n, " at ", Time.get_ticks_msec() / 1000, " s, ", Engine.get_frames_per_second(), " fps")
		RenderingServer.render_loop_enabled = not soft
		p._hush()
	get_tree().quit()
