class_name TankSound
extends Node3D
## What is heard of the tank besides its engine (CarSound plays that) : the links on the wheels and on the road, their squeal in a turn, the
## motors of the turret, the gun and the next shell going in. Cut by audio/make_sounds.py (tank) from free recordings.

var tank: Tank
var _tracks: AudioStreamPlayer3D
var _squeal: AudioStreamPlayer3D
var _motor: AudioStreamPlayer3D
var _gun: AudioStreamPlayer3D
var _load: AudioStreamPlayer3D
var _bits: Array[AudioStreamPlayer3D] = []
var _bit := 0


func _init(t: Tank) -> void:
	tank = t


func _ready() -> void:
	_tracks = _one("tank_tracks", true, 11.0)
	_squeal = _one("tank_squeal", true, 9.0)
	_motor = _one("tank_turret", true, 5.0)
	_gun = _one("tank_gun_0", false, 60.0)
	_gun.position = Vector3(0, 2, -5)
	_gun.bus = "Motore"                      # not muffled behind the armour: it is done below
	_load = _one("tank_load", false, 6.0)
	_load.position = Vector3(0, 2, 0.5)
	for i in 4:
		_bits.append(_one("hit_metal_0", false, 12.0))


func _one(file: String, loop: bool, size: float) -> AudioStreamPlayer3D:
	var p := AudioStreamPlayer3D.new()
	p.stream = Sound.stream(file, loop)
	p.position = Vector3(0, 0.8, 0)
	p.bus = "Strada"
	p.unit_size = size
	p.max_db = 5.0
	p.attenuation_filter_cutoff_hz = 20500.0
	p.panning_strength = 0.6
	add_child(p)
	return p


func shot() -> void:
	_gun.stream = Sound.stream("tank_gun_%d" % (randi() % maxi(Sound.count("tank_gun"), 1)))
	_gun.volume_db = 5.0 - 7.0 * Sound.inside_now
	_gun.pitch_scale = randf_range(0.96, 1.04) * (1.0 - 0.15 * Sound.inside_now)
	_gun.play()


func loaded() -> void:
	_load.volume_db = -4.0 + 5.0 * Sound.inside_now
	_load.play()


func crunch(at: Vector3) -> void:
	_say("hit_body", at, 3.0, 0.62)
	_say("hit_metal", at, 2.0, 0.6)


func glass(at: Vector3) -> void:
	_say("hit_glass", at, 2.0, 0.85)


func _say(kind: String, at: Vector3, db: float, pitch: float) -> void:
	var p := _bits[_bit]
	_bit = (_bit + 1) % _bits.size()
	p.stream = Sound.stream("%s_%d" % [kind, randi() % maxi(Sound.count(kind), 1)])
	p.global_position = at
	p.volume_db = db
	p.pitch_scale = pitch * randf_range(0.92, 1.08)
	p.play()


func update(playing: bool) -> void:
	var m := tank.mover
	var v := maxf(absf(m.belts[0]), absf(m.belts[1])) if playing else 0.0
	var ground := 1.0 if m.grounded > 0 else 0.4
	JetSound._voice(_tracks, 0.95 * pow(clampf(v / 12.0, 0.0, 1.3), 0.75) * ground, 0.50 + v / 17.0)
	var turn := clampf(absf(m.belts[0] - m.belts[1]) / 2.2, 0.0, 1.0) * clampf(m.scrub / 0.8, 0.0, 1.0) if playing else 0.0
	JetSound._voice(_squeal, 0.45 * turn, 0.75 + 0.25 * turn)
	JetSound._voice(_motor, clampf(tank.gun.turning / TankGun.TURNS, 0.0, 1.0) * (0.22 + 0.25 * Sound.inside_now) if playing else 0.0, 0.8 + 0.35 * clampf(tank.gun.turning, 0.0, 1.2))


func _exit_tree() -> void:
	for p: Node in get_children():
		p.stop()
