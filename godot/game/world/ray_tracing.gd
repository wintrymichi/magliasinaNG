class_name RayTracing
extends Node
## Ray tracing: what stands round the camera (houses, walls, roads, ground, trees) is given to the graphics card a second time, as trees that rays can search
## (RayBuilder), for the light that is thrown about (RayLight) and the reflections (ReflectionEffect).
##
## All of it is our own compute shaders, so it runs with Direct3D 12 and on any card of Forward+. Godot 4.8 has functions for the ray tracing units of the card, but only with
## Vulkan, which can lose michi's card (docs/lezioni/godot.md). Everything here happens on the main thread, a few meshes a frame.

const RADIUS := 260.0                    ## m round the camera: how far away things can be mirrored
const TREES := 110.0
const MAX_SURFACES := 16384
const MAX_INSTANCES := 32768
const PICTURES := 384                    ## layers, the ground's 32 included
const SIDE := 256                        ## pixels of a layer
const TRIANGLES := 2_500_000             ## that fit, 128 bytes each
const AT_ONCE := 60_000                  ## triangles of new meshes in a frame
const MS_A_FRAME := 1.5
const EVERY := 0.35
const CUT := 4                           ## a mesh of more than 20 m across comes as 2^CUT pieces
const AGAIN := 90.0                      ## m

var world: TicinoWorld
var daylight: Daylight
var night: NightLights
var effect: ReflectionEffect              ## null: switched off
var light: RayLight                       ## the same
var _parts := {}
var stats := {"meshes": 0, "instances": 0, "surfaces": 0, "vertices": 0}

var _rd: RenderingDevice
var builder: RayBuilder
var _surfaces: RID
var _ground_repeats: RID
var _pictures: RID
var _sampler: RID
var _copy: RID
var _copy_pipe: RID
var _used := {"s": 0, "p": 32}
var _last := []                          # the groups of things the last tree was made of
var _full := false
var _full_at := Vector3.ZERO
var _last_eye := Vector3.ZERO
var _wanted := []                        # meshes to add, the nearest last
var _meshes := {}                        # Mesh -> the root of its tree (-1: nothing to trace)
var _picture_of := {}                    # Texture2D -> layer
var _tiles := {}                         # key of world.loaded -> {node, list}
var _ground := {}                        # key -> root
var _ground_layers := ""
var _in := 0.0
var _sky_in := 0.0
var _sky_seen := -1
var _sky_of := -1                        # Daylight.changed_at of _sky
var _drawn := 0                          # frames since the light changed
var hurry := false                       ## tests and photos: all at once
var _sky: ImageTexture
var _sky_mean := Vector3.ONE * 0.8       # what it gives level ground in the open


static func possible() -> bool:
	return RenderingServer.get_rendering_device() != null


func _level_came(tile: Node3D, _n: MeshInstance3D) -> void:
	_tiles.erase(tile.get_meta("job").key)


## What shaders/rt_trace.glslinc declares, as set 1.
static func trace_uniforms(r: Dictionary) -> Array[RDUniform]:
	const BUF := RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER
	return [ReflectionEffect._uniform(BUF, 0, [r.nodes]), ReflectionEffect._uniform(BUF, 1, [r.tris]), ReflectionEffect._uniform(BUF, 2, [r.tops]),
			ReflectionEffect._uniform(BUF, 3, [r.things]), ReflectionEffect._uniform(BUF, 4, [r.surfaces]),
			ReflectionEffect._uniform(RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE, 5, [r.sampler, r.pictures]),
			ReflectionEffect._uniform(RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER, 6, [r.repeats])]


func _ready() -> void:
	world.levels.came.connect(_level_came)
	_rd = RenderingServer.get_rendering_device()
	builder = RayBuilder.new(_rd, int(Game.option("ray_triangles", str(TRIANGLES))), MAX_INSTANCES)
	_surfaces = _rd.storage_buffer_create(MAX_SURFACES * 48)
	_ground_repeats = _rd.uniform_buffer_create(128)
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
	_parts = {"nodes": builder.nodes, "tris": builder.tris, "tops": builder.tops, "things": builder.things, "surfaces": _surfaces, "pictures": _pictures,
			"sampler": _sampler, "repeats": _ground_repeats}
	WorldOrigin.shifted.connect(_on_shifted)


## What is wanted. After the node is in the scene.
func show_effects(reflections: bool, lights: bool, paths: bool) -> void:
	if reflections and effect == null:
		effect = ReflectionEffect.new()
		effect.setup(_parts)
		daylight.add_effect(effect)
	elif not reflections and effect:
		daylight.remove_effect(effect)
		effect.free_all()
		effect = null
	if lights and light == null:
		light = RayLight.new()
		light.setup(_parts)
		daylight.add_effect(light)
	elif not lights and light:
		daylight.remove_effect(light)
		light.free_all()
		light = null
	if light:
		light.paths = paths
	_sky_in = 0.0
	_sky_seen = -1
	_in = 0.0
	_last = []


func _exit_tree() -> void:
	show_effects(false, false, false)
	_forget()
	builder.free_all()
	for r: RID in [_surfaces, _ground_repeats, _pictures, _sampler, _copy]:
		_rd.free_rid(r)


## Not at once: the camera has not moved yet, and everything would seem too far away. _process comes after it, before the picture.
func _on_shifted(d: Vector3) -> void:
	_in = 0.0
	_last = []
	if light:
		light.moved += d


func _forget() -> void:
	builder.used = 0
	_last = []
	_meshes.clear()
	_wanted.clear()
	_ground.clear()
	_picture_of.clear()
	_ground_layers = ""
	_used = {"s": 0, "p": 32}
	_full = false


func _process(dt: float) -> void:
	_sky_in -= dt
	_drawn += 1
	if daylight.changed_at != _sky_seen:
		_sky_seen = daylight.changed_at
		_drawn = 0
	# the engine takes some frames to draw its reflected sky anew; reading it back is slow, so not all the time
	if _sky_seen != _sky_of and _sky_in <= 0.0 and (_drawn > 8 or _sky and daylight.time_speed > 0.0):
		_sky_in = 3.0
		_bake_sky()
	if light:
		var e := daylight.env
		var c := e.ambient_light_color.srgb_to_linear() * (1.0 - e.ambient_light_sky_contribution) * e.ambient_light_energy
		# By day that colour stands for sunlit ground and walls, which the rays find themselves; the sky then counts in full.
		var day: float = daylight.sky_mat.get_shader_parameter("clear")
		# A level spot in the open gets as much as without rays at any hour: a low sun or a mountain's shade made the road nearly black.
		var part := e.ambient_light_sky_contribution * e.ambient_light_energy
		var plain := Vector3(c.r, c.g, c.b) + _sky_mean * part
		var tint := RayLight.SHADE
		tint.b *= minf(1.0, RayLight.BLUEST * _sky_mean.x * tint.r / maxf(_sky_mean.z * tint.b, 1e-4))      # the sky of the evening is blue enough by itself
		var ours := Vector3(_sky_mean.x * tint.r, _sky_mean.y * tint.g, _sky_mean.z * tint.b)
		const EYE := Vector3(0.2126, 0.7152, 0.0722)
		var gain := RayLight.sky_gain * plain.dot(EYE) / maxf(ours.dot(EYE), 1e-4)
		c *= 1.0 - day
		light.tint = Color.WHITE.lerp(tint, day)
		light.fill = Color(c.r, c.g, c.b, lerpf(part, gain, day))
	_in -= dt
	if _in <= 0.0:
		_in = EVERY
		if light:
			light.lamps = _lamps()
		_build()
		return
	# new meshes, the nearest first; they are seen from the next _build on
	var until := Time.get_ticks_usec() + int(MS_A_FRAME * 1000.0)
	var before := builder.used
	while not _wanted.is_empty() and not _full:
		var m: Mesh = _wanted.pop_back()
		if not _meshes.has(m):
			_meshes[m] = _add_mesh(m)
			_last = []
			if _full:
				_full_at = get_viewport().get_camera_3d().global_position
				print("rays: full at %d triangles, %d surfaces, %d pictures; %d meshes, %d left out" % [builder.used, _used.s, _used.p, _meshes.size(), _wanted.size()])
				_meshes.erase(m)
				_wanted.clear()
		if not hurry and Time.get_ticks_usec() > until or builder.used - before > AT_ONCE * (4 if hurry else 1):
			break


## The street lamps near the camera, for light that the engine's own do not give: [place, reach, colour, 0].
func _lamps() -> PackedFloat32Array:
	var out := PackedFloat32Array()
	var cam := get_viewport().get_camera_3d()
	if cam == null or not night.on:
		return out
	var near := []
	for k: String in world.loaded:
		var n: Node3D = world.loaded[k]
		if not n.has_meta("lights") or _box(n.position, cam.global_position) > 120.0:
			continue
		var a: PackedFloat32Array = n.get_meta("lights")
		for i in range(0, a.size(), 7):
			if a[i + 6] < NightLights.SIGN_RANGE:
				continue
			var p := n.position + Vector3(a[i], a[i + 1] - 0.3, a[i + 2])
			near.append([p.distance_squared_to(cam.global_position), p, NightLights.tint(a, i), a[i + 6]])
	near.sort_custom(func(x: Array, y: Array) -> bool: return x[0] < y[0])
	for l: Array in near.slice(0, RayLight.MAX_LAMPS):
		var c: Color = l[2].srgb_to_linear() * NightLights.LAMP_POWER
		out.append_array([l[1].x, l[1].y, l[1].z, l[3], c.r, c.g, c.b, 0.0])
	return out


## True when everything near is known to the rays.
func done() -> bool:
	return not _last.is_empty() and _wanted.is_empty()


## The sky as the engine mirrors it: what a ray sees that meets nothing.
func _bake_sky() -> void:
	var img := RenderingServer.environment_bake_panorama(daylight.env.get_rid(), false, Vector2i(512, 256))
	if img == null or img.is_empty():
		_sky_in = 0.2                    # the engine has not drawn this sky yet
		return
	_sky = ImageTexture.create_from_image(img)
	_sky_mean = Vector3.ZERO
	var all_ := 0.0
	for y in range(0, 128, 8):
		for x in range(4, 512, 16):
			var a_ := (y + 4.5) / 256.0 * PI
			var q := img.get_pixel(x, y + 4)
			var w_ := cos(a_) * sin(a_)
			_sky_mean += Vector3(minf(q.r, 2.5), minf(q.g, 2.5), minf(q.b, 2.5)) * w_
			all_ += w_
	_sky_mean /= all_
	if OS.is_debug_build() and hurry:
		print("rays: the sky gives level ground %s, sun %s" % [_sky_mean, daylight._light.sun])
	_sky_of = daylight.changed_at
	for e: CompositorEffect in [effect, light]:
		if e:
			e.sky = _sky


# ---------------------------------------------------------------- what is near
func _build() -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var eye := cam.global_position
	# no room for more: what is nearest is in it (they came in that order). Begun anew only once the camera is elsewhere, or it would never end
	if _full and eye.distance_to(_full_at) > AGAIN:
		_forget()
	var t0 := Time.get_ticks_usec()
	for k: String in _tiles.keys():
		if not is_instance_valid(_tiles[k].node) or world.loaded.get(k) != _tiles[k].node:
			_tiles.erase(k)
	for k: String in _ground.keys():
		if not world.loaded.has(k):
			_ground.erase(k)
	var late := false
	var new := {}                        # Mesh -> distance
	var what := []                       # the tree is only made anew when this has changed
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
				if e < 0:
					continue
				_ground[k] = e
				late = Time.get_ticks_usec() - t0 > MS_A_FRAME * 1000.0 and not hurry
			what.append([n.position, _ground[k], null, null, CUT])
			continue
		if not _tiles.has(k):
			if late:
				continue
			_tiles[k] = {"node": n, "list": _things(n)}
			late = Time.get_ticks_usec() - t0 > MS_A_FRAME * 1000.0 and not hurry
		for a: Array in _tiles[k].list:
			var at: Vector3 = n.position + a[2]
			var far: float = at.distance_to(eye) - a[3]
			if far > (RADIUS if a[4] == null else TREES):
				continue
			if not _meshes.has(a[0]):
				if far < new.get(a[0], INF):
					new[a[0]] = far
				continue
			if _meshes[a[0]] >= 0:
				what.append([n.position, _meshes[a[0]], a[1], a[4], CUT if a[3] > 10.0 else 0])
	_wanted = [] if _full else new.keys()
	_wanted.sort_custom(func(a: Mesh, b: Mesh) -> bool: return new[a] > new[b])
	if OS.is_debug_build() and hurry and not new.is_empty():
		_count(new)
	if late:
		_in = 0.0                        # more is waiting: go on in the next frame
	if what.is_empty():
		_last = []                       # or the same list after a jump to the same place counts as known, and the rays stay off
		_ready_to_trace(false)
		return
	if what.size() == _last.size() and eye.distance_to(_last_eye) < 12.0 and what.hash() == _last.hash():
		return
	_last = what
	_last_eye = eye
	var places := PackedFloat32Array()
	var roots := PackedInt32Array()
	var groups := []
	var pieces := 0
	for w: Array in what:
		var n := 1
		if w[3] == null:
			var xf: Transform3D = w[2] if w[2] != null else Transform3D.IDENTITY
			places.append_array([xf.basis.x.x, xf.basis.y.x, xf.basis.z.x, xf.origin.x, xf.basis.x.y, xf.basis.y.y, xf.basis.z.y, xf.origin.y,
					xf.basis.x.z, xf.basis.y.z, xf.basis.z.z, xf.origin.z])
			roots.append(w[1])
			if not groups.is_empty() and groups[-1][3] > 1e8 and groups[-1][0] == w[0] and groups[-1][4] == w[4]:
				groups[-1][2] += 1
			else:
				groups.append([w[0], roots.size() - 1, 1, 1e9, w[4]])
			pieces += 1 << (w[4] as int)
		else:
			n = w[3].size() / 12
			if pieces + n > MAX_INSTANCES:
				continue
			groups.append([w[0] + (w[2] as Transform3D).origin, roots.size(), n, TREES, 0])
			pieces += n
			places.append_array(w[3])
			var r := PackedInt32Array()
			r.resize(n)
			r.fill(w[1])
			roots.append_array(r)
		if pieces >= MAX_INSTANCES - 16:
			break
	builder.all_things(places, roots, groups, eye, RADIUS + 200.0)
	_ready_to_trace(true)
	stats = {"meshes": _meshes.size(), "things": roots.size(), "pieces": pieces, "groups": groups.size(), "surfaces": _used.s, "triangles": builder.used, "pictures": _used.p,
			"ms": (Time.get_ticks_usec() - t0) / 1000.0}


## For tests: what the missing meshes would need, by distance.
func _count(new: Dictionary) -> void:
	var by := PackedInt32Array([0, 0, 0, 0, 0, 0])
	var top := []
	for m: Mesh in new:
		var n := 0
		for i in m.get_surface_count():
			n += (m as ArrayMesh).surface_get_array_index_len(i) / 3
		by[clampi(int(maxf(new[m], 0.0) / 50.0), 0, 5)] += n
		top.append([n, m.resource_path.get_file()])
	top.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
	print("rays: %d meshes to add, triangles by 50 m: %s, largest %s" % [new.size(), by, top.slice(0, 8)])


func _ready_to_trace(yes: bool) -> void:
	for e: CompositorEffect in [effect, light]:
		if e:
			e.ready_to_trace = yes


static func _box(corner: Vector3, eye: Vector3) -> float:
	var dx := maxf(maxf(corner.x - eye.x, eye.x - corner.x - 384.0), 0.0)
	var dz := maxf(maxf(eye.z - corner.z, corner.z - 384.0 - eye.z), 0.0)
	return sqrt(dx * dx + dz * dz)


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
	# the trees, by square and model, as the sun sees them
	var cells: Dictionary = n.get_meta("trees", {})
	for at: Vector2i in cells:
		var rows: PackedFloat32Array = cells[at][0]
		var by := {}
		var mid := Vector3.ZERO
		for a in range(0, rows.size(), TreeLibrary.FLOATS):
			var kind := int(rows[a + 13])
			if not by.has(kind):
				by[kind] = PackedFloat32Array()
			by[kind].append_array(rows.slice(a, a + 12))
			mid += Vector3(rows[a + 3], rows[a + 7], rows[a + 11])
		mid /= maxf(rows.size() / TreeLibrary.FLOATS, 1.0)
		for kind: int in by:
			out.append([TreeLibrary.meshes[kind][TreeLibrary.SHADE], Transform3D.IDENTITY, mid, 40.0, by[kind]])
	return out


# ---------------------------------------------------------------- copies on the graphics card
func _add_mesh(mesh: Mesh) -> int:
	if not mesh is ArrayMesh:
		return -1
	var parts := []
	var table := PackedByteArray()
	var rid := mesh.get_rid()
	var many: Array = mesh.get_meta("parts", [])       # surfaces of many materials (tools/build_pack.gd)
	var take := []
	var size := Vector3i.ZERO                          # bytes of corners, words, indices
	for i in mesh.get_surface_count():
		var mat := mesh.surface_get_material(i) as ShaderMaterial
		if mat == null or mat.shader == null or not ("world_" in mat.shader.resource_path or "tree_" in mat.shader.resource_path) or "blend" in mat.shader.resource_path:
			continue                           # paint on the road and water are not traced
		var verts: int = mesh.surface_get_array_len(i)
		var count: int = mesh.surface_get_array_index_len(i)
		var fmt: int = mesh.surface_get_format(i)
		if count == 0 or fmt & RenderingServer.ARRAY_FLAG_COMPRESS_ATTRIBUTES:
			continue
		var stride := RenderingServer.mesh_surface_get_format_attribute_stride(fmt, verts)
		var wide := 4 if verts > 65535 else 2
		take.append([i, mat, verts, count, fmt, stride, wide, size])
		size += Vector3i(verts * 12, verts * stride, (count * wide + 3) / 4 * 4)
	if take.is_empty():
		return -1
	var pos := builder.scratch("positions", size.x)
	var words := builder.scratch("words", size.y)
	var indices := builder.scratch("indices", size.z)
	for t: Array in take:
		var i: int = t[0]
		var mat: ShaderMaterial = t[1]
		var verts: int = t[2]
		var count: int = t[3]
		var fmt: int = t[4]
		var stride: int = t[5]
		var wide: int = t[6]
		var at: Vector3i = t[7]
		_rd.buffer_copy(RenderingServer.mesh_surface_get_vertex_buffer_rd_rid(rid, i), pos, 0, at.x, verts * 12)
		if stride > 0:
			_rd.buffer_copy(RenderingServer.mesh_surface_get_attribute_buffer_rd_rid(rid, i), words, 0, at.y, verts * stride)
		_rd.buffer_copy(RenderingServer.mesh_surface_get_index_buffer_rd_rid(rid, i), indices, 0, at.z, count * wide)
		var path := mat.shader.resource_path
		var cutout := "scissor" in path or "leaves" in path or "far" in path
		var uv := RenderingServer.mesh_surface_get_format_offset(fmt, verts, Mesh.ARRAY_TEX_UV) / 4 if fmt & Mesh.ARRAY_FORMAT_TEX_UV else 255
		var wide_flag := 1 if wide == 4 else 0
		if _used.s + take.size() + (many[i].size() / 3 if i < many.size() else 0) >= MAX_SURFACES:
			_full = true
			return -1
		var rows := mat.get_shader_parameter("table") as Texture2D         # none: the game has given the mesh its own material (PotPlants)
		if i < many.size() and not many[i].is_empty() and rows:
			var numbers: PackedFloat32Array = rows.get_meta("numbers")
			for q in range(0, many[i].size(), 3):
				var k: int = many[i][q] * 20
				var f := (16 if uv != 255 else 0) | (8 if numbers[k + 16] > 0.0 else 0) | (2 if numbers[k + 14] > 0.5 and fmt & Mesh.ARRAY_FORMAT_COLOR else 0)
				parts.append([at.x / 4, at.y / 4, stride / 4, uv, at.z / wide + many[i][q + 1], many[i][q + 2] / 3, _used.s + table.size() / 48, f | wide_flag])
				table.append_array(_surface(f, _picture_at(mat, int(numbers[k + 8])), numbers[k + 6] if cutout else 0.0,
						Color(numbers[k], numbers[k + 1], numbers[k + 2], numbers[k + 3]).linear_to_srgb(), Vector2(numbers[k + 12], numbers[k + 13])))
			continue
		var f := 16 if uv != 255 else 0
		if mat.get_shader_parameter("vertex_colour") and fmt & Mesh.ARRAY_FORMAT_COLOR:
			f |= 2
		var glow: Variant = mat.get_shader_parameter("glow")
		if glow is Color and glow.r > 0.0:
			f |= 8
		var tex: Variant = mat.get_shader_parameter("albedo_tex")
		var tint: Variant = mat.get_shader_parameter("tint")
		var cut: Variant = mat.get_shader_parameter("cutoff")
		var scale: Variant = mat.get_shader_parameter("uv_scale")
		parts.append([at.x / 4, at.y / 4, stride / 4, uv, at.z / wide, count / 3, _used.s + table.size() / 48, f | wide_flag])
		table.append_array(_surface(f, _picture(tex) if tex is Texture2D else 65535, (cut if cut != null else 0.5) if cutout else 0.0,
				tint if tint is Color else Color.WHITE, scale if scale is Vector2 else Vector2.ONE))
	return _tree_of(parts, table, mesh.get_aabb())


func _tree_of(parts: Array, table: PackedByteArray, box: AABB) -> int:
	if parts.is_empty():
		return -1
	var root := builder.mesh(parts, box)
	if root < 0:
		_full = true
		return -1
	_rd.buffer_update(_surfaces, _used.s * 48, table.size(), table)
	_used.s += table.size() / 48
	return root


## 48 bytes, as `Surface` in shaders/rt_trace.glslinc.
static func _surface(flags: int, picture: int, cutoff: float, tint: Color, scale: Vector2) -> PackedByteArray:
	var t := tint.srgb_to_linear()
	return PackedFloat32Array([t.r, t.g, t.b, t.a, scale.x, scale.y, cutoff]).to_byte_array() + PackedInt32Array([picture, flags, 0, 0, 0]).to_byte_array()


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


## The ground of a tile, a vertex every 6 m, with the number of its layer as colour. Its tree's root, -1: none.
func _add_ground(n: Node3D) -> int:
	const STEP := 4
	const SIDE_V := 65
	var d: TerrainTileData = n.get_meta("terrain", null)
	if d == null:
		return -1
	_ground_pictures(n.get_meta("job").zone)
	var pos := PackedFloat32Array()
	pos.resize(SIDE_V * SIDE_V * 3)
	var col := PackedByteArray()
	col.resize(SIDE_V * SIDE_V * 4)
	var lay := d.layers.get_data()
	var heights := d.heights
	var k := 0
	var low := INF
	var top := -INF
	for j in SIDE_V:
		for i in SIDE_V:
			var h := heights[j * STEP * 257 + i * STEP] - 0.25      # below the roads that lie on it
			low = minf(low, h)
			top = maxf(top, h)
			pos[k * 3] = i * STEP * 1.5
			pos[k * 3 + 1] = h
			pos[k * 3 + 2] = -j * STEP * 1.5
			col[k * 4] = mini(lay[(mini(j * STEP + 2, 255) + 1) * 258 + mini(i * STEP + 2, 255) + 1], 31)
			k += 1
	var idx := PackedInt32Array()
	for j in SIDE_V - 1:
		for i in SIDE_V - 1:
			if d.has_holes:
				var hole := false                # a tunnel's mouth: 255 in any of its 4 x 4 squares
				for y in STEP:
					for x in STEP:
						hole = hole or lay[(j * STEP + y + 1) * 258 + i * STEP + x + 1] == 255
				if hole:
					continue
			var a := j * SIDE_V + i
			idx.append_array([a, a + SIDE_V, a + SIDE_V + 1, a, a + SIDE_V + 1, a + 1])
	_rd.buffer_update(builder.scratch("positions", pos.size() * 4), 0, pos.size() * 4, pos.to_byte_array())
	_rd.buffer_update(builder.scratch("words", col.size()), 0, col.size(), col)
	_rd.buffer_update(builder.scratch("indices", idx.size() * 4), 0, idx.size() * 4, idx.to_byte_array())
	return _tree_of([[0, 0, 1, 255, 0, idx.size() / 3, _used.s, 1 | 4]], _surface(4, 65535, 0.0, Color.WHITE, Vector2.ONE),
			AABB(Vector3(0, low, -384), Vector3(384, top - low, 384)))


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
	var rep: PackedFloat32Array = par.layer_repeat.duplicate()
	rep.resize(32)
	_rd.buffer_update(_ground_repeats, 0, 128, rep.to_byte_array())
