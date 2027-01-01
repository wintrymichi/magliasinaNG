cd TD_ROOT/prova; until grep -q "^ALL\|^STOP" out/b_d34.txt; do sleep 3; done
S=../work/b22.sh; B="--background=1 --traffic=1"; G=TD_ROOT/luganoMixG
bash $S "b35p|Q35a|400|$B --mist=1 --smoke=3 --time=6 --plan=short|user_cold35"
grep -aqi "SHADER ERROR\|SCRIPT ERROR" out/o_Q35a.log && { echo STOP; exit; }
echo COLD
PACK=$G bash $S "b35p|H35|900|$B --plan=hops|user_x35"
PACK=$G bash $S "b34h|H34|900|$B --plan=hops|user_x34"; echo HOPS
PACK=$G bash $S "b35p|S35G1|600|$B --plan=shops|user_x35"
bash $S "b35p|J35|420|$B --hours=2,6 --plan=agnuzzo|user_x35" "b35p|M35|500|$B --time=2 --plan=masts|user_x35" "b35p|N35|700|$B --mists=0,2 --smoke=3 --plan=nights|user_x35"
PACK=$G bash $S "b35p|S35G2|600|$B --plan=shops|user_x35"
bash $S "b35p|H35v|700|$B --rounds=3 --plan=hops|user_x35"; echo ALL
