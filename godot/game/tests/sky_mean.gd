extends Node
## The light of the baked sky on level ground by the hour, for the rays (world/ray_tracing.gd): xvfb-run godot --path godot/game res://tests/sky_mean.tscn


func _ready() -> void:
	var d := Daylight.new()
	add_child(d)
	add_child(Camera3D.new())
	for hour: float in [8.0, 12.0, 14.5, 18.5, 21.5]:
		d.hour = hour
		for f in 14:
			await get_tree().process_frame
		var img := RenderingServer.environment_bake_panorama(d.env.get_rid(), false, Vector2i(256, 128))
		var line := "%.1f h:" % hour
		for most: float in [1e9, 2.5, 1.2, 0.8]:
			var sum := Vector3.ZERO
			var all := 0.0
			for y in 64:
				for x in 256:
					var a := (y + 0.5) / 128.0 * PI
					var p := img.get_pixel(x, y)
					var w := cos(a) * sin(a)
					sum += Vector3(minf(p.r, most), minf(p.g, most), minf(p.b, most)) * w
					all += w
			line += "  up to %s: %.3v" % [most, sum / all]
		print(line, "  sun %.2v  up %.2v  colour %s x %.2f, sky %.2f" % [d._light.sun, d._light.up, d.env.ambient_light_color.srgb_to_linear(), d.env.ambient_light_energy, d.env.ambient_light_sky_contribution])
	get_tree().quit()
