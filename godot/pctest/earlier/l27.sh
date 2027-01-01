cd TD_ROOT/prova; S=../work/b22.sh; B="--background=1 --traffic=0"; F="--carry=1 --least=8 --kmh=90 --metres=1400 --box=33,14,37,18"
export PACK=TD_ROOT/luganoB
bash $S "b27p|K27B1|300|$B --plan=case|user_x27" "b27f|E27B1|240|$B $F|user_x27" "b27p|K27B2|300|$B --plan=case|user_x27" "b27f|E27B2|240|$B $F|user_x27"
