extends SceneTree
## Puts the shared textures of several zones (build_pack.gd --textures-apart) into packs of at most 1.5 GB (GitHub takes 2).
##
##   godot --headless --path godot/game --script res://tools/pack_textures.gd -- <out folder> <textures folder>...

## Files named layer_<which layers.json>_<set>_<number>_<hash>.res are layers: they go into the texture arrays (texture_arrays.gd).

const MAX_BYTES := 1_500_000_000


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() < 2:
		printerr("usage: ... -- <out folder> <textures folder>...")
		quit(2)
		return
	var files := {}
	for d in a.slice(1):
		for f in DirAccess.get_files_at(d):
			if f.get_extension() == "res":
				files[f] = d + "/" + f
	var ok := _arrays(files, a[0])
	if not ok:
		quit(1)
		return
	var names := files.keys()
	names.sort()
	var p: PCKPacker = null
	var n := 0
	var size := 0
	for f: String in names:
		var bytes := FileAccess.open(files[f], FileAccess.READ).get_length()
		if p == null or size + bytes > MAX_BYTES:
			if p != null and p.flush() != OK:
				quit(1)
				return
			p = PCKPacker.new()
			size = 0
			if p.pck_start("%s/textures_%d.pck" % [a[0], n]) != OK:
				quit(1)
				return
			n += 1
		size += bytes
		if p.add_file("res://common/%s/" % ("arrays" if f in arrays else "textures") + f, files[f]) != OK:
			quit(1)
			return
	if p != null and p.flush() != OK:
		quit(1)
		return
	for f: String in arrays:
		DirAccess.remove_absolute(files[f])
	print("%d textures and %d arrays in %d packs" % [names.size() - arrays.size(), arrays.size(), n])
	quit(0)


var arrays := PackedStringArray()


## Takes the layers out of `files` and puts the arrays made of them in.
func _arrays(files: Dictionary, out: String) -> bool:
	var sets := {}
	for f: String in files.keys():
		if not f.begins_with("layer_"):
			continue
		var w := f.split("_")                          # layer, layers.json, set, number, hash
		var into: Dictionary = sets.get_or_add(w[1] + "_" + w[2], {})
		if into.has(int(w[3])):
			printerr("ERROR two pictures for one layer, zones of different times: %s, %s" % [into[int(w[3])].get_file(), f])
			return false
		into[int(w[3])] = files[f]
		files.erase(f)
	for s: String in sets:
		var f := s + ".ctexarray"
		if TextureArrays.write(out + "/" + f, s.get_slice("_", 1), sets[s]) != OK:
			printerr("ERROR ", f)
			return false
		files[f] = out + "/" + f
		arrays.append(f)
	return true
