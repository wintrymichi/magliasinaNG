extends Node3D
## The sky alone, without a map: quick pictures while working on it.
##   xvfb-run godot --path godot/game res://tests/sky_look.tscn -- --out=/tmp/shots --hours=9,16.5,20.7,23 --weather=1 [--yaw=180]


func _ready() -> void:
	get_window().size = Vector2i(960, 540)
	var d := Daylight.new()
	add_child(d)
	var cam := Camera3D.new()
	cam.fov = 75
	cam.position.y = 300
	add_child(cam)
	var ball := MeshInstance3D.new()
	ball.mesh = SphereMesh.new()
	ball.position = Vector3(0, 299.3, 0) + Vector3(0, 0, -3).rotated(Vector3.UP, deg_to_rad(float(Game.option("yaw", "180"))))
	add_child(ball)
	var n := 0
	for w in Game.option("skies", "1").split(","):
		Graphics.set_option("weather", int(w), false)
		for h in Game.option("hours", "16.5").split(","):
			d.hour = float(h)
			cam.rotation_degrees = Vector3(17, float(Game.option("yaw", "180")), 0)
			for f in 3:
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_window().get_texture().get_image().save_png("%s/sky_%d.png" % [Game.option("out", "/tmp/shots"), n])
			n += 1
	get_tree().quit()
