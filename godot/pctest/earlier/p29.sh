cd TD_ROOT/prova; S=../work/b22.sh; B="--background=1 --traffic=0"; F="--carry=1 --least=8 --kmh=90 --metres=1400 --box=33,14,37,18"
export PACK=TD_ROOT/luganoC
bash $S "b29p|K29C1|400|$B --plan=case|user_x29" "b29f|E29C1|240|$B $F|user_x29" "b29p|K29C2|400|$B --plan=case|user_x29" "b29f|E29C2|240|$B $F|user_x29"
