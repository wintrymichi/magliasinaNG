cd TD_ROOT/work
B="--traffic=1 --background=1"
for r in "X20fx|$B --plan=fx"; do
 while :; do python gap.py || exit 3
  export PRIO=normal; [ $(python idle.py) -gt 180 ] || export PRIO=low
  echo "priority $PRIO"; python dietro_x.py "b20p|${r%%|*}|400|${r#*|}|user_x20"; c=$?; [ $c = 6 ] || [ $c = 3 ] || break; done; done
