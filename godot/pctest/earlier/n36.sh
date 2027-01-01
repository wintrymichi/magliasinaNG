cd TD_ROOT/prova
S=../work/b22.sh; B="--background=1 --traffic=1"
bash $S "b36p|Q36a|400|$B --mist=1 --smoke=3 --time=6 --plan=short|user_cold36"
grep -aqi "SHADER ERROR\|SCRIPT ERROR" out/o_Q36a.log && { echo STOP; exit; }
[ -d user_x36 ] || cp -r user_cold36 user_x36; echo COLD
bash $S "b36p|R36|200|$B --plan=band|user_x36" "b35q|R35|200|$B --plan=band|user_x35"; echo BAND
bash $S "b36p|T36|500|$B --plan=seats|user_x36"; echo SEATS
bash $S "b36p|B36|700|--background=1 --traffic=0 --plan=beam|user_x36"; echo BEAM
bash $S "b36p|E36|260|--background=1 --traffic=0 --plan=edge|user_x36"; echo EDGE
bash $S "b36p|S36v1|600|$B --plan=shops|user_x36" "b35q|S35v1|600|$B --plan=shops|user_x35" "b35q|S35v2|600|$B --plan=shops|user_x35" "b36p|S36v2|600|$B --plan=shops|user_x36"
bash $S "b36p|N36|700|$B --mists=0,2 --smoke=3 --plan=nights|user_x36"; echo ALL
