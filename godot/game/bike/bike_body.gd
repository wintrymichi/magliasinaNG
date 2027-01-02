class_name BikeBody
extends Node3D
## A motorbike as it is drawn. The models are our own work (CC0), made by godot/bikes with code in Blender, one .glb each:
## frame; fork (turns with the bars, its origin is on their axis), slider (the lower legs with the front mudguard, origin at the axle),
## arm (the swing arm, origin at its pivot), wheel_f, wheel_r.

const FOLDER := "res://bike/models/"
const DRL := 1.4                         ## light of the front lamp by day
const TAIL := 0.30                       ## of the rear one, the brakes let go
const STAND := 0.16                      ## rad that it leans on its side stand

static var _scenes := {}                 ## what has been loaded once stays

var spec: BikeSpec
var mats := {}
var model: Node3D
var turned := Transform3D.IDENTITY       ## what the bars have turned about their axis, for the rider's hands
var _rest := {}                          # part -> its place at rest
var _axis := Vector3.UP
var _lit := false


static func file_of(s: CarSpec) -> String:
	return FOLDER + s.file + ".glb"


func _init(s: BikeSpec) -> void:
	spec = s
	mats = materials()
	_axis = Vector3(0, cos(s.rake), sin(s.rake))
	var f := file_of(s)
	if not _scenes.has(f):
		_scenes[f] = load(f)
	model = _scenes[f].instantiate()
	dress(model, mats)
	add_child(model)
	for n: Node3D in model.get_children():
		_rest[n.name] = n.position
	repaint(s.paint)


## Our materials by their name, a set for each bike: its paint and its lamps are its own.
static func materials() -> Dictionary:
	var out := {}
	for n: String in BikeMaterials.TABLE:
		var t: Array = BikeMaterials.TABLE[n]
		var m := StandardMaterial3D.new()
		m.resource_name = n
		m.albedo_color = Color(t[0], t[1], t[2]).linear_to_srgb()
		m.roughness = t[3]
		m.metallic = t[4]
		var more: Dictionary = t[5]
		if more.has("coat"):
			m.clearcoat_enabled = true
			m.clearcoat = 1.0
			m.clearcoat_roughness = 0.05
			m.metallic_specular = 0.75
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
		if n == "plate":
			m.albedo_texture = load(FOLDER + "bike_plate.png")
			m.albedo_color = Color.WHITE
		out[n] = m
	return out


static func dress(node: Node, with: Dictionary) -> void:
	for mi: MeshInstance3D in node.find_children("*", "MeshInstance3D", true, false):
		for i in mi.mesh.get_surface_count():
			var was := mi.mesh.surface_get_material(i)
			mi.set_surface_override_material(i, with.get(was.resource_name if was else "", with.black))
		mi.lod_bias = 4.0


func repaint(c: Color) -> void:
	mats.paint.albedo_color = c
	if spec.rim_colour.a == 0.0:
		mats.rim.albedo_color = c
	else:
		mats.rim.albedo_color = spec.rim_colour.linear_to_srgb()
	if spec.second.a > 0.0:
		mats.base.albedo_color = spec.second.linear_to_srgb()


func set_lamps(on: bool) -> void:
	_lit = on
	mats.lamp_front.emission_energy_multiplier = 3.5 if on else DRL
	mats.dial.emission_energy_multiplier = 0.25 if on else 0.5
	mats.ui.emission_energy_multiplier = 0.7 if on else 1.3


func brakes(on: bool) -> void:
	mats.lamp_rear.emission_energy_multiplier = 3.5 if on else (1.8 if _lit else TAIL)


func _part(n: String) -> Node3D:
	return model.get_node(n)


## Wheels, springs and bars as the physics have them.
func pose(m: BikeMover) -> void:
	var half := spec.wheelbase / 2.0
	show_parts(m.axle(0) - Vector3(0, spec.tyres.x, -half), m.axle(1) - Vector3(0, spec.tyres.y, half), m.bars, m.wheels[0].angle, m.wheels[2].angle)


## `front`, `rear`: how far the axles are from where they rest.
func show_parts(front: Vector3, rear: Vector3, bars: float, roll_f: float, roll_r: float) -> void:
	var head: Vector3 = _rest.fork
	var turn := Basis(_axis, -bars)
	turned = Transform3D(turn, head - turn * head)
	_part("fork").transform = turned * Transform3D(Basis(), head)
	_part("slider").transform = turned * Transform3D(Basis(), _rest.slider + front)
	_part("wheel_f").transform = turned * Transform3D(Basis(Vector3.RIGHT, -roll_f), _rest.wheel_f + front)
	var pivot: Vector3 = _rest.arm
	var was: Vector3 = _rest.wheel_r - pivot
	var now := was + rear
	var a := atan2(now.y, now.z) - atan2(was.y, was.z)
	_part("arm").rotation.x = -a
	_part("wheel_r").transform = Transform3D(Basis(Vector3.RIGHT, -roll_r), pivot + Basis(Vector3.RIGHT, -a) * was)


## What stays when the player gets off: on its side stand, the bars turned to it.
static func standing(s: BikeSpec, paint: Color) -> BikeBody:
	var b := BikeBody.new(s)
	b.repaint(paint)
	b.show_parts(Vector3.ZERO, Vector3.ZERO, -0.45, 0.4, 1.1)
	b.rotation.z = STAND
	b.position = Vector3(-0.02, 0.0, 0)
	b.mats.lamp_front.emission_energy_multiplier = 0.0
	b.mats.lamp_rear.emission_energy_multiplier = 0.0
	b.mats.ui.emission_energy_multiplier = 0.0
	b.tree_entered.connect(b._no_rider, CONNECT_ONE_SHOT)
	return b


## The boxes of the rider and of the pegs are not there on a bike that stands alone.
func _no_rider() -> void:
	if get_parent() is Parked:
		var shapes := get_parent().get_children().filter(func(n: Node) -> bool: return n is CollisionShape3D)
		for i: int in [BikeMover.RIDER_BOX, BikeMover.PEGS_BOX]:
			if i < shapes.size():
				shapes[i].set_deferred("disabled", true)
