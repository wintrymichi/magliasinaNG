class_name RoadPlants
## The plants at the roads that are no trees, modelled in godot/trees/make_plants.py: clipped hedges of four kinds, and the small trees and
## flowers in the pots of the squares. The packages have boxes and balls with a picture of leaves there. Their meshes keep their names and places
## and only get other surfaces, so everything that goes by the name (solids, breaking, sounds) still finds them, in every zone.

const DIR := "res://trees/plants/%s_%d.res"
## The packages' mesh, by a part of its name: our model and the leaves of its surfaces "leaf" and "flower".
const POTS := {"prop_piazza_tree_pot_tub": ["tub", "camellia", "geranium"], "prop_piazza_tree_pot_camellia": ["camellia", "camellia", ""],
		"prop_piazza_tree_pot_oleander": ["oleander", "oleander", ""], "prop_piazza_planter": ["planter", "geranium", ""]}
const HEDGE := "cypress_hedge"
## Cherry laurel, hornbeam, thuja, box: the leaves, and the share of the hedges over LOW m.
const KINDS := ["laurel", "beech", "cypress", "box"]
const SHARE := [0.42, 0.68, 1.0]
const LOW := 1.0                       ## m: lower ones are of box
## m: up to where our three finer models of a hedge are drawn, the fourth from there on; and the side of the squares in which each is drawn.
## The packages have one list for a whole tile, and the card takes every triangle of a list, also of what is too far for this level.
const SPANS := [24.0, 70.0, 150.0]
const SQUARES := [16.0, 48.0, 96.0]
const LINK := 1.25                     ## pieces nearer than this many lengths are one hedge, and of one kind

static var _lock := Mutex.new()
static var _mats := {}
static var _hedge: ShaderMaterial
static var _finer: Array[ArrayMesh] = []          # our first three models; the packages' own mesh gets the fourth


## On the main thread, before the map loads.
static func setup() -> void:
	if _hedge:
		return
	for l: String in ["camellia", "oleander", "geranium"]:
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/pot_leaves.gdshader")
		m.set_shader_parameter("albedo_tex", load("res://trees/textures/leaf_%s.webp" % l))
		m.set_shader_parameter("normal_tex", load("res://trees/textures/leaf_%s_n.webp" % l))
		_mats[l] = m
	var solid := ShaderMaterial.new()
	solid.shader = load("res://shaders/world_opaque.gdshader")
	solid.set_shader_parameter("vertex_colour", true)
	solid.set_shader_parameter("roughness_k", 0.72)
	_mats["solid"] = solid
	var bark := ShaderMaterial.new()
	bark.shader = solid.shader
	bark.set_shader_parameter("albedo_tex", load("res://trees/textures/bark_beech.webp"))
	bark.set_shader_parameter("normal_tex", load("res://trees/textures/bark_beech_n.webp"))
	bark.set_shader_parameter("has_normal", true)
	bark.set_shader_parameter("tint", Color(0.62, 0.55, 0.46))
	_mats["bark"] = bark
	_hedge = ShaderMaterial.new()
	_hedge.shader = load("res://shaders/hedge.gdshader")
	for i in KINDS.size():
		_hedge.set_shader_parameter("albedo_%d" % i, load("res://trees/textures/leaf_%s.webp" % KINDS[i]))
		_hedge.set_shader_parameter("normal_%d" % i, load("res://trees/textures/leaf_%s_n.webp" % KINDS[i]))
	for l in SPANS.size():
		var b := ArrayMesh.new()
		_dress(b, ["hedge"], l)
		_finer.append(b)


## On a worker thread, before the mesh is shown. False if it is no pot or hedge of ours.
static func dress(mesh: Mesh) -> bool:
	var m := mesh as ArrayMesh
	if m == null or _hedge == null:
		return false
	var n := m.resource_path.get_file().get_basename()
	var what: Array = []
	if HEDGE in n:
		what = ["hedge"]
	for k: String in POTS:
		if k in n:
			what = POTS[k]
	if what.is_empty():
		return false
	_lock.lock()
	if not m.has_meta("dressed"):
		m.set_meta("dressed", true)
		var level := n.get_slice("_", n.get_slice_count("_") - 1).to_int()
		_dress(m, what, SPANS.size() if what[0] == "hedge" else mini(level, 2))
	_lock.unlock()
	return true


static func _dress(m: ArrayMesh, what: Array, level: int) -> void:
	var path: String = DIR % [what[0], level]
	var ours := MeshFile.kept(path)
	if ours.is_empty():
		return
	if what[0] == "planter":                 # its trough stays
		for i in range(m.get_surface_count() - 1, -1, -1):
			var s := m.surface_get_material(i) as ShaderMaterial
			if s and "scissor" in s.shader.resource_path:
				m.surface_remove(i)
	else:
		m.clear_surfaces()
	var names: PackedStringArray = names_of(path)
	for i in ours.size():
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, ours[i])
		var mat: ShaderMaterial = _hedge if what[0] == "hedge" else _mats[what[1] if names[i] == "leaf" else what[2] if names[i] == "flower" else names[i]]
		m.surface_set_material(m.get_surface_count() - 1, mat)


static var _names := {}

## What the surfaces of our models are, in their order (tools/build_plants.gd).
static func names_of(path: String) -> PackedStringArray:
	if _names.is_empty():
		_names = JSON.parse_string(FileAccess.get_file_as_string("res://trees/plants/surfaces.json"))
	return PackedStringArray(_names[path.get_file().get_basename()])


## On a worker thread, before the chunks are built: every piece of a hedge gets its kind, the same for the whole row.
static func hedges(root: Node3D, tile: Vector2i) -> void:
	var spots: Array[Vector3] = []
	var tall: PackedFloat32Array = []
	var of := {}                             # rounded place -> number: the levels of a hedge lie at the same places
	var chunks: Array[InstanceChunk] = []
	for c in root.get_children():
		var k := c as InstanceChunk
		if k and k.mesh and HEDGE in k.mesh.resource_path.get_file():
			chunks.append(k)
	if chunks.is_empty():
		return
	var squares := {}
	const SIDE := 5.0
	for c in chunks:
		for i in range(0, c.xf.size(), 12):
			var p := c.position + Vector3(c.xf[i + 3], c.xf[i + 7], c.xf[i + 11])
			var key := Vector2i(roundi(p.x * 10.0), roundi(p.z * 10.0))
			if not of.has(key):
				of[key] = spots.size()
				(squares.get_or_add(Vector2i(floori(p.x / SIDE), floori(p.z / SIDE)), []) as Array).append(spots.size())
				spots.append(p)
				tall.append(Vector3(c.xf[i + 1], c.xf[i + 5], c.xf[i + 9]).length())
	var kinds := PackedFloat32Array()
	kinds.resize(spots.size())
	kinds.fill(-1.0)
	for first in spots.size():
		if kinds[first] >= 0.0:
			continue
		var row := [first]
		kinds[first] = 0.0
		var low := spots[first]
		var high := 0.0
		var at := 0
		while at < row.size():
			var a: int = row[at]
			at += 1
			high += tall[a]
			if spots[a].x + spots[a].z * 1.7 < low.x + low.z * 1.7:
				low = spots[a]
			var sq := Vector2i(floori(spots[a].x / SIDE), floori(spots[a].z / SIDE))
			for y in range(-1, 2):
				for x in range(-1, 2):
					for b: int in squares.get(sq + Vector2i(x, y), []):
						if kinds[b] < 0.0 and spots[a].distance_to(spots[b]) < 3.0 * LINK * maxf(tall[a], tall[b]):
							kinds[b] = 0.0
							row.append(b)
		var one := fposmod(sin(roundf(low.x) * 127.1 + roundf(low.z) * 311.7 + posmod(tile.x, 512) * 3.1 + posmod(tile.y, 512) * 1.7) * 43758.5453, 1.0)
		var kind := 0
		if 1.66 * high / row.size() < LOW:
			kind = 3
		else:
			while one > SHARE[kind]:
				kind += 1
		for a: int in row:
			kinds[a] = kind + 0.02 + 0.95 * fposmod(one * 57.0, 1.0)
	for c in chunks:
		var out := PackedFloat32Array()
		for i in range(0, c.xf.size(), 12):
			out.append(kinds[of[Vector2i(roundi((c.position.x + c.xf[i + 3]) * 10.0), roundi((c.position.z + c.xf[i + 11]) * 10.0))]])
		c.kinds = out
		if _finer.is_empty():
			continue
		if c.get_meta("level", 0) > 0:
			root.remove_child(c)
			c.free()
			continue
		c.lod = Vector3(SPANS[-1], 0, 0)
		c.visibility_range_begin = SPANS[-1]
		for l in range(SPANS.size() - 1, -1, -1):
			_squares(c, l)


## The pieces of c once more, as the finer model l, in small squares. They come right after c, as further levels of the same things (NearSolids._things).
static func _squares(c: InstanceChunk, l: int) -> void:
	var side: float = SQUARES[l]
	var of := {}
	for i in range(0, c.xf.size(), 12):
		of.get_or_add(Vector3i(floori(c.xf[i + 3] / side), 0, floori(c.xf[i + 11] / side)), []).append(i)
	for q: Vector3i in of:
		var n := InstanceChunk.new()
		var mid := Vector3(q.x + 0.5, 0, q.z + 0.5) * side
		for i: int in of[q]:
			mid.y += c.xf[i + 7] / of[q].size()
		for i: int in of[q]:
			var row := c.xf.slice(i, i + 12)
			row[3] -= mid.x
			row[7] -= mid.y
			row[11] -= mid.z
			n.xf.append_array(row)
			n.kinds.append(c.kinds[i / 12])
			n.half = maxf(n.half, Vector3(row[3], row[7], row[11]).length() + 2.5)
		n.mesh = _finer[l]
		n.position = c.position + mid
		n.set_meta("level", l + 1)
		n.lod = Vector3(SPANS[l - 1] if l > 0 else 0.0, SPANS[l], 0)
		n.visibility_range_end = SPANS[l]           # InstanceChunk.apply() leaves alone what has none
		c.add_sibling(TreeLibrary.named(n))


## For one that lies on the ground (Breaking), and for the size of the solid (NearSolids).
static func near() -> Mesh:
	return _finer[0] if _finer else null
