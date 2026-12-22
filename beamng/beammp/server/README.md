# Self-updating BeamMP server (MagliasinaNG)

Tools for the public BeamMP server `server.wintrymichi.ch:30814` (Ubuntu). They keep three things up to date
without anybody logging in:

- **the map**: the newest MagliasinaNG release with `magliaso_pura*.zip` assets (today `magliaso_pura_v3.4.zip`
  and `magliaso_pura_v3.4_skin.zip`; both are needed). The zips keep the release's names and bytes, because the
  players' launcher puts the same files in the BeamMP client cache (keyed by sha256);
- **BeamMP-Server**: the newest release of [BeamMP/BeamMP-Server](https://github.com/BeamMP/BeamMP-Server/releases)
  (pre-releases are skipped), the build for this Ubuntu version and CPU (e.g. `BeamMP-Server.ubuntu.24.04.x86_64`);
- **the updater itself**: `beammp_update.py` replaces itself with the copy on the `main` branch, only when that copy
  compiles.

Other mods in `Resources/Client` (cars and so on) are never touched: only `magliaso_pura*.zip` files are moved.

## How it works

`beammp-update.timer` runs `beammp_update.py --once` every 15 minutes as the server's user:

1. it looks up the releases on GitHub and downloads what is new into `magliasina_update/staging/` (resumable
   `.part` files, sha256 checked against the release digest, at least 2 GB left free);
2. it asks the running server how many players are online (the BeamMP "I" query on `127.0.0.1:<Port>`, the
   same one the server list uses). Updates wait while anybody is online, and also when the server gives no
   answer (`InformationPacket = false` in ServerConfig.toml: then the player count is unknown);
3. with 0 players: stop the server, move the old `magliaso_pura*.zip` to `magliasina_update/backup/map/` (only the
   last version is kept), move the new ones into `Resources/Client`, set `Map = "/levels/magliaso_pura/info.json"`
   in ServerConfig.toml if it says something else (a `.bak-<time>` copy first; no other line changes), start the
   server and wait until it answers the query with the new zips in its mod list (up to 90 s + 120 s: the server
   hashes new zips before it opens the port);
4. if the server does not come back, everything is put back (old zips, old binary) and the server is started
   again; that version is marked failed and not tried again until a newer one comes out;
5. a new BeamMP-Server binary is applied the same way, after the map, in its own restart: the new file must
   print its version with `--version` first (this catches missing libraries), the old binary stays as
   `<binary>.old`.

An apply that was cut off (power loss) is noticed at the next run from `apply_journal.json`, and the old files
are put back.

## Install (on the server, as the user that runs BeamMP)

```bash
curl -fsSLO https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/beammp/server/install_linux.sh
curl -fsSLO https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/beammp/server/beammp_update.py
bash install_linux.sh /path/to/the/BeamMP/server/folder
```

Without the folder argument the script takes the folder of the running BeamMP-Server, or the only
`ServerConfig.toml` under your home. It asks for your password (sudo) to install the systemd units. It is safe to
run again. It:

- backs up ServerConfig.toml, the mod list and `Resources/Server` (a tarball) and the mod zips (hard links, no
  extra space) into `magliasina_update/install_backups/<time>/` inside the server folder;
- tells you how the server runs now (systemd unit, screen, tmux, or a plain process);
- writes `beammp.service` if no unit exists, but does not stop a server you started by hand: it prints the two
  commands to switch to systemd when nobody is online. Until then the updater restarts the server the way it
  runs (SIGTERM, then the same screen/tmux command or the binary in the background);
- writes `/etc/sudoers.d/beammp-update` (your user may run only `systemctl start|stop|restart beammp.service`
  without a password), `beammp-update.service` and `beammp-update.timer`, and starts the timer.

Then check what it would do: `python3 magliasina_update/beammp_update.py --dry-run`.

## Status and logs

```bash
cd /path/to/server/magliasina_update
python3 beammp_update.py --status          # status.json plus a live query: players, version, mod list
journalctl -u beammp-update.service -e     # the runs
less beammp_update.log                     # the same, kept here (rotated, 3 x 1 MB)
systemctl list-timers beammp-update.timer  # next run
```

`status.json` has the installed map tag and zips (with sha256), the server version and binary, the last check,
the last restart and why, what is pending (downloaded or not), the last player count and the last error.

## Settings: `magliasina_update/beammp_update.json`

| Key | Default | Meaning |
|---|---|---|
| `server_dir`, `server_binary` | from the installer | the server folder and the binary it runs |
| `channel` | `stable` | `nightly` follows the pre-release "nightly" (untested builds) |
| `update_map`, `update_beammp`, `self_update` | `true` | turn one part off |
| `beammp_asset` | `auto` | or an exact asset name, e.g. `BeamMP-Server.ubuntu.22.04.x86_64` |
| `restart.method` | `auto` | `systemd` (the unit), `command` (`stop_cmd`/`start_cmd`, empty = SIGTERM / start the binary), `auto` = the unit when it is active or enabled |
| `force_restart_after_hours` | `0` | restart every N hours (only with 0 players); 0 = never |
| `verify_timeout_s`, `verify_extra_s_new_map` | `90`, `120` | how long to wait for the server after a start |
| `free_space_margin_gb` | `2` | disk space that must stay free after the downloads |

`GITHUB_TOKEN` in the environment (optional) raises the GitHub API limit; it is never sent to the download hosts.

## Rollback

```bash
python3 beammp_update.py --rollback        # previous map zips + <binary>.old back, server restarted
python3 beammp_update.py --release-hold    # allow the rolled-back / failed versions again
python3 beammp_update.py --force-restart   # apply staged updates now, even with players online
```

`--rollback` holds the version it rolled back from, so the next timer run does not install it again; a newer
release is installed normally. The rolled-back zips wait in `magliasina_update/rolled_back/`.

## Turning it off

```bash
sudo systemctl disable --now beammp-update.timer      # stop the automatic runs
# remove it completely:
sudo rm /etc/systemd/system/beammp-update.{service,timer} /etc/sudoers.d/beammp-update
sudo systemctl daemon-reload
```

The server itself (`beammp.service` or however it runs) is not affected. `magliasina_update/` can be deleted.

## Tests

`python -m pytest beamng/beammp/server/tests -q` (no network: fake releases with `file://` downloads and a fake
BeamMP server, `tests/fake_beammp.py`, that answers the "I" query).
