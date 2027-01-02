# b22.sh "<folder>|<tag>|<limit>|<options>|<user folder>"... : waits its turn, starts again if michi's game broke it off
cd TD_ROOT/work
for r in "$@"; do
 while :; do python gap.py || exit 3
  export PRIO=normal; [ $(python idle.py) -gt 180 ] || export PRIO=low
  echo "priority $PRIO"; python ${RUNNER:-dietro_x.py} "$r"; c=$?; [ $c = 6 ] || [ $c = 3 ] || break; done; done
