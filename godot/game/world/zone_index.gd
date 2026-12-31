class_name ZoneIndex
extends RefCounted
## Which tiles and collision cells the loaded zone packages have.

var zones := {}          # zone name -> manifest
var tiles := {}          # Vector2i -> zone name
var radii := {}          # Vector2i -> [radius of each of the tile's object files]
var cells := {}          # Vector2i -> zone name
var far := FarView.new()
var spawns: Array[Dictionary] = []


## Mounts every .pck of the folders, then reads the zones' manifests. Returns the number of zones. A pack is
## <zone>.pck, <zone>.part1.pck... of a big zone, or textures_0.pck... (tools/pack_textures.gd).
func load_from(dirs: PackedStringArray) -> int:
	var there := {}
	for dir in dirs:
		for f in DirAccess.get_files_at(dir) if DirAccess.dir_exists_absolute(dir) else PackedStringArray():
			if f.ends_with(".pck") and not there.has(f):
				there[f] = ProjectSettings.load_resource_pack(dir.path_join(f))
				if not there[f]:
					push_error("cannot open the package " + f)
	for f: String in there:
		if there[f] and not f.begins_with("textures") and not ".part" in f:
			_add(f.get_basename(), there)
	return zones.size()


func _add(zone: String, there: Dictionary) -> void:
	var m: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://zones/%s/manifest.json" % zone))
	if m is not Dictionary or m.get("format") != 1.0:
		push_error("package %s: no manifest of format 1" % zone)
		return
	for i in range(1, int(m.get("parts", 1))):
		if not there.get("%s.part%d.pck" % [zone, i], false):
			push_error("package %s: part %d is missing" % [zone, i])
			return
	zones[zone] = m
	for k: String in m.tiles:
		tiles[key(k)] = zone
		radii[key(k)] = m.tiles[k].get("radii", {}).keys().map(func(r: String) -> int: return int(r))
	far.add_zone(zone, m)
	for k: String in m.col:
		cells[key(k.trim_prefix("c_"))] = zone
	for s: Dictionary in m.get("spawns", []):
		# the map pipeline gives every zone these four, named after the first zone's places
		if s.name.get_slice("_spawn_", 1) in ["mid", "ligiaun"] or zone != "ti_0_0" and \
				s.name.ends_with("_spawn_magliaso") or zone != "ti_0_0" and s.name.ends_with("_spawn_pura"):
			continue
		spawns.append({"name": s.name, "zone": zone, "tile": Vector2i(int(s.tile[0]), int(s.tile[1])),
				"p": Vector3(s.p[0], s.p[1], s.p[2]), "yaw": float(s.yaw)})


static func key(k: String) -> Vector2i:
	return Vector2i(int(k.get_slice("_", 0)), int(k.get_slice("_", 1)))


func path(zone: String, file: String) -> String:
	return "res://zones/%s/%s" % [zone, file]
