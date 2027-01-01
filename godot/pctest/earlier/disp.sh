# the three tests that need a display, when nobody else runs a game
cd TD_ROOT/work; export PRIO=normal; R=TD_ROOT; mkdir -p ../prova/out/cars_t
for r in "cars_test.tscn -- --out=$R/prova/out/cars_t" "first_blow_test.tscn --" "draw_ahead_test.tscn --"; do t=${r%%.*}
 while :; do python gap.py || exit 3; python dietro_repo.py "$R/repo/godot/game|$t|240|res://tests/$r|user_test" | grep -E "^==|running" | cut -c1-200; [ ${PIPESTATUS[0]} = 6 ] || break; done
 grep -vE "leaked|^ *at:|^$" ../prova/out/o_$t.log | tail -25 | cut -c1-260; done
