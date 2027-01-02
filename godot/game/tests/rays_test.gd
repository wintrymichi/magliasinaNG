extends Node
## Our own ray tracing, the part without a picture: random triangles in several meshes, some of them at many places, and rays against them; every ray also against
## all triangles in the script. Ends with the number of rays that disagree, which must be 0.
##   godot --path godot/game res://tests/rays_test.tscn


func _ready() -> void:
	for f in ResourceLoader.list_directory("res://shaders"):
		if f.get_extension() == "glsl":
			var file := load("res://shaders/" + f) as RDShaderFile
			if file.base_error != "" or file.get_version_list().is_empty() or file.get_spirv().compile_error_compute != "":
				print("rays: NOT COMPILED %s: %s" % [f, file.base_error])
	var rd := RenderingServer.get_rendering_device()
	var b := RayBuilder.new(rd, 200000, 4096)
	seed(5)
	var meshes := []                       # [root, corners (3 a triangle)]
	for n: int in [1, 2, 3, 300, 1024, 2500]:
		var v := PackedVector3Array()
		for i in n:
			var at := Vector3(randf(), randf(), randf()) * 20.0
			for k in 3:
				v.append(at + Vector3(randf(), randf(), randf()) * (8.0 if n < 10 else 1.5))
		var pos := PackedFloat32Array()
		var box := AABB(v[0], Vector3.ZERO)
		for p in v:
			pos.append_array([p.x, p.y, p.z])
			box = box.expand(p)
		var idx := PackedInt32Array(range(v.size()))
		rd.buffer_update(b.scratch("positions", pos.size() * 4), 0, pos.size() * 4, pos.to_byte_array())
		rd.buffer_update(b.scratch("indices", idx.size() * 4), 0, idx.size() * 4, idx.to_byte_array())
		meshes.append([b.mesh([[0, 0, 0, 255, 0, n, 0, 1]], box), v])
	var places := PackedFloat32Array()
	var groups := []
	var roots := PackedInt32Array()
	var all := []                          # [transform, corners]
	for m: Array in meshes:
		var count := 1 if m[1].size() > 7000 else 7
		groups.append([Vector3(3, 0, -2), places.size() / 12, count, 100.0, groups.size() % 5])
		for i in count:
			roots.append(m[0])
			var xf := Transform3D(Basis.from_euler(Vector3(randf(), randf() * 6.0, 0)).scaled(Vector3.ONE * randf_range(0.5, 1.5)), Vector3(randf_range(-30, 30), randf_range(-5, 5), randf_range(-30, 30)))
			if i == 6:
				xf = Transform3D(Basis.from_scale(Vector3.ZERO), Vector3.ZERO)       # a felled tree
			for r in 3:
				places.append_array([xf.basis.x[r], xf.basis.y[r], xf.basis.z[r], xf.origin[r]])
			var world := Transform3D(xf.basis, xf.origin + Vector3(3, 0, -2))
			if xf.basis.determinant() != 0.0 and world.origin.length() <= 100.0:
				all.append([world, m[1]])
	b.all_things(places, roots, groups, Vector3.ZERO, 200.0)
	const RAYS := 64
	var rays := PackedFloat32Array()
	for i in RAYS:
		var from := Vector3(randf_range(-60, 60), randf_range(-10, 30), randf_range(-60, 60))
		var dir := (Vector3(randf_range(-30, 40), randf_range(0, 15), randf_range(-30, 40)) - from).normalized()
		rays.append_array([from.x, from.y, from.z, 200.0, dir.x, dir.y, dir.z, 0.0])
	var got := probe(rd, b, rays)
	var wrong := 0
	var hits := 0
	var visited := 0.0
	for i in RAYS:
		var from := Vector3(rays[i * 8], rays[i * 8 + 1], rays[i * 8 + 2])
		var dir := Vector3(rays[i * 8 + 4], rays[i * 8 + 5], rays[i * 8 + 6])
		var best := INF
		for a: Array in all:
			var back: Transform3D = a[0].affine_inverse()
			var o := back * from
			var d := back.basis * dir
			var v: PackedVector3Array = a[1]
			for k in range(0, v.size(), 3):
				var at: Variant = Geometry3D.ray_intersects_triangle(o, d, v[k], v[k + 1], v[k + 2])
				if at != null:
					best = minf(best, (a[0] * (at as Vector3)).distance_to(from))
		var t := got[i * 8]
		visited += got[i * 8 + 1]
		hits += int(t >= 0.0)
		if (t < 0.0) != (best == INF) or t >= 0.0 and absf(t - best) > 0.01:
			wrong += 1
			if wrong < 6:
				print("ray %d: the card says %.3f, the script %.3f" % [i, t, best])
	print("rays: %d of %d hit, %.0f nodes a ray, WRONG: %d" % [hits, RAYS, visited / RAYS, wrong])
	b.free_all()
	get_tree().quit(1 if wrong else 0)


## t, nodes, thing, -, colour, normal's height for each ray.
static func probe(rd: RenderingDevice, b: RayBuilder, rays: PackedFloat32Array, surfaces := RID(), pictures := RID(), sampler := RID(), repeats := RID()) -> PackedFloat32Array:
	const BUF := RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER
	var own: Array[RID] = []
	if not surfaces.is_valid():
		var none := PackedFloat32Array([1, 1, 1, 1, 1, 1, 0]).to_byte_array() + PackedInt32Array([65535, 0, 0, 0, 0]).to_byte_array()
		surfaces = rd.storage_buffer_create(48, none)
		var f := RDTextureFormat.new()
		f.texture_type = RenderingDevice.TEXTURE_TYPE_2D_ARRAY
		f.width = 4
		f.height = 4
		f.array_layers = 2
		f.format = RenderingDevice.DATA_FORMAT_R8G8B8A8_UNORM
		f.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT
		pictures = rd.texture_create(f, RDTextureView.new())
		sampler = rd.sampler_create(RDSamplerState.new())
		repeats = rd.uniform_buffer_create(128)
		own = [surfaces, pictures, sampler, repeats]
	var s := rd.shader_create_from_spirv((load("res://shaders/rt_probe.glsl") as RDShaderFile).get_spirv())
	var pipe := rd.compute_pipeline_create(s)
	var n := rays.size() / 8
	var from := rd.storage_buffer_create(rays.size() * 4, rays.to_byte_array())
	var to := rd.storage_buffer_create(n * 32)
	var one := rd.uniform_set_create([ReflectionEffect._uniform(BUF, 0, [from]), ReflectionEffect._uniform(BUF, 1, [to])], s, 0)
	var two := rd.uniform_set_create(RayTracing.trace_uniforms({"nodes": b.nodes, "tris": b.tris, "tops": b.tops, "things": b.things, "surfaces": surfaces,
			"pictures": pictures, "sampler": sampler, "repeats": repeats}), s, 1)
	var c := rd.compute_list_begin()
	rd.compute_list_bind_compute_pipeline(c, pipe)
	rd.compute_list_bind_uniform_set(c, one, 0)
	rd.compute_list_bind_uniform_set(c, two, 1)
	var push := PackedInt32Array([n, 0, 0, 0]).to_byte_array()
	rd.compute_list_set_push_constant(c, push, push.size())
	rd.compute_list_dispatch(c, (n + 63) / 64, 1, 1)
	rd.compute_list_end()
	var out := rd.buffer_get_data(to).to_float32_array()
	own.append_array([from, to, s])
	for r in own:
		rd.free_rid(r)
	return out
