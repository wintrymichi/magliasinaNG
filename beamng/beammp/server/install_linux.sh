#!/usr/bin/env bash
# Installs the MagliasinaNG BeamMP updater (beammp_update.py) on the Linux server that runs BeamMP-Server.
#
#   sudo bash install_linux.sh [SERVER_DIR]
#   sudo MAGLIASINA_BRANCH=<branch> bash install_linux.sh      # self-update from another branch than main
#
# Run it once with sudo from the account that administers the server. Safe to run again (idempotent).
#
# What it does:
#   1. finds the BeamMP systemd unit (MAGLIASINA_UNIT, default beammp.service) and reads its User= and
#      WorkingDirectory= (the server folder) and the BeamMP-Server binary of its ExecStart. An existing unit is
#      never rewritten. Without a unit it writes one (not enabled, not started) for the owner of SERVER_DIR,
#      plus a sudoers rule that lets that user start/stop it;
#   2. checks that the server's user may run "systemctl start|stop <unit>" with sudo and no password
#      (`sudo -n -l` as that user) and writes the exact command form into beammp_update.json; it warns when
#      the rule is missing (the updater then cannot restart the server and applies nothing);
#   3. backs up into <server>/magliasina_update/install_backups/<time>/: ServerConfig.toml WITHOUT the
#      AuthKey line, the list of mods, Resources/Server (tarball), the magliaso_pura zips (hard links: no extra
#      space) and the binary;
#   4. puts beammp_update.py and beammp_update.json into <server>/magliasina_update/ (owned by the server's
#      user), and installs beammp-update.service (runs as that user) + beammp-update.timer (every 15 min).
# The AuthKey in ServerConfig.toml is never printed and never copied.
set -euo pipefail

BRANCH_ENV="${MAGLIASINA_BRANCH:-}"
BRANCH="${BRANCH_ENV:-main}"
RAW="https://raw.githubusercontent.com/wintrymichi/magliasinaNG/${BRANCH}/beamng/beammp/server"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNIT="${MAGLIASINA_UNIT:-beammp.service}"
case "$UNIT" in *.service) ;; *) UNIT="$UNIT.service" ;; esac
UNIT_BASE="${UNIT%.service}"

say() { printf '\n== %s\n' "$*"; }
info() { printf '   %s\n' "$*"; }
warn() { printf '   WARNING: %s\n' "$*"; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "run it with sudo: sudo bash $0 $*"
command -v python3 >/dev/null || die "python3 is missing (apt install python3)"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' || die "python3 3.8 or newer needed"
command -v systemctl >/dev/null || die "systemd (systemctl) is needed for the timer"
PY="$(command -v python3)"
SYSTEMCTL="$(command -v systemctl)"

# ------------------------------------------------------------------ 1. the unit, the folder, the user
say "BeamMP unit $UNIT"
SD="${1:-}"
SVC_USER=""
BIN_PATH=""
HAVE_UNIT=0
if systemctl cat "$UNIT" >/dev/null 2>&1; then
    HAVE_UNIT=1
    SVC_USER="$(systemctl show "$UNIT" -p User --value)"
    WD="$(systemctl show "$UNIT" -p WorkingDirectory --value)"
    BIN_PATH="$(systemctl cat "$UNIT" | grep -E '^ExecStart=' | grep -oE "/[^ ;<>'\"()]*BeamMP-Server[^ ;<>'\"()]*" | head -n 1 || true)"
    [ -n "$SD" ] || SD="$WD"
    info "found: User=${SVC_USER:-root} WorkingDirectory=$WD ExecStart binary=${BIN_PATH:-?}"
    info "state: $(systemctl is-active "$UNIT" 2>/dev/null || true), $(systemctl is-enabled "$UNIT" 2>/dev/null || true) (not changed)"
else
    info "no unit $UNIT: one will be written (not enabled, not started)"
fi
[ -n "$SD" ] || die "give the server folder: sudo bash $0 /path/to/server"
SD="$(cd "$SD" && pwd -P)"
[ -f "$SD/ServerConfig.toml" ] || die "$SD has no ServerConfig.toml"
[ -n "$SVC_USER" ] || SVC_USER="$(stat -c %U "$SD")"
[ "$SVC_USER" != "root" ] || die "the server runs as root: the updater does not run as root. Use a server user."
id "$SVC_USER" >/dev/null 2>&1 || die "user $SVC_USER does not exist"
SVC_GROUP="$(id -gn "$SVC_USER")"
if [ -z "$BIN_PATH" ]; then
    BIN_PATH="$(find "$SD" -maxdepth 1 -type f -name 'BeamMP-Server*' -perm -u+x \
        ! -name '*.old' ! -name '*.new' ! -name '*.rolled_back' | sort | head -n 1)"
fi
[ -n "$BIN_PATH" ] && [ -x "$BIN_PATH" ] || die "no BeamMP-Server binary found (unit ExecStart or $SD)"
if [ "$(dirname "$BIN_PATH")" = "$SD" ]; then BIN="$(basename "$BIN_PATH")"; else BIN="$BIN_PATH"; fi
OWNER="$(stat -c %U "$SD")"
[ "$OWNER" = "$SVC_USER" ] || warn "$SD belongs to $OWNER, the server runs as $SVC_USER: the updater (as $SVC_USER) must be able to write there"
say "Server folder $SD, user $SVC_USER:$SVC_GROUP, binary $BIN"
python3 - "$SD/ServerConfig.toml" <<'EOF'
import re, sys
sec = ""
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    s = line.strip()
    if s.startswith("["):
        sec = s.strip("[]")
    elif sec in ("General", "Misc"):
        m = re.match(r"(Port|InformationPacket|Map|ResourceFolder|IP|ImScaredOfUpdates|UpdateReminderTime)\s*=\s*(.*)", s)
        if m:  # only these keys: the AuthKey is never printed
            print("   ServerConfig %s = %s" % (m.group(1), m.group(2)))
            if m.group(1) == "InformationPacket" and m.group(2).split("#")[0].strip() == "false":
                print("   WARNING: InformationPacket = false: the updater cannot see the player count and applies nothing")
EOF

# ------------------------------------------------------------------ 2. the sudo rule for start/stop
say "sudo rule of $SVC_USER for start/stop"
SUDO_SYSTEMCTL="sudo -n systemctl"
UNIT_ARG="$UNIT_BASE"
RULES="$(sudo -u "$SVC_USER" sudo -n -l 2>/dev/null || true)"
re_unit="${UNIT_BASE//./\\.}(\\.service)?"
STOP_RULE="$(printf '%s\n' "$RULES" | grep -oE "(/[^ ,:]*/)?systemctl stop ${re_unit}([ ,]|$)" | head -n 1 | sed -E 's/[ ,]$//' || true)"
START_RULE="$(printf '%s\n' "$RULES" | grep -oE "(/[^ ,:]*/)?systemctl start ${re_unit}([ ,]|$)" | head -n 1 | sed -E 's/[ ,]$//' || true)"
NEED_RULE=0
if [ -n "$STOP_RULE" ] && [ -n "$START_RULE" ] && grep -q NOPASSWD <<<"$RULES"; then
    rule_cmd="${STOP_RULE%% stop *}"
    UNIT_ARG="${STOP_RULE##* }"
    case "$rule_cmd" in /*) SUDO_SYSTEMCTL="sudo -n $rule_cmd" ;; esac
    info "ok: '$STOP_RULE' and '$START_RULE' without a password"
    info "the updater runs: $SUDO_SYSTEMCTL stop|start $UNIT_ARG"
else
    NEED_RULE=1
fi

# ------------------------------------------------------------------ 3. backup (no AuthKey)
TS="$(date +%Y%m%d-%H%M%S)"
UPD="$SD/magliasina_update"
BK="$UPD/install_backups/$TS"
say "Backup to $BK"
install -d -m 755 -o "$SVC_USER" -g "$SVC_GROUP" "$UPD"
install -d -m 700 -o "$SVC_USER" -g "$SVC_GROUP" "$UPD/install_backups" "$BK"
RES="$(python3 - "$SD/ServerConfig.toml" <<'EOF'
import re, sys
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    m = re.match(r'\s*ResourceFolder\s*=\s*"([^"]*)"', line)
    if m:
        print(m.group(1)); break
else:
    print("Resources")
EOF
)"
case "$RES" in /*) ;; *) RES="$SD/$RES" ;; esac
[ -d "$RES/Client" ] || die "$RES/Client is missing"
sed -E '/^[[:space:]]*AuthKey[[:space:]]*=/d' "$SD/ServerConfig.toml" > "$BK/ServerConfig.toml.without_authkey"
ls -l "$RES/Client" > "$BK/mods_list.txt"
if [ -d "$RES/Server" ]; then tar -czf "$BK/Resources_Server.tar.gz" -C "$RES" Server; fi
mkdir -p "$BK/map_zips"
find "$RES/Client" -maxdepth 1 -type f -name 'magliaso_pura*.zip' -exec ln -f {} "$BK/map_zips/" \;
cp -p "$BIN_PATH" "$BK/"
chown -R "$SVC_USER:$SVC_GROUP" "$BK"
info "ServerConfig.toml.without_authkey, mods_list.txt, Resources_Server.tar.gz, map_zips/ (hard links), $(basename "$BIN_PATH")"
info "the hard links keep the current map zips on disk until you delete $BK"

# ------------------------------------------------------------------ 4. the updater and its config
say "Updater in $UPD"
NEWPY="$UPD/beammp_update.py.install"
if [ -f "$HERE/beammp_update.py" ]; then
    cp "$HERE/beammp_update.py" "$NEWPY"
else
    curl -fsSL "$RAW/beammp_update.py" -o "$NEWPY"
fi
chown "$SVC_USER:$SVC_GROUP" "$NEWPY"
grep -q 'magliasinaNG-beammp-update' "$NEWPY" || die "beammp_update.py is not the MagliasinaNG updater"
sudo -u "$SVC_USER" "$PY" -I "$NEWPY" --help >/dev/null || die "beammp_update.py does not run with $PY"
install -m 755 -o "$SVC_USER" -g "$SVC_GROUP" "$NEWPY" "$UPD/beammp_update.py"
rm -f "$NEWPY"
python3 - "$UPD/beammp_update.json" "$SD" "$BIN" "$UNIT_ARG" "$SUDO_SYSTEMCTL" "$BRANCH_ENV" <<'EOF'
import json, os, sys
path, sd, binary, unit, systemctl, branch = sys.argv[1:]
cfg = {}
if os.path.exists(path):
    with open(path) as f:
        cfg = json.load(f)
new = {"channel": "stable", "update_map": True, "update_beammp": True, "beammp_asset": "auto",
       "self_update": True, "self_update_branch": "main", "enforce_map": False, "force_restart_after_hours": 0,
       "verify_timeout_s": 180, "verify_extra_s_new_map": 600, "empty_recheck_s": 35,
       "restart": {"stop_timeout_s": 90}}
for k, v in new.items():  # keep what the owner already set
    if isinstance(v, dict):
        cfg.setdefault(k, {})
        for kk, vv in v.items():
            cfg[k].setdefault(kk, vv)
    else:
        cfg.setdefault(k, v)
cfg["server_dir"], cfg["server_binary"] = sd, binary
cfg["restart"].update({"method": "systemd", "unit": unit, "systemctl": systemctl})
if branch:
    cfg["self_update_branch"] = branch
with open(path + ".tmp", "w") as f:
    json.dump(cfg, f, indent=2, sort_keys=True)
    f.write("\n")
os.replace(path + ".tmp", path)
show = {k: cfg[k] for k in ("channel", "self_update_branch", "enforce_map", "restart")}
print("   " + path + ": " + json.dumps(show))
EOF
chown "$SVC_USER:$SVC_GROUP" "$UPD/beammp_update.json"
chmod 644 "$UPD/beammp_update.json"

# ------------------------------------------------------------------ 5. systemd units
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
say "systemd units"
if [ "$HAVE_UNIT" = 0 ]; then
    cat > "$TMP/$UNIT" <<EOF
[Unit]
Description=BeamMP server (MagliasinaNG)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$SVC_USER
WorkingDirectory=$SD
ExecStart=$BIN_PATH
StandardInput=null
Restart=on-failure
RestartSec=10
KillSignal=SIGTERM
TimeoutStopSec=60

[Install]
WantedBy=multi-user.target
EOF
    install -m 644 "$TMP/$UNIT" "/etc/systemd/system/$UNIT"
    info "wrote /etc/systemd/system/$UNIT (not enabled, not started)"
    if [ "$NEED_RULE" = 1 ]; then
        cat > "$TMP/sudoers" <<EOF
# MagliasinaNG updater: lets $SVC_USER start and stop the BeamMP unit only.
$SVC_USER ALL=(root) NOPASSWD: $SYSTEMCTL start $UNIT_BASE, $SYSTEMCTL stop $UNIT_BASE, $SYSTEMCTL restart $UNIT_BASE
EOF
        visudo -cf "$TMP/sudoers" >/dev/null || die "the sudoers rule does not check out"
        install -m 440 "$TMP/sudoers" /etc/sudoers.d/beammp-update
        info "wrote /etc/sudoers.d/beammp-update ($SVC_USER may run: systemctl start|stop|restart $UNIT_BASE)"
        NEED_RULE=0
    fi
else
    info "$UNIT exists: left as it is"
fi

cat > "$TMP/beammp-update.service" <<EOF
[Unit]
Description=MagliasinaNG BeamMP updater (map, BeamMP-Server, itself)
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=$SVC_USER
Group=$SVC_GROUP
WorkingDirectory=$UPD
ExecStart=$PY $UPD/beammp_update.py --once
# A server started with the "command" method must outlive this run (not used with the systemd method).
KillMode=process
TimeoutStartSec=4h
Nice=10
IOSchedulingClass=idle
PrivateTmp=true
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
install -m 644 "$TMP/beammp-update.service" /etc/systemd/system/beammp-update.service
install -m 644 "$TMP/beammp-update.timer" /etc/systemd/system/beammp-update.timer
systemctl daemon-reload
systemctl enable --now beammp-update.timer
info "beammp-update.timer enabled: $(systemctl list-timers beammp-update.timer --no-legend 2>/dev/null | head -n 1)"
chown -R "$SVC_USER:$SVC_GROUP" "$UPD"

# ------------------------------------------------------------------ summary
say "Done"
if [ "$NEED_RULE" = 1 ]; then
    warn "$SVC_USER has no password-free sudo rule for 'systemctl start|stop $UNIT_BASE'."
    warn "The updater downloads updates but cannot restart the server, so it applies nothing. Add with 'sudo visudo -f /etc/sudoers.d/beammp':"
    warn "    $SVC_USER ALL=(root) NOPASSWD: $SYSTEMCTL start $UNIT_BASE, $SYSTEMCTL stop $UNIT_BASE, $SYSTEMCTL restart $UNIT_BASE"
    warn "then run this script again (it writes the exact command form into beammp_update.json)."
fi
info "check now (no changes):  sudo -u $SVC_USER $PY $UPD/beammp_update.py --dry-run"
info "status:                  sudo -u $SVC_USER $PY $UPD/beammp_update.py --status"
info "log:                     journalctl -u beammp-update.service -e   (and $UPD/beammp_update.log)"
info "next timer run:          systemctl list-timers beammp-update.timer"
