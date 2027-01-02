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


var wheels := PackedVector3Array()     ## front and rear: the hub's z, the radius, how far in the wheel reaches (x)
var texture := ImageTexture3D.new()
var rest := PackedVector3Array()       ## where the cage stays
var now := PackedVector3Array()        ## where it is while it swings
var _speed := PackedVector3Array()
var _swing := 0.0                      ## seconds left
var _uneven := PackedFloat32Array()    ## no two places are equally strong
var _start := PackedVector3Array()     ## how it was before this crash
var _crash := PackedVector3Array()     ## and what this crash has brought so far
var _mats: Array[ShaderMaterial] = []


func _init() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in N.x * N.y * N.z:
		_uneven.append(rng.randf_range(0.88, 1.12))
	clear()


func clear() -> void:
	rest.resize(N.x * N.y * N.z)
	rest.fill(Vector3.ZERO)
	now = rest.duplicate()
	_speed = rest.duplicate()
	_start = rest.duplicate()
	_crash = rest.duplicate()
	_swing = 0.0
	_upload()
	_tell(0.0)


func _tell(on: float) -> void:
	for m in _mats:
		m.set_shader_parameter("dmg_on", on)


static func place_of(i: int) -> Vector3:
	return LO + (HI - LO) * Vector3(i % N.x, i / N.x % N.y, i / (N.x * N.y)) / Vector3(N - Vector3i.ONE)


## How far the cage may move at `p`.
static func give(p: Vector3) -> float:
	var end := smoothstep(0.55, 1.35, absf(p.z + (0.25 if p.z < 0.0 else -0.35)))
	var side := smoothstep(0.55, 0.9, absf(p.x))
	return lerpf(lerpf(CABIN, SIDE, side), NOSE, end)


## How much of a push the frame takes without a trace (m): roof edge and pillars, the ends of the roof, the sills.
static func hold(p: Vector3) -> float:
	var roof := smoothstep(0.80, 1.05, p.y)
	var middle := 1.0 - smoothstep(1.1, 1.6, absf(p.z))
	var sill := (1.0 - smoothstep(0.25, 0.45, p.y)) * smoothstep(0.6, 0.8, absf(p.x)) * (1.0 - smoothstep(1.2, 1.6, absf(p.z)))
	return maxf(roof * lerpf(0.05, 0.13, middle), sill * 0.06)


## A blow between the places `a` and `b` (the same for a pole), towards `way`, `deep` metres. One crash is many blows in a few
## hundredths of a second, they add up; a later one (`fresh`) in the same place presses only where it is deeper than the dent
## that is there: so a car that is knocked about gets a few clear dents and not a skin like crumpled paper.
func push(a: Vector3, b: Vector3, way: Vector3, deep: float, fresh := true) -> void:
	if fresh:
		_start = rest.duplicate()
		_crash.fill(Vector3.ZERO)
	var reach := 0.55 + deep * 0.6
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
		var by := way * deep * f * _uneven[i]
		if p.y > 0.6 and absf(way.z) > 0.5:
			by.y += deep * f * 0.22                    # bonnet and boot lid buckle upwards
		_crash[i] += by
		var full := _crash[i].length()
		var new := maxf(full - hold(p), 0.0)
		if new <= 0.0:
			continue
		var dir := _crash[i] / full
		var had := maxf(_start[i].dot(dir), 0.0)
		var to := (_start[i] + dir * (maxf(new - had, 0.0) + 0.25 * minf(new, had))).limit_length(give(p))
		to.z = _clear_of_wheels(p, to.z)
		_speed[i] += (to - rest[i]) * 9.0
		now[i] += (to - rest[i]) * 0.8
		rest[i] = to
	_swing = 0.7                         # update() sends it to the card, once a picture and not for every blow
	_tell(1.0)


## Bumper corners and wings stop at the tyre, they are not pushed through it.
func _clear_of_wheels(p: Vector3, push: float) -> float:
	for w in wheels:
		if absf(p.x) < w.z - 0.05 or p.y > w.y * 2.0 + 0.1 or absf(p.z) < absf(w.x):
			continue
		var s := signf(w.x)
		if signf(p.z) == s:
			var free := maxf(absf(p.z) - absf(w.x) - w.y - 0.03, 0.04)
			push = -s * minf(-s * push, free)
	return push


## The push at a place, as the shader has it, without the folds.
func at(p: Vector3) -> Vector3:
	var g := ((p - LO) / (HI - LO) * Vector3(N - Vector3i.ONE)).clamp(Vector3.ZERO, Vector3(N - Vector3i.ONE))
	var c := Vector3i((g + Vector3.ONE * 0.5).floor())
	var f := g - Vector3(c)
	var h := Vector3.ONE * 0.5
	var w := [0.5 * (h - f) * (h - f), Vector3.ONE * 0.75 - f * f, 0.5 * (h + f) * (h + f)]
	var out := Vector3.ZERO
	for z in 3:
		for y in 3:
			for x in 3:
				var k := (c + Vector3i(x - 1, y - 1, z - 1)).clamp(Vector3i.ZERO, N - Vector3i.ONE)
				out += rest[k.x + N.x * (k.y + N.y * k.z)] * (w[x].x * w[y].y * w[z].z)
	return out


## The folds of the metal, 0 to 1: dmg_fold() in shaders/car_bent.gdshaderinc.
static func fold(p: Vector3) -> float:
	p += 0.05 * Vector3(sin(p.y * 3.7 + 1.0), sin(p.z * 3.7 + 1.0), sin(p.x * 3.7 + 1.0))
	var x := absf(fposmod(p.dot(Vector3(0.7, 1.3, 1.5)) + 0.13, 1.0) - 0.5) * 2.0
	var y := absf(fposmod(p.dot(Vector3(-1.1, 0.7, 1.2)) + 0.57, 1.0) - 0.5) * 2.0
	var z := absf(fposmod(p.dot(Vector3(1.0, -1.6, 0.6)) + 0.31, 1.0) - 0.5) * 2.0
	return maxf(minf(x, y), z * 0.8)


## The cage as it stays now, for a part that lies on the road: what the car meets later does not bend it.
func still() -> ImageTexture3D:
	var t := ImageTexture3D.new()
	t.create(Image.FORMAT_RGBAH, N.x, N.y, N.z, false, _layers(rest))
	return t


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


static func _layers(of: PackedVector3Array) -> Array[Image]:
	var layers: Array[Image] = []
	var n := N.x * N.y
	var all := of.to_byte_array()
	for z in N.z:
		var im := Image.create_from_data(N.x, N.y, false, Image.FORMAT_RGBF, all.slice(z * n * 12, (z + 1) * n * 12))
		im.convert(Image.FORMAT_RGBAH)
		layers.append(im)
	return layers


func _upload() -> void:
	var layers := _layers(now)
	if texture.get_width() != N.x:
		texture.create(Image.FORMAT_RGBAH, N.x, N.y, N.z, false, layers)
	else:
		texture.update(layers)


## The same material, bent by the cage. What the game changes later in `from` is brought over by `follow`.
func bend(from: StandardMaterial3D, painted: bool, both := false) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	var blend := from.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED
	var own := "_" + from.resource_name if from.resource_name in ["needle", "mirror"] else ""
	m.shader = load("res://shaders/car_bent%s.gdshader" % (own if own else "_blend" if blend else ("_2s" if both or from.cull_mode == BaseMaterial3D.CULL_DISABLED else "")))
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
	if from.resource_name == "paint":
		m.set_shader_parameter("flake", 1.0)
	if from.resource_name == "gap":
		m.set_shader_parameter("thin", 0.0)       # the lines are in the paint's picture
	_mats.append(m)
	follow(from, m)
	return m


static func follow(from: StandardMaterial3D, to: ShaderMaterial) -> void:
	# another car has its own pictures: with those of the one before, the light ran over the panels in ragged spots
	if from.normal_texture and to.get_shader_parameter("normal_map") != from.normal_texture:
		to.set_shader_parameter("normal_map", from.normal_texture)
	if from.albedo_texture and to.get_shader_parameter("albedo_map") != from.albedo_texture:
		to.set_shader_parameter("albedo_map", from.albedo_texture)
	if to.get_shader_parameter("albedo") != from.albedo_color:
		to.set_shader_parameter("albedo", from.albedo_color)
	var glow := from.emission_energy_multiplier if from.emission_enabled else 0.0
	if to.get_shader_parameter("emission_energy") != glow:
		to.set_shader_parameter("emission", from.emission)
		to.set_shader_parameter("emission_energy", glow)


## Tells the shader where a mesh lies in the car.
static func set_place(mi: GeometryInstance3D, t: Transform3D, much := 1.0) -> void:
	mi.set_instance_shader_parameter("dmg_give", much)
	mi.set_instance_shader_parameter("dmg_x", Vector4(t.basis.x.x, t.basis.y.x, t.basis.z.x, t.origin.x))
	mi.set_instance_shader_parameter("dmg_y", Vector4(t.basis.x.y, t.basis.y.y, t.basis.z.y, t.origin.y))
	mi.set_instance_shader_parameter("dmg_z", Vector4(t.basis.x.z, t.basis.y.z, t.basis.z.z, t.origin.z))
