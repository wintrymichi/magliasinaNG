extends Node
## The sky alone, without a map: a few seconds a picture. Same words as look.gd, also cam=yaw,pitch,fov.
##   xvfb-run godot --path godot/game res://tests/sky.tscn -- --out=/tmp/shots --tag=sky --list="weather=1/cam=0,20,70;hour=19"


func _ready() -> void:
	get_window().size = Vector2i(1280, 720)
	var day := Daylight.new()
	add_child(day)
	var cam := Camera3D.new()
	cam.far = 30000
	cam.position.y = 300
	add_child(cam)
	cam.make_current()
	var ground := MeshInstance3D.new()
	ground.mesh = PlaneMesh.new()
	ground.mesh.size = Vector2(4000, 4000)
	ground.position.y = 298
	var grey := StandardMaterial3D.new()
	grey.albedo_color = Color(0.085, 0.085, 0.085).linear_to_srgb()
	ground.mesh.material = grey
	add_child(ground)
	var ball := MeshInstance3D.new()
	ball.mesh = SphereMesh.new()
	ball.mesh.material = StandardMaterial3D.new()
	ball.mesh.material.metallic = 1.0
	ball.mesh.material.roughness = 0.0
	cam.add_child(ball)
	ball.position = Vector3(1.9, -0.95, -3)
	# a white wall that hides the low sun: its shaded side and the road (0.085) in its shadow
	var wall := MeshInstance3D.new()
	wall.mesh = BoxMesh.new()
	wall.mesh.size = Vector3(1, 12, 60)
	wall.mesh.material = StandardMaterial3D.new()
	wall.mesh.material.albedo_color = Color(0.5, 0.5, 0.5).linear_to_srgb()
	wall.position = Vector3(-14, 304, -20)
	add_child(wall)
	await get_tree().process_frame
	var n := 0
	var list := "day"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--list="):
			list = a.substr(7)
	for item in list.split(";"):
		for part in item.split("/"):
			var kv := part.split("=")
			if kv[0] == "cam":
				var c := kv[1].split_floats(",")
				cam.rotation_degrees = Vector3(c[1], c[0], 0)
				cam.fov = c[2]
			elif kv[0] == "hour":
				day.hour = float(kv[1])
			elif kv[0] in Graphics.OPTIONS:
				Graphics.set_option(kv[0], int(kv[1]), false)      # not into the saved settings
		for i in int(Game.option("frames", "8")):
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s_%d.png" % [Game.option("out", "/tmp/shots"), Game.option("tag", "sky"), n])
		n += 1
	get_tree().quit()
