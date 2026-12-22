# Variants of the streamer for the "pari" bench (shadow redraw round, 2026-12-22)

Each file goes to `<user>\ticino_stream_cfg.json` (stream.CFG_FILE, read after settings\ticino.json; delete it after
the runs). They need the Lua of branch `wt-perf` (or wherever these commits land): copy
`beamng/ticino/mod/lua/ge/extensions/ticino/*.lua` to `<user>\lua\ge\extensions\ticino\` as in lag_ab, step 3, and
remove that folder afterwards. Check beamng.log for the line `shadows: dynFlip ...`: it says what the run really used.
Fly `ticino_volo` twice per variant (compare the second, warm runs); for J/K/M also stand in Lugano
(`ticino_lugano_ai`): a dynamic object costs every frame, so the steady fps in a dense town is the other half of the
answer. Every file sets SLOW_FRAME_MS 45 so every frame over 45 ms has its slow-frame line (with "made dynamic N,
turned static M" and the tag `flip` in the counts lines).

| file | what it tests |
|---|---|
| E_base.json | defaults (the bar: round 4 E, ~460 frames over 50 ms, burst frame = Lua ~24 + RenderShadows ~20 + Render ~4) |
| J_dynflip.json | streamed objects (not the colliders) made dynamic, turned static in one frame every 2 s once within 3 tiles: does RenderShadows leave the burst frames (expected ~30 ms instead of ~50)? |
| K_dynflip_far.json | J + far ground, far trees, far houses dynamic for good (27 bursts a flight made only far shapes and still redrew the shadows) |
| L_dynflip_far_remake.json | K, but the static one is a NEW object of the loaded shape instead of setField('dynamic') (if J/K show the field flip does not take: fps in Lugano lower than E) |
| M_tutto_dinamico.json | every streamed object dynamic for good (the Malcantone's DYN_ALL): the 14 fps of Lugano (2026-10-30) were measured before the empty material blocks fix, so measure it again |
| N_dynflip_far_burst_piccoli.json | K with smaller, more frequent bursts (12 ms every 120 ms): once a burst no longer redraws the shadows, its own Lua is the frame |
| O_dynflip_far_segnaletica.json | K + road markings cast no shadow (flat paint on the road: nothing visible should change; check a screenshot) |

Read per run: mean fps, frames over 50 / 100 ms, the slow-frame lines by streamer act (burst / flip / near objects /
terrain swap) with their mean RenderShadows and Lua, the `dynamic N (M to turn static ...)` part of the counts lines.
