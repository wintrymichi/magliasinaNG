class_name NightLights
extends Node3D
## The street lamps and the car's headlights. The tiles bring the places of their lamps (meta "lights", written by
## build_pack.gd); a fixed number of real lights goes to the lamps nearest the car, all the others are a bright point.

const POOL := [10, 20, 32, 48]           ## real lights, by quality
const SHADOWS := [0, 0, 1, 3]            ## how many of them, the nearest, throw shadows
const LAMP_POWER := 13.0
const SIGNS := [0, 2, 4, 6]              ## lit signs near the car that throw light to all sides, by quality
const SIGNALS := [0, 1, 2, 3]           ## traffic lights and brake lights that shine on the road, by quality
const SIGNAL_M := 70.0                   ## m: farther away only their glow is drawn
const HEADS_POWER := 110.0
const HIGH_POWER := 150.0                 ## the high beam, which also reaches farther
const HEADS_HIGH := 1.45                 ## m: a good deal higher than the lamps are. From 0.66 m the light only grazes the road, and walls got it all
const SIGN_RANGE := 13.5                 ## a lamp of the map that reaches no farther is the one of a sign (road_lamps.py)
const TUNNEL := Vector2(13.9, 14.1)      ## the range of a lamp in a tunnel (tunnels.py of the map): these burn by day too
const TUNNEL_M := 260.0                  ## m: by day only those as near as this
const TAIL_POWER := 0.55                 ## the red of the rear lamps on the road
const TAIL_BRAKE := 1.8
## Lamps that the zones do not have, by tile: under the two roofs of the bus station in Lugano (Pensilina), which was black at night. Place in the
## tile, height over the sea. They need no post, they hang.
const HANGING := {
	"objects_35_16_": [Vector3(198, 280.3, -291), Vector3(212, 280.5, -287), Vector3(226, 280.6, -283), Vector3(240, 280.8, -279),
			Vector3(195, 278.4, -278), Vector3(210, 278.5, -273), Vector3(225, 278.7, -268), Vector3(237, 278.8, -264)],
}
const HANGING_LIGHT := [0.34, 0.30, 0.25, 32.0]      ## colour and range: a third of a street lamp, they hang low
## And street lamps with a post of our own, their feet, where a square has none at all. One that the map has within ALONE m takes its place.
const POSTS := {
	"objects_35_16_": [Vector3(243.5, 273.89, -246), Vector3(236, 273.81, -231), Vector3(227, 274.06, -254), Vector3(206, 274.18, -252),
			Vector3(184, 274.53, -250), Vector3(243, 274.27, -296), Vector3(277, 274.21, -289), Vector3(172, 274.60, -262), Vector3(181, 274.81, -306)],
}
const POST_LIGHT := [1.0, 0.87, 0.70, 40.0]
const POST_HIGH := 7.5                   ## m
const ALONE := 18.0
const EVERY := 0.2                       ## seconds between two choices

var world: TicinoWorld
var car: Node3D                          ## the drawn car: the headlights are its children
var on := false
var shine: Array = []                    ## what TrafficGlow.shine holds, for a scene without traffic (tests/night)
var traffic: Traffic                     ## its traffic lights and brake lights shine too
var broken := {}                         ## what the car has lost (CarDamage.broken): a lamp that is gone lights nothing
var _pool: Array[SpotLight3D] = []
var _signs: Array[OmniLight3D] = []
var _signals: Array[SpotLight3D] = []
var _head: SpotLight3D
var _back: OmniLight3D
var high := false:                       ## the high beam, which the player switches
	set(v):
		high = v
		_headlights()
var _wall := 1.0                         ## how free the road before the headlights is, 1: nothing near
var _wall_in := 0.0
var _halo := ShaderMaterial.new()
var _quad := QuadMesh.new()
var _in := 0.0
var _far := FarLights.new()
var _shops := ShopLights.new()


func _ready() -> void:
	_halo.shader = load("res://shaders/lamp_halo.gdshader")
	_halo.render_priority = CarShade.ON_GLASS
	_quad.size = Vector2.ONE
	_quad.material = _halo
	Graphics.changed.connect(func(k: String) -> void: if k == "lights": _build())
	_far.top_level = true
	_far.visible = false
	add_child(_far)
	beam()                               # takes a moment: now, not at dusk
	RenderingServer.global_shader_parameter_set("headlight_map", beam(true))
	_build()
	_shops.world = world
	add_child(_shops)


func _build() -> void:
	for l in _pool:
		l.queue_free()
	_pool.clear()
	for l in _signs:
		l.queue_free()
	_signs.clear()
	for l in _signals:
		l.queue_free()
	_signals.clear()
	var q := Graphics.get_option("lights")
	for i in POOL[q]:
		var l := SpotLight3D.new()
		l.rotation_degrees.x = -90
		l.spot_angle = 74.0
		l.spot_angle_attenuation = 0.55
		l.spot_attenuation = 1.1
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
		l.light_volumetric_fog_energy = 1.5
		l.visible = false
		add_child(l)
		_signs.append(l)
	# hardly any light on what stands there, but its mirror image on a damp road; the glow in the air is TrafficGlow's
	for i in SIGNALS[q]:
		# a lamp shines only to who comes, down on the road: to all sides it made the mast and the corner of the house red
		var l := SpotLight3D.new()
		l.spot_range = 32.0
		l.spot_attenuation = 0.6
		l.spot_angle = 30.0
		l.spot_angle_attenuation = 1.0
		l.light_volumetric_fog_energy = 0.0
		l.visible = false
		add_child(l)
		_signals.append(l)
	_headlights()


func set_on(v: bool) -> void:
	on = v
	_in = 0.0
	RenderingServer.global_shader_parameter_set("lamps", 1.0 if v else 0.0)
	_headlights()
	_far.set_on(v)
	_shops.set_on(v)
	if not v:
		for l in _pool:
			l.visible = false
		for l in _signs + _signals:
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


## Both headlights are one light: a few metres ahead their beams are one, and a second one would draw everything around the car a
## second time for its shadows. Its picture (beam()) is a dipped beam; the engine shows it only together with shadows.
func _headlights() -> void:
	if _head == null and on:
		_head = SpotLight3D.new()
		_head.position = _heads_at
		_head.light_color = Color(1.0, 0.95, 0.86)
		_head.spot_attenuation = 0.7
		car.add_child(_head)
		# what the lit road and the rear lamps give back to the car, which was nearly black from behind
		_back = OmniLight3D.new()
		_back.position = Vector3(0, 2.4, 4.6)
		_back.omni_range = 7.0
		_back.light_color = Color(1.0, 0.90, 0.80)
		_back.light_energy = 0.45
		_back.light_specular = 0.0                 # it shone in the dials
		_back.light_volumetric_fog_energy = 0.0
		car.add_child(_back)
		# the red of the rear lamps on the road behind
		_tail = SpotLight3D.new()
		_tail.light_color = Color(1.0, 0.055, 0.03)
		# a wide one that looks almost straight down, without an edge: a narrow one made a round spot with a dark gap behind the bumper
		_tail.spot_range = 5.0
		_tail.spot_attenuation = 1.0
		_tail.spot_angle_attenuation = 2.2
		_tail.rotation_degrees = Vector3(-70, 180, 0)
		_tail.light_volumetric_fog_energy = 0.3
		car.add_child(_tail)
		_place_tail()
	if _head:
		_head.visible = on
		if not on:
			RenderingServer.global_shader_parameter_set("headlight_at", Vector4.ZERO)
		_back.visible = on
		_tail.visible = on
		var fine: bool = Graphics.get_option("lights") >= 2
		_head.shadow_enabled = fine
		_head.light_projector = beam(high) if fine else null
		_head.spot_range = 170.0 if high else 75.0
		_head.spot_angle = 48.0 if fine else 36.0
		_head.spot_angle_attenuation = 0.35 if fine else 1.0
		_head.rotation_degrees.x = 0.0 if fine else (-1.5 if high else -5.0)
		_head.light_volumetric_fog_energy = 0.025 if fine else 0.05
	if car is CarBody:
		(car as CarBody).set_lamps(on)


var _heads_at := Vector3(0, HEADS_HIGH, -2.08)
var _tail: SpotLight3D


func _brakes() -> bool:
	var m: StandardMaterial3D = null
	if car is CarBody:
		m = (car as CarBody).brake_lights
	elif car is BikeBody:
		m = (car as BikeBody).mats.lamp_rear
	return m != null and m.emission_energy_multiplier > 2.5


## How much of the car's two front or rear lamps is left, 0 to 1.
func _whole(lamp: String) -> float:
	if car is not CarBody:
		return 1.0
	return 1.0 - 0.5 * (int(broken.has(lamp + "l")) + int(broken.has(lamp + "r")))


## Behind a car two lamps, behind a motorbike one: a narrower patch.
func _place_tail() -> void:
	var bike := _heads_at.z > -1.5
	_tail.position = Vector3(0, 0.85, 1.05) if bike else Vector3(0, 0.80, 2.15)
	_tail.spot_angle = 70.0 if bike else 80.0


## The headlights hang on this from now on: the car, or a ride with lamps of its own (then `at` is their place).
func carry(what: Node3D, at := Vector3(0, HEADS_HIGH, -2.08)) -> void:
	car = what
	_heads_at = at
	if _head:
		_head.reparent(car, false)
		_head.position = at
		_back.reparent(car, false)
		_tail.reparent(car, false)
		_place_tail()
	_headlights()


static var _beams := {}

## A dipped beam as a picture over the 96 degrees of the light: bright under the horizon, weaker to the sides and before the wheels, so
## that the road is about evenly lit from 3 to 40 m, and next to nothing above it. The high beam adds a narrow bright patch round the horizon;
## near the car the road stays as it was, more there would only blind the driver for what is far.
static func beam(far := false) -> ImageTexture:
	if _beams.has(far):
		return _beams[far]
	const N := 256
	var wide := tan(deg_to_rad(48.0))
	var img := Image.create(N, N, false, Image.FORMAT_RGB8)
	for y in N:
		var down := (2.0 * (y + 0.5) / N - 1.0) * wide
		for x in N:
			var side := (2.0 * (x + 0.5) / N - 1.0) * wide
			# the side of the road is lit a little higher than the oncoming lane
			var edge := 0.026 - 0.030 * smoothstep(0.0, 0.35, side)
			var under := smoothstep(edge - 0.012, edge + 0.03, down)
			var hot := exp(-pow(side / (0.24 + 0.8 * maxf(down, 0.0)), 2.0)) / (1.0 + pow(maxf(down, 0.0) / 0.11, 2.2))
			var spill := exp(-pow(side / 0.62, 2.0)) * 0.08
			var v := under * (hot + spill) + 0.003 * exp(-pow(side / 0.6, 2.0) - pow(down / 0.25, 2.0))
			if far:
				var patch := exp(-pow(side / 0.20, 2.0) - pow((down - 0.004) / (0.055 if down < 0.004 else 0.030), 2.0))
				var wide_patch := exp(-pow(side / 0.50, 2.0) - pow(down / 0.10, 2.0)) * 0.10
				v = v * HEADS_POWER / HIGH_POWER + patch + wide_patch
			# the end of the cone lay on the road before the wheels as a hard curve
			v = clampf(v, 0.0, 1.0) * smoothstep(1.0, 0.55, sqrt(side * side + down * down) / wide)
			img.set_pixel(x, y, Color(v, v, v).linear_to_srgb())
	img.generate_mipmaps()
	_beams[far] = ImageTexture.create_from_image(img)
	return _beams[far]


## The eye (and the beam's own lens) makes no white disc of a wall just before the car: the nearer, the less light.
func _look_ahead(dt: float) -> void:
	_wall_in -= dt
	if _wall_in <= 0.0:
		_wall_in = 0.1
		var from := _head.global_position - _head.global_basis.y * (HEADS_HIGH - 0.7)
		var ray := PhysicsRayQueryParameters3D.create(from, from - _head.global_basis.z * 20.0, Car.GROUND)
		var hit := get_world_3d().direct_space_state.intersect_ray(ray)
		_wall = clampf(pow(from.distance_to(hit.position) / 20.0, 1.5), 0.03, 1.0) if hit else 1.0
	_head.light_energy = lerpf(_head.light_energy, (HIGH_POWER if high else HEADS_POWER) * _wall * _whole("headlight_") * (1.0 if _head.light_projector else 0.25), minf(dt * 6.0, 1.0))


func _process(dt: float) -> void:
	if car:
		var f := -car.global_basis.z
		var beam := Vector2(f.x, f.z).normalized() * (2.0 if high else 1.0) if on else Vector2.ZERO
		RenderingServer.global_shader_parameter_set("headlight", Vector4(car.global_position.x, car.global_position.z, beam.x, beam.y))
	if on and _tail:
		_tail.light_energy = move_toward(_tail.light_energy, (TAIL_BRAKE if _brakes() else TAIL_POWER) * _whole("taillight_"), dt * 40.0)
	if on and _head and _head.is_inside_tree():
		_look_ahead(dt)
		var at := _head.global_position
		var to := -_head.global_basis.z
		var strong := _head.light_energy if high and _head.light_projector else 0.0
		RenderingServer.global_shader_parameter_set("headlight_at", Vector4(at.x, at.y, at.z, strong))
		RenderingServer.global_shader_parameter_set("headlight_to", Vector4(to.x, to.y, to.z, _head.spot_range))
	_in -= dt
	if _in > 0.0:
		return
	_in = EVERY
	var signs := []
	var near := []                       # [squared distance, place in the scene, colour, range]
	for k: String in world.loaded:
		var n: Node3D = world.loaded[k]
		if not n.has_meta("hung"):
			_hang(k, n)
		if not n.has_meta("lights"):
			continue
		var a: PackedFloat32Array = n.get_meta("lights")
		if on and not n.has_node("Halos"):
			n.add_child(_halos(a))
		if absf(n.position.x + 192.0 - world.focus.x) > 420.0 or absf(n.position.z - 192.0 - world.focus.z) > 420.0:
			continue
		for i in range(0, a.size(), 7):
			var under := a[i + 6] > TUNNEL.x and a[i + 6] < TUNNEL.y
			if not on and not under:
				continue
			var p := n.position + Vector3(a[i], a[i + 1], a[i + 2])
			if not on and p.distance_squared_to(world.focus) > TUNNEL_M * TUNNEL_M:
				continue
			(signs if a[i + 6] < SIGN_RANGE else near).append([p.distance_squared_to(world.focus), p, tint(a, i), a[i + 6], 3.5, under])
	# only a wet road mirrors the lamps in long bands; on a dry one there is hardly a hint of them
	var mirrors := smoothstep(0.05, 0.50, Daylight.wet)
	for l in _pool:
		l.light_specular = lerpf(0.03, 0.9, mirrors)
	for l in _signals:
		l.light_specular = lerpf(0.35, 4.0, mirrors)
	if on:
		_show_signals(traffic.glow.shine if traffic else shine)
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
			# 20 m from one to the next under a vault: they reach one another and light the walls up to the lamps, or the tube has dark rings
			l.spot_range = near[i][3] * (1.5 if near[i][5] else 0.75)
			l.spot_angle = 88.0 if near[i][5] else 74.0
			l.light_energy = LAMP_POWER * smoothstep(edge, edge * 0.7, sqrt(near[i][0]))


func _show_signals(all: Array) -> void:
	var eye := get_viewport().get_camera_3d()
	var from := eye.global_position if eye else world.focus
	var near := []                       # [distance, how much of it is seen, the entry]
	for s: Array in all:
		var to: Vector3 = from - s[0]
		var far := to.length()
		var ahead := to.dot(s[3]) / maxf(far, 0.01)
		# a road mirrors a lamp far ahead, hardly one that stands beside the car; and nobody sees the light of one that shows its back
		var seen := smoothstep(0.35, 0.85, ahead) * smoothstep(4.0, 26.0, far)
		if seen > 0.02 and far < SIGNAL_M:
			near.append([far, seen, s])
	near.sort_custom(func(x: Array, y: Array) -> bool: return x[0] < y[0])
	for i in _signals.size():
		var l := _signals[i]
		l.visible = i < near.size()
		if l.visible:
			var s: Array = near[i][2]
			l.look_at_from_position(s[0], s[0] + (s[3] as Vector3) - Vector3(0, 0.32, 0))
			l.light_color = s[1]
			l.light_energy = s[2] * near[i][1] * smoothstep(SIGNAL_M, SIGNAL_M * 0.7, near[i][0])


func _hang(key: String, n: Node3D) -> void:
	n.set_meta("hung", true)
	for k: String in HANGING:
		if key.begins_with(k):
			var a: PackedFloat32Array = n.get_meta("lights", PackedFloat32Array())
			for p: Vector3 in HANGING[k]:
				a.append_array([p.x, p.y, p.z])
				a.append_array(HANGING_LIGHT)
			n.set_meta("lights", a)
	for k: String in POSTS:
		if key.begins_with(k):
			_posts(n, POSTS[k])


func _posts(n: Node3D, feet: Array) -> void:
	var a: PackedFloat32Array = n.get_meta("lights", PackedFloat32Array())
	var stand := []
	for p: Vector3 in feet:
		var alone := true
		for i in range(0, a.size(), 7):
			alone = alone and (a[i + 6] < 35.0 or Vector2(a[i] - p.x, a[i + 2] - p.z).length() > ALONE)
		if alone:
			stand.append(p)
	for p: Vector3 in stand:
		a.append_array([p.x, p.y + POST_HIGH - 0.1, p.z])
		a.append_array(POST_LIGHT)
	n.set_meta("lights", a)
	if stand.is_empty():
		return
	var iron := StandardMaterial3D.new()
	iron.albedo_color = Color(0.16, 0.17, 0.18)
	iron.roughness = 0.6
	# a post and a flat round head
	for part: Array in [[0.055, 0.085, POST_HIGH, POST_HIGH / 2.0], [0.30, 0.30, 0.10, POST_HIGH + 0.05]]:
		var c := CylinderMesh.new()
		c.top_radius = part[0]
		c.bottom_radius = part[1]
		c.height = part[2]
		c.radial_segments = 12
		c.rings = 0
		c.material = iron
		var m := MultiMesh.new()
		m.transform_format = MultiMesh.TRANSFORM_3D
		m.mesh = c
		m.instance_count = stand.size()
		for i in stand.size():
			m.set_instance_transform(i, Transform3D(Basis(), stand[i] + Vector3(0, part[3], 0)))
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = m
		n.add_child(mi)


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
