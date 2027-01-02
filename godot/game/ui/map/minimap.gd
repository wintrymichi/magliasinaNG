class_name MiniMap
extends CanvasLayer
## The map at the bottom left while driving: a piece of the same sheet, turned to where the car looks, with the name of the road under it.

const SIZE := Vector2(300, 212)
const EDGE := 28.0                       ## px from the corner of the screen
const STRIP := 32.0                      ## px, the name of the road
const CAR_AT := Vector2(0.5, 0.64)       ## of SIZE: more of what comes than of what was
const TOWN := 2500.0                     ## m, how far a village may be whose name stands there on a road without one
const LOOK_S := 0.35                     ## s between two looks for the road's name

var game: Game
var _map := TicinoMap.one()
var _root := Control.new()
var _paper := Control.new()
var _sheet := Control.new()
var _marks := Control.new()
var _m := 2.2                            # metres a pixel
var _mid := Vector2.INF
var _turn := 0.0
var _name := ""
var _name_w := 0.0
var _look_in := 0.0
var _task := -1                          # the worker that looks for the road
var _found := {}
var _town := ""                          # the village near it
var _by_town := false                    # the name that stands there is the village's
var _reach := 0.0


func _init(the_game: Game) -> void:
	game = the_game
	layer = 4


func _ready() -> void:
	add_child(_root)
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for c: Control in [_paper, _sheet]:
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
		c.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
		_root.add_child(c)
	for c: Array in [[_paper, SIZE.y + STRIP, 0.0], [_sheet, SIZE.y + STRIP, STRIP]]:
		c[0].offset_left = EDGE
		c[0].offset_right = EDGE + SIZE.x
		c[0].offset_top = -EDGE - c[1]
		c[0].offset_bottom = -EDGE - c[2]
	_paper.draw.connect(_draw_paper)
	_sheet.clip_contents = true
	_sheet.draw.connect(_draw_sheet)
	_marks.size = SIZE
	_marks.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_marks.draw.connect(_draw_marks)
	_sheet.add_child(_marks)
	_reach = maxf((SIZE * CAR_AT).length(), (SIZE * (Vector2.ONE - CAR_AT)).length())


## How much of the corner it takes, for what else wants to stand there.
func height() -> float:
	return SIZE.y + STRIP + 14.0 if visible else 0.0


func update(at: Transform3D, speed: float, dt: float) -> void:
	visible = Settings.get_option("minimap") == 1 and not game.menu.visible and not game.free.on and not game.loading.visible
	if not visible:
		return
	_map.tiles.tick()
	var p := MapRoads.from_scene(at.origin)
	var f := -at.basis.z
	var turn := atan2(f.x, -f.z)             # 0 to the north, to the right positive
	# twice the view on the motorway; in the jet far more
	var want := clampf(1.9 + speed * 0.055, 1.9, 4.2) if not game.jet.on else clampf(speed * 0.1, 6.0, 22.0)
	_m = lerpf(_m, want, 1.0 - exp(-dt * 0.9))
	if Vector2(f.x, f.z).length() > 0.3:      # on its roof or straight up it has no direction
		_turn = lerp_angle(_turn, turn, 1.0 - exp(-dt * 9.0)) if _mid != Vector2.INF and _mid.distance_to(p) < 200.0 else turn
	_mid = p
	# night: paper that glares would be the brightest thing in the picture
	_root.modulate = Color.WHITE.lerp(Color(0.50, 0.49, 0.47), game.daylight.night)
	_sheet.queue_redraw()
	_marks.queue_redraw()
	_look_in -= dt
	if _look_in < 0.0 and _task < 0 and _map.roads.ready():
		_look_in = LOOK_S
		_task = WorkerThreadPool.add_task(_look.bind(p, at.origin.y, Vector2(f.x, -f.z)), true, "name of the road")
	elif _task >= 0 and WorkerThreadPool.is_task_completed(_task):
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1
		var n: String = _found.get("name", "") if _found.get("dist", INF) < 14.0 and not game.jet.on else ""
		var by_town := n == ""
		if by_town:
			n = _town
		if n != _name or by_town != _by_town:
			_name = n
			_by_town = by_town
			_paper.queue_redraw()


func _exit_tree() -> void:
	if _task >= 0:
		WorkerThreadPool.wait_for_task_completion(_task)


func _look(p: Vector2, high: float, way: Vector2) -> void:
	_found = _map.roads.nearest(p, 30.0, high, way)
	_town = _map.places.town_near(p, TOWN) if _map.places.ready() else ""


func _draw_paper() -> void:
	# far from any name there is no strip for it either
	var r := Rect2(Vector2.ZERO, _paper.size if _name else SIZE)
	_paper.draw_rect(r.grow(5.0), MapStyle.PAPER)
	_paper.draw_rect(r.grow(5.0), MapStyle.INK, false, 1.0)
	_paper.draw_rect(Rect2(Vector2.ZERO, SIZE).grow(1.0), MapStyle.INK, false, 1.5)
	if _name:
		_paper.draw_string(UiTheme.font(500 if _by_town else 700, 82), Vector2(6, SIZE.y + 23), _name, HORIZONTAL_ALIGNMENT_LEFT, SIZE.x - 12, 19,
				MapStyle.SOFT if _by_town else MapStyle.INK)


func _draw_sheet() -> void:
	_sheet.draw_rect(Rect2(Vector2.ZERO, SIZE), MapStyle.PAPER)
	if _mid == Vector2.INF:
		return
	_sheet.draw_set_transform(SIZE * CAR_AT, -_turn, Vector2.ONE / _m)
	var reach := Vector2.ONE * _reach * _m
	if _map.tiles.sharp(_m):
		_map.tiles.draw(_sheet, _mid, reach, _m)
	else:
		MapPage.draw_roads(_sheet, _map.roads, _mid, Rect2(_mid - reach, reach * 2.0), _m)
	_sheet.draw_set_transform(Vector2.ZERO)


func _draw_marks() -> void:
	MapStyle.car(_marks, SIZE * CAR_AT, 0.0, 11.0)
	# north, on the edge where it is
	var c := SIZE * CAR_AT
	var d := Vector2.UP.rotated(-_turn)
	var room := Rect2(Vector2.ZERO, SIZE).grow(-13.0)
	var far := INF
	for i in 2:
		if absf(d[i]) > 1e-4:
			far = minf(far, ((room.end[i] if d[i] > 0.0 else room.position[i]) - c[i]) / d[i])
	var n := c + d * far
	_marks.draw_circle(n, 11.0, MapStyle.PAPER, true, -1.0, true)
	_marks.draw_circle(n, 11.0, MapStyle.INK, false, 1.2, true)
	_marks.draw_string(UiTheme.font(800, 88), n + Vector2(-8, 5.5), "N", HORIZONTAL_ALIGNMENT_CENTER, 16, 15, MapStyle.INK)
