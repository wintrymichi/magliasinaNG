cd TD_ROOT/prova; until grep -q "^ALL" out/b_33.txt; do sleep 3; done
S=../work/b22.sh; B="--background=1 --traffic=1"
bash $S "b33q|M33|500|$B --time=2 --plan=masts|user_x33" "b31q|M31|500|$B --time=2 --plan=masts|user_x31" "b33p|J33|420|$B --hours=2,6 --plan=agnuzzo|user_x33" "b33f|F33|430|--background=1 --traffic=0 --kmh=120 --metres=11000|user_x33" "b33f|F33c|430|$B --carry=1 --kmh=120 --metres=10500|user_x33" "b31f|F31c|430|$B --carry=1 --kmh=120 --metres=10500|user_x31"; echo ALL
