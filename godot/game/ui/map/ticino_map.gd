class_name TicinoMap
extends RefCounted
## The printed map, the roads and the addresses, loaded once for the full-screen map, the minimap and the loading screen.

static var _one: TicinoMap

var tiles := MapTiles.new()
var roads := MapRoads.new()
var places := MapPlaces.new()


static func one() -> TicinoMap:
	if _one == null:
		_one = TicinoMap.new()
	return _one


## Begins to load, on a worker thread. `dirs`: the folders of the zones.
func start(dirs: PackedStringArray) -> void:
	WorkerThreadPool.add_task(func() -> void:
		tiles.open(dirs)
		roads.load_file()
		places.load_file(), false, "map of Ticino")


## The sheet round a place as one picture, for the loading screen: `px` large, `m` metres a pixel; null while there is no map.
## `mid` in map metres: MapRoads.from_tile(place.tile, place.p).
static func sheet(mid: Vector2, px: Vector2i, m: float) -> Texture2D:
	if _one == null or _one.tiles.levels.is_empty():
		return null
	var im := _one.tiles.picture(mid, px, m)
	return ImageTexture.create_from_image(im) if im else null


## m of the level's squares -> the national map it is printed from, as it stands in the margin.
static func scale_name(m: float) -> String:
	return {100.0: "1:1 000 000", 40.0: "1:500 000", 20.0: "1:200 000", 10.0: "1:100 000", 5.0: "1:50 000", 2.5: "1:25 000", 1.25: "1:25 000"}.get(m, "")


## LV95, the numbers in the margin of every Swiss map.
static func lv95(p: Vector2) -> Vector2:
	return Vector2(2710830.0 + (p.x - 7230.0) * 1.0001374973, 1094360.0 + (p.y - 4731.0) * 1.0001374973)
