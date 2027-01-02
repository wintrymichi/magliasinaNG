class_name SlowWatch
extends Node
## Under 25 pictures a second for 2 s while driving: one line in the log says where the time goes, by itself, at most every 10 s. While
## all is well it only counts the pictures. The parts are those of SlowFrames, which is there only from the first slow second on.

const SLOW_FPS := 25.0
const WINDOW_US := 1000000
const AGAIN_MS := 10000
const KEEP := 20                         # good seconds after which the count goes again: to put it up looks through the whole tree

var game: Game
var lines := 0
var _frames: SlowFrames
var _began := 0
var _pictures := 0
var _steps := 0
var _gpu := 0.0
var _slow := 0                           # slow seconds one after the other
var _good := 0
var _told := -AGAIN_MS


func _init(g: Game) -> void:
	game = g


func _ready() -> void:
	_over()


func _over() -> void:
	_began = Time.get_ticks_usec()
	_pictures = 0
	_gpu = 0.0
	_steps = Engine.get_physics_frames()


func _process(_dt: float) -> void:
	_pictures += 1
	if _frames:
		_gpu += RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid())
	var t := Time.get_ticks_usec() - _began
	if t < WINDOW_US:
		return
	var fps := _pictures * 1e6 / t
	if fps >= SLOW_FPS or game.loading.visible or game.menu.visible or game._moving or not get_window().has_focus() and DisplayServer.get_name() != "headless":
		_slow = 0
		_good += 1
		if _frames and _good >= KEEP:
			_count(false)
		elif _frames:
			_frames.start_over()
		_over()
		return
	_slow += 1
	_good = 0
	if _frames == null:
		_count(true)
		_over()
	elif _slow >= 2 and Time.get_ticks_msec() - _told >= AGAIN_MS:
		_tell(fps)
		_frames.start_over()
		_over()
	elif t > 10 * WINDOW_US:
		_frames.start_over()
		_over()


func _count(yes: bool) -> void:
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), yes)
	if yes:
		_frames = SlowFrames.new(game.world, INF)
		_frames.quiet = true
		add_child(_frames)
	else:
		_frames.queue_free()
		_frames = null


func _tell(fps: float) -> void:
	_told = Time.get_ticks_msec()
	lines += 1
	var car := game.car
	var wrecks := game.traffic.bodies.wrecks.filter(func(w: TrafficBodies.Wreck) -> bool: return not w.body.sleeping).size() if game.traffic and game.traffic.bodies else 0
	var rubble := game.destruction.rubble.live.filter(func(p: Rubble.Piece) -> bool: return not p.body.sleeping).size() if game.destruction.rubble else 0
	print("SLOW: %.0f fps at %d km/h with %s in tile %s; %.1f physics steps a picture; ms a picture: %s; card %.1f ms; card memory %.0f MB (step %d); awake: %d wrecks, %d pieces of rubble; being loaded %d" % [
			fps, roundi(car.linear_velocity.length() * 3.6), car.spec.name, WorldOrigin.tile_at(car.global_position), float(Engine.get_physics_frames() - _steps) / maxi(_pictures, 1),
			_frames.means(), _gpu / maxi(_pictures, 1), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0, game.card_limit.step,
			wrecks, rubble, game.world._jobs.size()])
