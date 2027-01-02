class_name Game
extends Node3D
## Puts the map, the car, the camera and the panels together.
##
## Command line (after --): --spawn=<part of the name>  --packages=<folder>  --shot=<png> (one picture, then quits)
## Without a place it opens on the menu; tests, which put this scene inside their own, always start in the car.

var world := TicinoWorld.new()
var car := Car.new()
var body := CarBody.new()
var camera := ChaseCamera.new()
var daylight := Daylight.new()
var weather: Weather
var slow_watch: SlowWatch                ## writes into the log why it is slow
var card_limit: CardLimit                ## keeps it below the memory of the graphics card
var light_field: LightField
var night_lights := NightLights.new()
var _stick_out := false            # the stick of the high beam is pushed
var _held := -1.0                  # s since the gamepad's Y went down, -1: it is up
var _lamp := OmniLight3D.new()       # lights the car at night while it is being chosen in the menu
var solids: NearSolids
var destruction: Destruction
var car_sound: CarSound
var damage: CarDamage
var world_sound: WorldSound
var traffic: Traffic
var people: People
var trial: TimeTrial                     # the hill climbs
var ray_tracing: RayTracing              # only while it is switched on and the card can do it
var hud: Hud
var explosions: Explosions
var jet: Jet
var ride: Ride                           # what is moved instead of a car: the jet, a boat, a person (garage/README.md); null: a car
const INTRO_WAIT_MS := 5000             # a slow disk: the video begins all the same
const KEEP_MAP_M := 7000.0              # from farther away the free camera's map has little of the car's
const PARKED_MOST := 6                  # vehicles that the player left standing
var _rides := {}                         # name of the spec -> Ride
var _wanted: CarSpec                     # the last choice: reading a ride's files takes a while
var _coat := Color.WHITE                 # the paint of what is driven
var testing := false                    # the inputs come from a test
var menu: GameMenu
var minimap: MiniMap
var free := FreeCamera.new(self)          # the camera that leaves the car
var loading: LoadingScreen
var intro: Intro                         # only while the video at the start is there
var _turn := 0.7                         # of the camera round the car, in the menu at the start
var _before := Transform3D.IDENTITY      # of the car, one physics step ago
var _now := Transform3D.IDENTITY
var _speeds := []                        # of the car while it is held
var _safe := {}                          # the last good place: tile, local position, yaw
var _safe_in := 0.0
var _jump := 0                           # counts the jumps
var _mirror: LakeMirror
var _moving := true                      # during a jump

signal ready_to_drive


static func option(name: String, fallback := "") -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--%s=" % name):
			return a.get_slice("=", 1)
	return fallback


func _ready() -> void:
	night_lights.world = world
	night_lights.car = body
	daylight.lamps_changed.connect(night_lights.set_on)
	daylight.lamps_changed.connect(func(lit: bool) -> void:
		if jet.body:
			jet.body.set_lamps(lit))
	daylight.horizon = Horizon.new()
	add_child(world)
	add_child(car)
	solids = NearSolids.new(world, car)
	add_child(solids)
	destruction = Destruction.new(world, car, solids)
	add_child(destruction)
	add_child(DrawAhead.new(DrawAhead.rubble.bind(destruction.rubble)))
	add_child(DrawAhead.new(DrawAhead.smoke))
	add_child(DrawAhead.new(SkidMarks.sample))
	add_child(DrawAhead.new(Exhaust.samples))
	if option("cold") == "":                # tests: without it, the programs are built while driving
		add_child(DrawAhead.new(DrawAhead.world))
	add_child(BlackBox.new(self))
	card_limit = CardLimit.new()
	card_limit.changed.connect(func(_step: int) -> void: world.shift_detail(_detail()))
	card_limit.loads = func() -> bool: return _moving
	card_limit.filled.connect(func(full: bool) -> void: world.card_full = full)
	add_child(card_limit)
	if option("slow") != "":
		add_child(SlowFrames.new(world, float(option("slow"))))
	else:
		slow_watch = SlowWatch.new(self)
		add_child(slow_watch)
	destruction.on = Driving.get_option("breaking") == 1
	car_sound = CarSound.new(car)
	destruction.sound = car_sound
	car_sound.ground_of = world.ground_name
	body.add_child(car_sound)
	damage = CarDamage.new(car, body, car_sound)
	add_child(damage)
	night_lights.broken = damage.broken
	damage.set_mode(Driving.get_option("damage"))
	damage.spoilt.connect(func() -> void: hud.message("Auto danneggiata: %s la ripara" % Controls.label(Controls.codes("reset")[0])))
	world_sound = WorldSound.new(world, solids)
	add_child(world_sound)
	add_child(Rumble.new(car))
	add_child(body)
	add_child(camera)
	_lamp.position = Vector3(-1.5, 2.0, 0.0)
	_lamp.omni_range = 12.0
	_lamp.visible = false
	camera.add_child(_lamp)
	add_child(night_lights)
	add_child(daylight)
	light_field = LightField.new(world, daylight)
	add_child(light_field)
	camera.make_current()
	hud = Hud.new()
	add_child(hud)
	menu = GameMenu.new()
	add_child(menu)
	menu.map_asked.connect(_open_map)
	minimap = MiniMap.new(self)
	add_child(minimap)
	add_child(free)
	menu.free_asked.connect(free.begin)
	add_child(Film.new(self))
	_on_lake()
	Graphics.changed.connect(func(key: String) -> void:
		if key == "lake":
			_on_lake())
	weather = Weather.new(self)
	add_child(weather)
	add_child(TyreSmoke.new(car))
	add_child(SkidMarks.new(car))
	var exhaust := Exhaust.new(car, body, car_sound)
	exhaust.daylight = daylight
	add_child(exhaust)
	add_child(CarShade.new(car))
	add_child(CarMirror.new(body, daylight))
	explosions = Explosions.new(self)
	add_child(explosions)
	jet = Jet.new(self)
	add_child(jet)
	menu.jump.connect(func(place: Dictionary) -> void:
		trial.stop()
		jump_to(place, true))
	menu.car_chosen.connect(use_car)
	trial = TimeTrial.new(self)
	add_child(trial)
	menu.races.set_up(trial, world.index)
	menu.race_chosen.connect(func(race: Dictionary) -> void:
		if ride or not car.spec.races:       # the races are for cars
			_to_car(CarSpec.compact())
		trial.start(race))
	menu.race_left.connect(trial.stop)
	menu.closed.connect(func() -> void:
		if trial.panel.wants_mouse():
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE)
	menu.cars.show_car(car.spec, car.spec.paint)
	traffic = Traffic.new(self)
	# a test drives on an empty road, unless it asks; --traffic=0 empties the road everywhere
	traffic.on = option("traffic") != "0" and (get_tree().current_scene == self or option("traffic") != "")
	add_child(traffic)
	night_lights.traffic = traffic
	people = People.new(self)
	people.on = option("people") != "0" and (get_tree().current_scene == self or option("people") != "")
	add_child(people)
	loading = LoadingScreen.new()
	add_child(loading)
	loading.begin("", null)
	var alone := option("spawn") == "" and option("shot") == ""      # no place was asked for on the command line
	var video := Intro.find() if alone else null
	if video:
		intro = Intro.new(video)
		loading.hold = true
		intro.done.connect(loading.let_go)
		add_child(intro)
	Settings.hide_mouse()
	car.ground_of = world.ground_name
	Driving.apply(car)
	Driving.changed.connect(func(key: String) -> void:
		Driving.apply(car)
		if ride:
			return                       # leave() looks at the choices
		if key == "damage":
			damage.set_mode(Driving.get_option("damage"))
		elif key == "breaking":
			destruction.on = Driving.get_option("breaking") == 1)
	WorldOrigin.shifted.connect(_on_shifted)
	process_physics_priority = -10           # the origin moves before the car's step
	var dirs := PackedStringArray([OS.get_executable_path().get_base_dir().path_join("zones"), "user://zones",
			"res://zones"])
	if option("packages") != "":
		dirs = [option("packages")]
	for i in 2:
		await get_tree().process_frame       # the loading screen is there before the packages are opened
	var start := get_tree().current_scene == self and alone
	if get_tree().current_scene == self:     # not in a test, which wants the car it knows
		await _last_car()
	if intro and not start:
		intro.end()
	TicinoMap.one().start(dirs)
	menu.map.index = world.index
	if world.index.load_from(dirs) == 0:
		if intro:
			intro.end()
		loading.fail("Nessuna zona trovata", "Metti i file .pck delle zone nella cartella \"zones\" accanto al gioco, poi riavvialo.")
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		car.freeze = true
		return
	var t1 := Time.get_ticks_msec()
	menu.set_version(map_version())
	TicinoMap.one().places.set_spots(world.index.spawns)
	await ShaderWarmup.run(self)
	print("start: packages open at %d ms, first shaders in %d ms" % [t1, Time.get_ticks_msec() - t1])
	ready_to_drive.connect(_tell_first_picture, CONNECT_ONE_SHOT)
	Graphics.changed.connect(_on_graphics)
	for k: String in ["rays", "view", "detail", "indirect"]:
		_on_graphics(k)
	var where := option("spawn", "magliaso_paese")
	if start and Settings.last_place != "":
		where = Settings.last_place
	if start:
		ready_to_drive.connect(menu.open.bind(true), CONNECT_ONE_SHOT)
	if is_instance_valid(intro) and not intro.over:
		await _watch_intro()
	var ahead := ReadAhead.new()
	ahead.world = world
	add_child(ahead)
	var first := trial.book.find(option("race")) if option("race") != "" else {}
	if first and trial.book.playable(first, world.index):
		trial.start.call_deferred(first)
	else:
		var spot := _find_spawn(where)
		if start and Settings.last_spot and world.index.tiles.has(Settings.last_spot.tile):
			spot = Settings.last_spot
		jump_to.call_deferred(ride.home() if ride and start else spot, true)
	if option("shot") != "":
		await ready_to_drive
		await world.load_now(1e9)
		for i in 5:
			await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(option("shot"))
		get_tree().quit()


## Under the video everything else stands still: the map loading there made its first second and a half stutter on a hard disk (6.5 s of video took
## 18), then still the people, whose figures and shader came in the middle of it (2.7 s). What the video needs is read before it, and so is
## the sheet on which it ends.
func _watch_intro() -> void:
	intro.process_mode = PROCESS_MODE_ALWAYS
	loading.process_mode = PROCESS_MODE_ALWAYS
	get_tree().paused = true
	var t0 := Time.get_ticks_msec()
	var film := WorkerThreadPool.add_task(intro.read_ahead)
	while Time.get_ticks_msec() - t0 < INTRO_WAIT_MS and not intro.over and not (WorkerThreadPool.is_task_completed(film) and loading.sheet_there()):
		await get_tree().process_frame
		if not is_instance_valid(intro):
			break
	for i in 2:
		await get_tree().process_frame       # what was done in one piece before it is over
	if is_instance_valid(intro) and not intro.over:
		print("start: the video begins at %d ms, it waited %d ms" % [Time.get_ticks_msec(), Time.get_ticks_msec() - t0])
		intro.play()
		if not intro.over:
			await intro.done
	get_tree().paused = false
	loading.process_mode = PROCESS_MODE_INHERIT
	Pool.wait(film)


func _on_lake() -> void:
	if Graphics.get_option("lake") == 1 and _mirror == null:
		_mirror = LakeMirror.new(world, daylight)
		add_child(_mirror)
	elif Graphics.get_option("lake") == 0 and _mirror:
		_mirror.queue_free()
		_mirror = null


func _on_graphics(key: String) -> void:
	match key:
		"view":
			world.set_view([6, 8, 10][Graphics.get_option(key)])
		"relief":
			Surfaces.apply()
		"indirect":
			light_field.set_on(Graphics.get_option(key) == 1)
		"detail", "grass", "tall", "woods":
			world.set_detail(_detail())
			world.set_plants(Graphics.get_option("grass"), Graphics.get_option("woods"), Graphics.get_option("tall"))
		"rays", "reflections":
			var rays := Graphics.get_option("rays")
			var reflections := Graphics.get_option("reflections") == Graphics.RAYS
			if (rays > 0 or reflections) and ray_tracing == null and RayTracing.possible():
				ray_tracing = RayTracing.new()
				ray_tracing.world = world
				ray_tracing.daylight = daylight
				ray_tracing.night = night_lights
				add_child(ray_tracing)
			if ray_tracing:
				ray_tracing.show_effects(reflections, rays > 0, rays == 2)
			if ray_tracing and rays == 0 and not reflections:
				ray_tracing.queue_free()
				ray_tracing = null


## How far the detail levels reach: the player's choice, less when the card gets full.
func _detail() -> float:
	return [0.6, 1.0, 1.6][Graphics.get_option("detail")] * card_limit.keep()


func map_version() -> String:
	var out := PackedStringArray()
	for m: Dictionary in world.index.zones.values():
		if not str(m.map_version) in out:
			out.append(str(m.map_version))
	return ", ".join(out)


func _find_spawn(part: String) -> Dictionary:
	if part.count(",") == 5:               # tests: any place as tile, position, yaw in degrees
		var at := part.split_floats(",")
		return {"name": "place", "tile": Vector2i(int(at[0]), int(at[1])), "p": Vector3(at[2], at[3], at[4]), "yaw": deg_to_rad(at[5])}
	for s in world.index.spawns:
		if part.to_lower() in str(s.name).to_lower():
			return s
	return world.index.spawns[0]


## Loads what is round the place and puts the car there. With `screen` the loading screen covers it.
func jump_to(place: Dictionary, screen := false) -> void:
	free.drop()
	_jump += 1
	var mine := _jump
	if screen:
		loading.begin(GameMenu.pretty(place.get("name", "")), world, "Mappa " + map_version(), place)
		if get_tree().current_scene == self and not place.has("race") and not place.has("jet") and place.has("name"):
			Settings.remember_place(place.name, {} if "_" in place.name else place)
		await get_tree().process_frame
		if mine != _jump:
			return
	if ride:
		if not place.has("here"):
			place = ride.place_for(place)
		ride.before_jump(place)
	explosions.clear()
	var flies := place.has("air")
	# close by (a reset) what is loaded stays, and so does the origin
	var at := WorldOrigin.to_scene(place.tile, place.p)
	var anew := world.loaded.is_empty() or at.distance_to(world.focus) > (2500.0 if flies else 800.0) or not flies and not world.ready_at(at)
	if anew:
		for p in get_tree().get_nodes_in_group("enterable"):
			if p is Parked:
				p.queue_free()               # its ground goes
		world.clear()
		card_limit.anew()
		light_field.clear()
		WorldOrigin.reset(place.tile)
		at = place.p
	world.focus = at
	world.velocity = Basis(Vector3.UP, place.yaw) * Vector3(0, 0, -place.air) if flies else Vector3.ZERO
	_moving = true
	car.freeze = true
	car.set_physics_process(true)
	_speeds = []
	traffic.restart(at, anew)
	people.restart(anew)
	await world.load_now()
	if not flies:
		await light_field.wait_here()
	# the physics server has the new ground from the next step on
	await get_tree().physics_frame
	await get_tree().physics_frame
	if mine != _jump:
		return                              # another jump began meanwhile
	if flies:
		_speeds = ride.put(at, place)
		car.set_physics_process(false)
		_land(place)
		return
	if place.has("aside") and not ride:
		at = _room_near(at, place.yaw, place.aside)
	var q := PhysicsRayQueryParameters3D.create(at + Vector3(0, 1.0 if place.has("here") else 3.0, 0), at - Vector3(0, 30, 0), 1, [car.get_rid()])
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	var up := Vector3.UP
	if hit:
		at = hit.position
		up = _ground_up(at, place.yaw)
	if ride:
		_speeds = ride.put(at, place)
	else:
		car.place(at, place.yaw, up)
	_safe = {"tile": WorldOrigin.tile_at(at), "p": WorldOrigin.local_at(at), "yaw": place.yaw}
	_land(place)


## Beside a narrow road a wall can stand in the lane: the place on the road nearest to `at` where the car touches nothing, its middle
## (`aside` m to the left) or some metres along. `at` itself where there is none.
func _room_near(at: Vector3, yaw: float, aside: float) -> Vector3:
	var space := get_world_3d().direct_space_state
	var b := Basis(Vector3.UP, yaw)
	for along: float in [0.0, 3.0, -3.0, 6.0, -6.0, 9.0, -9.0]:
		for left: float in ([0.0, aside * 0.5, aside] if aside > 0.0 else [0.0]):
			var p := at + b * Vector3(-left, 0, -along)
			var ground := space.intersect_ray(PhysicsRayQueryParameters3D.create(p + Vector3(0, 3, 0), p - Vector3(0, 3, 0), 1, [car.get_rid()]))
			if ground.is_empty():
				continue
			var t := Transform3D(Basis(Quaternion(Vector3.UP, _ground_up(ground.position, yaw))) * b, ground.position + Vector3(0, 0.12, 0))
			if car.fits(t):
				return ground.position
	return at


## The end of a jump: the car, or the jet, is there.
func _land(_place: Dictionary) -> void:
	_now = car.global_transform
	_before = _now
	camera.snap(_now)
	_moving = false
	car_sound.start()
	if loading.visible:
		loading.finish()
	ready_to_drive.emit()


## Which way is up for a car that stands there: from the ground under its four wheels. In the menu the car is held, so its
## springs do not lay it on a slope.
func _ground_up(at: Vector3, yaw: float) -> Vector3:
	var b := Basis(Vector3.UP, yaw)
	var p: Array[Vector3] = []
	var x := car.spec.track / 2.0 - 0.02
	var z := car.spec.wheelbase / 2.0
	for c: Vector3 in [Vector3(-x, 0, -z), Vector3(x, 0, z), Vector3(x, 0, -z), Vector3(-x, 0, z)]:
		var o := at + b * c
		var hit := get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(o + Vector3(0, 1, 0),
				o - Vector3(0, 1, 0), 1, [car.get_rid()]))
		if hit.is_empty():
			return Vector3.UP
		p.append(hit.position)
	var up := (p[1] - p[0]).cross(p[2] - p[3]).normalized()
	return up if up.y > 0.85 else Vector3.UP        # steeper is a wall or an edge, not a slope


## For the log: how long the first pictures of the world took. A new game on a graphics card that never saw it needs longer.
func _tell_first_picture() -> void:
	var t0 := Time.get_ticks_msec()
	if DisplayServer.get_name() == "headless":
		return
	while get_viewport().disable_3d:
		await get_tree().process_frame
	for i in 3:
		await RenderingServer.frame_post_draw
	print("start: place loaded at %d ms, first pictures in %d ms%s" % [t0, Time.get_ticks_msec() - t0,
			" (first time with this game and card)" if Settings.first_pictures() else ""])
	# short: the card's programs are still to be made, at the next place (46 on the PC: 0.3 s here, 9.1 s at the first jump). The sheet says so there too
	if Time.get_ticks_msec() - t0 > 2000:
		Settings.remember_pictures()


func is_moving() -> bool:
	return _moving


## Where the player is: the map loads round it, traffic and people live there.
func around() -> Vector3:
	return free.at if free.on else _now.origin


func pace() -> Vector3:
	return free.velocity if free.on else car.linear_velocity


func _toggle_free() -> void:
	if free.on:
		free.leave()
	else:
		free.begin()


## The map round the car again, after the free camera was far away. The car keeps its place and its speed.
func load_round_car() -> void:
	_jump += 1
	var mine := _jump
	_moving = true
	loading.begin("Ritorno all'auto" if ride == null else "Ritorno", world, "Mappa " + map_version())
	await get_tree().process_frame
	if mine != _jump:
		return
	# what both places need stays: taking 47,000 nodes away and loading them again took 25 s and filled the card
	if world.focus.distance_to(car.global_position) > KEEP_MAP_M:
		world.clear()
		light_field.clear()
	WorldOrigin.follow(car.global_position, true)
	world.focus = car.global_position
	world.velocity = Vector3.ZERO
	traffic.restart(car.global_position, true)
	await world.load_now()
	await light_field.wait_here()
	await get_tree().physics_frame
	await get_tree().physics_frame
	if mine != _jump:
		return
	_moving = false
	loading.finish()


## Out of the woods or off its roof: onto the nearest road, the way the car looks; in a race to its last checkpoint.
func _rescue() -> void:
	if ride:
		ride.back()
	elif trial.state == TimeTrial.RUN:
		trial.recover()
	elif not trial.holds():
		var to := nearest_road()
		if to:
			jump_to(to)
		elif _safe:
			jump_to(_safe)


## The place for jump_to on the road nearest to the car, {} where there is none on the map.
func nearest_road() -> Dictionary:
	var p := _now.origin
	var f := -_now.basis.z
	# fallen under the ground it asks as if it stood on it, or a tunnel would be the nearest
	var ground := world.height_at(p)
	var high := ground if not is_nan(ground) and p.y < ground - 12.0 and not _in_tunnel() else p.y
	var road := TicinoMap.one().roads.nearest(MapRoads.from_scene(p), 4000.0, high, Vector2(f.x, -f.z))
	if road.is_empty():
		return {}
	var to := MapRoads.place(road, "strada")
	return to if world.index.tiles.has(to.tile) else {}


## In a tunnel the car stands on its road with the mountain above.
func _in_tunnel() -> bool:
	return car.wheels.any(func(w: Tyre) -> bool: return w.contact)


func _open_map() -> void:
	menu.map.you = MapRoads.from_scene(_now.origin) if not world.loaded.is_empty() else Vector2.INF
	var f := -_now.basis.z
	menu.map.you_turn = atan2(f.x, -f.z)
	menu.open_map()


func _on_shifted(delta: Vector3) -> void:
	car.shift(delta)
	_before.origin += delta
	_now.origin += delta


func _physics_process(dt: float) -> void:
	_before = _now
	_now = car.global_transform
	if _moving:
		return
	if free.on:
		WorldOrigin.follow(free.at, free.velocity == Vector3.ZERO, false, free.velocity.length() > 60.0)
		_hold(true)
		return
	WorldOrigin.follow(_now.origin, car.linear_velocity.length_squared() < 0.1, camera.mode == 2, ride != null and ride.airborne())
	# no ground there yet: wait for it instead of falling through
	_hold((ride.must_wait() if ride else not world.ready_at(car.global_position)) or menu.visible)
	if car.freeze:
		return
	if ride:
		ride.tick(dt)
		return
	_remember(dt)
	var t := WorldOrigin.tile_at(_now.origin)
	if not world.index.tiles.has(t) and not _safe.is_empty():
		hud.message("Qui finisce la mappa installata.")
		_safe.yaw += PI
		jump_to(_safe)
	elif world.fell_out(_now.origin, 40.0, [car.get_rid()]):
		hud.message("Sei caduto sotto il terreno: segnala il punto, tile %s." % t)
		_rescue()


## Stops the car in the middle of its drive, or lets it go on as fast as it was: a frozen body forgets its speed.
func _hold(on: bool) -> void:
	if on and not car.freeze:
		_speeds = [car.linear_velocity, car.angular_velocity] if car.linear_velocity.length() > 0.5 else []
		car.freeze = true
		car.set_physics_process(_speeds.is_empty())     # a car that stands goes on finding its ground
	elif not on and car.freeze:
		car.freeze = false
		car.set_physics_process(true)
		if _speeds:
			car.linear_velocity = _speeds[0]
			car.angular_velocity = _speeds[1]
		_speeds = []


func _remember(dt: float) -> void:
	_safe_in -= dt
	var up := car.global_basis.y.y
	if _safe_in <= 0.0 and up > 0.9 and car.wheels.all(func(w: Tyre) -> bool: return w.contact):
		_safe_in = 1.0
		var p := car.global_position
		_safe = {"tile": WorldOrigin.tile_at(p), "p": WorldOrigin.local_at(p), "yaw": car.global_rotation.y}


func _process(dt: float) -> void:
	_hold_y(dt)
	# drawn between the last two physics steps, so any frame rate looks smooth
	var t := _before.interpolate_with(_now, Engine.get_physics_interpolation_fraction())
	if ride:
		ride.show_at(t, dt)
	else:
		body.global_transform = t
		body.pose(car)
		world.grass.press(t, Vector2(car.half.x + 0.11, car.half.z))
		damage.update(dt)
	hud.visible = not (menu.visible or free.on)
	var quiet := _moving or menu.visible or loading.visible
	if quiet != Settings._calm:
		Settings.calm(quiet)
	_lamp.light_energy = daylight.night * 0.6
	_lamp.visible = menu.shows_car() and daylight.night > 0.0
	var turned := Controls.take_look(dt)             # also when nobody wants it: the mouse must not save it up
	if not (quiet or testing or free.on):
		camera.turn_look(turned, car.linear_velocity.length(), dt)
	if menu.at_start or menu.shows_car():
		_turn += dt * 0.07 + menu.take_turn(dt)
		camera.circle(t, _turn, get_world_3d().direct_space_state, car.get_rid(), menu.shows_car())
	elif free.on:
		free.run(dt, turned)
	elif not ride:
		camera.follow(t, car.linear_velocity, dt, Input.is_action_pressed("look_back"),
				get_world_3d().direct_space_state, car.get_rid())
	if not _moving:
		world.focus = around()
	if world.flight and dt > 0.0:
		var was := Vector2(world.velocity.x, -world.velocity.z)
		var v := Vector2(pace().x, -pace().z)
		if was.length() > 30.0 and v.length() > 30.0:
			world.turning = lerpf(world.turning, was.angle_to(v) / dt, 1.0 - exp(-dt * 8.0))
	else:
		world.turning = 0.0
	world.velocity = pace()
	hud.high_beam = night_lights.on and night_lights.high
	hud.update(car, world)
	minimap.update(t, car.linear_velocity.length(), dt)
	trial.panel.make_room(minimap.height())
	Sound.hush(_moving or menu.visible)
	Radio.run(not quiet and not (ride and ride.spec.kind == "foot") and (get_tree().current_scene == self or option("radio") == "1"))
	Sound.place(1.0 if camera.mode == 2 else 0.0, world_sound.update(camera.global_position, car.linear_velocity.length(), dt), dt)
	if trial.holds():
		# at the lights and after the finish; the foot leaves the brake before the gearbox takes it for reverse
		car.gas = 0.0
		car.brake = 0.7 if car.speed > 2.0 else 0.0
		car.handbrake = 0.0 if car.speed > 2.0 else 1.0
		car.steer = 0.0
	elif free.on:
		car.gas = 0.0
		car.brake = 0.0
		car_sound.horn(false)
	elif testing:
		pass
	elif ride:
		if not quiet:
			ride.hands(dt)
	else:
		car.gas = Input.get_action_strength("gas")
		car.brake = Input.get_action_strength("brake")
		car.handbrake = Input.get_action_strength("handbrake")
		car.clutch = Input.get_action_strength("clutch")
		var s := Input.get_action_strength("right") - Input.get_action_strength("left")
		car_sound.horn(Input.is_action_pressed("horn"))
		car_sound.handbrake(car.handbrake > 0.5)
		car.steer = signf(s) * pow(absf(s), 1.4)      # finer near the middle of a stick


func _unhandled_input(e: InputEvent) -> void:
	if menu.visible or _moving:
		_held = -1.0
		return
	if e is InputEventJoypadButton and e.pressed and e.button_index in [JOY_BUTTON_LEFT_STICK, JOY_BUTTON_RIGHT_STICK] \
			and Input.is_joy_button_pressed(e.device, JOY_BUTTON_LEFT_STICK) and Input.is_joy_button_pressed(e.device, JOY_BUTTON_RIGHT_STICK):
		_toggle_free()
		return
	if free.on and free.takes(e):
		return
	if e.is_action_pressed("free_camera"):   # before a ride, which takes every key that is not its own
		_toggle_free()
		return
	if e is InputEventJoypadButton and e.button_index == JOY_BUTTON_Y and not e.has_meta("short"):
		_on_y(e)
		return
	if ride and ride.takes(e) or not ride and _gears(e):
		return
	if e.is_action_pressed("menu"):
		menu.open()
	elif e.is_action_pressed("map"):
		_open_map()
	elif e.is_action_pressed("camera"):
		camera.next_mode()
		hud.message(ChaseCamera.NAMES[camera.mode])
	elif e.is_action_pressed("reset"):
		_rescue()
	elif e.is_action_pressed("race"):
		trial.ask()
	elif e.is_action_pressed("gearbox"):
		hud.message("Cambio: " + Driving.turn("gearbox"))
	elif e.is_action_pressed("assists"):
		var on := 0 if Driving.AIDS.any(func(k: String) -> bool: return Driving.get_option(k) == 1) else 1
		for k: String in Driving.AIDS:
			Driving.set_option(k, on)
		hud.message("ABS, trazione e stabilità " + ("accesi" if on else "spenti"))
	elif e.is_action_pressed("drift"):
		var mode := Driving.turn("mode")
		hud.message("Modalità %s%s" % [mode.to_lower(), ": questa auto scivola con il freno a mano"
				if car.drift and car.spec.front_drive == 1.0 else ""])
	elif not ride and _flicks(e):
		if night_lights.on:
			night_lights.high = not night_lights.high
			hud.message("Abbaglianti " + ("accesi" if night_lights.high else "spenti"))
		else:
			hud.message("Abbaglianti: solo al buio")
	elif e.is_action_pressed("enter"):
		enter()
	elif e.is_action_pressed("next_car"):
		next_car()
	elif e.is_action_pressed("radio") and Radio.runs():
		Radio.turn()
	elif e.is_action_pressed("radio_next") and Radio.runs():
		Radio.next_song()


const HOLD_S := 0.4


## The gamepad's Y: held it is "get out / in", a short press is what the button has in the list of keys (the view). On foot beside a vehicle a short
## press gets in too.
func _on_y(e: InputEventJoypadButton) -> void:
	if e.pressed:
		_held = 0.0
		return
	var short := _held >= 0.0
	_held = -1.0
	if not short:
		return
	if ride and ride.spec.kind == "foot" and nearest_to_enter():
		enter()
		return
	var tap: InputEventJoypadButton = e.duplicate()
	tap.pressed = true
	tap.set_meta("short", true)
	_unhandled_input(tap)


func _hold_y(dt: float) -> void:
	if _held < 0.0:
		return
	_held += dt
	if _held > HOLD_S:
		_held = -1.0
		enter()


## The switch of the high beam. A stick counts once each time it is pushed well out, and the pedals of a steering wheel do not count.
func _flicks(e: InputEvent) -> bool:
	if e is InputEventJoypadMotion:
		if not e.is_action("high_beam") or not Input.is_joy_known(e.device):
			return false
		return _stick(e.get_action_strength("high_beam"))
	return e.is_action_pressed("high_beam")


func _stick(out: float) -> bool:
	var was := _stick_out
	_stick_out = out > (0.3 if was else 0.7)
	return _stick_out and not was


## Gears by hand. The buttons of a wheel's H lever stay pressed while a gear is in; keys are only tapped.
func _gears(e: InputEvent) -> bool:
	if e.is_echo() or car.engine.automatic:
		return false
	var asked := false
	if Driving.get_option("gearbox") == Driving.LEVER:
		for g in range(-1, 7):
			var a := "gear_" + ("r" if g < 0 else ("n" if g == 0 else str(g)))
			if e.is_action_pressed(a):
				asked = true
				car.engine.shift_into(g, car.shaft())
			elif e is InputEventJoypadButton and e.is_action_released(a) and car.engine.gear == g:
				car.engine.shift_into(0, car.shaft())
				return true
	else:
		for d: int in [1, -1]:
			if e.is_action_pressed("shift_up" if d > 0 else "shift_down"):
				asked = true
				car.engine.shift_by(d, car.shaft())
	if asked and car.engine.refused:
		hud.message(car.engine.refused)
	return asked


func next_car() -> void:
	if trial.active():
		hud.message("In gara l'auto non si cambia.")
		return
	var all := Garage.cars()
	var i := all.find_custom(func(s: CarSpec) -> bool: return s.name == car.spec.name)
	var s := all[(i + 1) % all.size()]
	use_car(s, s.paint)
	hud.message(s.name)


## Changes the car where it stands or drives, and keeps the choice for the next start. What is not a car begins at its home.
func use_car(s: CarSpec, paint: Color) -> void:
	if free.on:
		await free.leave()
	_wanted = s
	if s.kind != "car":
		await _use_ride(s, paint)
		return
	if s.name != car.spec.name or ride:
		trial.stop()                         # another car, another race
		var home := _to_car(s)
		if home:
			jump_to.call_deferred(home, true)
	_paint(s, paint)


func _paint(s: CarSpec, paint: Color) -> void:
	if s.kind == "car":
		body.repaint(paint)
	_coat = paint
	if s.kind == "foot":
		return
	menu.cars.show_car(s, paint)
	if get_tree().current_scene == self:
		Settings.remember_car(s.name, paint)


## This car on the road, also after a ride. Returns where it must go then ({}: it can stay).
func _to_car(s: CarSpec) -> Dictionary:
	_wanted = s
	var home := _leave_ride()
	car.fit(s)
	if body.has_method("fit"):
		body.call("fit", s)
		camera.eyes = body.eyes()
	damage.bind()
	_coat = s.paint
	menu.cars.show_car(s, s.paint)
	_shape_view()
	return home


func _leave_ride() -> Dictionary:
	if ride == null:
		return {}
	var was := ride
	ride = null
	return was.leave()


## The ride in place of the car: at `place`, {}: at its home.
func _use_ride(s: CarSpec, paint: Color, place := {}) -> void:
	if ride and ride.spec.name == s.name and place.is_empty():
		return
	trial.stop()
	if s.kind != "foot":
		menu.cars.show_car(s, paint)
	if not _rides.has(s.name):
		_rides[s.name] = Garage.make(self, s)
	var r: Ride = _rides[s.name]
	if r.get_parent() == null:
		r.spec = s
		add_child(r)
	await r.fetch()
	if _wanted != s or ride == r and place.is_empty():       # another choice meanwhile
		return
	_leave_ride()
	ride = r
	r.paint = paint
	r.board()
	_shape_view()
	_paint(s, paint)
	if place:
		await jump_to(place)
	elif not world.index.zones.is_empty():   # else it is the start, which jumps itself
		var home := r.home()
		await jump_to(home, home.has("name"))


## Any vehicle on the spot: `at` in the scene, on the ground or a little above it.
func board(s: CarSpec, paint: Color, at: Transform3D) -> void:
	_wanted = s
	var place := {"tile": WorldOrigin.tile_at(at.origin), "p": WorldOrigin.local_at(at.origin), "yaw": at.basis.get_euler().y, "here": true}
	if s.kind != "car":
		await _use_ride(s, paint, place)
		return
	trial.stop()
	_to_car(s)
	_paint(s, paint)
	await jump_to(place)


# ---------------------------------------------------------------- getting out and in (garage/README.md)
## The key: out of what is driven, or on foot into what is near.
func enter() -> void:
	if ride == null or ride.spec.kind != "foot":
		await step_out()
		return
	var near := nearest_to_enter()
	if near:
		await step_in(near)


## What can be got into within `metres` of the body, or null.
func nearest_to_enter(metres := 2.5) -> Node3D:
	var best: Node3D = null
	for n: Node3D in get_tree().get_nodes_in_group("enterable"):
		var far: float = n.door().distance_to(car.global_position)
		if far < metres and not n.is_queued_for_deletion():
			best = n
			metres = far
	return best


## The vehicle stays as a Parked and the player stands beside its door. False if that is not possible now.
func step_out() -> bool:
	var foot := Garage.of_kind("foot")
	if foot == null or _moving or trial.active() or ride and ride.spec.kind == "foot":
		return false
	if not (ride.may_leave() if ride else car.linear_velocity.length() < 2.0):
		hud.message("Prima fermati.")
		return false
	var left := Parked.new(car.spec, _coat, car.boxes(), _standing())
	left.transform = car.global_transform
	left.player = car.get_rid()
	add_child(left)
	_forget_parked()
	var out := Transform3D(Basis(Vector3.UP, car.global_rotation.y), left.door())
	await board(foot, foot.paint, out)
	return true


## Into a Parked, or anything else of the group "enterable", which goes: the player has it now.
func step_in(what: Node3D) -> void:
	if _moving:
		return
	var s: CarSpec = what.spec
	var paint: Color = what.paint
	var at := what.global_transform
	what.remove_from_group("enterable")
	if what is CollisionObject3D:
		what.collision_layer = 0             # else the new one stands on it
	what.queue_free()
	await board(s, paint, at)


## A model of what the player has now.
func _standing() -> Node3D:
	if ride:
		return ride.standing(_coat)
	var b := CarBody.new()
	b.fit(car.spec)
	b.repaint(_coat)
	b.ready.connect(b.pose.bind(car), CONNECT_ONE_SHOT)
	return b


func _forget_parked() -> void:
	var all: Array = get_tree().get_nodes_in_group("enterable").filter(func(n: Node) -> bool: return n is Parked)
	for i in all.size() - PARKED_MOST:       # the oldest come first
		all[i].queue_free()


## The view round the car in the menu, and which numbers are on the screen.
func _shape_view() -> void:
	camera.round_m = car.spec.circle.x
	camera.round_up = car.spec.circle.y
	camera.chase = car.spec.chase
	hud.only_words = ride != null and ride.only_words


func _last_car() -> void:
	var last := Settings.last_car()
	for s: CarSpec in Garage.specs():
		if last and s.name == last[0]:
			await use_car(s, last[1])
