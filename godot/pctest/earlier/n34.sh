cd TD_ROOT/prova; until grep -q "^ALL\|^STOP" out/b_33s.txt; do sleep 3; done
S=../work/b22.sh; B="--background=1 --traffic=1"
bash $S "b34p|Q34a|180|$B --mist=3 --smoke=3 --time=6 --plan=quick|user_cold34"
if ! grep -q "Q34a exit 0x0" out/b_34.txt || grep -ai "SHADER ERROR\|SCRIPT ERROR\|shader compilation\|^ERROR" out/o_Q34a.log | grep -qv "leaked at exit"; then echo STOP; exit; fi
bash $S "b34p|N34n|900|$B --mist=2 --smoke=3 --plan=nights|user_x34" "b34p|W34|600|--background=1 --traffic=0 --turn=0.4 --mist=0 --plan=puffs|user_x34" "b34p|A34|600|$B --mist=0 --smoke=3 --plan=lamps|user_x34" "b34p|N34m|900|$B --mist=2 --smoke=3 --plan=nights|user_x34"; echo ALL
