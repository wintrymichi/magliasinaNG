class_name NightLights
extends Node3D
## The street lamps and the car's headlights. The tiles bring the places of their lamps (meta "lights", written by
## build_pack.gd); a fixed number of real lights goes to the lamps nearest the car, all the others are a bright point.

const POOL := [10, 20, 32, 48]           ## real lights, by quality
const SHADOWS := [0, 0, 1, 3]            ## how many of them, the nearest, throw shadows
const LAMP_POWER := 13.0
const SIGNS := [0, 2, 4, 6]              ## lit signs near the car that throw light to all sides, by quality
const SIGN_RANGE := 13.5                 ## a lamp of the map that reaches no farther is the one of a sign (road_lamps.py)
const EVERY := 0.2                       ## seconds between two choices

var world: TicinoWorld
var car: Node3D                          ## the drawn car: the headlights are its children
var on := false
var traffic: Traffic                     ## its traffic lights and brake lights shine too
var _pool: Array[SpotLight3D] = []
var _signs: Array[OmniLight3D] = []
var _heads: Array[SpotLight3D] = []
var _halo := ShaderMaterial.new()
var _quad := QuadMesh.new()
var _in := 0.0
var _far := FarLights.new()


func _ready() -> void:
	_halo.shader = load("res://shaders/lamp_halo.gdshader")
	_halo.render_priority = CarShade.ON_GLASS
	_quad.size = Vector2.ONE
	_quad.material = _halo
	Graphics.changed.connect(func(k: String) -> void: if k == "lights": _build())
	_far.top_level = true
	_far.visible = false
	add_child(_far)
	_build()


func _build() -> void:
	for l in _pool:
		l.queue_free()
	_pool.clear()
	for l in _signs:
		l.queue_free()
	_signs.clear()
	var q := Graphics.get_option("lights")
	for i in POOL[q]:
		var l := SpotLight3D.new()
		l.rotation_degrees.x = -90
		l.spot_angle = 74.0
		l.spot_angle_attenuation = 0.55
		l.spot_attenuation = 1.1
		l.light_specular = 0.9
		l.light_volumetric_fog_energy = 1.6
		l.shadow_enabled = i < SHADOWS[q]
		l.shadow_bias = 0.06
		l.visible = false
		add_child(l)
		_pool.append(l)
	for i in SIGNS[q]:
		var l := OmniLight3D.new()
		l.omni_range = 16.0
		l.omni_attenuation = 1.3
		l.light_volumetric_fog_energy = 3.0
		l.visible = false
		add_child(l)
		_signs.append(l)


func set_on(v: bool) -> void:
	on = v
	_in = 0.0
	RenderingServer.global_shader_parameter_set("lamps", 1.0 if v else 0.0)
	_headlights()
	_far.set_on(v)
	if not v:
		for l in _pool:
			l.visible = false
		for l in _signs:
			l.visible = false
		for k: String in world.loaded:
			var h: Node = world.loaded[k].get_node_or_null("Halos")
			if h:
				h.queue_free()


## The colour of lamp i (its first number). The map's sodium (1, 0.615, 0.344) came out salmon here, real sodium light is amber.
static func tint(a: PackedFloat32Array, i: int) -> Color:
	if a[i + 3] > 0.95 and absf(a[i + 4] - 0.615) < 0.02 and a[i + 5] < 0.40:
		return Color(1.0, 0.70, 0.27)
	return Color(a[i + 3], a[i + 4], a[i + 5])


func _headlights() -> void:
	if _heads.is_empty() and on:
		for x in [-0.62, 0.62]:
			var l := SpotLight3D.new()
			l.position = Vector3(x, 0.66, -2.08)
			l.rotation_degrees = Vector3(-3.2, -signf(x) * 1.5, 0)
			l.light_color = Color(1.0, 0.95, 0.86)
			l.light_energy = 14.0
			l.spot_range = 75.0
			l.spot_angle = 34.0
			l.spot_angle_attenuation = 1.6
			l.spot_attenuation = 1.0
			l.light_volumetric_fog_energy = 0.45
			l.shadow_enabled = Graphics.get_option("lights") >= 2
			car.add_child(l)
			_heads.append(l)
	for l in _heads:
		l.visible = on
	if car is CarBody:
		(car as CarBody).set_lamps(on)


func _process(dt: float) -> void:
	if car:
		var f := -car.global_basis.z
		var beam := Vector2(f.x, f.z).normalized() if on else Vector2.ZERO
		RenderingServer.global_shader_parameter_set("headlight", Vector4(car.global_position.x, car.global_position.z, beam.x, beam.y))
	_in -= dt
	if not on or _in > 0.0:
		return
	_in = EVERY
	var signs := []
	var near := []                       # [squared distance, place in the scene, colour, range]
	for k: String in world.loaded:
		var n: Node3D = world.loaded[k]
		if not n.has_meta("lights"):
			continue
		var a: PackedFloat32Array = n.get_meta("lights")
		if not n.has_node("Halos"):
			n.add_child(_halos(a))
		if absf(n.position.x + 192.0 - world.focus.x) > 420.0 or absf(n.position.z - 192.0 - world.focus.z) > 420.0:
			continue
		for i in range(0, a.size(), 7):
			var p := n.position + Vector3(a[i], a[i + 1], a[i + 2])
			(signs if a[i + 6] < SIGN_RANGE else near).append([p.distance_squared_to(world.focus), p, tint(a, i), a[i + 6], 3.5])
	for s: Array in traffic.glow.shine if traffic else []:
		signs.append([(s[0] as Vector3).distance_squared_to(world.focus), s[0], s[1], 0.0, s[2]])
	near.sort_custom(func(x: Array, y: Array) -> bool: return x[0] < y[0])
	signs.sort_custom(func(x: Array, y: Array) -> bool: return x[0] < y[0])
	for i in _signs.size():
		var l := _signs[i]
		l.visible = i < signs.size() and signs[i][0] < 200.0 * 200.0
		if l.visible:
			l.global_position = signs[i][1]
			l.light_color = signs[i][2]
			l.light_energy = signs[i][4] * smoothstep(200.0, 140.0, sqrt(signs[i][0]))
	# the last ones are dim, so that nobody sees them change place
	var edge := sqrt(near[_pool.size()][0]) if near.size() > _pool.size() else 230.0
	for i in _pool.size():
		var l := _pool[i]
		l.visible = i < near.size() and near[i][0] < edge * edge
		if l.visible:
			l.global_position = near[i][1]
			l.light_color = near[i][2]
			l.spot_range = near[i][3] * 0.75
			l.light_energy = LAMP_POWER * smoothstep(edge, edge * 0.7, sqrt(near[i][0]))


func _halos(a: PackedFloat32Array) -> MultiMeshInstance3D:
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_colors = true
	m.mesh = _quad
	m.instance_count = a.size() / 7
	for i in m.instance_count:
		var j := i * 7
		m.set_instance_transform(i, Transform3D(Basis(), Vector3(a[j], a[j + 1], a[j + 2])))
		m.set_instance_color(i, tint(a, j))
	var mi := MultiMeshInstance3D.new()
	mi.name = "Halos"
	mi.multimesh = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 20.0
	return mi
