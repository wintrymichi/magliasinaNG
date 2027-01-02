class_name MeshFile
## Reads the arrays of a packaged mesh from its .res file. ArrayMesh.surface_get_arrays() asks the graphics card, and waits
## until it has drawn all it was given: 30 ms on a fast one, a step that is seen. This runs on any thread and touches no
## server. tests/mesh_file_test.gd compares the two.

static var _kept := {}
static var _lock := Mutex.new()

var _b: PackedByteArray
var _o := 0
var _shift := 0                          # what the offsets in the file count that is not in _b
var _names: PackedStringArray = []
var _others: PackedStringArray = []
var _raw := false


## As read(), and kept: for the few models that are used again and again.
static func kept(path: String) -> Array:
	_lock.lock()
	var out: Array = _kept.get(path, [])
	_lock.unlock()
	if out.is_empty():
		out = read(path)
		_lock.lock()
		_kept[path] = out
		_lock.unlock()
	return out


## The arrays of every surface, [] when the file is not as expected.
static func read(path: String) -> Array:
	var f := MeshFile.new()
	f._b = _unpacked(path)
	if FileAccess.get_file_as_bytes(path).slice(0, 4).get_string_from_ascii() == "RSRC":
		f._shift = 4
	return f._mesh() if f._b.size() > 100 else []


## The surfaces as they lie in the file, nothing decoded.
static func raw(path: String) -> Array:
	var f := MeshFile.new()
	f._raw = true
	f._b = _unpacked(path)
	if FileAccess.get_file_as_bytes(path).slice(0, 4).get_string_from_ascii() == "RSRC":
		f._shift = 4
	return f._mesh() if f._b.size() > 100 else []


## The repeated things of a tile's scene file (InstanceChunk), its meshes not loaded: [path of the mesh, place of the chunk, rows], only
## those of the finest level whose mesh's file name matches `names`.
static func chunks(path: String, names: RegEx) -> Array[Array]:
	var f := MeshFile.new()
	f._b = _unpacked(path)
	if FileAccess.get_file_as_bytes(path).slice(0, 4).get_string_from_ascii() == "RSRC":
		f._shift = 4
	return f._chunks(names) if f._b.size() > 100 else ([] as Array[Array])


static func _unpacked(path: String) -> PackedByteArray:
	var raw := FileAccess.get_file_as_bytes(path)
	var magic := raw.slice(0, 4).get_string_from_ascii()
	if magic == "RSRC":
		return raw.slice(4)
	if magic != "RSCC":
		return PackedByteArray()
	var mode := raw.decode_u32(4)
	var block := raw.decode_u32(8)
	var total := raw.decode_u32(12)
	var n := total / block + 1
	var at := 16 + n * 4
	var out := PackedByteArray()
	for i in n:
		var size := raw.decode_u32(16 + i * 4)
		var want := block if i < n - 1 else total % block
		if want > 0:
			out.append_array(raw.slice(at, at + size).decompress(want, mode))
		at += size
	return out


func _u32() -> int:
	_o += 4
	return _b.decode_u32(_o - 4)


func _u64() -> int:
	_o += 8
	return _b.decode_s64(_o - 8)


func _string() -> String:
	var n := _u32()
	_o += n
	return _b.slice(_o - n, _o).get_string_from_utf8()


func _name() -> String:
	var i := _u32()
	if i & 0x80000000:
		var n := i & 0x7fffffff
		_o += n
		return _b.slice(_o - n, _o).get_string_from_utf8()
	return _names[i]


## Goes to the properties of the file's resource. False if it is not a `type`.
func _open(type: String) -> bool:
	_o = 8                                   # endianness, 64 bit reals
	_u32()
	_u32()
	var version := _u32()
	_string()                                # type
	_u64()
	var flags := _u32()
	_u64()                                   # uid
	if flags & 8:
		_string()
	_o += 11 * 4
	for i in _u32():
		_names.append(_string())
	for i in _u32():                         # other files
		_string()
		_others.append(_string())
		if flags & 2:
			_u64()
	var at := 0
	for i in _u32():
		_string()
		at = _u64()                          # the last one is the resource itself
	_o = at - _shift
	return version <= 6 and _string() == type


func _mesh() -> Array:
	if not _open("ArrayMesh"):
		return []
	for i in _u32():
		var key := _name()
		var v: Variant = _value()
		if key == "_surfaces":
			return v if _raw else (v as Array).map(_surface)
	return []


## As SceneState reads it: of each node parent, owner, type, name, instance, its properties (name, value) and groups.
func _chunks(names: RegEx) -> Array[Array]:
	var out: Array[Array] = []
	if not _open("PackedScene"):
		return out
	for i in _u32():
		var key := _name()
		var v: Variant = _value()
		if key != "_bundled":
			continue
		var end := _o
		_o = v.names
		var words := PackedStringArray()
		for w in _u32():
			words.append(_string())
		_o = end
		var mesh_at := words.find("mesh")
		var rows_at := words.find("xf")
		var place_at := words.find("transform")
		var level_at := words.find("metadata/level")
		var n: PackedInt32Array = v.nodes
		var o := 0
		for k: int in v.node_count:
			var own := {}
			for p in n[o + 5]:
				own[n[o + 6 + p * 2] & 0x3fffffff] = v.variants[n[o + 7 + p * 2]]
			o += 6 + n[o + 5] * 2
			o += 1 + n[o]
			if not own.has(rows_at) or not own.get(mesh_at) is int or own.get(level_at, 0) > 0:
				continue
			var mesh := _others[own[mesh_at]]
			if names.search(mesh.get_file()):
				out.append([mesh, (own.get(place_at, Transform3D.IDENTITY) as Transform3D).origin, own[rows_at]])
	return out


func _value() -> Variant:
	var t := _u32()
	match t:
		1:
			return null
		2:
			return _u32() != 0
		3:
			_o += 4
			return _b.decode_s32(_o - 4)
		4:
			_o += 4
			return _b.decode_float(_o - 4)
		5:
			return _string()
		40:
			return _u64()
		41:
			_o += 8
			return _b.decode_double(_o - 8)
		44:
			return _name()
		10:
			_o += 8
			return null
		12:
			_o += 12
			return null
		13, 14, 11, 20, 50:
			_o += 16
			return null
		15:
			_o += 24
			return null
		24:
			match _u32():
				1:
					_string()
					_string()
				2:
					_u32()
				3:
					return _u32()                # a number in _others
			return null
		26:
			var d := {}
			for i in _u32() & 0x7fffffff:
				var k: Variant = _value()
				d[k] = _value()
			return d
		30:
			var a := []
			for i in _u32() & 0x7fffffff:
				a.append(_value())
			return a
		31:
			var n := _u32()
			_o += n
			var out := _b.slice(_o - n, _o)
			_o += (4 - n % 4) % 4
			return out
		17:
			_o += 48
			return Transform3D(Basis.IDENTITY, Vector3(_b.decode_float(_o - 12), _b.decode_float(_o - 8), _b.decode_float(_o - 4)))
		22:
			var n := _u32()
			for i in (n & 0xffff) + (n >> 16 & 0x7fff):
				_name()
			return null
		32, 33:
			var n := _u32() * 4
			_o += n
			var out := _b.slice(_o - n, _o)
			return out.to_int32_array() if t == 32 else out.to_float32_array()
		34:
			# only where it is: the lists of names of a tile's trees are long and nobody asks for them
			var at := _o
			var o := _o + 4
			for i in _b.decode_u32(_o):
				o += 4 + _b.decode_u32(o)
			_o = o
			return at
	push_error("MeshFile: value of type %d at %d" % [t, _o])
	return null


func _surface(s: Dictionary) -> Array:
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	var n: int = s.vertex_count
	var format: int = s.format
	if format & Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES:
		push_error("MeshFile: compressed mesh")
		return []
	var vb: PackedByteArray = s.vertex_data
	a[Mesh.ARRAY_VERTEX] = vb.slice(0, n * 12).to_vector3_array()
	var stride := (4 if format & Mesh.ARRAY_FORMAT_NORMAL else 0) + (4 if format & Mesh.ARRAY_FORMAT_TANGENT else 0)
	var at := n * 12
	if format & Mesh.ARRAY_FORMAT_NORMAL:
		var nr := PackedVector3Array()
		nr.resize(n)
		for i in n:
			nr[i] = Vector3.octahedron_decode(Vector2(vb.decode_u16(at + i * stride) / 65535.0, vb.decode_u16(at + i * stride + 2) / 65535.0))
		a[Mesh.ARRAY_NORMAL] = nr
	if format & Mesh.ARRAY_FORMAT_TANGENT:
		var tg := PackedFloat32Array()
		tg.resize(n * 4)
		for i in n:
			# the sign of the binormal is folded into the second number
			var y := vb.decode_u16(at + i * stride + 6) / 65535.0 * 2.0 - 1.0
			var t := Vector3.octahedron_decode(Vector2(vb.decode_u16(at + i * stride + 4) / 65535.0, absf(y)))
			tg[i * 4] = t.x
			tg[i * 4 + 1] = t.y
			tg[i * 4 + 2] = t.z
			tg[i * 4 + 3] = signf(y)
		a[Mesh.ARRAY_TANGENT] = tg
	var ab: PackedByteArray = s.get("attribute_data", PackedByteArray())
	var wide := (4 if format & Mesh.ARRAY_FORMAT_COLOR else 0) + (8 if format & Mesh.ARRAY_FORMAT_TEX_UV else 0) + (8 if format & Mesh.ARRAY_FORMAT_TEX_UV2 else 0)
	var own := format & Mesh.ARRAY_FORMAT_CUSTOM0 != 0
	var bytes := format >> Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT & 7 == Mesh.ARRAY_CUSTOM_RGBA8_UNORM      # the row of the material table
	if own:
		if not bytes and format >> Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT & 7 != Mesh.ARRAY_CUSTOM_RGBA_FLOAT:
			push_error("MeshFile: custom data of another type")
			return []
		wide += 4 if bytes else 16
	var p := 0
	if format & Mesh.ARRAY_FORMAT_COLOR:
		var c := PackedColorArray()
		c.resize(n)
		for i in n:
			c[i] = Color8(ab[i * wide], ab[i * wide + 1], ab[i * wide + 2], ab[i * wide + 3])
		a[Mesh.ARRAY_COLOR] = c
		p += 4
	for k: Array in [[Mesh.ARRAY_FORMAT_TEX_UV, Mesh.ARRAY_TEX_UV], [Mesh.ARRAY_FORMAT_TEX_UV2, Mesh.ARRAY_TEX_UV2]]:
		if format & k[0]:
			var uv := PackedVector2Array()
			uv.resize(n)
			for i in n:
				uv[i] = Vector2(ab.decode_float(i * wide + p), ab.decode_float(i * wide + p + 4))
			a[k[1]] = uv
			p += 8
	if own and bytes:
		var row := PackedInt32Array()
		row.resize(n)
		for i in n:
			row[i] = ab.decode_s32(i * wide + p)
		a[Mesh.ARRAY_CUSTOM0] = row.to_byte_array()
	elif own:
		var cu := PackedFloat32Array()
		cu.resize(n * 4)
		for i in n:
			for k in 4:
				cu[i * 4 + k] = ab.decode_float(i * wide + p + k * 4)
		a[Mesh.ARRAY_CUSTOM0] = cu
	var ix := PackedInt32Array()
	if s.has("index_count"):
		var ib: PackedByteArray = s.index_data
		var m: int = s.index_count
		if ib.size() >= m * 4:
			ix = ib.to_int32_array()
		else:
			ix.resize(m)
			for i in m:
				ix[i] = ib.decode_u16(i * 2)
	else:
		ix = PackedInt32Array(range(n))
	a[Mesh.ARRAY_INDEX] = ix
	return a


## The flags that add_surface_from_arrays() needs for the own numbers of the vertices.
static func flags(a: Array) -> int:
	if a[Mesh.ARRAY_CUSTOM0] == null:
		return 0
	return (Mesh.ARRAY_CUSTOM_RGBA8_UNORM if a[Mesh.ARRAY_CUSTOM0] is PackedByteArray else Mesh.ARRAY_CUSTOM_RGBA_FLOAT) << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT


## A surface of many materials (tools/build_pack.gd, `parts`: row, first index, how many, and so on) as one for each, without the
## row: MeshCut keeps it by itself.
static func by_material(a: Array, parts: PackedInt32Array) -> Array[Array]:
	var out: Array[Array] = []
	var all: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	for i in range(0, parts.size(), 3):
		var ix := all.slice(parts[i + 1], parts[i + 1] + parts[i + 2])
		var low := 1 << 30
		var high := -1
		for k in ix:
			low = mini(low, k)
			high = maxi(high, k)
		for k in ix.size():
			ix[k] -= low
		var b := []
		b.resize(Mesh.ARRAY_MAX)
		for j in Mesh.ARRAY_MAX:
			if a[j] == null or j == Mesh.ARRAY_CUSTOM0 or j == Mesh.ARRAY_INDEX:
				continue
			var each: int = a[j].size() / a[Mesh.ARRAY_VERTEX].size()
			b[j] = a[j].slice(low * each, (high + 1) * each)
		b[Mesh.ARRAY_INDEX] = ix
		out.append(b)
	return out
