#!/bin/bash
# MagliasinaNG installer for macOS (Apple Silicon) with BeamMac.
#
# BeamMac (https://github.com/jx-grxf/BeamMac) runs the Windows BeamNG.drive in Wine, with Direct3D 11 translated to
# Metal. The map is a normal mod, so on a Mac it only has to land in the mods folder inside BeamMac's Wine prefix.
# This script does what the Windows launcher does on install: it downloads the map zips from GitHub (a stopped
# download goes on where it stopped), removes older versions of the map, clears the game's cache of the old map and
# turns the new zips on in mods/db.json.
#
# Use (in Terminal):
#   bash <(curl -fsSL https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/mac/install_mac.sh)
#   (asks Stable / Nightly / Lite / Remove; add --stable, --nightly, --lite or --remove after the ")" to skip the
#   question, --mods DIR to give the mods folder by hand)
#
# Only bash 3.2, curl and osascript (JavaScript for db.json), which every Mac has. Nothing is installed.

set -euo pipefail

REPO="wintrymichi/magliasinaNG"
API="https://api.github.com/repos/$REPO/releases"
LEVEL="magliaso_pura"

channel=""
mods=""
while [ $# -gt 0 ]; do
  case "$1" in
    --stable) channel=stable ;;
    --nightly) channel=nightly ;;
    --lite) channel=lite ;;
    --remove) channel=remove ;;
    --mods) shift; mods="${1:-}" ;;
    -h|--help) echo "Options: --stable --nightly --lite --remove --mods DIR"; exit 0 ;;
    *) echo "Unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
  shift
done

say() { printf '%s\n' "$*"; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------------------------------------- the mods folder

# BeamMac keeps its Wine prefix in BEAMMAC_HOME/data/prefix (default ~/Library/Application Support/BeamMac). Like
# BeamMac itself, take the newest "mods" folder below a BeamNG folder in the prefix users' AppData/Local.
find_mods() {
  local home="${BEAMMAC_HOME:-$HOME/Library/Application Support/BeamMac}"
  local users="$home/data/prefix/drive_c/users"
  [ -d "$users" ] || return 1
  local best="" best_t=0 d t
  while IFS= read -r d; do
    case "$d" in *[Bb]eam[Nn][Gg]*) ;; *) continue ;; esac
    t=$(stat -f %m "$d" 2>/dev/null || echo 0)
    if [ "$t" -gt "$best_t" ]; then best="$d"; best_t="$t"; fi
  done < <(find "$users" -maxdepth 7 -type d -name mods -path '*/AppData/Local/*' 2>/dev/null)
  [ -n "$best" ] || return 1
  printf '%s\n' "$best"
}

if [ -z "$mods" ]; then
  mods=$(find_mods) || die "BeamNG's mods folder was not found in BeamMac.
Install BeamMac (https://github.com/jx-grxf/BeamMac), start BeamNG.drive once from it and quit the game,
then run this again. If BeamMac lives on another disk, set BEAMMAC_HOME or pass --mods <folder>."
fi
[ -d "$mods" ] || die "no such folder: $mods"
user_dir=$(cd "$mods/.." && pwd)
say "BeamNG mods folder: $mods"

if pgrep -f 'BeamNG.drive.x64.exe' >/dev/null 2>&1; then
  die "BeamNG.drive is running. Quit the game first (BeamMac's Stop button), then run this again."
fi

# ---------------------------------------------------------------------------------------------- which version

ram_gb=$(( $(sysctl -n hw.memsize 2>/dev/null || echo 0) / 1073741824 ))
if [ -z "$channel" ]; then
  say ""
  say "Which version of the Malcantone map?"
  say "  1) Stable  - the latest release (recommended, 32 GB of memory)"
  say "  2) Nightly - newer, not fully tested"
  say "  3) Lite    - fewer details for 16 GB of memory (test build)"
  say "  4) Remove the map"
  [ "$ram_gb" -gt 0 ] && [ "$ram_gb" -le 16 ] && say "  This Mac has ${ram_gb} GB of memory: Lite is the better choice."
  printf 'Choice [1]: '
  read -r answer || answer=1
  case "${answer:-1}" in
    1) channel=stable ;; 2) channel=nightly ;; 3) channel=lite ;; 4) channel=remove ;;
    *) die "no such choice: $answer" ;;
  esac
fi

# ---------------------------------------------------------------------------------------------- db.json

# mods/db.json through JavaScript for Automation (every Mac has it; no python or jq needed). Arguments: the db.json
# path, a "|"-separated list of removed zips and one of installed zips. Removed zips lose their entry, installed zips
# are turned on (the game turns every mod off after a game update), test overlays zz_mng* are turned off. A copy of
# the old file is kept as db.json.bak.
fix_db() {
  [ -f "$mods/db.json" ] || return 0
  osascript -l JavaScript - "$mods/db.json" "$1" "$2" <<'JS' || say "mods/db.json not changed (turn the map on in the game's mod manager)."
ObjC.import('Foundation');
function fixDb(text, gone, ours) {
  var root = JSON.parse(text);
  if (!root || typeof root.mods !== 'object' || root.mods === null) return null;
  var changed = 0;
  Object.keys(root.mods).forEach(function (key) {
    var e = root.mods[key];
    if (!e || typeof e !== 'object') return;
    var file = (typeof e.filename === 'string' && e.filename.length) ? e.filename : key + '.zip';
    file = file.replace(/\\/g, '/').split('/').pop().toLowerCase();
    if (gone.indexOf(file) >= 0 && ours.indexOf(file) < 0) { delete root.mods[key]; changed++; }
    else if (ours.indexOf(file) >= 0 && e.active !== true) { e.active = true; changed++; }
    else if (file.indexOf('zz_mng') === 0 && e.active !== false) { e.active = false; changed++; }
  });
  return changed ? JSON.stringify(root, null, 2) : null;
}
function list(s) { return s ? s.toLowerCase().split('|').filter(function (x) { return x.length; }) : []; }
function run(argv) {
  var path = argv[0];
  var text = $.NSString.stringWithContentsOfFileEncodingError(path, $.NSUTF8StringEncoding, null);
  if (text.isNil()) return 'mods/db.json not read';
  var out = fixDb(text.js, list(argv[1]), list(argv[2]));
  if (out === null) return 'mods/db.json: nothing to change';
  $.NSFileManager.defaultManager.removeItemAtPathError(path + '.bak', null);
  $.NSFileManager.defaultManager.copyItemAtPathToPathError(path, path + '.bak', null);
  if (!$(out).writeToFileAtomicallyEncodingError(path, true, $.NSUTF8StringEncoding, null)) return 'mods/db.json not written';
  return 'mods/db.json updated (old copy in db.json.bak)';
}
JS
}

clear_cache() {
  local cache="$user_dir/temp/levels/$LEVEL"
  if [ -d "$cache" ]; then rm -rf "$cache" && say "Cleared the game's cache of the old map."; fi
}

# The map zips in mods (magliaso_pura*.zip) other than the ones named in $1 ("|"-separated): removed.
remove_others() {
  local keep="|$1|" gone="" f name
  for f in "$mods"/"$LEVEL"*.zip "$mods"/"$LEVEL"*.zip.part; do
    [ -e "$f" ] || continue
    name=$(basename "$f")
    case "$keep" in *"|$name|"*) continue ;; esac
    rm -f "$f" && say "Removed $name" >&2
    gone="$gone|$name"
  done
  printf '%s\n' "${gone#|}"
}

if [ "$channel" = remove ]; then
  gone=$(remove_others "")
  clear_cache
  fix_db "$gone" ""
  say "The map was removed."
  exit 0
fi

# ---------------------------------------------------------------------------------------------- download

case "$channel" in
  stable) url="$API/latest" ;;
  nightly) url="$API/tags/nightly" ;;
  lite) url="$API/tags/lite-test" ;;
esac
json=$(curl -fsSL -H 'Accept: application/vnd.github+json' "$url") || die "GitHub did not answer ($url). Check the connection and try again."
tag=$(printf '%s' "$json" | grep -o '"tag_name": *"[^"]*"' | head -1 | sed 's/.*"\([^"]*\)"$/\1/')
urls=$(printf '%s' "$json" | grep -o '"browser_download_url": *"[^"]*"' | sed 's/.*"\(https[^"]*\)"$/\1/' \
  | grep "/${LEVEL}[^/]*\.zip$" || true)
[ -n "$urls" ] || die "the release $tag has no map zip."
if [ "$channel" != lite ]; then urls=$(printf '%s\n' "$urls" | grep -v '_lite' || true); fi
say "Version: $tag"

need=0
for u in $urls; do
  size=$(printf '%s' "$json" | tr -d '\n' | tr '{' '\n' | grep -F "\"$u\"" | grep -o '"size": *[0-9]*' | head -1 | grep -o '[0-9]*$' || echo 0)
  need=$(( need + ${size:-0} ))
done
free_kb=$(df -k "$mods" | awk 'NR==2 {print $4}')
if [ "$need" -gt 0 ] && [ $(( free_kb * 1024 )) -lt $(( need + 2147483648 )) ]; then
  die "not enough free disk: $(( need / 1073741824 + 2 )) GB needed, $(( free_kb / 1048576 )) GB free."
fi

installed=""
for u in $urls; do
  name=$(basename "$u")
  installed="$installed|$name"
  if [ -f "$mods/$name" ]; then say "$name is already there."; continue; fi
  say "Downloading $name ..."
  tries=0
  until curl -fL --retry 3 -C - -o "$mods/$name.part" "$u"; do
    tries=$(( tries + 1 ))
    [ "$tries" -lt 5 ] || die "the download of $name stopped. Run the script again: it goes on where it stopped."
    sleep $(( 2 + tries * 3 ))
  done
  mv -f "$mods/$name.part" "$mods/$name"
done
installed="${installed#|}"

# ---------------------------------------------------------------------------------------------- clean up

gone=$(remove_others "$installed")
[ -n "$gone" ] && clear_cache
fix_db "$gone" "$installed"

say ""
say "Done: Malcantone $tag is installed and turned on."
say "Start BeamNG.drive from BeamMac, then Freeroam -> Malcantone - Magliaso, Pura and around."
say "The first load is slow (the game converts the map's shapes); the next ones are faster."
