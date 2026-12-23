# BeamMP server

The official BeamMP server server.wintrymichi.ch:30814 and its self-updater (beamng/beammp/server). The launcher's
Online panel is in docs/lezioni/launcher.md.

## Facts about the server (read-only inspection, 2026-12-22)

- It runs on the Ubuntu home server as systemd unit `beammp` (user/group `beammp`, `/opt/beammp`), ExecStart pipes
  `bridge/console.in` into the server's console; a web panel (`beammp-panel`, node, `/opt/beammp-panel`) writes console
  commands into that file. Do not touch the panel or `bridge/`.
- A sudoers rule lets user `beammp` run only `systemctl start|stop|restart beammp` without a password: the updater runs
  as `beammp` and uses exactly that, so no wider sudo rule is needed.
- `Resources/Client` holds other mods (cars) and many `*.zip.disabled`: the updater moves only `magliaso_pura*.zip`.
  `Resources/Client/mods.json` is BeamMP's own cache of size + sha256 by file name.
- The DNS name is not behind the Cloudflare proxy (registrar DNS): keep it that way, the proxy carries no UDP.

## Mistakes and lessons

- Cloudflare Tunnel cannot publish a BeamMP server for free (TCP+UDP 30814): public hostnames are HTTP only, private
  routes need the Cloudflare One client on every player, Spectrum TCP/UDP is Enterprise only.
- The `I` info reply is the last heartbeat (up to ~30 s old) and empty when InformationPacket is false: one "0 players"
  reply is not enough to restart. The updater asks twice 35 s apart and also counts ESTABLISHED remote TCP connections.
- First updater version copied ServerConfig.toml (with the AuthKey) into `.bak` files and the installer's tarball:
  backups now drop the AuthKey line.
- First version returned early when the server was down and could leave it stopped after an exception between stop and
  start; and a crashing run never reached the self-update, so a fix pushed to main could not arrive. Now: a
  `stopped_by_updater` mark, every stop/start in try/finally, and the self-update in a `finally`.
- The post-update check looked for `/name;` in the mod list; accept `/name.zip;` too, or every map update rolls back.
- A first check workflow printed whois of the home IP and probed ports 22/80/443 into a public Actions log: removed,
  and the run's log deleted (`gh api -X DELETE repos/.../actions/runs/<id>/logs`).
- Restarts after a new map take minutes: BeamMP hashes 2.5 GB of new zips before opening the port
  (`verify_extra_s_new_map` 600 s).
- The installer enables the timer and its first run starts at once: on 2026-12-22 it was a REAL update (v3.1.1 ->
  v3.4 downloaded, server stopped and restarted at 0 players in ~1 min) before the planned `--dry-run`. Expect that,
  or run `--dry-run` before enabling the timer. A `--dry-run` launched while the timer runs answers "another run is in
  progress" (lock).
- After an apply, status.json still showed `pending.map_staged: true` until the next run: now cleared when applied.

## "Socket Closed Code 3" for everyone: BeamJoyCore hung (2026-12-23)

- Players got "Disconnected: Socket Closed Code 3" (launcher VehicleEvent.cpp TCPRcv: the connection closed while waiting for
  a packet header). Server.log: at 15:54 UTC "'BJConVehicleSpawn' in 'BeamJoyCore' is taking very long", then from 16:07
  every join stopped at "Identifying new ClientConnection..." + "'BJConPlayerAuth' ... is taking very long", never
  "Identification success"; after 16:54 no log line at all, two threads at 100 % CPU. The server waits for the
  onPlayerAuth handlers without a limit (TNetwork::Authentication, WaitForAll), so one hung Lua plugin (BeamJoyCore
  2.0.8) blocks every join. What made BeamJoy hang is not known.
- systemd still says "active" and the port still accepts connections: neither shows this fault. Look in Server.log for the
  last "Identification success" and for "is taking very long". Only a restart of beammp clears it.
- The server list kept showing 2 players although one had left at 15:58 UTC: do not read it as "people are playing".
- BeamMP's status page showed slow auth/backend the same afternoon: a red herring, both answered at once when checked.
- BeamJoy was taken off the server the same day (michi: "togli beamJOY"): its three folders in Resources/Server moved to a
  backup outside Resources with the server stopped, nothing else depended on it, joins worked again 5 minutes later. The
  first event that never returned was its vehicle spawn handler; its code shows no endless loop, and BeamMP does not log
  which vehicle was spawned. Guess, not proven: its Lua JSON reader on a huge or malformed vehicle config.
- Save Server.log before restarting: BeamMP starts a new one.
