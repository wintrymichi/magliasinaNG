#!/bin/bash
# Tries the built app without its window, with the real releases (launcher_mac.yml; on any Mac: ./test_app.sh build/MagliasinaNG-mac.zip,
# it only writes into a new temporary folder). Needs about 10 GB of free disk and downloads about 5 GB.
set -euo pipefail
zip=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
here=$(cd "$(dirname "$0")" && pwd)
T="${RUNNER_TEMP:-$(mktemp -d)}/t"
mkdir "$T"; cd "$T"
ditto -xk "$zip" .
APP="$T/MagliasinaNG.app"; X="$APP/Contents/MacOS/MagliasinaNG"
export MAGLIASINA_LAUNCHER_DIR="$T/own" BEAMMAC_HOME="$T/BeamMac"
REL=https://github.com/wintrymichi/magliasinaNG/releases/download
ok() { echo "OK: $*"; }
die() { echo "FAIL: $*"; exit 1; }

"$X" --texts "$APP/Contents/Resources/Texts/keys.txt" || die "texts"
ok "texts in every language"

# BeamMac with a game that was never started, then started
U="$BEAMMAC_HOME/data/prefix/drive_c/users/player/AppData/Local/BeamNG/BeamNG.drive/current"; M="$U/mods"
mkdir -p "$BEAMMAC_HOME/data/prefix/drive_c/users/Public"
"$X" --places > places.txt; grep -q 'never started' places.txt || die "BeamMac without a user folder"
if "$X" --install stable; then die "installed without a user folder"; fi
mkdir -p "$M" "$U/temp/levels/magliaso_pura" "$U/temp/levels/other"
"$X" --places > places.txt; grep -q "$U" places.txt || die "BeamMac's user folder not found"
ok "BeamMac found"

# an older version put in by hand, off in the game's list; the update downloads only what changed
curl -fsSL --retry 4 -o "$M/magliaso_pura_v3.6.2.zip" "$REL/v3.6.2/magliaso_pura_v3.6.2.zip"
curl -fsSL -H "Authorization: Bearer ${GH_TOKEN:-}" https://api.github.com/repos/wintrymichi/magliasinaNG/releases/latest > latest.json
python3 - "$M/db.json" > newest.txt <<'P'
import json, sys
a = [a for a in json.load(open("latest.json"))["assets"] if a["name"].startswith("magliaso_pura") and a["name"].endswith(".zip")]
name = a[0]["name"]
print(name, a[0]["digest"][7:])
json.dump({"header": {"version": 1.1}, "mods": {
    "magliaso_pura_v3.6.2": {"active": False, "filename": "magliaso_pura_v3.6.2.zip", "fullpath": "/mods/magliaso_pura_v3.6.2.zip", "stat": {"modtime": 1766600000.125}},
    "new": {"active": False, "filename": name}, "zz_mng_test": {"active": True, "filename": "zz_mng_test.zip"},
    "car": {"active": False, "filename": "car.zip"},
    "multiplayermap": {"active": False, "filename": name, "fullpath": "/mods/multiplayer/" + name}}}, open(sys.argv[1], "w"))
P
read -r name sha < newest.txt
echo "newest: $name $sha"
"$X" --install v3.6.2 > adopt.txt; grep -q 'taken as installed' adopt.txt || die "the zip in mods not adopted"
"$X" --cost stable
"$X" --install stable | tee update.txt
grep -q 'built: ' update.txt || die "the update was not built from the old zip"
got=$(sed -n 's/.*built: \([0-9]*\) bytes.*/\1/p' update.txt); again=$(sed -n 's/.* \([0-9]*\) files taken from the release again.*/\1/p' update.txt)
[ "$got" -lt 200000000 ] || die "the update downloaded $got bytes"
[ "$again" = 0 ] || die "$again files could not be made from the old ones"
[ "$(shasum -a 256 "$M/$name" | cut -d' ' -f1)" = "$sha" ] || die "sha256 of $name"
[ ! -e "$M/magliaso_pura_v3.6.2.zip" ] && [ -e "$U/magliasina_previous/magliaso_pura_v3.6.2.zip" ] || die "the old version was not moved aside"
[ ! -e "$U/temp/levels/magliaso_pura" ] && [ -e "$U/temp/levels/other" ] || die "level cache"
if ls "$M" | grep part; then die "parts left"; fi
python3 - "$M/db.json" <<'P' || die "db.json"
import json, sys
m = json.load(open(sys.argv[1]))["mods"]
print({k: v["active"] for k, v in m.items()})
assert "magliaso_pura_v3.6.2" not in m and m["new"]["active"] is True and m["zz_mng_test"]["active"] is False
assert m["car"]["active"] is False and m["multiplayermap"]["active"] is False
P
ok "update: $got bytes instead of $(stat -f %z "$M/$name")"

"$X" --spawns | tee spawns.txt; grep -q 'spawn_magliaso=Magliaso' spawns.txt || die "start points"
"$X" --verify || die "verify"
"$X" --rollback; [ -e "$M/magliaso_pura_v3.6.2.zip" ] && [ ! -e "$M/$name" ] || die "going back"
"$X" --rollback; [ -e "$M/$name" ] && [ -e "$U/magliasina_previous/magliaso_pura_v3.6.2.zip" ] || die "and again"
ok "back and forth"
printf 'x' | dd of="$M/$name" bs=1 seek=1000000 conv=notrunc 2>/dev/null
if "$X" --verify; then die "a damaged zip passed"; fi
"$X" --remove
if ls "$M" | grep magliaso; then die "remove"; fi
ok "damage seen, map removed"

# a whole download, stopped halfway and resumed
code=0; MAGLIASINA_STOP_AFTER=150000000 "$X" --crono 002-Penudria || code=$?
[ $code = 3 ] || die "stop: exit $code"
part=$(stat -f %z "$M"/magliasina_crono_penudria.zip.part); [ "$part" -gt 100000000 ] || die "the part is $part bytes"
"$X" --crono 002-Penudria | tee crono.txt; grep -q "going on from" crono.txt || die "not resumed"
[ -e "$M/magliasina_crono_penudria.zip" ] || die "hill climb"
if ls "$M" | grep part; then die "parts left"; fi
ok "resumed from $part bytes"

"$X" --server || die "server"

# «Install everything». First BeamMac itself, the real one: the download, the check, the copy. Its own setup only runs on Apple Silicon.
export MAGLIASINA_FORCE_ARM=1 MAGLIASINA_NO_SPACE_CHECK=1 MAGLIASINA_APPS="$T/apps1" BEAMMAC_HOME="$T/real" MAGLIASINA_LAUNCHER_DIR="$T/own1"
code=0; "$X" --setup-tools | tee tools.txt || code=$?
[ -x "$T/apps1/BeamMac.app/Contents/Resources/BeamMac/bin/setup" ] || die "BeamMac not installed"
if [ "$(uname -m)" = arm64 ]; then
  [ $code = 0 ] || die "BeamMac's setup: exit $code"
  [ -f "$T/real/data/prefix/drive_c/Program Files (x86)/Steam/steam.exe" ] || die "Steam"
  "$X" --places | tee places.txt; grep -q "BeamNG.drive/current" places.txt || die "user folder"
  ok "BeamMac, Wine and Steam installed"
else
  [ $code = 1 ] && grep -q "Apple-Silicon" tools.txt || die "BeamMac's setup on Intel: exit $code"
  ok "BeamMac installed, and its refusal of Intel understood"
fi

# then the whole way with stand-ins for BeamMac's scripts, Steam and the game (nobody can sign in to Steam here)
export MAGLIASINA_APPS="$T/apps2" BEAMMAC_HOME="$T/stub" MAGLIASINA_LAUNCHER_DIR="$T/own2" MAGLIASINA_WAIT=20
"$here/test_beammac.sh" "$MAGLIASINA_APPS"
"$X" --setup | tee setup.txt || die "setup"
U="$T/stub/data/prefix/drive_c/users/runner/AppData/Local/BeamNG/BeamNG.drive/current"
[ -e "$U/mods/$name" ] || die "the map is not in the new user folder"
"$X" --play magliaso_pura | tee play.txt; grep -q "started: map" play.txt || die "play"
cat "$T/stub/calls.txt"
grep -q -- "wine .*steam.exe -silent -applaunch 284160 -gfx dx11 -level magliaso_pura/main.level.json" "$T/stub/calls.txt" || die "the game's arguments"
sleep 9                                     # the stand-in for the game ends
STUB_NO_GAME=1 "$X" --play magliaso_pura | tee play.txt; grep -q "started: menu" play.txt || die "play through BeamMac's script"
ok "from nothing to the game with one job"
unset MAGLIASINA_FORCE_ARM MAGLIASINA_APPS
export MAGLIASINA_LAUNCHER_DIR="$T/own"

# the self-update: the app takes itself for 0.0.1 and finds the same app on the draft release, when it is there already
code=0; MAGLIASINA_LAUNCHER_TAG=launcher-test MAGLIASINA_PRETEND_VERSION=0.0.1 "$X" --update-only || code=$?
[ $code = 0 ] || [ $code = 4 ] || die "self-update: exit $code"
codesign --verify --deep --strict "$APP" && "$X" --places > /dev/null || die "the app after the update"
if [ $code = 0 ]; then ok "self-update"; else echo "NOTE: no Mac launcher on the draft release yet, self-update not tried"; fi
echo "all OK"
