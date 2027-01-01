cd TD_ROOT/prova; until grep -q "^POSTO" out/b_posto.txt; do sleep 3; done
S=../work/b22.sh; B="--background=1 --traffic=0 --plan=edge"; G=TD_ROOT/luganoMixG
PACK=$G bash $S "b33e|E33G|260|$B|user_x33"
PACK=$G bash $S "b35e|E35G|260|$B|user_x35"
bash $S "b33e|E33v|260|$B|user_x33" "b35e|E35v|260|$B|user_x35"; echo ALL
