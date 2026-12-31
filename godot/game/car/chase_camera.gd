class_name ChaseCamera
extends Camera3D
## Three views: behind, bonnet, driver. It keeps only values relative to the car, so an origin shift cannot be seen.

const NAMES := ["Inseguimento", "Cofano", "Interno"]

var mode := 0
var eyes: Array = CarBody.EYES.compatta    ## of the bonnet and the driver, in the car's axes
var round_m := 6.6                        ## circle(): how far from the car, and how high its middle is
var round_up := 0.75
var _yaw := 0.0
var _pitch := 0.0
var _back := false


func _init() -> void:
	near = 0.12
	far = 30000.0
	fov = 62.0


func snap(car: Transform3D) -> void:
	_yaw = car.basis.get_euler().y
	_pitch = 0.0


func follow(car: Transform3D, velocity: Vector3, dt: float, look_back: bool, space: PhysicsDirectSpaceState3D, skip: RID) -> void:
	h_offset = 0.0
	v_offset = 0.0
	var speed := velocity.length()
	if mode > 0:
		var eye: Vector3 = eyes[mode - 1]
		global_transform = car * Transform3D(Basis(Vector3.UP, PI if look_back else 0.0), eye)
		fov = 68.0
		return
	var want := car.basis.get_euler().y
	var flat := Vector3(velocity.x, 0, velocity.z)
	if flat.length() > 4.0 and flat.dot(-car.basis.z) > 0.0:
		# between where the car points and where it goes
		want = lerp_angle(want, atan2(-flat.x, -flat.z), 0.45)
	_yaw = lerp_angle(_yaw, want, 1.0 - exp(-dt * 5.0))
	_pitch = lerpf(_pitch, clampf(-asin(clampf(car.basis.z.y, -1, 1)), -0.35, 0.35), 1.0 - exp(-dt * 3.0))
	var b := Basis(Vector3.UP, _yaw + (PI if look_back else 0.0))
	var target := car.origin + Vector3(0, 1.15, 0)
	var dist := 5.9 + speed * 0.018
	var dir := (b * Vector3(0, 0.27 - _pitch * 0.8, 1)).normalized()
	var at := target + dir * dist
	if space:
		var q := PhysicsRayQueryParameters3D.create(target, at + dir * 0.4, 1, [skip])
		var hit := space.intersect_ray(q)
		if hit:
			at = target + dir * maxf(target.distance_to(hit.position) - 0.4, 1.2)
	global_position = at
	look_at(target + b * Vector3(0, 0.0, -2.0))
	fov = 62.0 + clampf(speed * 0.22, 0.0, 14.0)


## Slowly round the standing car, which is kept to the right of the menu's column; with `raised`, also over a page
## at the bottom.
func circle(car: Transform3D, turn: float, space: PhysicsDirectSpaceState3D, skip: RID, raised := false) -> void:
	var target := car.origin + Vector3(0, round_up, 0)
	var dir := (Basis(Vector3.UP, car.basis.get_euler().y + turn) * Vector3(0, 0.2, -1)).normalized()
	var at := target + dir * round_m
	var q := PhysicsRayQueryParameters3D.create(target, at + dir * 0.4, 1, [skip])
	var hit := space.intersect_ray(q)
	if hit:
		at = target + dir * maxf(target.distance_to(hit.position) - 0.4, 2.5)
	global_position = at
	look_at(target + Vector3(0, 0.35, 0))
	h_offset = -at.distance_to(target) * 0.19
	v_offset = -at.distance_to(target) * 0.17 if raised else 0.0
	fov = 50.0
