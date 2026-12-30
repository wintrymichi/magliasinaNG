# Godot port: lessons

## Sync (`shared/`)

- An ID holds the forest type, so a build that renames types loses them: between the zone draft v39 and the nightly of 2026-12-29 the trees away
  from the roads went from `far_narrow_a` to `far_tree_oak_forest_b` (about 31,000 in 49 tiles of ti_0_0). Everything else had the same ID in the
  built zone and in the streaming level, at the same place to the digit. An edit of a renamed tree becomes a conflict, not a wrong change.
- A street lamp is a forest row and, apart from it, a `SpotLight` 1.2 m in front and 8.4 m up. Moving only the post left the light in the air.
- The yaw of a tree that stands alone carries +1080 and gets or loses it with its neighbours: it must not count in the order of equal IDs.
- `s:` shapes are not all merged pieces: the speed camera box (`props/radars/radar_box`) is one model used five times in ti_0_0.
- Rows of `t_*.trees.json` cannot carry an ID (they are plain lists) and `objects.lua` gives every unknown field of an entry to the engine. So the
  first ID of a moved thing is in a file beside them (`z/<zone>/shared_edits.json`).
- 2.2 million forest items through numpy one by one: over 2 minutes; with plain `math` 21 s.
