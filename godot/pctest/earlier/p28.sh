cd TD_ROOT/prova; S=../work/b22.sh; B="--background=1 --traffic=0"; F="--carry=1 --least=8 --kmh=90 --metres=1400 --box=33,14,37,18"
export PACK=TD_ROOT/luganoC
bash $S "b28p|K28C1|400|$B --plan=case|user_x28" "b28f|E28C1|240|$B $F|user_x28" "b28p|K28C2|400|$B --plan=case|user_x28" "b28f|E28C2|240|$B $F|user_x28"
