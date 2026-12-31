class_name GameSky
## Sky, sun and haze: a clear afternoon.


static func make() -> Node3D:
	var root := Node3D.new()
	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.rotation_degrees = Vector3(-42, -140, 0)
	sun.light_color = Color(1.0, 0.95, 0.87)
	sun.light_energy = 2.6
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 400.0
	sun.directional_shadow_split_1 = 0.05
	sun.directional_shadow_split_2 = 0.15
	sun.directional_shadow_split_3 = 0.4
	sun.shadow_bias = 0.04
	sun.shadow_normal_bias = 1.2
	root.add_child(sun)
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.27, 0.42, 0.64)
	sky_mat.sky_horizon_color = Color(0.74, 0.79, 0.84)
	sky_mat.ground_horizon_color = Color(0.70, 0.75, 0.80)
	sky_mat.ground_bottom_color = Color(0.40, 0.42, 0.40)
	sky_mat.sun_angle_max = 6.0
	sky_mat.ground_curve = 0.1
	var sky := Sky.new()
	sky.sky_material = sky_mat
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_sky_contribution = 0.35
	env.ambient_light_color = Color(0.74, 0.74, 0.72)
	env.ambient_light_energy = 0.8
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.0
	env.fog_enabled = true
	env.fog_light_color = Color(0.62, 0.70, 0.80)
	env.fog_density = 0.00006
	env.fog_sky_affect = 0.0
	env.fog_aerial_perspective = 0.5
	var we := WorldEnvironment.new()
	we.environment = env
	root.add_child(we)
	return root
