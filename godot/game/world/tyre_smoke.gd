class_name TyreSmoke
extends Node3D
## Smoke of sliding tyres, dust on loose ground, spray on a wet road: one emitter a wheel. It only looks at the wheels.

const SMOOTH := ["ASPHALT", "ASPHALT_OLD", "CONCRETE", "COBBLESTONE", "default"]
## colour (sRGB) and how much of it flies
const LOOSE := {
	"DIRT": [Color(0.50, 0.42, 0.33), 1.0], "GRAVEL": [Color(0.62, 0.59, 0.54), 1.0], "GRASS": [Color(0.42, 0.40, 0.29), 0.35],
	"LEAVES_STRONG": [Color(0.42, 0.35, 0.26), 0.4], "LEAVES_THIN": [Color(0.42, 0.35, 0.26), 0.4], "ROCK": [Color(0.6, 0.58, 0.55), 0.4],
}
const SLIDES := 3.0                      ## m/s of the rubber over the road from which it smokes
const LIFE := 3.0
const HANGS := 2.0                       ## so many times longer volumetric smoke hangs in the air
const STEPS := 5                         ## places a ray looks at inside a puff
const STANDING := 0.3                    ## how thick the smoke is when the car stands: all puffs are at one place then
const AMOUNT := [0, 50, 130, 100]             ## puffs a wheel, by Graphics' smoke

var car: Car
var amounts := PackedFloat32Array([0, 0, 0, 0])      ## 0-1, what each wheel gives now
var kinds := ["", "", "", ""]                        ## smoke, dust, spray
var _emitters: Array[GPUParticles3D] = []
var _looks: Array[ShaderMaterial] = []
var _last: Array[Vector3] = []
var _quiet := 0.0
var _lingers := 1.0
var _heat := PackedFloat32Array([0, 0, 0, 0])


func _init(c: Car) -> void:
	car = c


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: position += d)
	Graphics.changed.connect(func(k: String) -> void:
		if k == "smoke":
			_build())
	_build()


func _build() -> void:
	for e in _emitters:
		e.queue_free()
	_emitters.clear()
	_last.clear()
	var n: int = AMOUNT[Graphics.get_option("smoke")]
	if n == 0:
		return
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	var look := ShaderMaterial.new()
	look.shader = load("res://shaders/smoke.gdshader")
	look.render_priority = CarShade.SMOKE_BEFORE
	if Graphics.get_option("smoke") == 3:
		look.set_shader_parameter("steps", STEPS)
		look.set_shader_parameter("billows", Daylight.soft_noise)
	var behind: ShaderMaterial = look.duplicate()
	behind.render_priority = CarShade.SMOKE_BEHIND
	behind.set_shader_parameter("nearer", -1.0)
	look.next_pass = behind
	quad.material = look
	_looks = [look, behind]
	for i in 4:
		var e := GPUParticles3D.new()
		e.amount = n
		e.lifetime = LIFE * _hangs()
		e.fixed_fps = 0                  # as often as a picture: from and to are those of the picture
		e.local_coords = true
		e.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		e.draw_order = GPUParticles3D.DRAW_ORDER_VIEW_DEPTH
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/smoke_move.gdshader")
		e.process_material = m
		e.draw_pass_1 = quad
		e.emitting = false
		add_child(e)
		_emitters.append(e)
		_last.append(Vector3.INF)


func _hangs() -> float:
	return HANGS if Graphics.get_option("smoke") == 3 else 1.0


func _process(dt: float) -> void:
	if _emitters.is_empty():
		return
	var speed := car.linear_velocity.length()
	var wet := Daylight.soaked * Weather.open_air
	var inside := Projection(car.global_transform.affine_inverse())
	_lingers = move_toward(_lingers, 0.12 if _quiet > 0.3 and speed < 3.0 else 1.0, dt / (1.4 if _quiet > 0.3 else 0.4))
	for m in _looks:
		m.set_shader_parameter("lingering", _lingers)
		m.set_shader_parameter("car_at", car.global_position + Vector3.UP * 0.6)
		m.set_shader_parameter("car_in", inside)
	for i in 4:
		var w := car.wheels[i]
		var e := _emitters[i]
		var at := car.global_position + w.point - position
		var slide := w.slide.length() if w.contact else 0.0
		var a := 0.0
		var kind := "smoke"
		var colour := Color(0.86, 0.86, 0.87, 0.42)
		var how := Vector4(3.2, 0.30, 1.3, 1.0)
		var push := car.linear_velocity * 0.12 + Vector3.UP * 0.5
		var spread := 0.7
		if w.contact and LOOSE.has(w.ground):
			var l: Array = LOOSE[w.ground]
			kind = "dust"
			a = l[1] * (1.0 - 0.8 * wet) * clampf(smoothstep(4.0, 26.0, speed) * 0.7 + smoothstep(1.5, 9.0, slide), 0.0, 1.0)
			colour = Color(l[0], 0.40)
			how = Vector4(3.0, -0.05, 1.5, 0.95)
			spread = 1.0
		elif w.contact and wet > 0.0 and slide < 9.0:
			kind = "spray"
			a = wet * smoothstep(8.0, 32.0, speed)
			colour = Color(0.84, 0.87, 0.90, 0.26)
			how = Vector4(1.7, -1.2, 1.9, 0.42)
			push = car.linear_velocity * 0.45 + Vector3.UP * (0.8 + speed * 0.035)
			spread = 0.9
		elif w.contact and w.ground in SMOOTH:
			# rubber needs a moment to get hot enough
			var hot := smoothstep(SLIDES, 14.0, slide) * clampf(w.load / Tyre.NOMINAL_LOAD, 0.0, 1.6) * (1.0 - 0.7 * wet)
			_heat[i] = move_toward(_heat[i], hot, dt * (2.5 if hot > _heat[i] else 1.6))
			a = clampf(_heat[i] * 1.3, 0.0, 1.0) if hot > 0.0 else 0.0
		if kind != "smoke":
			_heat[i] = 0.0
		if car.freeze:
			a = 0.0
		if a < 0.03:
			a = 0.0
		amounts[i] = a
		kinds[i] = kind
		if a == 0.0:
			e.emitting = false
			_last[i] = Vector3.INF
			continue
		if _last[i] == Vector3.INF or _last[i].distance_to(at) > 8.0:
			_last[i] = at
		var m: ShaderMaterial = e.process_material
		m.set_shader_parameter("from", _last[i])
		m.set_shader_parameter("to", at)
		m.set_shader_parameter("push", push)
		m.set_shader_parameter("spread", spread)
		if _hangs() > 1.0:
			if kind == "smoke":
				how = Vector4(4.6, 0.16, 1.1, 1.0)
			else:
				how.w /= HANGS                     # dust and spray fall as before
		# a burnout on the spot: all puffs are at one place before the camera, so fewer, smaller and shorter ones
		var rolling := smoothstep(2.0, 10.0, speed)
		if kind == "smoke":
			how.x *= lerpf(0.68, 1.0, rolling)
			how.w *= lerpf(0.60, 1.0, rolling)
		m.set_shader_parameter("kind", how)
		colour.a *= 0.45 + 0.55 * a
		if kind == "smoke":
			colour.a *= lerpf(STANDING if _hangs() == 1.0 else 0.55, 1.0, smoothstep(2.0, 14.0, speed))
		m.set_shader_parameter("colour", colour)
		_last[i] = at
		e.amount_ratio = (0.15 + 0.85 * a) * (lerpf(0.45, 1.0, rolling) if kind == "smoke" else 1.0)
		e.visibility_aabb = AABB(at - Vector3(120, 20, 120), Vector3(240, 60, 240))
		e.emitting = true

	# nothing flies any more: the emitters may move, so that their numbers stay small
	_quiet = 0.0 if amounts[0] + amounts[1] + amounts[2] + amounts[3] > 0.0 else _quiet + dt
	if _quiet > LIFE * _hangs() * 1.3 and position.distance_to(car.global_position) > 500.0:
		position = car.global_position
