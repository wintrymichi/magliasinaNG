#!/bin/bash
# A stand-in for BeamMac.app in the folder $1: the same script names, made-up Steam and game (test_app.sh).
set -euo pipefail
B="$1/BeamMac.app/Contents/Resources/BeamMac/bin"
mkdir -p "$B"
cat > "$B/setup" <<'S'
#!/bin/bash
mkdir -p "$BEAMMAC_HOME"; echo "setup $*" >> "$BEAMMAC_HOME/calls.txt"
S="$BEAMMAC_HOME/data/prefix/drive_c/Program Files (x86)/Steam"
for i in 1 2 3 4 5 6; do printf '\033[1;36m==>\033[0m [%s/6] step\n' $i; printf '###   50.0%%\r'; sleep 0.2; done
mkdir -p "$BEAMMAC_HOME/engines/BeamNG.app/Contents/MacOS" "$S/config" "$S/steamapps" "$BEAMMAC_HOME/data/prefix/drive_c/users/Public" "$BEAMMAC_HOME/data/prefix/drive_c/users/runner"
touch "$BEAMMAC_HOME/engines/BeamNG.app/Contents/MacOS/wine" "$S/steam.exe"
S
cat > "$B/beamng" <<'S'
#!/bin/bash
echo "beamng $*" >> "$BEAMMAC_HOME/calls.txt"
S="$BEAMMAC_HOME/data/prefix/drive_c/Program Files (x86)/Steam"; M="$S/steamapps/appmanifest_284160.acf"
state() { printf '"AppState"\n{\n\t"appid"\t\t"284160"\n\t"StateFlags"\t\t"%s"\n\t"BytesToDownload"\t\t"1000000"\n\t"BytesDownloaded"\t\t"%s"\n}\n' "$1" "$2" > "$M"; }
case "$*" in
  *--steam-only*) [ -n "${STUB_NO_LOGIN:-}" ] || (sleep 2; printf '"users"\n{\n\t"1"\n\t{\n\t\t"AccountName"\t\t"x"\n\t}\n}\n' > "$S/config/loginusers.vdf") > /dev/null 2>&1 & ;;
  *--install-game*) (sleep 1; for n in 100000 500000 900000; do state 1026 $n; sleep 2; done
      mkdir -p "$S/steamapps/common/BeamNG.drive/Bin64"; touch "$S/steamapps/common/BeamNG.drive/Bin64/BeamNG.drive.x64.exe"; state 4 1000000) > /dev/null 2>&1 & ;;
esac
exit 0
S
cat > "$B/wine" <<'S'
#!/bin/bash
echo "wine $*" >> "$BEAMMAC_HOME/calls.txt"
case "$*" in
  reg*) echo '    ActiveUser    REG_DWORD    0x1a2b3c' ;;
  *-applaunch*) [ -n "${STUB_NO_GAME:-}" ] || (exec -a 'C:\BeamNG.drive\Bin64\BeamNG.drive.x64.exe' sleep 8) > /dev/null 2>&1 & ;;
esac
exit 0
S
chmod +x "$B"/*
