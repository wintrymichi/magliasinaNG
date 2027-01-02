class_name CarShade
extends MeshInstance3D
## The dark under the player's car, where the sky's light does not come. The sun's shadow alone left the cars floating under a
## closed sky, and the screen space occlusion does not know what is behind the bumper. The traffic has the same sheet as a
## surface of its models (TrafficModels).

const SOFT := 0.80                       ## m, from full dark to none
const HIGH := 0.03
const SIZES := {"bike": Vector2(0.45, 1.75), "tank": Vector2(3.3, 7.0)}
## In which order the see-through things round a car are drawn. The marks and the wear of the roads have 0 to 13, from the packages.
const SMOKE_BEHIND := 14
const SHADE := 15
const GLASS := 16
const ON_GLASS := 17                     ## cracks, and the points of light of lamps
const SMOKE_BEFORE := 20

static var _mat: ShaderMaterial
var car: Car
var _for := "car"                        # the kind of vehicle that the sheet was made for


func _init(c: Car) -> void:
	car = c
	top_level = true
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var m := ArrayMesh.new()
	add_to(m, 1.80, 4.25)
	mesh = m


static func material() -> ShaderMaterial:
	if _mat == null:
		_mat = ShaderMaterial.new()
		_mat.shader = load("res://shaders/car_shade.gdshader")
		_mat.render_priority = SHADE
	return _mat


## A sheet for a vehicle of this size: nine fields, the middle one all dark.
static func add_to(m: ArrayMesh, wide: float, long: float) -> void:
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	var xs := [-wide / 2 - SOFT * 0.6, -wide / 2 + SOFT * 0.4, wide / 2 - SOFT * 0.4, wide / 2 + SOFT * 0.6]
	var zs := [-long / 2 - SOFT * 0.5, -long / 2 + SOFT * 0.5, long / 2 - SOFT * 0.5, long / 2 + SOFT * 0.5]
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var uv := PackedVector2Array()
	var index := PackedInt32Array()
	for j in 4:
		for i in 4:
			points.append(Vector3(xs[i], HIGH, zs[j]))
			normals.append(Vector3.UP)
			uv.append(Vector2(1.0 if i in [0, 3] else 0.0, 1.0 if j in [0, 3] else 0.0))
	for j in 3:
		for i in 3:
			var k := j * 4 + i
			# the cut of a corner runs from inside to outside, so that it is round
			index.append_array([k, k + 1, k + 5, k, k + 5, k + 4] if (i == 0) == (j == 0) else [k, k + 1, k + 4, k + 1, k + 5, k + 4])
	a[Mesh.ARRAY_VERTEX] = points
	a[Mesh.ARRAY_NORMAL] = normals
	a[Mesh.ARRAY_TEX_UV] = uv
	var none := PackedVector2Array()
	none.resize(16)
	a[Mesh.ARRAY_TEX_UV2] = none             # the same format as the traffic's other surfaces
	a[Mesh.ARRAY_INDEX] = index
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	m.surface_set_material(m.get_surface_count() - 1, material())


func _process(_dt: float) -> void:
	var on := 0
	var mid := Vector3.ZERO
	var up := Vector3.ZERO
	for w in car.wheels:
		if w.contact:
			on += 1
			mid += w.point
			up += w.normal
	var bike := car.spec.kind == "bike"
	if car.spec.kind != _for:              # a sheet of its own size
		_for = car.spec.kind
		var size: Vector2 = SIZES.get(_for, Vector2(1.80, 4.25))
		var m := ArrayMesh.new()
		add_to(m, size.x, size.y)
		mesh = m
	visible = on >= (2 if bike else 3) and car.is_visible_in_tree()
	if not visible:
		return
	var shown := car.get_global_transform_interpolated()
	up = up.normalized()
	var back := shown.basis.z.slide(up).normalized()
	var at := shown.origin + mid / on
	# the middle of the wheels that touch is not the middle of the car
	at += (shown.origin - at).slide(up)
	global_transform = Transform3D(Basis(up.cross(back), up, back), at)
