cd TD_ROOT/prova; S=../work/b22.sh
while [ "$(grep -c '^==' out/b_23e.txt)" -lt 2 ]; do sleep 3; done
bash $S "b23f|F23d1|300|--background=1 --traffic=0 --spawn=agno --metres=9000 --kmh=400|user_x23" "b23f|F23d2|400|--background=1 --traffic=0 --spawn=agno --metres=15000 --kmh=400 --least=21|user_x23"
