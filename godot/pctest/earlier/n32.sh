cd TD_ROOT/prova; until grep -q "^ALL" out/b_31j.txt; do sleep 4; done
S=../work/b22.sh; B="--background=1 --traffic=1"
bash $S "b30p|J30n|420|$B --hours=5,6 --plan=agnuzzo|user_x30"; echo JUNCTION
bash $S "b32p|Q32a|180|$B --mist=3 --smoke=3 --time=6 --plan=quick|user_cold32"
if ! grep -q "Q32a exit 0x0" out/b_32.txt || grep -aqi "SHADER ERROR\|SCRIPT ERROR\|shader compilation\|^ERROR" out/o_Q32a.log; then echo STOP; exit; fi
rm -rf user_x32; cp -r user_cold32 user_x32
bash $S "b31p|N31n|600|$B --mist=1 --smoke=3 --mists=0,1 --plan=nights|user_x31" "b32p|N32n|900|$B --mist=2 --smoke=3 --plan=nights|user_x32" "b32p|W32|600|$B --mist=0 --plan=puffs|user_x32" "b31p|N31m|600|$B --mist=1 --smoke=3 --mists=0,1 --plan=nights|user_x31" "b32p|N32m|900|$B --mist=2 --smoke=3 --plan=nights|user_x32"; echo ALL
