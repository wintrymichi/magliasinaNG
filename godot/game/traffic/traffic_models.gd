class_name TrafficModels
## The light vehicles (godot/cars/traffic/make_traffic.py writes models.bin): a mesh for each kind and level of detail.

const FILE := "res://traffic/models.bin"
const LEVELS := 3
## Metres up to which a level is drawn, at the menu's middle detail.
const UPTO := [38.0, 130.0, 900.0]

static var meshes: Array = []              ## [kind][level]
static var material: ShaderMaterial


static func load_all() -> void:
	if meshes:
		return
	material = ShaderMaterial.new()
	material.shader = load("res://shaders/traffic.gdshader")
	var c := PackedColorArray()
	for p: Array in TrafficKinds.PAINTS:
		c.append(p[0])
	c.resize(16)
	material.set_shader_parameter("paints", c)
	var f := FileAccess.open(FILE, FileAccess.READ)
	if f == null or f.get_buffer(4).get_string_from_ascii() != "TMDL":
		push_error("traffic: no models")
		return
	for k in f.get_32():
		var all := []
		for l in LEVELS:
			var v := f.get_32()
			var i := f.get_32()
			var a := []
			a.resize(Mesh.ARRAY_MAX)
			a[Mesh.ARRAY_VERTEX] = f.get_buffer(v * 12).to_vector3_array()
			a[Mesh.ARRAY_NORMAL] = f.get_buffer(v * 12).to_vector3_array()
			a[Mesh.ARRAY_TEX_UV] = f.get_buffer(v * 8).to_vector2_array()
			a[Mesh.ARRAY_TEX_UV2] = f.get_buffer(v * 8).to_vector2_array()
			a[Mesh.ARRAY_INDEX] = f.get_buffer(i * 4).to_int32_array()
			var m := ArrayMesh.new()
			m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
			m.surface_set_material(0, material)
			all.append(m)
		meshes.append(all)
