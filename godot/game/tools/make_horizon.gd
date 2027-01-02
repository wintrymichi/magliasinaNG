extends SceneTree
## Writes world/horizon.bin (see world/horizon.gd) out of the far ground of a far.pck:
##   godot --headless --path godot/game --script res://tools/make_horizon.gd -- <far.pck>
## To be made again when the base of Ticino gets other mountains.

const DIR := "res://zones/far/mesh"


func _init() -> void:
	_make()
	quit()


func _make() -> void:
	ProjectSettings.load_resource_pack(OS.get_cmdline_user_args()[0])
	var file := load("res://world/mesh_file.gd")
	var cells := {}                                   # level 2: 4 x 4 tiles, a height every 48 m
	var lo := Vector2i(1 << 30, 1 << 30)
	var hi := -lo
	for f in DirAccess.get_files_at(DIR):
		if f.begins_with("far.ground.2."):
			var c := Vector2i(int(f.split(".")[3].get_slice("_", 0)), int(f.split(".")[3].get_slice("_", 1)))
			cells[c] = f
			lo = lo.min(c)
			hi = hi.max(c)
	var w := (hi.x - lo.x + 1) * 16
	var h := (hi.y - lo.y + 1) * 16
	var out := PackedInt32Array()
	out.resize(w * h)
	for c: Vector2i in cells:
		var v: PackedVector3Array = file.read(DIR.path_join(cells[c]))[0][0]
		for p in v:
			# the highest within 48 m: a crest must not fall between two numbers. The skirts under the edges are lower anyway
			var x := (c.x - lo.x) * 16 + p.x / 96.0
			var y := (c.y - lo.y) * 16 - p.z / 96.0
			for i in [floori(x), ceili(x)]:
				for j in [floori(y), ceili(y)]:
					if i >= 0 and j >= 0 and i < w and j < h:
						out[j * w + i] = maxi(out[j * w + i], int(p.y * 10.0))
	var b := PackedByteArray()
	b.resize(w * h * 2)
	for i in out.size():
		b.encode_u16(i * 2, clampi(out[i], 0, 65535))
	var f := FileAccess.open("res://world/horizon.bin", FileAccess.WRITE)
	for n: int in [lo.x * 4, lo.y * 4, w, h]:
		f.store_32(n & 0xFFFFFFFF)
	f.store_buffer(b.compress(FileAccess.COMPRESSION_ZSTD))
	print("%d x %d heights, highest %.0f m, %d KB" % [w, h, Array(out).max() / 10.0, f.get_position() / 1024])
