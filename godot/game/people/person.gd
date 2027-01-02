class_name Person
extends Node3D
## A figure that walks, looks, talks and makes gestures. Nothing is recorded: every pose is worked out, so the feet stand still on the ground at any
## speed and a gesture can begin in the middle of a step. The models come from godot/people; all of them have the same joints.
##
## Who uses it sets `velocity` (m/s in the scene), `look_at_point`, `gesture`, `mood`, `talking` and calls update() each picture.

const FOLDER := "res://people/models/"
const NAMES := ["ermes", "marisa", "kevin", "fiduciario", "urs", "salvatore", "bernasconi", "cantoniere", "giulia", "contessa", "ornella", "nello"]
## Height in the game, 1 is 1.79 m (godot/people/cast.py: TALL).
const TALL := {"ermes": 0.94, "marisa": 0.90, "kevin": 0.99, "fiduciario": 1.02, "urs": 1.06, "salvatore": 0.97, "bernasconi": 1.0, "cantoniere": 0.98,
		"giulia": 0.935, "contessa": 0.97, "ornella": 0.92, "nello": 0.985, "guidatore": 1.0}
const THIGH := 0.4152                     ## m, from joint to joint
const SHIN := 0.4005
const HIP_UP := 0.90
const ANKLE_UP := 0.085
const WIND := Vector2(6.5, 2.5)           ## as Daylight.WIND

## What the hands do in each gesture, the right and the left one, [] for a hand that swings free: [where the wrist is, where the elbow points, how far the
## palm is turned up, how far the wrist is bent, how far the fingers are]. In metres and radians seen from the chest, x to the hand's own side.
const ARMS := {
	"": [[], []],
	"hips": [[Vector3(0.235, -0.20, -0.02), Vector3(1, 0, 0.5), 0.2, 0.5, 0.5], [Vector3(0.235, -0.20, -0.02), Vector3(1, 0, 0.5), 0.2, 0.5, 0.5]],
	"crossed": [[Vector3(-0.07, 0.03, -0.225), Vector3(1, -0.6, 0.3), -0.2, 0.2, 0.5], [Vector3(-0.05, -0.03, -0.185), Vector3(1, -0.6, 0.3), -0.2, 0.2, 0.5]],
	"talk": [[Vector3(0.20, 0.01, -0.29), Vector3(0.5, -1, 0.5), 0.9, 0.1, 0.25], [Vector3(0.22, -0.04, -0.27), Vector3(0.5, -1, 0.5), 0.9, 0.1, 0.25]],
	"cosa": [[Vector3(0.14, 0.09, -0.27), Vector3(0.4, -1, 0.3), 1.45, 0.75, 0.95], []],           # fingers together, up and down
	"cosa_due": [[Vector3(0.14, 0.09, -0.27), Vector3(0.4, -1, 0.3), 1.45, 0.75, 0.95], [Vector3(0.14, 0.09, -0.27), Vector3(0.4, -1, 0.3), 1.45, 0.75, 0.95]],
	"wave": [[Vector3(0.35, 0.40, -0.10), Vector3(1, -0.8, 0.2), -1.4, 0.0, 0.05], []],
	"fist": [[Vector3(0.23, 0.36, -0.20), Vector3(1, -0.7, 0.2), 0.2, 0.0, 1.7], []],
	"point": [[Vector3(0.13, 0.20, -0.48), Vector3(0.6, -1, 0.2), -0.6, 0.0, 0.1], []],
	"phone": [[Vector3(0.08, 0.10, -0.27), Vector3(0.5, -1, 0.3), 1.0, 0.25, 0.6], []],               # looks at it
	"call": [[Vector3(0.155, 0.35, -0.03), Vector3(1, -0.7, -0.5), 0.4, 0.2, 0.9], []],               # at the ear
	"drink": [[Vector3(0.17, 0.02, -0.27), Vector3(0.5, -1, 0.4), 0.0, 0.0, 0.7], []],
	"radar": [[Vector3(0.10, 0.17, -0.40), Vector3(0.9, -1, 0.2), 0.0, 0.0, 0.8], [Vector3(0.05, 0.13, -0.37), Vector3(0.9, -1, 0.2), 0.5, 0.3, 0.8]],
	"shrug": [[Vector3(0.36, 0.02, -0.20), Vector3(0.2, -1, 0.3), 1.6, -0.3, 0.1], [Vector3(0.36, 0.02, -0.20), Vector3(0.2, -1, 0.3), 1.6, -0.3, 0.1]],
	"scared": [[Vector3(0.20, 0.34, -0.24), Vector3(1, -0.8, 0.1), -1.2, -0.3, 0.1], [Vector3(0.20, 0.34, -0.24), Vector3(1, -0.8, 0.1), -1.2, -0.3, 0.1]],
	"think": [[Vector3(0.05, 0.235, -0.20), Vector3(0.5, -1, 0), 0.5, 0.3, 1.1], [Vector3(-0.04, -0.02, -0.19), Vector3(1, -0.6, 0.3), -0.2, 0.2, 0.5]],
	"hat": [[Vector3(0.19, 0.53, -0.10), Vector3(1, 0.1, -0.2), -0.4, 0.5, 0.4], []],             # holds it in the wind
}
const SHOULDER := Vector3(0.172, 0.195, 0.007)        ## from the chest's joint; x to the arm's side, as all of these
const UPPER := Vector3(0.14577, -0.2213, 0.012)       ## of the model as it was made, arms half out
const FORE := Vector3(0.1348, -0.2046, -0.018)
const BLENDER := Quaternion(-0.70710678, 0, 0, 0.70710678)      ## a quarter turn about x
const BLENDER_BACK := Quaternion(0.70710678, 0, 0, 0.70710678)

enum {HIPS, SPINE, CHEST, NECK, HEAD, THIGH_, SHIN_, FOOT_, TOE_, SHOULDER_, ARM_, FORE_, HAND_, FINGERS_}       ## joints; those with _ have a right one and, 9 on, a left one
const JOINTS := ["hips", "spine", "chest", "neck", "head", "thigh_r", "shin_r", "foot_r", "toe_r", "shoulder_r", "arm_r", "fore_r", "hand_r", "fingers_r",
		"thigh_l", "shin_l", "foot_l", "toe_l", "shoulder_l", "arm_l", "fore_l", "hand_l", "fingers_l"]

static var shader: Shader                 ## who loads on a thread sets it first
static var cloth: ShaderMaterial

var who := ""
var velocity := Vector3.ZERO
var yaw := 0.0                            ## where it looks; the node's own turn follows
var gesture := ""
var mood := 0.0                           ## -1 cross ... 1 glad
var talking := false
var voice: AudioStreamPlayer3D            ## when the line has a sound, the mouth goes with it
var look_at_point := Vector3.INF          ## scene
var fright := 0.0                         ## 1: has just been frightened, fades by itself
var air := 0.0                            ## m over the ground (jump)
var gust := Vector3.ZERO                  ## m/s, of a car that has just passed; fades by itself
var still := 1.0                          ## of the fidgeting
var heat := 0.0                           ## 1: out of breath
var skeleton: Skeleton3D
var mesh: MeshInstance3D
var phase := 0.0                          ## of the step
var tall := 1.0
var _bone := PackedInt32Array()           # of each of JOINTS
var _shape := {}
var _seed := 0.0
var _clock := 0.0
var _goal := [[], []]                     # of each hand, as in ARMS
var _hold := [0.0, 0.0]                   # 1: the hand is there, 0: the arm swings
var _head := Vector2.ZERO
var _eyes := Vector2.ZERO
var _dart := Vector2.ZERO                 # the eyes jump a little by themselves
var _dart_in := 0.0
var _blink_in := 1.5
var _blink := 0.0
var _mouth := 0.0
var _smile := 0.0
var _sway := Vector3.ZERO
var _sway_v := Vector3.ZERO
var _was_v := Vector3.ZERO
var _lean := Vector2.ZERO
var _run := 0.0
var _crouch := 0.0
var _go := 0.0                            # 0 stands, 1 walks: fades the steps in and out
var _rise := 0.0
var _beat := 0.0


static func file(name: String) -> String:
	return FOLDER + name + ".glb"


## `scene`: the loaded file (People fetches it on a thread).
func _init(name_: String, scene: PackedScene) -> void:
	who = name_
	tall = TALL.get(name_, 1.0)
	_seed = randf()
	_clock = randf() * 50.0
	var n: Node3D = scene.instantiate()
	add_child(n)
	skeleton = n.find_children("*", "Skeleton3D", true, false)[0]
	mesh = n.find_children("*", "MeshInstance3D", true, false)[0]
	for j: String in JOINTS:
		_bone.append(skeleton.find_bone(j))
	for k in ["open", "smile", "sad", "blink", "brow_up"]:
		_shape[k] = mesh.find_blend_shape_by_name(k)
	if cloth == null:
		cloth = ShaderMaterial.new()
		cloth.shader = shader if shader else load("res://shaders/person.gdshader")
	mesh.material_override = cloth                # one for all: what differs are numbers of the instance
	mesh.custom_aabb = mesh.get_aabb().grow(0.7)   # else it is worked out anew from all joints for each pose
	scale = Vector3.ONE * tall


## As new: somebody else of the same kind comes.
func fresh() -> void:
	velocity = Vector3.ZERO
	gesture = ""
	mood = 0.0
	talking = false
	voice = null
	look_at_point = Vector3.INF
	fright = 0.0
	gust = Vector3.ZERO
	still = 1.0
	rotation = Vector3.ZERO
	_seed = randf()
	_clock = randf() * 50.0
	_hold = [0.0, 0.0]
	_head = Vector2.ZERO
	_sway = Vector3.ZERO
	_sway_v = Vector3.ZERO
	_was_v = Vector3.ZERO
	_lean = Vector2.ZERO
	_run = 0.0
	_crouch = 0.0
	_go = 0.0


## `q` in the game's axes. The joints have those of Blender (z up): only the hips are turned, all others stand as their parent.
func _turn(joint: int, q: Quaternion) -> void:
	# BLENDER_BACK * q * BLENDER, written out
	skeleton.set_bone_pose_rotation(_bone[joint], q * BLENDER if joint == HIPS else Quaternion(q.x, -q.z, q.y, q.w))


## `near`: with fingers, toes and the small movements of the face.
func update(dt: float, near := true) -> void:
	dt = minf(dt, 0.1)
	_clock += dt
	_steer_cloth(dt)
	var flat := Vector3(velocity.x, 0, velocity.z)
	var speed := flat.length()
	rotation.y = lerp_angle(rotation.y, yaw, 1.0 - exp(-dt * 9.0))
	var ease_ := 1.0 - exp(-dt * 8.0)
	_go = move_toward(_go, clampf(speed / 0.5, 0.0, 1.0), dt * 5.0)
	_run = lerpf(_run, smoothstep(2.2, 3.6, speed), ease_)
	fright = move_toward(fright, 0.0, dt * 0.9)
	_crouch = lerpf(_crouch, 0.10 * clampf(fright * 1.5, 0.0, 1.0), ease_)
	# in the figure's own size
	var v := (flat * Basis(Vector3.UP, rotation.y)) / tall
	var fast := v.length()
	var beat := clampf(0.62 + 0.36 * fast, 0.65, 1.75)
	phase = fposmod(phase + beat * dt * (1.0 if fast > 0.05 else 0.0), 1.0)
	_body(dt, v, fast, fast / beat, ease_, near)
	if near or talking or fright > 0.0:
		_face(dt)


func _body(dt: float, v: Vector3, fast: float, stride: float, _ease: float, near: bool) -> void:
	var t := _clock
	var a := TAU * phase
	var idle := (1.0 - _go) * still
	var shift := sin(t * 0.42 + _seed * 9.0) * idle                    # from one leg to the other
	var breath := sin(t * (1.5 + 2.5 * heat))
	var acc := (v - _was_v) / maxf(dt, 0.001)
	_was_v = v
	_lean = _lean.lerp(Vector2(clampf(-v.z * 0.022 - acc.z * 0.012, -0.25, 0.35), clampf(acc.x * 0.015, -0.2, 0.2)), 1.0 - exp(-dt * 6.0))
	# the hips: two small jumps a stride, lower the wider the step
	var wide := minf(stride * lerpf(0.62, 0.30, _run), 0.92) / 2.0
	var low := (THIGH + SHIN) - sqrt(maxf(pow(THIGH + SHIN, 2.0) - wide * wide, 0.2))
	_rise = -low * 0.55 * _go + _go * lerpf(0.026, 0.045, _run) * cos(a * 2.0 + lerpf(2.4, 1.0, _run)) - 0.012 - _crouch - 0.03 * _run
	_rise -= 0.06 * clampf(air * 3.0, 0.0, 1.0)
	var hip := Vector3(0.022 * sin(a) * _go * (1.0 - 0.6 * _run) + 0.030 * shift, HIP_UP + 0.03 + _rise, 0.0)
	var hips_yaw := 0.13 * sin(a) * _go * clampf(stride, 0.0, 1.5)
	var hips_roll := -0.045 * cos(a) * _go * (1.0 - 0.4 * _run) + 0.05 * shift
	var hq := Quaternion.from_euler(Vector3(-_lean.x * 0.45 - _crouch * 1.6, hips_yaw, hips_roll))
	skeleton.set_bone_pose_position(_bone[HIPS], hip)
	_turn(HIPS, hq)
	var bend := -_lean.x * 0.55 - 0.05 * _run + 0.012 * breath
	_turn(SPINE, Quaternion.from_euler(Vector3(bend - _crouch * 1.2, -hips_yaw * 0.9, -hips_roll * 0.8)))
	_turn(CHEST, Quaternion.from_euler(Vector3(0.016 * breath - _crouch, -hips_yaw * 0.9, -hips_roll * 0.3 + 0.02 * shift)))
	for s in 2:
		_leg(s, fposmod(phase + 0.5 * s, 1.0), v, stride, hip, hq, near)
	_arms(dt, a, stride, near, breath)
	# the head stays level and turns to what it looks at
	var want := Vector2(0.10 * sin(t * 0.31 + _seed * 20.0) * idle, 0.0)
	if look_at_point != Vector3.INF:
		var d := (look_at_point - (global_position + Vector3(0, 1.62 * tall, 0))) * global_basis.orthonormalized()
		var to := atan2(-d.x, -d.z)
		if absf(to) < 1.9:
			want = Vector2(clampf(to, -1.15, 1.15), clampf(atan2(d.y, Vector2(d.x, d.z).length()), -0.5, 0.45))
	elif gesture == "phone":
		want = Vector2(-0.15, -0.45)
	_head = _head.lerp(want, 1.0 - exp(-dt * 7.0))
	_eyes = _eyes.lerp(((want - _head) * 0.9 + _dart).limit_length(0.5), 1.0 - exp(-dt * 22.0))
	var nod := 0.05 * sin(t * 5.1 + _seed) * float(talking) + 0.03 * sin(t * 2.3)* float(talking)
	_turn(NECK, Quaternion.from_euler(Vector3(_head.y * 0.4 + _lean.x * 0.5 + nod * 0.4 + _crouch, _head.x * 0.42, 0)))
	_turn(HEAD, Quaternion.from_euler(Vector3(_head.y * 0.6 + _lean.x * 0.4 + nod + _crouch * 1.2, _head.x * 0.58, 0.05 * sin(t * 0.6 + _seed * 5.0) * still - _head.x * 0.06)))


## One leg out of where its foot must be: on the ground it goes back as fast as the body goes on, so it does not slide.
func _leg(s: int, p: float, v: Vector3, stride: float, hip: Vector3, hq: Quaternion, near: bool) -> void:
	var side := 1.0 if s == 0 else -1.0
	var duty := lerpf(0.62, 0.34, _run)
	var way := Vector3(v.x, 0, v.z).normalized() if v.length() > 0.05 else Vector3(0, 0, -1)
	var reach := minf(stride * duty, 0.98)
	var along := 0.0
	var up := 0.0
	var pitch := 0.0                                       # + toes up
	var toe := 0.0
	if p < duty:
		var u := p / duty
		along = reach * (0.5 - u)
		var off := smoothstep(0.55, 1.0, u)
		up = 0.085 * off
		pitch = 0.30 * (1.0 - smoothstep(0.0, 0.22, u)) * (1.0 - _run) - 0.75 * off
		toe = 0.75 * off
	else:
		var u := (p - duty) / (1.0 - duty)
		var e := u * u * (3.0 - 2.0 * u)
		along = reach * (e - 0.5)
		up = 0.085 * (1.0 - smoothstep(0.0, 0.5, u)) + sin(u * PI) * lerpf(0.055, 0.27, _run) * clampf(stride, 0.3, 1.2)
		pitch = lerpf(-0.75, 0.30 * (1.0 - _run), smoothstep(0.0, 0.85, u))
		toe = 0.75 * (1.0 - smoothstep(0.0, 0.3, u))
	if way.z > 0.3:                                        # backwards: the heel does not roll
		pitch *= 0.3
		toe *= 0.3
	var hang := clampf(air * 4.0, 0.0, 1.0)
	var foot := Vector3(0.098 * side - hip.x * 0.0, ANKLE_UP, 0.012) + (way * along + Vector3(0, up, 0)) * _go
	foot.z += (0.035 * side * (1.0 - _go)) * still
	foot.x += 0.012 * side * (1.0 - _go) - 0.5 * hip.x * _go * 0.0
	foot = foot.lerp(Vector3(0.10 * side, 0.20 + 0.10 * side, -0.05 * side), hang)
	pitch = lerpf(pitch * _go, -0.5, hang)
	# the joint of the thigh, as the hips stand now
	var h := hip + hq * Vector3(0.092 * side, -0.03, 0.0)
	var d := foot - h
	var far := clampf(d.length(), 0.25, (THIGH + SHIN) * 0.9985)
	d = d.normalized()
	var knee := acos(clampf((THIGH * THIGH + SHIN * SHIN - far * far) / (2.0 * THIGH * SHIN), -1.0, 1.0))        # PI: straight
	var top := acos(clampf((THIGH * THIGH + far * far - SHIN * SHIN) / (2.0 * THIGH * far), -1.0, 1.0))
	var axis := d.cross(Vector3(0.10 * side, 0, -1)).normalized()            # the knee goes forward
	var aim := Quaternion(Vector3(0.0, -1.0, 0.0), d)
	var thigh := Quaternion(axis, top) * aim
	var shin := Quaternion(axis, top - (PI - knee)) * aim
	var left := 9 * s
	_turn(THIGH_ + left, hq.inverse() * thigh)
	_turn(SHIN_ + left, thigh.inverse() * shin)
	var out := -0.13 * side - 0.05 * side * (1.0 - _go)
	_turn(FOOT_ + left, shin.inverse() * Quaternion.from_euler(Vector3(pitch, out, 0)))
	if near:
		_turn(TOE_ + left, Quaternion(Vector3.RIGHT, toe * _go))


func _arms(dt: float, a: float, stride: float, near: bool, breath: float) -> void:
	var g := "scared" if fright > 0.35 else gesture
	var t := _clock
	_beat = move_toward(_beat, 1.0 if talking else 0.3, dt * 3.0)
	var ease_ := 1.0 - exp(-dt * (16.0 if fright > 0.35 else 7.5))
	for s in 2:
		var side := 1.0 if s == 0 else -1.0
		var left := 9 * s
		var hold: Array = ARMS.get(g, ARMS[""])[s]
		if hold:
			if _hold[s] < 0.02:
				_goal[s] = hold.duplicate()
			for i in 5:
				_goal[s][i] = lerp(_goal[s][i], hold[i], ease_)
		_hold[s] = lerpf(_hold[s], 1.0 if hold else 0.0, ease_)
		var free: float = 1.0 - _hold[s]
		# hanging, it swings against the legs
		var swing := -sin(a + lerpf(0.25, 0.1, _run)) * side * _go * clampf(stride, 0.0, 2.2) * lerpf(0.34, 0.36, _run)
		var forward := 0.05 + swing
		var out := 0.10 + 0.10 * _run + 0.012 * breath
		var bent := lerpf(0.22, 1.55, _run) + maxf(swing, 0.0) * 0.5
		var along := Vector3(0.55 * side, -0.835, 0.0)
		var flex := Vector3(0.835, 0.55 * side, 0.0)             # the elbow's axis
		# from the pose of the model, arms half out, down to the side: 0.58 rad
		var arm := Quaternion(Vector3.RIGHT, forward) * Quaternion(Vector3.BACK, side * (out - 0.50))
		var fore := Quaternion(flex, bent)
		var hand := Quaternion(flex, 0.10)
		var curl := 0.35 + 0.35 * _run
		var up := 0.0
		if _hold[s] > 0.01:
			var w: Array = _goal[s]
			var at: Vector3 = w[0]
			var palm: float = w[2]
			var wrist: float = w[3]
			# what the gesture does while it lasts
			match g:
				"talk":
					at += Vector3(0.05 * sin(t * 2.9 + s * 1.2), 0.055 * sin(t * 3.7 + s * 1.9 + _seed) + 0.025 * sin(t * 7.3 + s), 0.04 * sin(t * 4.3 + s * 2.4)) * _beat
					palm += 0.45 * sin(t * 3.1 + s * 2.0) * _beat
					wrist += 0.25 * sin(t * 5.2 + s) * _beat
				"cosa", "cosa_due":
					at += Vector3(0, 0.030, 0.022) * sin(t * 13.0)
					wrist += 0.28 * sin(t * 13.0 - 0.7)
				"wave":
					at.x += 0.075 * sin(t * 8.5)
				"fist":
					at += Vector3(0, 0.045, -0.06) * sin(t * 14.0)
				"point":
					at += Vector3(0, 0.012, -0.03) * sin(t * 8.0)
				"drink":
					var u := smoothstep(0.80, 0.95, sin(t * 0.55 + _seed * 6.0))
					at = at.lerp(Vector3(0.085, 0.245, -0.205), u)
					palm -= 0.5 * u
				"scared":
					at += Vector3(0.01, 0.01, 0.0) * sin(t * 37.0 + s)
				"shrug":
					at.y += 0.02 * sin(t * 2.0)
				"think":
					wrist += 0.10 * sin(t * 2.6) if s == 0 else 0.0
			at.y += 0.005 * breath
			var got := _reach(at * Vector3(side, 1, 1), (w[1] as Vector3) * Vector3(side, 1, 1), side)
			up = clampf((at.y - 0.15) * 1.2, 0.0, 0.45) + (0.20 if g == "shrug" else 0.0)
			arm = arm.slerp(got[0], _hold[s])
			fore = fore.slerp(got[0].inverse() * got[1] * Quaternion(along, side * palm * 0.5), _hold[s])
			hand = hand.slerp(Quaternion(along, side * palm * 0.5) * Quaternion(Vector3.BACK, -side * wrist), _hold[s])
			curl = lerpf(curl, w[4], _hold[s])
		var lift := Quaternion(Vector3.BACK, side * up * 0.5 * (1.0 - free))
		_turn(SHOULDER_ + left, lift)
		_turn(ARM_ + left, lift.inverse() * arm)
		_turn(FORE_ + left, fore)
		_turn(HAND_ + left, hand)
		if near:
			_turn(FINGERS_ + left, Quaternion(Vector3.BACK, -side * curl))       # towards the palm, which looks to the body


## The turns of the upper arm and the forearm, seen from the chest, with which the wrist is at `at` and the elbow points to `pole`.
func _reach(at: Vector3, pole: Vector3, side: float) -> Array:
	var d := at - SHOULDER * Vector3(side, 1, 1)
	var l1 := UPPER.length()
	var l2 := FORE.length()
	var far := clampf(d.length(), 0.12, (l1 + l2) * 0.995)
	d = d.normalized()
	var off := (pole - d * pole.dot(d)).normalized()
	var c := clampf((l1 * l1 + far * far - l2 * l2) / (2.0 * l1 * far), -1.0, 1.0)
	var elbow := d * (l1 * c) + off * (l1 * sqrt(1.0 - c * c))
	var upper := elbow / l1
	var fore := (d * far - elbow).normalized()
	var n := upper.cross(fore).normalized()
	var n0 := Vector3(0.835, 0.55 * side, 0.0)
	return [_from_to(UPPER * Vector3(side, 1, 1), n0, upper, n), _from_to(FORE * Vector3(side, 1, 1), n0, fore, n)]


static func _from_to(along0: Vector3, n0: Vector3, along1: Vector3, n1: Vector3) -> Quaternion:
	return Quaternion(Basis.looking_at(along1, n1) * Basis.looking_at(along0, n0).inverse())


func _face(dt: float) -> void:
	_dart_in -= dt
	if _dart_in < 0.0:
		_dart_in = randf_range(0.5, 2.6)
		_dart = Vector2(randf_range(-0.09, 0.09), randf_range(-0.05, 0.05)) if randf() < 0.7 else Vector2.ZERO
	_blink_in -= dt
	if _blink_in < 0.0:
		_blink_in = randf_range(1.8, 5.5)
		_blink = 1.0
	_blink = move_toward(_blink, 0.0, dt * 6.5)
	var open := 0.0
	if talking:
		if voice and voice.playing:
			var bus := AudioServer.get_bus_index(voice.bus)
			open = clampf(db_to_linear(AudioServer.get_bus_peak_volume_left_db(bus, 0)) * 3.0, 0.0, 1.0) if bus >= 0 else 0.0
		else:
			# syllables: about five a second, with pauses
			var say := sin(_clock * 31.0) * 0.5 + 0.5
			open = say * (0.45 + 0.55 * sin(_clock * 11.3 + _seed * 3.0)) * smoothstep(-0.75, -0.4, sin(_clock * 2.1) + 0.3 * sin(_clock * 5.3))
	if fright > 0.35:
		open = maxf(open, 0.85)
	_mouth = lerpf(_mouth, clampf(open, 0.0, 1.0), 1.0 - exp(-dt * 28.0))
	_smile = lerpf(_smile, mood, 1.0 - exp(-dt * 5.0))
	_set_shape("open", _mouth)
	_set_shape("blink", 0.0 if fright > 0.4 else smoothstep(0.0, 0.6, _blink))
	_set_shape("smile", maxf(_smile, 0.0))
	_set_shape("sad", maxf(-_smile, 0.0))
	_set_shape("brow_up", clampf(fright * 2.0 + 0.5 * float(talking) * maxf(sin(_clock * 1.7), 0.0), 0.0, 1.0))
	mesh.set_instance_shader_parameter("gaze", Vector4(-_eyes.x, _eyes.y, heat, _seed))


func _set_shape(k: String, v: float) -> void:
	if absf(mesh.get_blend_shape_value(_shape[k]) - v) > 0.004:
		mesh.set_blend_shape_value(_shape[k], v)


## The loose cloth is one weight on a spring: the wind, the own speed and the gust of a passing car pull at it.
func _steer_cloth(dt: float) -> void:
	gust *= exp(-dt * 1.9)
	var breeze := 0.55 + 0.45 * sin(_clock * 0.7 + _seed * 4.0) * sin(_clock * 0.23)
	var flow := Vector3(WIND.x, 0, WIND.y) * 0.42 * breeze + gust - velocity
	var b := global_basis.orthonormalized() if is_inside_tree() else Basis.IDENTITY
	var pull := (flow * b) * 0.030
	pull = pull.limit_length(0.34)
	for i in 2:
		var h := dt / 2.0
		_sway_v += ((pull - _sway) * 62.0 - _sway_v * 5.5) * h
		_sway += _sway_v * h
	_sway = _sway.limit_length(0.45)
	mesh.set_instance_shader_parameter("sway", Vector4(_sway.x, _sway.y, _sway.z, clampf(flow.length() * 0.13, 0.15, 1.8)))
