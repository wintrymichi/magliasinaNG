cd TD_ROOT/prova; S=../work/b22.sh; B="--background=1 --traffic=0"
bash ../work/m27.sh
export PACK=TD_ROOT/luganoB
bash $S "b27p|K27B1|400|$B --plan=case|user_x27" "b27p|K27B2|400|$B --plan=case|user_x27"
unset PACK
bash $S "b23f|F23e3|220|$B --spawn=agno --metres=9000 --kmh=240|user_a23"
