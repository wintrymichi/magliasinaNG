# paint.sh <tag> <project folder in prova or "repo"> [spawn] [cars] [hours] [views]: pictures of the cars in the map
cd TD_ROOT/work; export PRIO=normal; R=TD_ROOT; mkdir -p ../prova/out/p_$1
[ $2 = repo ] && P=$R/repo/godot/game || P=$R/prova/$2
while :; do python gap.py || exit 3
 python dietro_repo.py "$P|p_$1|280|res://tests/car_place.tscn -- --mute=1 --rumble=0 --packages=TD_GAME/zones --spawn=${3:-magliaso_paese} --out=$R/prova/out/p_$1 --cars=${4:-1} --hours=${5:-16.5} --views=${6:-front,side,rear,chase}|user_x20" | grep -E "^==|SCRIPT|running" | cut -c1-220; [ ${PIPESTATUS[0]} = 6 ] || break; done
grep -E "GPU|SHADER|SCRIPT|ERROR" ../prova/out/o_p_$1.log | grep -v leaked | head -12 | cut -c1-250
