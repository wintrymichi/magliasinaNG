cd TD_ROOT/prova; until grep -q "^ALL\|^STOP" out/b_33g.txt; do sleep 3; done
S=../work/b22.sh; B="--background=1 --traffic=1"
bash $S "b34p|N34n|900|$B --mist=2 --smoke=3 --plan=nights|user_x34" "b34p|W34|600|--background=1 --traffic=0 --turn=0.4 --mist=0 --plan=puffs|user_x34" "b34p|A34|600|$B --mist=0 --smoke=3 --plan=lamps|user_x34" "b34p|N34m|900|$B --mist=2 --smoke=3 --plan=nights|user_x34"; echo ALL
