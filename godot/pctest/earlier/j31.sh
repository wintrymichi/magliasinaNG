cd TD_ROOT/prova; until grep -q "^ALL" out/b_31.txt; do sleep 4; done
S=../work/b22.sh; B="--background=1 --traffic=1"
bash $S "b31p|J31n|420|$B --hours=5,6 --plan=agnuzzo|user_x31" "b30p|J30n|420|$B --hours=5,6 --plan=agnuzzo|user_x30" "b31p|J31m|420|$B --hours=5,6 --plan=agnuzzo|user_x31" "b30p|J30m|420|$B --hours=5,6 --plan=agnuzzo|user_x30" "b31p|H31|300|$B --plan=hours|user_x31"; echo ALL
