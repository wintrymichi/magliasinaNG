class_name RayTracing
extends Node
## Ray tracing, for reflections (ReflectionEffect) and ambient occlusion (OcclusionEffect): what stands round the car (houses, walls, roads, ground, trees) is given to the graphics card
## a second time, as a structure that rays can search, and the effects ask it what every smooth surface mirrors and how open every place is to the sky.
##
## Godot 4.8 has the functions for it in RenderingDevice (experimental) but no effect of its own. It needs Vulkan and a card
## with ray queries: see `possible()`. Everything here happens on the main thread, a few meshes a frame.

const RADIUS := 260.0                    ## m round the camera: how far away things can be mirrored
const TREES := 110.0
const MAX_SURFACES := 16384
const MAX_INSTANCES := 4096
const PICTURES := 384                    ## layers, the ground's 32 included
const SIDE := 256                        ## pixels of a layer
const POSITIONS := 5_000_000             ## vertices that fit
const WORDS := 20_000_000                ## of colours and UVs, 4 bytes each
const INDICES := 12_000_000
const MS_A_FRAME := 1.5
const EVERY := 0.35
const STORAGE := RenderingDevice.BUFFER_CREATION_AS_STORAGE_BIT
const AS_INPUT := RenderingDevice.BUFFER_CREATION_ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT \
		| RenderingDevice.BUFFER_CREATION_DEVICE_ADDRESS_BIT

var world: TicinoWorld
var daylight: Daylight
var effect: ReflectionEffect              ## null: switched off
var occlusion: OcclusionEffect
var _repeats := PackedFloat32Array()
var _parts := {}
var stats := {"meshes": 0, "instances": 0, "surfaces": 0, "vertices": 0}

var _rd: RenderingDevice
var _positions: RID
var _words: RID
var _index16: RID
var _index32: RID
var _surfaces: RID
var _pictures: RID
var _sampler: RID
var _copy: RID
var _copy_pipe: RID
var _tlas: RID
var _used := {"v": 0, "w": 0, "i16": 0, "i32": 0, "s": 0, "p": 32}
var _full := false
var _wanted := []                        # meshes to add, the nearest last
var _meshes := {}                        # Mesh -> [blas, first surface] ([] = nothing to trace)
var _picture_of := {}                    # Texture2D -> layer
var _tiles := {}                         # key of world.loaded -> {node, list}
var _ground := {}                        # key -> blas entry
var _ground_layers := ""
var _in := 0.0
var _sky_in := 0.0
var _sky_seen := -1
var _sky: ImageTexture


## Only with Vulkan: with Direct3D 12 it was never tried, and a fault there can stop the graphics card. `--rays=1` tries it.
static func possible() -> bool:
	if RenderingServer.get_current_rendering_driver_name() != "vulkan" and Game.option("rays") == "":
		return false
	var rd := RenderingServer.get_rendering_device()
	return rd != null and rd.has_feature(RenderingDevice.SUPPORTS_RAY_QUERY)


func _level_came(tile: Node3D, _n: MeshInstance3D) -> void:
	_tiles.erase(tile.get_meta("job").key)


static func why_not() -> String:
	if RenderingServer.get_current_rendering_driver_name() != "vulkan":
		return "Il ray tracing c'è solo con Vulkan: restano i riflessi e le ombre normali."
	return "Questa scheda grafica non può usare il ray tracing."


func _ready() -> void:
	world.levels.came.connect(_level_came)
	_rd = RenderingServer.get_rendering_device()
	_positions = _rd.vertex_buffer_create(POSITIONS * 12, PackedByteArray(), STORAGE | AS_INPUT)
	_index16 = _rd.index_buffer_create(INDICES, RenderingDevice.INDEX_BUFFER_FORMAT_UINT16, PackedByteArray(), false, STORAGE | AS_INPUT)
	_index32 = _rd.index_buffer_create(INDICES, RenderingDevice.INDEX_BUFFER_FORMAT_UINT32, PackedByteArray(), false, STORAGE | AS_INPUT)
	_words = _rd.storage_buffer_create(WORDS * 4)
	_surfaces = _rd.storage_buffer_create(MAX_SURFACES * 64)
	var f := RDTextureFormat.new()
	f.texture_type = RenderingDevice.TEXTURE_TYPE_2D_ARRAY
	f.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
	f.width = SIDE
	f.height = SIDE
	f.array_layers = PICTURES
	f.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_STORAGE_BIT
	_pictures = _rd.texture_create(f, RDTextureView.new())
	var ss := RDSamplerState.new()
	ss.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	ss.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	ss.mip_filter = RenderingDevice.SAMPLER_FILTER_LINEAR
	ss.repeat_u = RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT
	ss.repeat_v = RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT
	_sampler = _rd.sampler_create(ss)
	_copy = _rd.shader_create_from_spirv((load("res://shaders/rt_picture.glsl") as RDShaderFile).get_spirv())
	_copy_pipe = _rd.compute_pipeline_create(_copy)
	_tlas = _rd.tlas_create(MAX_INSTANCES, RenderingDevice.ACCELERATION_STRUCTURE_PREFER_FAST_TRACE_BIT)
	_parts = {"tlas": _tlas, "pictures": _pictures, "positions": _positions, "words": _words, "i16": _index16,
			"i32": _index32, "surfaces": _surfaces, "sampler": _sampler}
	WorldOrigin.shifted.connect(_on_shifted)


## Which effects are wanted. After the node is in the scene.
func show_effects(reflections: bool, ambient: bool, rays: int) -> void:
	if reflections and effect == null:
		effect = ReflectionEffect.new()
		effect.setup(_parts)
		effect.repeats = _repeats
		_sky_in = 0.0
		daylight.add_effect(effect)
	elif not reflections and effect:
		daylight.remove_effect(effect)
		effect.free_all()
		effect = null
	if ambient and occlusion == null:
		occlusion = OcclusionEffect.new()
		occlusion.setup(_parts)
		occlusion.repeats = _repeats
		daylight.add_effect(occlusion)
	elif not ambient and occlusion:
		daylight.remove_effect(occlusion)
		occlusion.free_all()
		occlusion = null
	if occlusion:
		occlusion.rays = rays
	_in = 0.0


func _exit_tree() -> void:
	show_effects(false, false, 0)
	_forget()
	for r: RID in [_tlas, _positions, _index16, _index32, _words, _surfaces, _pictures, _sampler, _copy]:
		if r.is_valid():
			_rd.free_rid(r)


## Not at once: the camera has not moved yet, and everything would seem too far away. _process comes after it, before the picture.
func _on_shifted(_d: Vector3) -> void:
	_in = 0.0


func _forget() -> void:
	for e: Array in _meshes.values() + _ground.values():
		if not e.is_empty():
			_rd.free_rid(e[0])
	_meshes.clear()
	_wanted.clear()
	_ground.clear()
	_picture_of.clear()
	_ground_layers = ""
	_used = {"v": 0, "w": 0, "i16": 0, "i32": 0, "s": 0, "p": 32}
	_full = false


func _process(dt: float) -> void:
	_sky_in -= dt
	if effect:
		if daylight.changed_at != _sky_seen:
			_sky_seen = daylight.changed_at
			effect.drawn = 0
		# the engine takes some frames to draw its reflected sky anew; reading it back is slow, so not all the time
		if _sky_seen != effect.sky_of and _sky_in <= 0.0 and (effect.drawn > 8 or effect.sky and daylight.time_speed > 0.0):
			_sky_in = 3.0
			_bake_sky()
	_in -= dt
	if _in <= 0.0:
		_in = EVERY
		_build()
		return
	# new meshes, the nearest first; they are drawn from the next _build on
	var until := Time.get_ticks_usec() + int(MS_A_FRAME * 1000.0)
	while not _wanted.is_empty() and not _full:
		var m: Mesh = _wanted.pop_back()
		if not _meshes.has(m):
			_meshes[m] = _add_mesh(m)
		if Time.get_ticks_usec() > until:
			break


## The sky as the engine mirrors it, as sharp as that is: the shader exchanges this light for that of what stands in front.
func _bake_sky() -> void:
	var img := RenderingServer.environment_bake_panorama(daylight.env.get_rid(), false, Vector2i(512, 256))
	if img == null or img.is_empty():
		return
	_sky = ImageTexture.create_from_image(img)
	effect.sky = _sky
	effect.sky_of = daylight.changed_at


# ---------------------------------------------------------------- what is near
func _build() -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var eye := cam.global_position
	if _full:
		_forget()
	var t0 := Time.get_ticks_usec()
	for k: String in _tiles.keys():
		if not is_instance_valid(_tiles[k].node) or world.loaded.get(k) != _tiles[k].node:
			_tiles.erase(k)
	for k: String in _ground.keys():
		if not world.loaded.has(k):
			_rd.free_rid(_ground[k][0])
			_ground.erase(k)
	var out: Array[RDAccelerationStructureInstance] = []
	var late := false
	var new := {}                        # Mesh -> distance
	for k: String in world.loaded:
		var n: Node3D = world.loaded[k]
		var kind: String = n.get_meta("job").kind
		if kind != "objects" and kind != "ground" or _box(n.position, eye) > RADIUS:
			continue
		if kind == "ground":
			if not _ground.has(k):
				if late:
					continue
				var e := _add_ground(n)
				if e.is_empty():
					continue
				_ground[k] = e
			_put(out, _ground[k], Transform3D(Basis(), n.position))
			late = late or Time.get_ticks_usec() - t0 > MS_A_FRAME * 1000.0
			continue
		if not _tiles.has(k):
			if late:
				continue
			_tiles[k] = {"node": n, "list": _things(n)}
		for a: Array in _tiles[k].list:
			var at: Vector3 = n.position + a[2]
			if at.distance_to(eye) - a[3] > RADIUS:
				continue
			if not _meshes.has(a[0]):
				var d: float = at.distance_to(eye) - a[3]
				if d < new.get(a[0], INF):
					new[a[0]] = d
				continue
			var e: Array = _meshes[a[0]]
			if e.is_empty():
				continue
			if a[4] == null:
				_put(out, e, Transform3D(a[1].basis, n.position + a[1].origin))
			else:
				_put_many(out, e, n.position + a[1].origin, a[4], eye)
	_wanted = new.keys()
	_wanted.sort_custom(func(a: Mesh, b: Mesh) -> bool: return new[a] > new[b])
	if out.is_empty():
		_ready_to_trace(false)
		return
	_rd.tlas_build(_tlas, out)
	_ready_to_trace(true)
	stats = {"meshes": _meshes.size(), "instances": out.size(), "surfaces": _used.s, "vertices": _used.v}
	if late:
		_in = 0.0                        # more ground is waiting: go on in the next frame


func _ready_to_trace(yes: bool) -> void:
	for e: CompositorEffect in [effect, occlusion]:
		if e:
			e.ready_to_trace = yes


static func _box(corner: Vector3, eye: Vector3) -> float:
	var dx := maxf(maxf(corner.x - eye.x, eye.x - corner.x - 384.0), 0.0)
	var dz := maxf(maxf(eye.z - corner.z, corner.z - 384.0 - eye.z), 0.0)
	return sqrt(dx * dx + dz * dz)


func _put(out: Array[RDAccelerationStructureInstance], e: Array, xf: Transform3D) -> void:
	if out.size() >= MAX_INSTANCES:
		return
	var i := RDAccelerationStructureInstance.new()
	i.blas = e[0]
	i.id = e[1]
	i.hit_sbt_range = -1                 # rays asked from a compute shader need no hit shaders
	i.transform = xf
	i.flags = RenderingDevice.ACCELERATION_STRUCTURE_INSTANCE_TRIANGLE_FACING_CULL_DISABLE_BIT
	out.append(i)


func _put_many(out: Array[RDAccelerationStructureInstance], e: Array, at: Vector3, xf: PackedFloat32Array, eye: Vector3) -> void:
	for i in range(0, xf.size(), 12):
		if NearSolids.nothing(xf, i / 12):
			continue
		var p := at + Vector3(xf[i + 3], xf[i + 7], xf[i + 11])
		if p.distance_squared_to(eye) < TREES * TREES:
			_put(out, e, Transform3D(Basis(Vector3(xf[i], xf[i + 4], xf[i + 8]), Vector3(xf[i + 1], xf[i + 5], xf[i + 9]),
					Vector3(xf[i + 2], xf[i + 6], xf[i + 10])), p))


## The things of a tile's node: [mesh, transform, middle, radius, transforms of the repeated ones or null].
func _things(n: Node3D) -> Array:
	var out := []
	for c in n.get_children():
		if c is InstanceChunk:
			# of the detail levels the one drawn at 60 m, but nothing that is only drawn near (grass)
			if c.is_in_group("g_cover") or c.lod.x > 60.0 or c.lod.y > 0.0 and c.lod.y <= 60.0:
				continue
			out.append([c.mesh, c.transform, c.position, c.half + 20.0, c.xf])
		elif c is MeshInstance3D and c.mesh and c.visibility_range_begin <= 0.0 and not c.has_meta("cells"):
			var b: AABB = c.transform * c.mesh.get_aabb()
			out.append([c.mesh, c.transform, b.get_center(), b.size.length() * 0.5, null])
	return out


# ---------------------------------------------------------------- copies on the graphics card
func _room(what: String, n: int, most: int) -> int:
	var at: int = _used[what]
	if at + n > most:
		_full = true
		return -1
	_used[what] = at + n
	return at


func _add_mesh(mesh: Mesh) -> Array:
	if not mesh is ArrayMesh:
		return []
	var geo: Array[RDAccelerationStructureGeometry] = []
	var table := PackedByteArray()
	var rid := mesh.get_rid()
	var many: Array = mesh.get_meta("parts", [])       # surfaces of many materials (tools/build_pack.gd)
	for i in mesh.get_surface_count():
		var mat := mesh.surface_get_material(i) as ShaderMaterial
		if mat == null or mat.shader == null or not "world_" in mat.shader.resource_path or "blend" in mat.shader.resource_path:
			continue                           # paint on the road and water are not traced
		var verts: int = mesh.surface_get_array_len(i)
		var count: int = mesh.surface_get_array_index_len(i)
		var fmt: int = mesh.surface_get_format(i)
		if count == 0 or fmt & RenderingServer.ARRAY_FLAG_COMPRESS_ATTRIBUTES:
			continue
		var stride := RenderingServer.mesh_surface_get_format_attribute_stride(fmt, verts)
		var wide := verts > 65535
		var v := _room("v", verts, POSITIONS)
		var w := _room("w", verts * stride / 4, WORDS)
		var x := _room("i32", count, INDICES) if wide else _room("i16", count + count % 2, INDICES)
		if v < 0 or w < 0 or x < 0 or _used.s + geo.size() >= MAX_SURFACES:
			_full = true
			return []
		_rd.buffer_copy(RenderingServer.mesh_surface_get_vertex_buffer_rd_rid(rid, i), _positions, 0, v * 12, verts * 12)
		if stride > 0:
			_rd.buffer_copy(RenderingServer.mesh_surface_get_attribute_buffer_rd_rid(rid, i), _words, 0, w * 4, verts * stride)
		_rd.buffer_copy(RenderingServer.mesh_surface_get_index_buffer_rd_rid(rid, i), _index32 if wide else _index16, 0,
				x * (4 if wide else 2), count * (4 if wide else 2))
		var cutout := "scissor" in mat.shader.resource_path
		geo.append(_geometry(v, verts, x, count, wide, not cutout))
		var flags := 1 if wide else 0
		if mat.get_shader_parameter("vertex_colour") and fmt & Mesh.ARRAY_FORMAT_COLOR:
			flags |= 2
		if i < many.size() and not many[i].is_empty():
			var numbers: PackedFloat32Array = (mat.get_shader_parameter("table") as Texture2D).get_meta("numbers")
			geo.pop_back()
			for q in range(0, many[i].size(), 3):
				var k: int = many[i][q] * 20
				if _used.s + geo.size() >= MAX_SURFACES:
					_full = true
					return []
				geo.append(_geometry(v, verts, x + many[i][q + 1], many[i][q + 2], wide, not cutout))
				var f := (1 if wide else 0) | (16 if fmt & Mesh.ARRAY_FORMAT_TEX_UV else 0) | (8 if numbers[k + 16] > 0.0 else 0) \
						| (2 if numbers[k + 14] > 0.5 and fmt & Mesh.ARRAY_FORMAT_COLOR else 0)
				table.append_array(_surface(v, w, stride / 4,
						RenderingServer.mesh_surface_get_format_offset(fmt, verts, Mesh.ARRAY_TEX_UV) / 4 if f & 16 else 0, x + many[i][q + 1], f,
						_picture_at(mat, int(numbers[k + 8])), numbers[k + 6] if cutout else 0.0,
						Color(numbers[k], numbers[k + 1], numbers[k + 2], numbers[k + 3]).linear_to_srgb(), Vector2(numbers[k + 12], numbers[k + 13])))
			continue
		var glow: Variant = mat.get_shader_parameter("glow")
		if glow is Color and glow.r > 0.0:
			flags |= 8
		var uv := 0
		if fmt & Mesh.ARRAY_FORMAT_TEX_UV:
			flags |= 16
			uv = RenderingServer.mesh_surface_get_format_offset(fmt, verts, Mesh.ARRAY_TEX_UV) / 4
		var tex: Variant = mat.get_shader_parameter("albedo_tex")
		var tint: Variant = mat.get_shader_parameter("tint")
		var cut: Variant = mat.get_shader_parameter("cutoff")
		var scale: Variant = mat.get_shader_parameter("uv_scale")
		table.append_array(_surface(v, w, stride / 4, uv, x, flags, _picture(tex) if tex is Texture2D else 65535,
				(cut if cut != null else 0.5) if cutout else 0.0, tint if tint != null else Color.WHITE,
				scale if scale != null else Vector2.ONE))
	return _structure(geo, table)


func _geometry(v: int, verts: int, x: int, count: int, wide: bool, opaque: bool) -> RDAccelerationStructureGeometry:
	var g := RDAccelerationStructureGeometry.new()
	g.vertex_buffer = _positions
	g.vertex_format = RenderingDevice.DATA_FORMAT_R32G32B32_SFLOAT
	g.vertex_stride = 12
	g.vertex_offset = v * 12
	g.vertex_count = verts
	g.index_buffer = _index32 if wide else _index16
	g.index_offset = x * (4 if wide else 2)
	g.index_count = count
	g.flags = RenderingDevice.ACCELERATION_STRUCTURE_GEOMETRY_OPAQUE_BIT if opaque else 0
	return g


## 64 bytes, as `Surface` in the shader.
static func _surface(v: int, w: int, stride: int, uv: int, x: int, flags: int, picture: int, cutoff: float, tint: Color,
		scale: Vector2) -> PackedByteArray:
	var t := tint.srgb_to_linear()
	return PackedInt32Array([v, w, stride, uv, x, flags, picture]).to_byte_array() \
			+ PackedFloat32Array([cutoff, t.r, t.g, t.b, t.a, scale.x, scale.y, 0.0, 0.0]).to_byte_array()


func _structure(geo: Array[RDAccelerationStructureGeometry], table: PackedByteArray) -> Array:
	if geo.is_empty():
		return []
	var first := _room("s", geo.size(), MAX_SURFACES)
	_rd.buffer_update(_surfaces, first * 64, table.size(), table)
	var blas := _rd.blas_create(geo, RenderingDevice.ACCELERATION_STRUCTURE_PREFER_FAST_TRACE_BIT)
	_rd.blas_build(blas)
	return [blas, first]


## The same for a picture that lies at `place` (the table of materials, godot/FORMAT.md).
func _picture_at(mat: ShaderMaterial, place: int) -> int:
	if place < 0:
		return 65535
	if place >= 2000:
		var own: Variant = mat.get_shader_parameter("albedo_tex")
		return _picture(own) if own is Texture2D else 65535
	var from: TextureLayered = mat.get_shader_parameter("albedo_small" if place < 1000 else "albedo_big")
	var key := [from, place]
	if not _picture_of.has(key):
		var layer := 65535
		if _used.p < PICTURES:
			layer = _used.p
			_used.p += 1
			var all := RenderingServer.texture_get_rd_texture(from.get_rid(), true)
			var one := _rd.texture_create_shared_from_slice(RDTextureView.new(), all, place % 1000, 0, _rd.texture_get_format(all).mipmaps)
			_copy_picture(one, layer, from.get_width())
			_rd.free_rid(one)
		_picture_of[key] = layer
	return _picture_of[key]


## The layer that holds a small copy of `tex`.
func _picture(tex: Texture2D) -> int:
	if _picture_of.has(tex):
		return _picture_of[tex]
	var layer := 65535
	if _used.p < PICTURES:
		layer = _used.p
		_used.p += 1
		_copy_picture(RenderingServer.texture_get_rd_texture(tex.get_rid(), true), layer, maxi(tex.get_width(), tex.get_height()))
	_picture_of[tex] = layer
	return layer


func _copy_picture(from: RID, layer: int, size: int) -> void:
	var a := RDUniform.new()
	a.uniform_type = RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE
	a.binding = 0
	a.add_id(_sampler)
	a.add_id(from)
	var b := RDUniform.new()
	b.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE
	b.binding = 1
	b.add_id(_pictures)
	var set_ := _rd.uniform_set_create([a, b], _copy, 0)
	var push := PackedInt32Array([layer, SIDE]).to_byte_array() \
			+ PackedFloat32Array([maxf(log(float(size) / SIDE) / log(2.0), 0.0), 0.0]).to_byte_array()
	var l := _rd.compute_list_begin()
	_rd.compute_list_bind_compute_pipeline(l, _copy_pipe)
	_rd.compute_list_bind_uniform_set(l, set_, 0)
	_rd.compute_list_set_push_constant(l, push, push.size())
	_rd.compute_list_dispatch(l, SIDE / 8, SIDE / 8, 1)
	_rd.compute_list_end()
	_rd.free_rid(set_)


## The ground of a tile, a vertex every 6 m, with the number of its layer as colour.
func _add_ground(n: Node3D) -> Array:
	const STEP := 4
	const SIDE_V := 65
	var d: TerrainTileData = n.get_meta("terrain", null)
	if d == null or d.has_holes:
		return []
	_ground_pictures(n.get_meta("job").zone)
	var pos := PackedFloat32Array()
	pos.resize(SIDE_V * SIDE_V * 3)
	var col := PackedByteArray()
	col.resize(SIDE_V * SIDE_V * 4)
	var lay := d.layers.get_data()
	var k := 0
	for j in SIDE_V:
		for i in SIDE_V:
			pos[k * 3] = i * STEP * 1.5
			pos[k * 3 + 1] = d.heights[j * STEP * 257 + i * STEP] - 0.25      # below the roads that lie on it
			pos[k * 3 + 2] = -j * STEP * 1.5
			col[k * 4] = mini(lay[(mini(j * STEP + 2, 255) + 1) * 258 + mini(i * STEP + 2, 255) + 1], 31)
			k += 1
	var idx := PackedByteArray()
	idx.resize((SIDE_V - 1) * (SIDE_V - 1) * 12)
	k = 0
	for j in SIDE_V - 1:
		for i in SIDE_V - 1:
			var a := j * SIDE_V + i
			for q: int in [a, a + SIDE_V, a + SIDE_V + 1, a, a + SIDE_V + 1, a + 1]:
				idx.encode_u16(k, q)
				k += 2
	var v := _room("v", SIDE_V * SIDE_V, POSITIONS)
	var w := _room("w", SIDE_V * SIDE_V, WORDS)
	var x := _room("i16", idx.size() / 2, INDICES)
	if v < 0 or w < 0 or x < 0:
		return []
	_rd.buffer_update(_positions, v * 12, pos.size() * 4, pos.to_byte_array())
	_rd.buffer_update(_words, w * 4, col.size(), col)
	_rd.buffer_update(_index16, x * 2, idx.size(), idx)
	return _structure([_geometry(v, SIDE_V * SIDE_V, x, idx.size() / 2, false, true)],
			_surface(v, w, 1, 0, x, 4, 65535, 0.0, Color.WHITE, Vector2.ONE))


## The first 32 layers of the pictures are the ground's.
func _ground_pictures(zone: String) -> void:
	if _ground_layers != "" or not world._shaders.has(zone):
		return
	_ground_layers = zone
	var par: Dictionary = world._shaders[zone]
	var arr: Texture2DArray = par.albedo
	var from := RenderingServer.texture_get_rd_texture(arr.get_rid(), true)
	for i in mini(arr.get_layers(), 32):
		var one := _rd.texture_create_shared_from_slice(RDTextureView.new(), from, i, 0, 1)
		_copy_picture(one, i, SIDE)
		_rd.free_rid(one)
	_repeats = par.layer_repeat
	for e: CompositorEffect in [effect, occlusion]:
		if e:
			e.repeats = _repeats
