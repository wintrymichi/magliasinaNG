# bash g.sh <car index> <views> <out sheet> [cols]
. TD_ROOT/env.sh; cd TD_ROOT/repo/godot/game
gd --headless --path . --import 2>&1 | grep -E "ERROR|WARN" | head
rm -f $B/shots/g/*.png
timeout 60 bash -c ". $B/env.sh; gd --path . --script res://tests/car_look.gd -- TD_ROOT/shots/g --car=$1 --views=$2 $5 $6" 2>&1 | grep -E "ERROR|WARN|drawn|at:" | head
cd $B/shots/g; python ../../work/sheet.py ../$3.png ${4:-2} 960 $(for v in ${2//,/ }; do ls *_$v.png; done)
