# go "<job>": waits until no game runs for a minute, then drives; again from the start if michi's game cut it off
go(){ while :; do
  python free.py || exit 3
  if [ $(python idle.py) -gt 180 ]; then export PRIO=normal; else export PRIO=low; fi
  echo "priority $PRIO $(date +%T)"; python dietro4.py "$1"; c=$?
  [ $c = 6 ] || [ $c = 3 ] || return 0
  echo "cut off, waiting"; done; }
