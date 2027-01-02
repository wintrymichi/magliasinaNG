class_name CarBody
extends Node3D
## The car as it is drawn. The models are our own work (CC0, no maker's): made by godot/cars in Blender, one .glb each.
## Every part that can bend or come off is a node of its own under `model`: body, bonnet, boot, bumper_front, bumper_rear,
## door_fl.., wing_fl.., mirror_l.., headlight_l.., taillight_l.., windscreen, rear_window, window_fl.. (in their doors),
## exhaust, interior, steering_wheel; some also spoiler and others. Origins are at the hinge or the fixing.

const FILES := {"Compatta": "compatta", "Sportiva": "sportiva", "Rally 4x4": "rally"}
const FOLDER := "res://car/models/"
const PAINT := Color(0.55, 0.045, 0.04)
const AXLE := 1.30
const WHEEL_TURNS := 7.0                ## how much more the steering wheel turns than the wheels
const LOD_BIAS := 16.0                  ## the normal maps belong to the full mesh: coarser ones only farther away
const DRL := 1.4                        ## light of the front lamps by day
const TAIL := 0.60                      ## and of the rear ones, the brakes let go

var wheels: Array[Node3D] = []          ## front left, front right, rear left, rear right: steer (this) > spin (child 0)
var brake_lights: StandardMaterial3D
var model: Node3D                       ## the parts, by name
var links: CarLinks                     ## arms and dampers that move with the wheels, null if the model has none
var file := ""
var dials := []                         ## of the model that is shown, [] if it has none that move
var _eyes := []
var _mats := {}
var _steering: Node3D
var _steering_rest := Basis.IDENTITY
var _lit := false
var needles := Vector2(-1, -1)          ## speed and revs, -1 to 1 over the scale
var behind := Vector3.ZERO              ## for the mirrors: m driven, how the road bends behind the car (1/m), its heading
## Where the eyes are for the views from the bonnet and from the driver's seat.
const EYES := {"compatta": [Vector3(0, 1.10, -0.98), Vector3(-0.36, 1.13, 0.16)],
		"sportiva": [Vector3(0, 1.02, -0.88), Vector3(-0.36, 1.065, 0.08)],
		"rally": [Vector3(0, 1.10, -0.95), Vector3(-0.36, 1.13, 0.12)]}
## The two large dials: the middle of the left one (the speed), how far to the right the revs are, the speed at the end of the
## scale in km/h, the middle height of the cabin's mirror. Each scale has nine long marks over 270 degrees, the revs go to 8000.
const DIALS := {"compatta": [Vector3(-0.44, 0.921, -0.506), 0.16, 240.0, 1.295], "sportiva": [Vector3(-0.428, 0.858, -0.40), 0.136, 320.0, 1.160],
		"rally": [Vector3(-0.428, 0.921, -0.48), 0.136, 240.0, 1.270]}
const DIAL_REST := Vector2(-0.55, -0.8)               ## where the models have the needles, -1 to 1 over the scale
const RIMS := {"rally": Color(0.40, 0.25, 0.10)}      ## linear; the others keep the table's
static var _scenes := {}                ## what has been loaded once stays


func _init() -> void:
	for n: String in CarMaterials.TABLE:
		_mats[n] = _made(n)
	_mats.paint.albedo_color = PAINT
	_mats.paint.roughness = 0.07                  # smooth: the clear coat's own reflection is not in the traced ones
	_mats.paint.metallic_specular = 0.75
	_mats.paint2.metallic_specular = 0.75
	_mats.paint.clearcoat_enabled = true
	_mats.paint.clearcoat = 1.0
	_mats.paint.clearcoat_roughness = 0.05
	brake_lights = _mats.lamp_rear
	for i in 4:
		var steer := Node3D.new()
		steer.add_child(Node3D.new())
		steer.position = Vector3(0.77 * (-1 if i % 2 == 0 else 1), 0.32, -AXLE if i < 2 else AXLE)
		add_child(steer)
		wheels.append(steer)
	fit(CarSpec.compact())


static func _mat(c: Color, rough: float, metal: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rough
	m.metallic = metal
	return m


static func _made(n: String) -> StandardMaterial3D:
	var t: Array = CarMaterials.TABLE[n]
	var m := _mat(Color(t[0], t[1], t[2]).linear_to_srgb(), t[3], t[4])
	m.resource_name = n
	var more: Dictionary = t[5]
	if more.has("alpha"):
		m.albedo_color.a = more.alpha
		m.render_priority = CarShade.GLASS
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if more.has("glow"):
		m.emission_enabled = true
		m.emission = Color(more.glow[0], more.glow[1], more.glow[2]).linear_to_srgb()
		m.emission_energy_multiplier = more.glow[3]
	if n == "plate":
		m.albedo_texture = load(FOLDER + "number_plate.png")
	if more.has("two"):
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m


## Shows the model of this car, in its paint.
func fit(s: CarSpec) -> void:
	var f: String = s.file if s.file else FILES.get(s.name, "compatta")
	if not ResourceLoader.exists(FOLDER + f + ".glb"):
		f = "compatta"
	dials = s.dials if s.file else DIALS.get(f, DIALS.compatta)
	_eyes = s.eyes if s.eyes else EYES.get(f, EYES.compatta)
	if f != file:
		_build(f, s)
	repaint(s.paint)


func _build(f: String, s: CarSpec) -> void:
	file = f
	if not _scenes.has(f):
		_scenes[f] = load(FOLDER + f + ".glb")
	if model:
		remove_child(model)
		model.queue_free()
	model = _scenes[f].instantiate()
	model.name = "Model"
	var t: Array = CarMaterials.TABLE.rim
	_mats.rim.albedo_color = (s.rim_colour if s.rim_colour.a > 0.0 else RIMS.get(f, Color(t[0], t[1], t[2])) as Color).linear_to_srgb()
	for part: String in ["paint", "rim"]:
		# the map holds the true curve of the surface: small differences, drawn larger than they are
		var map := "%s%s_%s_n.png" % [FOLDER, f, part]
		var m: StandardMaterial3D = _mats[part]
		m.normal_enabled = ResourceLoader.exists(map)
		if m.normal_enabled:
			m.normal_texture = load(map)
			m.normal_scale = CarMaterials.NORMAL_SCALE
	# the gaps between the panels are fine dark lines in a picture: as holes they were thinner than a pixel and broke up into dots
	var lines: String = FOLDER + f + "_paint_gap.png"
	_mats.paint.albedo_texture = load(lines) if ResourceLoader.exists(lines) else null
	_mats.paint.ao_texture = _mats.paint.albedo_texture
	_mats.paint.ao_enabled = _mats.paint.ao_texture != null
	_mats.paint.ao_light_affect = 1.0
	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var was := mi.mesh.surface_get_material(i)
			mi.set_surface_override_material(i, _mats.get(was.resource_name if was else "", _mats.black))
		mi.lod_bias = LOD_BIAS
	if links:
		remove_child(links)
		links.queue_free()
	links = CarLinks.of(model, s.radius)
	if links:
		add_child(links)
	add_child(model)
	CarMirror.dress.call_deferred(self)
	_steering = model.get_node_or_null("steering_wheel")
	if _steering:
		_steering_rest = _steering.basis
	var wheel: MeshInstance3D = model.get_node("wheel")
	var rubber := ShaderMaterial.new()
	rubber.shader = load("res://shaders/car_tyre.gdshader")
	rubber.set_shader_parameter("radius", wheel.mesh.get_aabb().size.y / 2.0)
	rubber.set_shader_parameter("rim", {"sportiva": 0.236, "rally": 0.214}.get(f, s.rim))
	rubber.set_shader_parameter("blocks", f == "rally" or s.blocks)
	for i in wheel.mesh.get_surface_count():
		if wheel.get_surface_override_material(i) == _mats.tyre:
			wheel.set_surface_override_material(i, rubber)
	var caliper: MeshInstance3D = model.get_node("caliper")
	for i in 4:
		var steer := wheels[i]
		steer.position = Vector3(s.track / 2 * (-1 if i % 2 == 0 else 1), s.radius, s.wheelbase / 2 * (-1 if i < 2 else 1))
		var spin := steer.get_child(0)
		for old in spin.get_children() + steer.get_children().slice(1):
			old.get_parent().remove_child(old)
			old.queue_free()
		var left := i % 2 == 0
		var w: MeshInstance3D = wheel.duplicate()
		w.basis = Basis(Vector3.UP, PI if left else 0.0)       # its outer side is at +x
		spin.add_child(w)
		var c: MeshInstance3D = caliper.duplicate()
		c.basis = Basis.from_scale(Vector3(-1 if left else 1, 1, 1))
		steer.add_child(c)
	for n: Node in [wheel, caliper]:
		model.remove_child(n)
		n.free()
	if links:
		links.pose(wheels)


## Places of the two inner cameras: bonnet, driver.
func eyes() -> Array:
	return _eyes


func repaint(c: Color) -> void:
	_mats.paint.albedo_color = c


## What lies in the cabin, and how much of the night's light gets in there: the engine's sky light and the moon go through the roof.
const INSIDE := {"liner": 0.14, "cloth": 0.3, "cloth2": 0.4, "leather": 0.4, "dash": 0.4, "carpet": 0.3, "cage": 0.25}


## Head and tail lamps on, as at night.
func set_lamps(on: bool) -> void:
	_lit = on
	_mats.lamp_front.emission_energy_multiplier = 3.0 if on else DRL
	_mats.beam.emission_energy_multiplier = 6.0 if on else 0.25
	_mats.dish.emission_energy_multiplier = 1.8 if on else 0.0
	for n: String in INSIDE:
		var t: Array = CarMaterials.TABLE[n]
		var k: float = INSIDE[n] if on else 1.0
		_mats[n].albedo_color = Color(t[0] * k, t[1] * k, t[2] * k).linear_to_srgb()


## Shows the wheels where the suspension has them, and the brake lights.
func pose(car: Car) -> void:
	for i in 4:
		var w := car.wheels[i]
		# the arms of an open car end where they end; for a moment the tyre then gives instead
		wheels[i].position = Vector3(w.hub.x, w.hub.y - (maxf(w.length, -0.03) if links else w.length), w.hub.z)
		wheels[i].rotation.y = -w.steer
		wheels[i].get_child(0).rotation.x = -w.angle
	if links:
		links.pose(wheels)
	if _steering:
		_steering.basis = _steering_rest * Basis(Vector3.BACK, -(car.wheels[0].steer + car.wheels[1].steer) * 0.5 * WHEEL_TURNS)
	var dt := get_process_delta_time()
	var to := Vector2(absf(car.speed) * 3.6 / (dials[2] if dials else 240.0), car.engine.rpm / 8000.0) * 2.0 - Vector2.ONE
	needles = needles.lerp(to.clampf(-1.0, 1.03), 1.0 - exp(-dt * 18.0))
	var bend := clampf(car.angular_velocity.y / car.speed, -0.03, 0.03) if car.speed > 3.0 else 0.0
	behind = Vector3(fposmod(behind.x + car.speed * dt, 9.0), lerpf(behind.y, -bend, 1.0 - exp(-dt * 2.5)), global_rotation.y)
	var on := car.brake > 0.05 and car.engine.gear >= 0
	brake_lights.emission_energy_multiplier = 3.5 if on else (1.0 if _lit else TAIL)
