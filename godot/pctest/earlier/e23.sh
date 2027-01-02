cd TD_ROOT/prova; S=../work/b22.sh
while [ "$(grep -c '^==' out/b_23d.txt)" -lt 6 ]; do sleep 3; done
bash $S "b23f|F23a2|400|--background=1 --traffic=0 --spawn=agno --road=a2 --metres=15000 --kmh=400|user_x23" "b23f|F23a2c|400|--background=1 --traffic=1 --spawn=agno --road=a2 --carry=1 --metres=15000 --kmh=380|user_x23"
