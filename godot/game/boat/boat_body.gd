class_name BoatBody
extends Node3D
## A boat as it is drawn: the model of godot/boats with its moving parts, flag and lamps.

var model: Node3D
var _mats := {}
var _parts := {}
var _rest := {}
var _turn := 0.0
var _blow := 0.2
var _flag: ShaderMaterial
var _lamp := OmniLight3D.new()
var _beam := SpotLight3D.new()


static func file(id: String) -> String:
	return "res://boat/models/%s.glb" % id


func _init(id: String, scene: PackedScene) -> void:
	for n: String in BoatMaterials.TABLE:
		_mats[n] = _made(n)
	model = scene.instantiate()
	add_child(model)
	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var was := mi.mesh.surface_get_material(i)
			mi.set_surface_override_material(i, _mats.get(was.resource_name if was else "", _mats.black))
		mi.lod_bias = 6.0
		_parts[str(mi.name)] = mi
		_rest[str(mi.name)] = mi.transform
	var line: Dictionary = BoatLines.TABLE[id]
	_lamp.position = Vector3(0, 1.5, float(line.z[0]) - 0.8)
	_lamp.light_color = Color(1.0, 0.93, 0.8)
	_lamp.omni_range = 7.0
	_lamp.light_energy = 0.6
	_lamp.visible = false
	add_child(_lamp)
	# a searchlight on the bow, for the night
	_beam.position = Vector3(0, 1.15, float(line.z[line.z.size() - 1]) * 0.55)
	_beam.rotation.x = -0.07
	_beam.spot_range = 130.0
	_beam.spot_angle = 17.0
	_beam.light_energy = 9.0
	_beam.light_color = Color(1.0, 0.96, 0.88)
	_beam.visible = false
	add_child(_beam)


func _made(n: String) -> Material:
	var t: Array = BoatMaterials.TABLE[n]
	var more: Dictionary = t[5]
	if more.has("flag"):
		_flag = ShaderMaterial.new()
		_flag.shader = load("res://shaders/boat_flag.gdshader")
		return _flag
	var m := StandardMaterial3D.new()
	m.resource_name = n
	m.albedo_color = Color(t[0], t[1], t[2]).linear_to_srgb()
	m.roughness = t[3]
	m.metallic = t[4]
	if more.has("map"):
		m.albedo_texture = load("res://boat/models/%s.png" % more.map)
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	if more.has("coat"):
		m.clearcoat_enabled = true
		m.clearcoat = 1.0
		m.clearcoat_roughness = 0.04
	if more.has("alpha"):
		m.albedo_color.a = more.alpha
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.render_priority = CarShade.GLASS
	if more.has("glow"):
		m.emission_enabled = true
		m.emission = Color(more.glow[0], more.glow[1], more.glow[2]).linear_to_srgb()
		m.emission_energy_multiplier = more.glow[3]
	if more.has("two"):
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m


## The boat's colour; the letters on it stay readable.
func repaint(c: Color) -> void:
	_mats.paint.albedo_color = c.linear_to_srgb()
	var light := c.get_luminance() > 0.25
	_mats.letters.albedo_color = Color(0.13, 0.15, 0.20) if light else Color(0.88, 0.88, 0.86)


func set_lamps(on: bool) -> void:
	for n: String in ["lamp_red", "lamp_green", "lamp_white"]:
		_mats[n].emission_energy_multiplier = 5.0 if on else 0.0
	_mats.gauge.emission_energy_multiplier = 0.5 if on else 0.0
	_lamp.visible = on
	_beam.visible = on


func pose(p: BoatPhysics, dt: float) -> void:
	_swing("wheel", Vector3.BACK, -p.turned / p.kind.turn * 2.4)
	_swing("drive", Vector3.UP, p.turned)
	# the propeller goes with the leg that it sits on
	_turn = fposmod(_turn + p.revs * 58.0 * dt * (signf(p.thrust) if p.thrust != 0.0 else 1.0), TAU)
	var n: Node3D = _parts.prop
	var at := Transform3D(Basis(Vector3.BACK, _turn), (_rest.prop as Transform3D).origin)
	if p.kind.vector > 0.9:
		var d: Transform3D = _rest.drive
		at = Transform3D(Basis(), d.origin) * Transform3D(Basis(Vector3.UP, p.turned), Vector3.ZERO) * Transform3D(Basis(), -d.origin) * at
	n.transform = at
	_blow = lerpf(_blow, clampf(0.15 + absf(p.speed) / 12.0, 0.0, 1.0), 1.0 - exp(-dt * 2.0))
	if _flag:
		_flag.set_shader_parameter("blow", _blow)


func _swing(part: String, axis: Vector3, by: float) -> void:
	var r: Transform3D = _rest[part]
	(_parts[part] as Node3D).basis = r.basis * Basis(axis, by)
