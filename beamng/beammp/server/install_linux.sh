#!/usr/bin/env bash
# Installs the MagliasinaNG BeamMP updater (beammp_update.py) on the Linux server that runs BeamMP-Server.
#
#   bash install_linux.sh [SERVER_DIR]
#
# Run it as the user that owns the BeamMP server folder (not as root). It uses sudo for the systemd units
# and the sudoers rule, and says so before each step. Safe to run again (idempotent).
#
# What it does:
#   1. finds the server folder (argument, the running BeamMP-Server process, or a search under $HOME);
#   2. makes a backup in <server>/magliasina_update/install_backups/<time>/ (ServerConfig.toml, the list of
#      mods, Resources/Server as a tarball, the mod zips as hard links: no extra disk space);
#   3. finds out how the server runs (systemd unit, screen, tmux, plain process) and prints it;
#   4. copies beammp_update.py into <server>/magliasina_update/ and writes beammp_update.json;
#   5. writes beammp.service when no unit exists (it does NOT stop a hand-started server: it prints the
#      commands to switch over when nobody is online), a sudoers rule that lets the updater start/stop that
#      unit, and beammp-update.service + beammp-update.timer (every 15 minutes).
# The AuthKey in ServerConfig.toml is never printed and never copied out of the server folder.
set -euo pipefail

BRANCH="${MAGLIASINA_BRANCH:-main}"
RAW="https://raw.githubusercontent.com/wintrymichi/magliasinaNG/${BRANCH}/beamng/beammp/server"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNIT_DEFAULT="beammp.service"

say() { printf '\n== %s\n' "$*"; }
info() { printf '   %s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || die "run this as the user that owns the BeamMP server folder, not as root"
command -v python3 >/dev/null || die "python3 is missing (sudo apt install python3)"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' || die "python3 3.8 or newer needed"
command -v systemctl >/dev/null || die "systemd (systemctl) is needed for the timer"

# ------------------------------------------------------------------ 1. the server folder and its process
server_pids() {  # pids of running BeamMP-Server* binaries owned by anyone we can see
    local p exe
    for p in /proc/[0-9]*; do
        exe="$(readlink "$p/exe" 2>/dev/null || true)"
        case "$(basename "${exe% (deleted)}")" in BeamMP-Server*) echo "${p#/proc/}" ;; esac
    done
}

ppid_of() {  # parent pid; /proc/<pid>/stat field 2 (comm) may hold spaces, so cut after its ")"
    sed 's/.*) //' "/proc/$1/stat" 2>/dev/null | awk '{print $2}'
}

SD="${1:-}"
PID=""
for p in $(server_pids); do
    cwd="$(readlink "/proc/$p/cwd" 2>/dev/null || true)"
    if [ -z "$SD" ] && [ -n "$cwd" ]; then SD="$cwd"; fi
    if [ -n "$SD" ] && [ "$cwd" = "$(cd "$SD" 2>/dev/null && pwd -P)" ]; then PID="$p"; fi
done
if [ -z "$SD" ]; then
    mapfile -t found < <(find "$HOME" -maxdepth 5 -type f -name 'ServerConfig.toml' 2>/dev/null)
    [ "${#found[@]}" -eq 1 ] || die "found ${#found[@]} ServerConfig.toml under $HOME; give the server folder: bash $0 /path/to/server"
    SD="$(dirname "${found[0]}")"
fi
SD="$(cd "$SD" && pwd -P)"
[ -f "$SD/ServerConfig.toml" ] || die "$SD has no ServerConfig.toml"
OWNER="$(stat -c %U "$SD")"
[ "$OWNER" = "$(id -un)" ] || die "$SD belongs to $OWNER: run this script as $OWNER"

if [ -n "$PID" ]; then
    BIN="$(readlink "/proc/$PID/exe")"; BIN="$(basename "${BIN% (deleted)}")"
else
    BIN="$(find "$SD" -maxdepth 1 -type f -name 'BeamMP-Server*' -perm -u+x \
        ! -name '*.old' ! -name '*.new' ! -name '*.rolled_back' -printf '%f\n' | sort | head -n 1)"
fi
[ -n "$BIN" ] || die "no BeamMP-Server binary in $SD"
say "Server folder: $SD (owner $OWNER), binary: $BIN"
python3 - "$SD/ServerConfig.toml" <<'EOF'
import re, sys
sec = ""
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    s = line.strip()
    if s.startswith("["):
        sec = s.strip("[]")
    elif sec == "General":
        m = re.match(r"(Port|InformationPacket|Map|ResourceFolder|IP)\s*=\s*(.*)", s)
        if m:  # only these keys: the AuthKey is never printed
            print("   ServerConfig %s = %s" % (m.group(1), m.group(2)))
EOF

# ------------------------------------------------------------------ 2. backup
TS="$(date +%Y%m%d-%H%M%S)"
UPD="$SD/magliasina_update"
BK="$UPD/install_backups/$TS"
say "Backup to $BK"
mkdir -p "$BK"
chmod 700 "$UPD/install_backups" "$BK"
RES="Resources"
[ -d "$SD/$RES" ] || die "$SD/$RES is missing"
ls -l "$SD/$RES/Client" > "$BK/mods_list.txt"
tar -czf "$BK/backup.tar.gz" -C "$SD" ServerConfig.toml "$RES/Server" -C "$BK" mods_list.txt
mkdir -p "$BK/Client_hardlinks"
find "$SD/$RES/Client" -maxdepth 1 -type f -name '*.zip' -exec ln -f {} "$BK/Client_hardlinks/" \;
cp -p "$SD/$BIN" "$BK/$BIN"
info "backup.tar.gz (config, mods list, Resources/Server), Client_hardlinks/ (zips, no extra space), $BIN"
info "note: the hard links keep the current zips on disk until you delete $BK"

# ------------------------------------------------------------------ 3. how does the server run?
say "How the server runs"
UNIT=""
MODE="not running"
START_CMD=""
for f in /etc/systemd/system/*.service /lib/systemd/system/*.service /usr/lib/systemd/system/*.service; do
    [ -f "$f" ] || continue
    if grep -qE "^(ExecStart|WorkingDirectory)=.*(BeamMP-Server|$SD)" "$f" 2>/dev/null; then
        UNIT="$(basename "$f")"; break
    fi
done
if [ -n "$PID" ]; then
    cg="$(grep -oE '[^/]+\.service' "/proc/$PID/cgroup" 2>/dev/null | grep -v '^user@' | tail -n 1 || true)"
    if [ -n "$cg" ] && [ "$cg" != "beammp-update.service" ]; then UNIT="$cg"; fi
    MODE="process $PID, started by hand"
    a="$PID"
    while [ -n "$a" ] && [ "$a" -gt 1 ]; do
        comm="$(cat "/proc/$a/comm" 2>/dev/null || true)"
        case "$comm" in
            screen|SCREEN)
                name="$(screen -ls 2>/dev/null | grep -oE "[[:space:]]$a\.[^[:space:]]+" | head -n 1 | sed "s/^[[:space:]]$a\.//" || true)"
                MODE="screen session '${name:-?}' (pid $PID)"
                START_CMD="screen -dmS ${name:-beammp} ./$BIN"
                break ;;
            tmux*)
                name="$(tmux list-panes -a -F '#{session_name} #{pane_pid}' 2>/dev/null | while read -r s pp; do
                    b="$PID"; while [ -n "$b" ] && [ "$b" -gt 1 ]; do [ "$b" = "$pp" ] && echo "$s"; b="$(ppid_of "$b")"; done
                done | head -n 1)"
                MODE="tmux session '${name:-?}' (pid $PID)"
                START_CMD="tmux new-session -d -s ${name:-beammp} -c $SD ./$BIN"
                break ;;
        esac
        a="$(ppid_of "$a")"
    done
    if [ -n "$UNIT" ] && systemctl is-active --quiet "$UNIT"; then MODE="systemd unit $UNIT (pid $PID)"; fi
fi
info "$MODE"
[ -n "$UNIT" ] && info "systemd unit for BeamMP: $UNIT ($(systemctl is-active "$UNIT" 2>/dev/null || true), $(systemctl is-enabled "$UNIT" 2>/dev/null || true))"

# ------------------------------------------------------------------ 4. the updater and its config
say "Updater in $UPD"
if [ -f "$HERE/beammp_update.py" ]; then
    install -m 755 "$HERE/beammp_update.py" "$UPD/beammp_update.py"
else
    curl -fsSL "$RAW/beammp_update.py" -o "$UPD/beammp_update.py.dl"
    python3 -m py_compile "$UPD/beammp_update.py.dl"
    install -m 755 "$UPD/beammp_update.py.dl" "$UPD/beammp_update.py"
    rm -f "$UPD/beammp_update.py.dl"
fi
python3 - "$UPD/beammp_update.json" "$SD" "$BIN" "${UNIT:-$UNIT_DEFAULT}" "$START_CMD" <<'EOF'
import json, os, sys
path, sd, binary, unit, start_cmd = sys.argv[1:]
cfg = {}
if os.path.exists(path):
    cfg = json.load(open(path))
new = {"server_dir": sd, "server_binary": binary, "channel": "stable", "update_map": True,
       "update_beammp": True, "beammp_asset": "auto", "self_update": True, "force_restart_after_hours": 0,
       "restart": {"method": "auto", "unit": unit, "start_cmd": start_cmd, "stop_cmd": "", "stop_timeout_s": 60}}
for k, v in new.items():  # keep what the owner already set
    if isinstance(v, dict):
        cfg.setdefault(k, {})
        for kk, vv in v.items():
            cfg[k].setdefault(kk, vv)
    else:
        cfg.setdefault(k, v)
cfg["server_dir"], cfg["server_binary"] = sd, binary
if start_cmd:  # detected now (screen/tmux): wins over an older value
    cfg["restart"]["start_cmd"] = start_cmd
json.dump(cfg, open(path + ".tmp", "w"), indent=2, sort_keys=True)
os.replace(path + ".tmp", path)
print("   " + path + ": " + json.dumps({k: cfg[k] for k in ("channel", "restart")}))
EOF

# ------------------------------------------------------------------ 5. systemd units (sudo)
SYSTEMCTL="$(command -v systemctl)"
UNIT="${UNIT:-$UNIT_DEFAULT}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
say "systemd units (sudo needed: you may be asked for your password)"
if [ ! -f "/etc/systemd/system/$UNIT" ] && [ ! -f "/lib/systemd/system/$UNIT" ] && [ ! -f "/usr/lib/systemd/system/$UNIT" ]; then
    cat > "$TMP/$UNIT" <<EOF
[Unit]
Description=BeamMP server (MagliasinaNG)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$OWNER
WorkingDirectory=$SD
ExecStart=$SD/$BIN
StandardInput=null
Restart=on-failure
RestartSec=10
KillSignal=SIGTERM
TimeoutStopSec=60

[Install]
WantedBy=multi-user.target
EOF
    sudo install -m 644 "$TMP/$UNIT" "/etc/systemd/system/$UNIT"
    info "wrote /etc/systemd/system/$UNIT (not enabled, not started)"
    NEW_UNIT=1
else
    info "using the existing unit $UNIT"
    NEW_UNIT=0
fi

cat > "$TMP/sudoers" <<EOF
# MagliasinaNG updater: lets $OWNER start and stop the BeamMP unit only.
$OWNER ALL=(root) NOPASSWD: $SYSTEMCTL start $UNIT, $SYSTEMCTL stop $UNIT, $SYSTEMCTL restart $UNIT
EOF
sudo visudo -cf "$TMP/sudoers" >/dev/null || die "the sudoers rule does not check out"
sudo install -m 440 "$TMP/sudoers" /etc/sudoers.d/beammp-update
info "wrote /etc/sudoers.d/beammp-update ($OWNER may run: systemctl start|stop|restart $UNIT)"

cat > "$TMP/beammp-update.service" <<EOF
[Unit]
Description=MagliasinaNG BeamMP updater (map, BeamMP-Server, itself)
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=$OWNER
WorkingDirectory=$UPD
ExecStart=/usr/bin/env python3 $UPD/beammp_update.py --once
# A server started by the updater with the "command" method (screen, tmux, plain) must outlive this run.
KillMode=process
TimeoutStartSec=4h
Nice=10
IOSchedulingClass=idle
EOF
cat > "$TMP/beammp-update.timer" <<EOF
[Unit]
Description=Run the MagliasinaNG BeamMP updater every 15 minutes

[Timer]
OnBootSec=5min
OnCalendar=*:0/15
RandomizedDelaySec=60
Persistent=true

[Install]
WantedBy=timers.target
EOF
sudo install -m 644 "$TMP/beammp-update.service" /etc/systemd/system/beammp-update.service
sudo install -m 644 "$TMP/beammp-update.timer" /etc/systemd/system/beammp-update.timer
sudo systemctl daemon-reload
sudo systemctl enable --now beammp-update.timer
info "beammp-update.timer enabled: $(systemctl list-timers beammp-update.timer --no-legend 2>/dev/null | head -n 1)"

# ------------------------------------------------------------------ summary
say "Done"
info "check now (no changes): python3 $UPD/beammp_update.py --dry-run"
info "status:                 python3 $UPD/beammp_update.py --status"
info "log:                    journalctl -u beammp-update.service -e   (and $UPD/beammp_update.log)"
if [ "$NEW_UNIT" = 1 ] || ! systemctl is-active --quiet "$UNIT"; then
    echo
    if [ -n "$PID" ]; then
        info "The server runs outside systemd ($MODE). The updater can restart it like that"
        info "(SIGTERM, then: ${START_CMD:-the binary in the background}), but systemd is more robust."
        info "To switch over when nobody is online (python3 $UPD/beammp_update.py --status shows players):"
        info "    kill -TERM $PID            # stops the server cleanly (BeamMP handles SIGTERM)"
        info "    sudo systemctl enable --now $UNIT"
    else
        info "The server is not running. To start it under systemd (and at every boot):"
        info "    sudo systemctl enable --now $UNIT"
    fi
fi
