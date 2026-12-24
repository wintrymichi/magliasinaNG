# Self-updating BeamMP server (MagliasinaNG)

Tools for the public BeamMP server `server.wintrymichi.ch:30814` (Ubuntu, `/opt/beammp`). They keep three things
up to date without anybody logging in, and only restart the server when nobody is on it:

- **the map**: the newest MagliasinaNG release with `magliaso_pura*.zip` assets (from v3.6 on one zip,
  `magliaso_pura_v3.6.zip`; v3.2 to v3.5 were two, the map and its `_skin.zip`). The zips keep the release's names and bytes, because the
  players' launcher puts the same files in the BeamMP client cache (keyed by sha256);
- **BeamMP-Server**: the newest release of [BeamMP/BeamMP-Server](https://github.com/BeamMP/BeamMP-Server/releases)
  (pre-releases are skipped), the build for this Ubuntu version and CPU (e.g. `BeamMP-Server.ubuntu.24.04.x86_64`);
- **the updater itself**: `beammp_update.py` replaces itself with the copy on GitHub (branch `self_update_branch`,
  default `main`), only when that copy compiles and runs.

Other mods in `Resources/Client` (cars and so on) are never touched: only `magliaso_pura*.zip` files are moved.

## How it works

`beammp-update.timer` runs `beammp_update.py --once` every 15 minutes as the server's user (`beammp`):

1. it looks up the releases on GitHub and downloads what is new into `magliasina_update/staging/` (resumable
   `.part` files, sha256 checked against the release digest, at least 2 GB left free);
2. it checks that the server is empty: the BeamMP "I" query on `127.0.0.1:<Port>` (the same one the server
   list uses) must say 0 players twice, about 35 s apart (the reply is the last heartbeat, up to ~30 s old),
   and no other host may have a TCP connection open on the server port (`/proc/net/tcp*`; our own query from
   127.0.0.1 does not count). Updates wait while anybody is online, and also when the server gives no player
   count (`InformationPacket = false` in ServerConfig.toml);
3. when it is empty: `sudo -n systemctl stop beammp`, move the old `magliaso_pura*.zip` to
   `magliasina_update/backup/map/` (only the last version is kept), move the new ones into `Resources/Client`,
   `sudo -n systemctl start beammp`, and wait until the server answers the query with the new zips in its mod
   list (up to 180 s + 600 s: the server hashes new zips, 2.5 GB, before it opens the port);
4. if the server does not come back, everything is put back (old zips, old binary) and the server is started
   again; that version is marked failed and not tried again until a newer one comes out;
5. a new BeamMP-Server binary is applied the same way, after the map, in its own restart (the server must be
   empty again): the new file must print its version with `--version` first (this catches missing libraries),
   the old binary stays as `<binary>.old`;
6. at the end (also when the run failed) the updater replaces itself with the copy on the branch
   `self_update_branch`, when that copy compiles and runs.

Safety nets:

- before every stop `status.json` gets `stopped_by_updater`; it is cleared only when the server answers again.
  Every stop has a `finally` that starts the server again, and if the script itself dies (power loss, bug) the
  next run sees the mark and starts the server. A server that you stopped yourself is left alone;
- an apply that was cut off is noticed at the next run from `apply_journal.json` and the old files are put back
  (first checking that nobody is on the server, if it runs);
- only `magliaso_pura*.zip` files are moved. The other mods and the `*.zip.disabled` files in `Resources/Client`
  and `Resources/Client/mods.json` (BeamMP rewrites it) are never touched;
- ServerConfig.toml is not changed (`ImScaredOfUpdates`, `UpdateReminderTime`, `Map` stay as they are) unless
  `enforce_map` is `true`; then only the `Map` line is set, and its old value goes to `status.json` (no copy of
  the file is made, because it holds the AuthKey). The AuthKey is never printed, logged or copied.

## Install on server.wintrymichi.ch (once, as wintry)

The server runs as the systemd unit `beammp.service` (user `beammp`, folder `/opt/beammp`), and `beammp` may
already run `systemctl start|stop|restart beammp` with sudo and no password. The installer needs your password
once (sudo). Until the branch is merged into `main`, take the files from the branch:

```bash
mkdir -p ~/beammp-magliasina && cd ~/beammp-magliasina
B=claude/project-thread-yucopu
curl -fsSLO "https://raw.githubusercontent.com/wintrymichi/magliasinaNG/$B/beamng/beammp/server/install_linux.sh"
curl -fsSLO "https://raw.githubusercontent.com/wintrymichi/magliasinaNG/$B/beamng/beammp/server/beammp_update.py"
sudo MAGLIASINA_BRANCH=$B bash install_linux.sh
cd /opt/beammp/magliasina_update
sudo -u beammp python3 beammp_update.py --dry-run    # what it would do, changes nothing
sudo -u beammp python3 beammp_update.py --status     # players, version, mod list, last run
```

After the merge, set `"self_update_branch": "main"` in `/opt/beammp/magliasina_update/beammp_update.json` (or
run the installer again with `MAGLIASINA_BRANCH=main`); without that change the updater keeps following the
branch, and once the branch is deleted it simply stops updating itself (it logs a warning).

The installer (safe to run again):

- reads `beammp.service` (User, WorkingDirectory, the binary in ExecStart) and leaves it as it is. Only when no
  such unit exists it writes one (not enabled, not started) and a sudoers rule; other unit name:
  `MAGLIASINA_UNIT=name`; other folder: `sudo bash install_linux.sh /path/to/server`;
- checks the sudo rule (`sudo -u beammp sudo -n -l`) and writes the exact command form into
  `beammp_update.json` (e.g. `sudo -n /usr/bin/systemctl stop beammp`); without the rule it prints the line to
  add, because the updater could not restart the server;
- backs up into `/opt/beammp/magliasina_update/install_backups/<time>/`: ServerConfig.toml without the AuthKey
  line, the mod list, `Resources/Server` (tarball), the `magliaso_pura` zips (hard links, no extra space) and
  the binary;
- puts the updater into `/opt/beammp/magliasina_update/` (owner `beammp`) and installs
  `beammp-update.service` (User=beammp) + `beammp-update.timer` (every 15 min, Persistent, random delay 60 s).

## Status and logs

```bash
cd /opt/beammp/magliasina_update
sudo -u beammp python3 beammp_update.py --status   # status.json plus a live query: players, version, mods
journalctl -u beammp-update.service -e             # the runs
less beammp_update.log                             # the same, kept here (rotated, 3 x 1 MB)
systemctl list-timers beammp-update.timer          # next run
```

`status.json` has the installed map tag and zips (with sha256), the server version and binary, the last check,
the last restart and why, what is pending (downloaded or not), the last player count, `stopped_by_updater` (only
while the updater has the server stopped) and the last error.

## Settings: `/opt/beammp/magliasina_update/beammp_update.json`

To follow the untested nightly builds instead of the releases, change one line: `"channel": "nightly"`.

| Key | Default | Meaning |
|---|---|---|
| `server_dir`, `server_binary` | from the installer | the server folder and the binary it runs |
| `channel` | `stable` | `stable`: newest release (not pre-release) with `magliaso_pura*.zip`; `nightly`: the pre-release "nightly" |
| `update_map`, `update_beammp`, `self_update` | `true` | turn one part off |
| `self_update_branch` | `main` | branch the updater takes its new copy from |
| `enforce_map` | `false` | `true`: also set `Map = "/levels/magliaso_pura/info.json"` in ServerConfig.toml |
| `beammp_asset` | `auto` | or an exact asset name, e.g. `BeamMP-Server.ubuntu.24.04.x86_64` |
| `restart.method` | `systemd` (installer) | `systemd` (the unit), `command` (`stop_cmd`/`start_cmd`), `auto` |
| `restart.unit`, `restart.systemctl` | `beammp`, `sudo -n /usr/bin/systemctl` | must match the sudoers rule word for word |
| `force_restart_after_hours` | `0` | restart every N hours (only when empty); 0 = never |
| `verify_timeout_s`, `verify_extra_s_new_map` | `180`, `600` | how long to wait for the server after a start |
| `empty_recheck_s` | `35` | wait between the two player queries |
| `free_space_margin_gb` | `2` | disk space that must stay free after the downloads |

`GITHUB_TOKEN` in the environment (optional) raises the GitHub API limit; it is never sent to the download hosts.

## Rollback

```bash
cd /opt/beammp/magliasina_update
sudo -u beammp python3 beammp_update.py --rollback        # previous map zips + <binary>.old back, restarted
sudo -u beammp python3 beammp_update.py --release-hold    # allow the rolled-back / failed versions again
sudo -u beammp python3 beammp_update.py --force-restart   # apply staged updates now, even with players online
```

`--rollback` holds the version it rolled back from, so the next timer run does not install it again; a newer
release is installed normally. The rolled-back zips wait in `magliasina_update/rolled_back/`.

## Turning it off

```bash
sudo systemctl disable --now beammp-update.timer      # stop the automatic runs
# remove it completely:
sudo rm /etc/systemd/system/beammp-update.{service,timer}
sudo systemctl daemon-reload
```

The server itself (`beammp.service`) and its sudo rule are not affected. `magliasina_update/` can be deleted
(`install_backups/` holds hard links to old map zips: deleting it frees their space).

## Tests

`python -m pytest beamng/beammp/server/tests -q` (no network: fake releases with `file://` downloads and a fake
BeamMP server, `tests/fake_beammp.py`, that answers the "I" query). The installer: `bash -n` and `shellcheck`.
