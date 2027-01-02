class_name ShaderWarmup
## Draws one small thing with every shader of the game, before any loading thread starts.
##
## Godot compiles a shader on the same worker threads that load the map, and a loading thread that needs a shader waits
## for it. When all the workers wait there is none left to compile: the start hangs for ever (seen about one time in
## three on four cores). After this the shaders are ready, also those of the effects that a higher quality switches on
## later, and nothing stutters when it is seen for the first time.

const SHADERS := ["world_opaque", "world_opaque_2s", "world_scissor", "world_scissor_2s", "world_blend", "world_blend_2s",
		"water", "far", "terrain", "lamp_halo", "car_bent", "car_bent_2s", "car_bent_blend", "car_bent_needle", "car_bent_mirror", "tree_wood", "tree_leaves", "tree_far",
		"grass", "dust", "smoke", "far_lights", "ghost", "traffic", "traffic_halo", "traffic_glass", "jet_flame", "jet_trail",
		"jet_fire", "jet_screen", "shop_light", "skid_mark", "exhaust_fire", "exhaust_smoke", "far_wood", "far_wood_shadow", "tree_shadow", "hedge", "pot_leaves",
		"world_opaque_many", "world_opaque_many_2s", "world_scissor_many", "world_scissor_many_2s", "world_blend_many",
		"world_blend_many_2s", "spray", "boat_flag", "person", "rain_drops", "bolt", "blast_fire"]


static var _kept: Array[Shader] = []


static func run(host: Node) -> void:
	if DisplayServer.get_name() == "headless":
		return                               # nothing is drawn there: frame_post_draw never comes
	if Game.option("warm") == "0":           # tests without a graphics card: compiled, but not drawn, which takes 6 GB of memory there
		for n: String in SHADERS:
			_kept.append(load("res://shaders/%s.gdshader" % n))
		return
	var vp := SubViewport.new()
	vp.size = Vector2i(64, 64)
	vp.own_world_3d = true
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	host.add_child(vp)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.ssr_enabled = true
	env.ssao_enabled = true
	env.ssil_enabled = true
	env.fog_enabled = true
	env.volumetric_fog_enabled = true
	var we := WorldEnvironment.new()
	we.environment = env
	vp.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.shadow_enabled = true
	vp.add_child(sun)
	var lamp := SpotLight3D.new()
	lamp.shadow_enabled = true
	vp.add_child(lamp)
	vp.add_child(Camera3D.new())
	var quad := QuadMesh.new()
	quad.size = Vector2(0.4, 0.4)
	for i in SHADERS.size():
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/%s.gdshader" % SHADERS[i])
		var mi := MeshInstance3D.new()
		mi.mesh = quad
		mi.material_override = m
		mi.position = Vector3((i % 4 - 1.5) * 0.5, (i / 4 - 1) * 0.5, -2.0)
		mi.extra_cull_margin = 1000.0
		vp.add_child(mi)
	var fog := FogVolume.new()               # the banks of the option mist
	fog.shape = RenderingServer.FOG_VOLUME_SHAPE_WORLD
	fog.material = ShaderMaterial.new()
	fog.material.shader = load("res://shaders/fog_banks.gdshader")
	vp.add_child(fog)
	for i in 3:
		await RenderingServer.frame_post_draw
	vp.queue_free()
