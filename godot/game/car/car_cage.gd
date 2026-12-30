class_name CarCage
extends RefCounted
## The soft body of a car, coarse: a cage of points round it. A blow pushes the points near it for good and the cage
## swings a little before it rests. Every mesh of the car is bent by it in its vertex shader, so any model works.
## Cage points are in the car's axes (-Z forwards), pushes in metres.

const N := Vector3i(9, 6, 17)
const LO := Vector3(-1.08, 0.0, -2.35)
const HI := Vector3(1.08, 1.62, 2.35)
const NOSE := 0.60                     ## the most that the ends, the sides and the cabin give way
const SIDE := 0.30
const CABIN := 0.20


var texture := ImageTexture3D.new()
var rest := PackedVector3Array()       ## where the cage stays
var now := PackedVector3Array()        ## where it is while it swings
var _speed := PackedVector3Array()
var _swing := 0.0                      ## seconds left
var _uneven := PackedFloat32Array()    ## no two places are equally strong


func _init() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in N.x * N.y * N.z:
		_uneven.append(rng.randf_range(0.75, 1.2))
	clear()


func clear() -> void:
	rest.resize(N.x * N.y * N.z)
	rest.fill(Vector3.ZERO)
	now = rest.duplicate()
	_speed = rest.duplicate()
	_swing = 0.0
	_upload()


static func place_of(i: int) -> Vector3:
	return LO + (HI - LO) * Vector3(i % N.x, i / N.x % N.y, i / (N.x * N.y)) / Vector3(N - Vector3i.ONE)


## How far the cage may move at `p`.
static func give(p: Vector3) -> float:
	var end := smoothstep(0.55, 1.35, absf(p.z + (0.25 if p.z < 0.0 else -0.35)))
	var side := smoothstep(0.55, 0.9, absf(p.x))
	return lerpf(lerpf(CABIN, SIDE, side), NOSE, end)


## A blow between the places `a` and `b` (the same for a pole), towards `way`, `deep` metres.
func push(a: Vector3, b: Vector3, way: Vector3, deep: float) -> void:
	var reach := 0.42 + deep * 0.7
	var ab := b - a
	var long := maxf(ab.length_squared(), 1e-6)
	for i in rest.size():
		var p := place_of(i)
		var d := p - a - ab * clampf((p - a).dot(ab) / long, 0.0, 1.0)
		# less far up and down: what is above and under the blow comes along
		d.y *= 0.6
		var f := exp(-d.length_squared() / (reach * reach))
		if f < 0.02:
			continue
		var most := give(p)
		var by := way * deep * f * _uneven[i]
		if p.y > 0.6 and absf(way.z) > 0.5:
			by.y += deep * f * 0.22                    # bonnet and boot lid buckle upwards
		var to := (rest[i] + by).limit_length(most)
		_speed[i] += (to - rest[i]) * 9.0
		now[i] += (to - rest[i]) * 0.8
		rest[i] = to
	_swing = 0.7
	_upload()


## The push at a place, between the points of the cage.
func at(p: Vector3) -> Vector3:
	var g := ((p - LO) / (HI - LO) * Vector3(N - Vector3i.ONE)).clamp(Vector3.ZERO, Vector3(N - Vector3i.ONE) - Vector3.ONE * 0.001)
	var c := Vector3i(g)
	var f := g - Vector3(c)
	var out := Vector3.ZERO
	for k in 8:
		var o := Vector3i(k & 1, k >> 1 & 1, k >> 2)
		var w := (f.x if o.x else 1.0 - f.x) * (f.y if o.y else 1.0 - f.y) * (f.z if o.z else 1.0 - f.z)
		out += rest[(c.x + o.x) + N.x * ((c.y + o.y) + N.y * (c.z + o.z))] * w
	return out


func update(dt: float) -> void:
	if _swing <= 0.0:
		return
	_swing -= dt
	dt = minf(dt, 0.02)
	for i in rest.size():
		var v := _speed[i] + ((rest[i] - now[i]) * 1500.0 - _speed[i] * 14.0) * dt
		_speed[i] = v
		now[i] += v * dt
	if _swing <= 0.0:
		now = rest.duplicate()
		_speed.fill(Vector3.ZERO)
	_upload()


func _upload() -> void:
	var layers: Array[Image] = []
	var n := N.x * N.y
	var all := now.to_byte_array()
	for z in N.z:
		var im := Image.create_from_data(N.x, N.y, false, Image.FORMAT_RGBF, all.slice(z * n * 12, (z + 1) * n * 12))
		im.convert(Image.FORMAT_RGBAH)
		layers.append(im)
	if texture.get_width() != N.x:
		texture.create(Image.FORMAT_RGBAH, N.x, N.y, N.z, false, layers)
	else:
		texture.update(layers)


## The same material, bent by the cage. What the game changes later in `from` is brought over by `follow`.
func bend(from: StandardMaterial3D, painted: bool) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	var blend := from.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED
	m.shader = load("res://shaders/car_bent%s.gdshader" % ("_blend" if blend else ("_2s" if from.cull_mode == BaseMaterial3D.CULL_DISABLED else "")))
	const CHANNELS := [Vector4(1, 0, 0, 0), Vector4(0, 1, 0, 0), Vector4(0, 0, 1, 0), Vector4(0, 0, 0, 1), Vector4(0.33, 0.34, 0.33, 0)]
	var set_to := {"roughness": from.roughness, "metallic": from.metallic, "specular": from.metallic_specular,
			"roughness_channel": CHANNELS[from.roughness_texture_channel], "metallic_channel": CHANNELS[from.metallic_texture_channel],
			"has_normal_map": from.normal_enabled and from.normal_texture != null, "normal_scale": from.normal_scale,
			"clearcoat": from.clearcoat if from.clearcoat_enabled else 0.0, "clearcoat_roughness": from.clearcoat_roughness,
			"uv_scale": Vector2(from.uv1_scale.x, from.uv1_scale.y), "uv_offset": Vector2(from.uv1_offset.x, from.uv1_offset.y),
			"vertex_colour": from.vertex_color_use_as_albedo, "albedo_map": from.albedo_texture, "roughness_map": from.roughness_texture,
			"metallic_map": from.metallic_texture, "normal_map": from.normal_texture, "emission_map": from.emission_texture,
			"dmg_cage": texture, "dmg_paint": 1.0 if painted else 0.0}
	for k: String in set_to:
		if set_to[k] != null:
			m.set_shader_parameter(k, set_to[k])
	m.render_priority = from.render_priority
	follow(from, m)
	return m


static func follow(from: StandardMaterial3D, to: ShaderMaterial) -> void:
	if to.get_shader_parameter("albedo") != from.albedo_color:
		to.set_shader_parameter("albedo", from.albedo_color)
	var glow := from.emission_energy_multiplier if from.emission_enabled else 0.0
	if to.get_shader_parameter("emission_energy") != glow:
		to.set_shader_parameter("emission", from.emission)
		to.set_shader_parameter("emission_energy", glow)


## Tells the shader where a mesh lies in the car.
static func set_place(mi: GeometryInstance3D, t: Transform3D) -> void:
	mi.set_instance_shader_parameter("dmg_x", Vector4(t.basis.x.x, t.basis.y.x, t.basis.z.x, t.origin.x))
	mi.set_instance_shader_parameter("dmg_y", Vector4(t.basis.x.y, t.basis.y.y, t.basis.z.y, t.origin.y))
	mi.set_instance_shader_parameter("dmg_z", Vector4(t.basis.x.z, t.basis.y.z, t.basis.z.z, t.origin.z))
