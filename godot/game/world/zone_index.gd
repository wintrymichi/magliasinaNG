class_name ZoneIndex
extends RefCounted
## Which tiles and collision cells the loaded zone packages have.

var zones := {}          # zone name -> manifest
var tiles := {}          # Vector2i -> zone name
var cells := {}          # Vector2i -> zone name
var far := FarView.new()
var spawns: Array[Dictionary] = []


## Mounts every <zone>.pck of the folders, then reads the manifests. Returns the number of zones.
func load_from(dirs: PackedStringArray) -> int:
	for dir in dirs:
		for f in DirAccess.get_files_at(dir) if DirAccess.dir_exists_absolute(dir) else PackedStringArray():
			if f.ends_with(".pck") and not zones.has(f.get_basename()):
				if not ProjectSettings.load_resource_pack(dir.path_join(f)):
					push_error("cannot open the package " + f)
					continue
				if f.begins_with("textures"):          # what the zones share (tools/pack_textures.gd)
					continue
				_add(f.get_basename())
	return zones.size()


func _add(zone: String) -> void:
	var m: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://zones/%s/manifest.json" % zone))
	if m is not Dictionary or m.get("format") != 1.0:
		push_error("package %s: no manifest of format 1" % zone)
		return
	zones[zone] = m
	for k: String in m.tiles:
		tiles[key(k)] = zone
	far.add_zone(zone, m)
	for k: String in m.col:
		cells[key(k.trim_prefix("c_"))] = zone
	for s: Dictionary in m.get("spawns", []):
		spawns.append({"name": s.name, "zone": zone, "tile": Vector2i(int(s.tile[0]), int(s.tile[1])),
				"p": Vector3(s.p[0], s.p[1], s.p[2]), "yaw": float(s.yaw)})


static func key(k: String) -> Vector2i:
	return Vector2i(int(k.get_slice("_", 0)), int(k.get_slice("_", 1)))


func path(zone: String, file: String) -> String:
	return "res://zones/%s/%s" % [zone, file]
