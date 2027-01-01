cd TD_ROOT/work
J=TD_ROOT/prova/jet/godot/game; O=TD_ROOT/prova/out
A="--packages=TD_GAME/zones --mute=1 --rumble=0 --traffic=1 --background=1 --size=2560x1440"
export ENG="--disable-vsync"
for r in "Jtour|--spawn=agno --shots=$O/jet" "Jcar|--spawn=agno --car=1"; do
 while :; do python gap.py || exit 3
  export PRIO=normal; [ $(python idle.py) -gt 180 ] || export PRIO=low
  echo "priority $PRIO"; python dietro_jet.py "$J|${r%%|*}|600|res://tests/jet_tour.tscn -- $A ${r#*|}|user_jet"; c=$?; [ $c = 6 ] || [ $c = 3 ] || break; done; done
