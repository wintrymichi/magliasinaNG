# bash place.sh <cars> <hours> <views> <sheet> [cols]
. TD_ROOT/env.sh; cd TD_ROOT/repo/godot/game; rm -f $B/shots/real/*
gd --headless --path . --import 2>&1 | grep -E "ERROR|WARN" | head
timeout 110 bash -c ". $B/env.sh; gd --path . res://tests/car_place.tscn -- --mute=1 --rumble=0 --packages=TD_DISK/zones --spawn=${SPAWN:-magliaso_paese} --out=TD_ROOT/shots/real --cars=$1 --hours=$2 --views=$3" 2>&1 | grep -E "GPU|SCRIPT|Parse|ERROR: [^0-9P]" | head -30
cd $B/shots/real; python ../../work/sheet.py ../$4.png ${5:-2} 960 $(ls -tr *.png)
