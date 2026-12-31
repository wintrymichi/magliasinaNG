class_name JetBody
extends Node3D
## The jet as it is drawn: the model of godot/jet (our own work, no real aircraft) with its moving parts, flame and lamps.

const FILE := "res://air/models/jet.glb"
const EYE := Vector3(0, 2.735, -2.62)          ## of the pilot
const PODS: Array[Vector3] = [Vector3(-4.68, 1.95, 4.3), Vector3(4.68, 1.95, 4.3)]
const HALF := Vector3(5.2, 2.6, 11.2)         ## of the space that it and its flame take, round (0, 2, 3)
const NOZZLE := Vector3(0, 1.87, 6.55)
const LEGS := {"gear_nose": 1.5708, "gear_right": 1.5708, "gear_left": 1.5708}

var model: Node3D
var screens: Array[ShaderMaterial] = []
var _mats := {}
var _rest := {}                                ## part -> its transform at rest
var _parts := {}
var _flame: Array[ShaderMaterial] = []
var _light := OmniLight3D.new()
var _landing := SpotLight3D.new()
var _nozzle: MeshInstance3D
var _turn := [0.0, 0.0, 0.0]
static var _scene: PackedScene


func _init() -> void:
	for n: String in JetMaterials.TABLE:
		_mats[n] = _made(n)
	if _scene == null:
		_scene = load(FILE)
	model = _scene.instantiate()
	add_child(model)
	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var was := mi.mesh.surface_get_material(i)
			mi.set_surface_override_material(i, _mats.get(was.resource_name if was else "", _mats.black))
		mi.lod_bias = 8.0
		_rest[str(mi.name)] = mi.transform
		_parts[str(mi.name)] = mi
	(_part("canopy_glass") as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	(_part("hud_glass") as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_nozzle = _part("nozzle")
	# the flame: one cone in another, both only light
	for k in 2:
		var mesh := CylinderMesh.new()
		mesh.top_radius = [0.46, 0.27][k]
		mesh.bottom_radius = [0.10, 0.03][k]
		mesh.height = 1.0
		mesh.radial_segments = 28
		mesh.rings = 14
		mesh.cap_top = false
		mesh.cap_bottom = false
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/jet_flame.gdshader")
		m.set_shader_parameter("inner", k == 1)
		mesh.material = m
		var f := MeshInstance3D.new()
		f.mesh = mesh
		f.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		f.transform = Transform3D(Basis(Vector3.RIGHT, -PI / 2), NOZZLE)      # its foot points backwards
		f.name = "flame_%d" % k
		add_child(f)
		_flame.append(m)
	_light.position = NOZZLE + Vector3(0, 0, 2.5)
	_light.light_color = Color(1.0, 0.55, 0.25)
	_light.omni_range = 26.0
	_light.visible = false
	add_child(_light)
	_landing.position = Vector3(0, 0.98, -3.75)
	_landing.rotation.x = -0.05
	_landing.spot_range = 160.0
	_landing.spot_angle = 16.0
	_landing.light_energy = 14.0
	_landing.visible = false
	add_child(_landing)


func _part(n: String) -> Node3D:
	return _parts[n]


func _made(n: String) -> Material:
	var t: Array = JetMaterials.TABLE[n]
	if n.begins_with("screen_"):
		var s := ShaderMaterial.new()
		s.shader = load("res://shaders/jet_screen.gdshader")
		s.set_shader_parameter("kind", ["screen_l", "screen_m", "screen_r"].find(n))
		screens.append(s)
		return s
	var m := StandardMaterial3D.new()
	m.resource_name = n
	m.albedo_color = Color(t[0], t[1], t[2]).linear_to_srgb()
	m.roughness = t[3]
	m.metallic = t[4]
	var more: Dictionary = t[5]
	if more.has("maps"):
		m.albedo_texture = load("res://air/models/jet_skin.png")
		m.roughness = 1.0
		m.metallic = 1.0
		m.roughness_texture = load("res://air/models/jet_orm.png")
		m.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
		m.metallic_texture = m.roughness_texture
		m.metallic_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_BLUE
		m.normal_enabled = true
		m.normal_texture = load("res://air/models/jet_n.png")
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	if more.has("alpha"):
		m.albedo_color.a = more.alpha
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if more.has("glow"):
		m.emission_enabled = true
		m.emission = Color(more.glow[0], more.glow[1], more.glow[2]).linear_to_srgb()
		m.emission_energy_multiplier = more.glow[3]
	if more.has("two"):
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m


## The pilot's own view: without the pilot's head before it.
func inside(on: bool) -> void:
	_part("pilot").visible = not on


func set_lamps(on: bool) -> void:
	_mats.strip.emission_energy_multiplier = 2.2 if on else 0.15
	_landing.set_meta("night", on)


## Shows the parts where the flight has them.
func pose(f: JetFlight, dt: float) -> void:
	var up := 1.0 - f.gear                              # 0 down ... 1 folded; the doors close in the last part
	var fold := smoothstep(0.0, 0.82, up)
	var shut := smoothstep(0.82, 1.0, up)
	var i := 0
	for leg: String in ["gear_nose", "gear_right", "gear_left"]:
		var n := _part(leg)
		var r: Transform3D = _rest[leg]
		var inward := 0.42 * (1.0 if leg == "gear_left" else (-1.0 if leg == "gear_right" else 0.0)) * fold
		n.transform = Transform3D(Basis(Vector3.BACK, inward) * Basis(Vector3.RIGHT, LEGS[leg] * fold), r.origin + Vector3(0, 0.22 * fold, 0.5 * fold))
		n.visible = up < 0.99
		var w: Node3D = n.get_child(0)
		var wr: Transform3D = _rest[str(w.name)]
		_turn[i] = fposmod(_turn[i] + f.spin[i] * dt, TAU)
		w.transform = Transform3D(Basis(Vector3.RIGHT, -_turn[i]), wr.origin + Vector3(0, f.squat[i], 0))
		i += 1
	if up == 0.0:
		var nose := _part("gear_nose")
		nose.basis = Basis(Vector3.UP, -f.steer)
	var open := 1.0 - shut
	_swing("door_nose_l", Vector3.BACK, -1.45 * open)
	_swing("door_nose_r", Vector3.BACK, 1.45 * open)
	_swing("door_right", Vector3.BACK, 1.35 * open)
	_swing("door_left", Vector3.BACK, -1.35 * open)
	_swing("flap_right", Vector3.RIGHT, 0.5 * f.flaps - 0.2 * f.pitch_now)
	_swing("flap_left", Vector3.RIGHT, 0.5 * f.flaps - 0.2 * f.pitch_now)
	_swing("aileron_right", Vector3.RIGHT, 0.2 * f.flaps - 0.38 * f.roll_now - 0.12 * f.pitch_now)
	_swing("aileron_left", Vector3.RIGHT, 0.2 * f.flaps + 0.38 * f.roll_now - 0.12 * f.pitch_now)
	_swing("canard_right", Vector3.RIGHT, 0.35 * f.pitch_now + 0.05 - 0.35 * f.plate)
	_swing("canard_left", Vector3.RIGHT, 0.35 * f.pitch_now + 0.05 - 0.35 * f.plate)
	# as air brakes the rudders open against each other
	_swing("rudder_right", Vector3.UP, 0.42 * f.yaw_now + 0.5 * f.plate)
	_swing("rudder_left", Vector3.UP, 0.42 * f.yaw_now - 0.5 * f.plate)
	_nozzle.set_blend_shape_value(0, clampf(f.heat * 0.9 + maxf(0.25 - f.engine, 0.0) * 2.0, 0.0, 1.0))
	var flicker := randf_range(0.94, 1.06)
	for k in 2:
		var n: MeshInstance3D = get_node("flame_%d" % k)
		var long: float = [6.4, 3.6][k] * (0.35 + 0.65 * f.heat) * flicker
		n.visible = f.heat > 0.02
		n.scale = Vector3(1.0 + f.heat * 0.10, long, 1.0 + f.heat * 0.10)
		n.position = NOZZLE + Vector3(0, 0, long / 2.0 - 0.15)
		_flame[k].set_shader_parameter("heat", f.heat * flicker)
	_light.visible = f.heat > 0.05
	_light.light_energy = 5.0 * f.heat * flicker
	_landing.visible = _landing.get_meta("night", false) and f.gear > 0.9
	_mats.lamp.emission_energy_multiplier = 6.0 if f.gear > 0.5 else 0.0
	var blink := fmod(Time.get_ticks_msec() / 1000.0, 1.2) < 0.12
	_mats.lamp_white.emission_energy_multiplier = 14.0 if blink else 0.6


## Numbers for the screens in the cockpit.
func show_flight(f: JetFlight, basis_now: Basis, altitude: float) -> void:
	var nose := asin(clampf(-basis_now.z.y, -1.0, 1.0))
	var bank := atan2(-basis_now.x.y, basis_now.y.y)
	for s in screens:
		s.set_shader_parameter("nose", nose)
		s.set_shader_parameter("bank", bank)
		s.set_shader_parameter("heading", -basis_now.get_euler().y)
		s.set_shader_parameter("numbers", Vector4(f.speed * 3.6, altitude, f.engine, f.heat))


func _swing(part: String, axis: Vector3, by: float) -> void:
	var r: Transform3D = _rest[part]
	_part(part).basis = r.basis * Basis(axis, by)
