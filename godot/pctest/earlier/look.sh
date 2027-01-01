# look.sh after|before <cars...>: the damage pictures, waiting for a gap
cd TD_ROOT/work; R=TD_ROOT; export PRIO=normal; w=$1; shift
[ $w = after ] && P=$R/repo/godot/game || P=$R/prova/repo_before
for c in "$@"; do while :; do python gap.py || exit 3
 python dietro_repo.py "$P|D$w$c|150|res://tests/damage_look.tscn -- --out=$R/prova/out/dmg_$w --car=$c|user_test" | grep -E "^==|SCRIPT|Parse|running" | cut -c1-200; [ ${PIPESTATUS[0]} = 6 ] || break; done; done
