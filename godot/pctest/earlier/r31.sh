cd TD_ROOT/prova; until grep -q "^ALL" out/b_30d.txt; do sleep 3; done
S=../work/b22.sh; B="--background=1 --traffic=1"; F="--carry=1 --least=8 --kmh=90 --metres=1400 --box=33,14,37,18"
bash $S "b31p|Q31a|120|$B --plan=quick|user_cold31" "b31p|J31|420|$B --plan=agnuzzo|user_x31" "b31p|K31A1|400|$B --plan=case|user_x31" "b31f|E31A1|240|$B $F|user_x31" "b31p|P31A1|500|$B --slow=14 --plan=lugano|user_x31"; echo FIRST
ENG=--gpu-profile bash $S "b31p|P31G|600|$B --slow=14 --plan=lugano|user_x31"
bash $S "b31p|K31F1|400|$B --far_roads=0 --plan=case|user_x31" "b31p|K31A2|400|$B --plan=case|user_x31" "b31f|E31A2|240|$B $F|user_x31" "b31p|L31menu|400|$B --plan=breaks --do=menu --times=2|user_x31"
ENG=--gpu-profile bash $S "b31p|N31F|300|$B --far_roads=0 --plan=passes|user_x31" "b31p|N31A|300|$B --plan=passes|user_x31"
bash $S "b31p|Q31b|120|$B --plan=quick|user_x31"; echo ALL
