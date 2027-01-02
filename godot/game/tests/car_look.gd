extends Node
## Pictures of a car model, by day in the open: godot --path godot/game res://tests/car_look.tscn -- <out folder>
## [--car=0|1|2|<file in garage/>] [--travel=0.15: the right wheels up by so much, the left ones down; of cars with links] [--views=front,rear,...] [--size=1280x720] [--brake=1] [--steer=degrees]

const VIEWS := {
	"front": [Vector3(-3.9, 1.35, -5.2), Vector3(0, 0.62, -0.1), 34.0], "rear": [Vector3(3.9, 1.6, 5.2), Vector3(0, 0.66, 0.1), 34.0],
	"side": [Vector3(-9.5, 0.95, 0), Vector3(0, 0.68, 0), 20.0], "nose": [Vector3(0, 0.85, -8), Vector3(0, 0.68, 0), 18.0],
	"tail": [Vector3(0, 1.0, 8), Vector3(0, 0.68, 0), 18.0], "high": [Vector3(-3.6, 2.6, -4.4), Vector3(0, 0.55, -0.2), 34.0],
	"lamp": [Vector3(-1.7, 0.95, -3.2), Vector3(-0.55, 0.62, -1.8), 34.0], "rearlamp": [Vector3(1.7, 1.1, 3.3), Vector3(0.5, 0.75, 1.8), 34.0],
	"wheel": [Vector3(-2.6, 0.55, -1.9), Vector3(-0.8, 0.36, -1.3), 32.0], "door": [Vector3(-3.0, 1.2, -0.6), Vector3(-0.7, 0.85, 0.1), 40.0],
	"driver": [Vector3(-0.36, 1.065, 0.08), Vector3(-0.36, 1.065, -5), 68.0], "bonnetcam": [Vector3(0, 1.10, -0.98), Vector3(0, 1.10, -5), 68.0],
	"cabin": [Vector3(0.55, 1.25, 0.75), Vector3(-0.25, 0.85, -0.6), 75.0], "chase": [Vector3(0, 2.7, 5.7), Vector3(0, 1.15, -2), 62.0],
}


func _ready() -> void:
	_run.call_deferred()


func _option(n: String, fallback: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--%s=" % n):
			return a.get_slice("=", 1)
	return fallback


func _run() -> void:
	var wh := _option("size", "1280x720").split("x")
	var root := get_tree().root
	root.size = Vector2i(int(wh[0]), int(wh[1]))
	# plain light, no map. A scene and not a --script: the body's mirror needs the autoloads
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-42, -140, 0)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 25.0
	root.add_child(sun)
	var we := WorldEnvironment.new()
	we.environment = Environment.new()
	we.environment.background_mode = Environment.BG_SKY
	we.environment.sky = Sky.new()
	we.environment.sky.sky_material = ProceduralSkyMaterial.new()
	we.environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	we.environment.ssao_enabled = true
	root.add_child(we)
	var floor_mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(300, 300)
	floor_mi.mesh = pm
	floor_mi.material_override = CarBody._mat(Color(0.3, 0.3, 0.31), 0.9, 0)
	root.add_child(floor_mi)
	var body := CarBody.new()
	root.add_child(body)
	var which := _option("car", "0")
	var spec: CarSpec = CarSpec.all()[int(which)] if which.is_valid_int() else load("res://garage/%s.gd" % which).spec()
	var far := spec.circle.x / 6.6 * (1.0 if spec.file == "" else 1.08)
	body.fit(spec)
	for i in 2:
		body.wheels[i].rotation_degrees.y = float(_option("steer", "0"))
	for i in 4:
		body.wheels[i].position.y += float(_option("travel", "0")) * (1.0 if i % 2 == 1 else -1.0)
	if body.links:
		body.links.pose(body.wheels)
	if _option("brake", "") != "":
		body.brake_lights.emission_energy_multiplier = 3.5
	if _option("lamps", "") != "":
		body.set_lamps(true)
	var cam := Camera3D.new()
	cam.near = 0.12
	root.add_child(cam)
	var out := OS.get_cmdline_user_args()[0]
	for v: String in _option("views", "front,rear,side").split(","):
		cam.fov = VIEWS[v][2]
		var at: Vector3 = VIEWS[v][0]
		var to: Vector3 = VIEWS[v][1] * (1.0 if far == 1.0 else 1.25)
		cam.look_at_from_position(to + (at - VIEWS[v][1]) * far, to)
		for f in 4:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/%s_%s.png" % [out, body.file, v])
	print("drawn: %d triangles in the last view" % RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
	get_tree().quit()
