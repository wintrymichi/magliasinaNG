class_name Exhaust
extends Node3D
## Pops and bangs of the exhaust: fuel that burns only in the tail pipe, when the foot leaves the gas, in a fast shift up and at the
## limiter. Each is a tongue of fire, its flash, small clouds that stay behind in the air, and its sound (CarSound.pop).
## It hangs in the scene and not on the car: what has come out does not go along.

## Ends of the tail pipes in the car's axes, by CarBody.file
const PIPES := {"compatta": [Vector3(-0.565, 0.338, 2.0), Vector3(0.565, 0.338, 2.0)],
		"sportiva": [Vector3(-0.525, 0.30, 1.96), Vector3(0.525, 0.30, 1.96)], "rally": [Vector3(0.5, 0.325, 1.97)]}
const FLAMES := 8
const PUFFS := 40
const BURNS := 0.11                      ## s that a tongue of fire lives
const WARMS := 2.0                       ## s of full work until the pipe is hot enough
const WIND := Vector3(0.6, 0.0, 0.25)    ## as of the tyre smoke

signal popped(strength: float)

var car: Car
var body: CarBody
var sound: CarSound
var daylight: Daylight                   ## at night the camera's eye is wide open: the same fire would be a white spot
var heat := 0.0                          ## 0 cold to 1 hot
var _pressed := 0.0                      # how far the gas was down a moment ago
var _due: Array[Vector2] = []            # seconds until it bangs, strength
var _wait := 0.0
var _was_shifting := false
var _gas := 0.0
var _flames: Array[Dictionary] = []
var _puffs: Array[Dictionary] = []
var _fire_node: MultiMeshInstance3D
var _smoke_node: MultiMeshInstance3D
var _fire := MultiMesh.new()
var _smoke := MultiMesh.new()
var _fire_mat: ShaderMaterial
var _flash := OmniLight3D.new()
var _flash_now := 0.0
var _side := 0


func _init(c: Car, b: CarBody, s: CarSound) -> void:
	car = c
	body = b
	sound = s


static func fire_mesh() -> Mesh:
	var m := BoxMesh.new()
	m.material = ShaderMaterial.new()
	m.material.shader = load("res://shaders/exhaust_fire.gdshader")
	m.material.set_shader_parameter("billows", Daylight.soft_noise)
	m.material.render_priority = CarShade.SMOKE_BEFORE + 1
	return m


static func smoke_mesh() -> Mesh:
	var m := QuadMesh.new()
	m.size = Vector2.ONE
	m.material = ShaderMaterial.new()
	m.material.shader = load("res://shaders/exhaust_smoke.gdshader")
	m.material.set_shader_parameter("billows", Daylight.soft_noise)
	m.material.render_priority = CarShade.SMOKE_BEFORE
	return m


static func _many(mm: MultiMesh, mesh: Mesh, n: int, colours: bool) -> MultiMeshInstance3D:
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.use_colors = colours
	mm.mesh = mesh
	mm.instance_count = n
	mm.visible_instance_count = 0
	var i := MultiMeshInstance3D.new()
	i.multimesh = mm
	i.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	i.custom_aabb = AABB(Vector3(-60, -20, -60), Vector3(120, 40, 120))
	return i


## For DrawAhead: one of each.
static func samples() -> Array:
	var out := []
	for k in 2:
		var mm := MultiMesh.new()
		out.append(_many(mm, fire_mesh() if k == 0 else smoke_mesh(), 1, k == 1))
		mm.visible_instance_count = 1
		mm.set_instance_custom_data(0, Color(0.2, 0.5, 1.0))
		if k == 1:
			mm.set_instance_color(0, Color(0.5, 0.5, 0.5, 0.5))
	return out


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: position += d)
	# hidden while there is nothing: their shaders read the depth, and one in sight makes the card copy it in every picture
	_fire_node = _many(_fire, fire_mesh(), FLAMES, false)
	_smoke_node = _many(_smoke, smoke_mesh(), PUFFS, true)
	_fire_node.visible = false
	_smoke_node.visible = false
	add_child(_fire_node)
	add_child(_smoke_node)
	_fire_mat = _fire.mesh.material
	_flash.light_color = Color(1.0, 0.55, 0.22)
	_flash.omni_range = 5.0
	_flash.omni_attenuation = 1.6
	_flash.shadow_enabled = false
	_flash.visible = false
	add_child(_flash)


## When it bangs. At the pace of the physics: a shift is over in a tenth of a second.
func _physics_process(dt: float) -> void:
	var e := car.engine
	if car.freeze or car.wings and not car.wings.rolls or e.stalled or car_is_away():
		_due.clear()
		_was_shifting = false
		return
	var size: float = car.spec.pops
	var revs := e.rpm / car.spec.limit
	heat = move_toward(heat, clampf(car.gas * revs * 1.4, 0.0, 1.0), dt / (WARMS if car.gas * revs * 1.4 > heat else 7.0))
	_wait -= dt
	var shifts := e.shifting > 0.0
	if heat > 0.25 and size > 0.0:
		if _pressed > 0.6 and car.gas < 0.08 and _gas >= 0.08 and revs > 0.45:
			# the foot leaves the gas: a salvo that dies away
			var n := roundi(randf_range(1.5, 5.0) * size * smoothstep(0.35, 0.9, revs) + 0.6)
			var at := randf_range(0.05, 0.14)
			for k in n:
				_due.append(Vector2(at, size * heat * randf_range(0.45, 1.0) * pow(0.86, k)))
				at += randf_range(0.055, 0.26)
		elif shifts and not _was_shifting and car.gas > 0.7 and revs > 0.6 and e._next > e._from and randf() < 0.35 + 0.6 * size:
			_due.append(Vector2(car.spec.shift_s * 0.55, size * randf_range(0.75, 1.1)))
		elif e.cut and car.gas > 0.5 and _wait <= 0.0:
			_wait = randf_range(0.09, 0.24)
			if randf() < 0.3 + 0.6 * size:
				_due.append(Vector2(0.0, size * randf_range(0.5, 0.95)))
	_was_shifting = shifts
	_gas = car.gas
	_pressed = maxf(car.gas, _pressed - dt * 3.0)
	if car.gas > 0.3 and not shifts and not e.cut:
		_due = _due.filter(func(d: Vector2) -> bool: return d.x < 0.03)      # gas again: the fuel burns where it should
	for k in range(_due.size() - 1, -1, -1):
		_due[k].x -= dt
		if _due[k].x <= 0.0:
			pop(_due[k].y)
			_due.remove_at(k)


func car_is_away() -> bool:
	return sound != null and sound.away


## One bang. `strength`: 0.15 a crackle, 1 a bang that lights the road.
func pop(strength: float) -> void:
	strength = clampf(strength, 0.1, 1.2)
	var pipes: Array = car.spec.pipes if car.spec.pipes else PIPES.get(body.file, PIPES.compatta)
	_side = (_side + 1) % pipes.size()
	if sound:
		sound.pop(pipes[_side], strength)
	popped.emit(strength)
	if _flames.is_empty() and _puffs.is_empty() and position.distance_to(body.global_position) > 300.0:
		position = body.global_position
	for k in pipes.size():
		# a strong one comes out of all pipes, a weak one now here, now there
		if k != _side and strength < 0.55:
			continue
		var s := strength * (1.0 if k == _side else 0.8)
		if s > 0.28:
			if _flames.size() >= FLAMES:
				_flames.pop_front()
			_flames.append({"pipe": pipes[k], "age": 0.0, "size": s, "seed": randf(), "turn": randf() * TAU, "life": BURNS * (0.65 + 0.6 * s)})
		if Graphics.get_option("smoke") > 0:
			_puff(pipes[k], s)
	_flash_now = maxf(_flash_now, strength)


func _puff(pipe: Vector3, s: float) -> void:
	var t := body.global_transform
	var out := t.basis.z.normalized()
	for k in 2 + int(s > 0.5):
		if _puffs.size() >= PUFFS:
			_puffs.pop_front()
		var grey := randf_range(0.20, 0.36)
		_puffs.append({"at": t * pipe + out * (0.10 + 0.14 * k) - position, "age": 0.0, "life": randf_range(0.7, 1.3) * (0.6 + 0.6 * s),
				"v": car.linear_velocity * randf_range(0.55, 0.85) + out * randf_range(2.0, 5.0) * (0.5 + s) + Vector3(randf() - 0.5, randf() * 0.8, randf() - 0.5) * 0.9,
				"size": randf_range(0.75, 1.15) * (0.45 + 0.75 * s), "seed": randf(), "turn": randf() * TAU, "spin": randf_range(-0.9, 0.9),
				"colour": Color(grey, grey * 0.985, grey * 0.97, randf_range(0.30, 0.55) * (0.45 + 0.55 * s))})


func _process(dt: float) -> void:
	var t := body.global_transform
	_fire_mat.set_shader_parameter("bright", lerpf(1.0, 0.28, _night()))
	for f in _flames:
		f.age += dt / f.life
	_flames = _flames.filter(func(f: Dictionary) -> bool: return f.age < 1.0)
	_fire.visible_instance_count = _flames.size()
	_fire_node.visible = not _flames.is_empty()
	for i in _flames.size():
		var f := _flames[i]
		var long: float = (0.42 + 0.80 * f.size) * (0.75 + 0.45 * f.age)
		var wide: float = 0.17 + 0.21 * f.size * (0.8 + 0.4 * f.age)
		# turned round its own axis, so that no two look the same
		var b := t.basis.orthonormalized() * Basis(Vector3.BACK, f.turn) * Basis.from_scale(Vector3(wide, wide, long))
		_fire.set_instance_transform(i, Transform3D(b, t * (f.pipe + Vector3(0, 0, long * 0.5 - 0.02)) - position))
		_fire.set_instance_custom_data(i, Color(f.age, f.seed, 0.45 + 0.65 * f.size))
	_flash_now = move_toward(_flash_now, 0.0, dt / BURNS)
	_flash.visible = _flash_now > 0.25
	if _flash.visible:
		var pipes: Array = car.spec.pipes if car.spec.pipes else PIPES.get(body.file, PIPES.compatta)
		_flash.global_position = t * (Vector3(0, 0.02, 0.45) + (pipes[0] + pipes[-1]) * 0.5)
		_flash.light_energy = lerpf(3.5, 0.9, _night()) * _flash_now * _flash_now
	_move_puffs(dt)


func _night() -> float:
	return daylight.night if daylight else 0.0


func _move_puffs(dt: float) -> void:
	for p in _puffs:
		p.age += dt / p.life
		p.v = WIND + (p.v - WIND) * exp(-dt * 3.2)
		p.v.y += 0.35 * dt
		p.at += p.v * dt
		p.turn += p.spin * dt
	_puffs = _puffs.filter(func(p: Dictionary) -> bool: return p.age < 1.0)
	_smoke.visible_instance_count = _puffs.size()
	_smoke_node.visible = not _puffs.is_empty()
	if _puffs.is_empty():
		return
	var cam := get_viewport().get_camera_3d()
	if cam:                                  # a MultiMesh draws in its own order: the far ones first
		var eye := cam.global_position - position
		_puffs.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.at.distance_squared_to(eye) > b.at.distance_squared_to(eye))
	for i in _puffs.size():
		var p := _puffs[i]
		var s: float = p.size * lerpf(0.28, 1.0, sqrt(p.age))
		_smoke.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * s), p.at))
		_smoke.set_instance_custom_data(i, Color(p.age, p.seed, p.turn))
		var c: Color = p.colour
		c.a *= smoothstep(0.02, 0.22, p.age) * pow(1.0 - p.age, 1.5)      # first there is fire
		_smoke.set_instance_color(i, c)
