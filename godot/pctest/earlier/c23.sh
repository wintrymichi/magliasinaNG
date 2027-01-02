cd TD_ROOT/prova; B="--traffic=1 --background=1"; S=../work/b22.sh
bash $S "b23p|L23both|400|$B --plan=breaks --do=both --times=9|user_x23" "b23p|L23leap|400|$B --plan=breaks --do=leap --times=9|user_x23" \
 "b23f|F23carry|400|$B --spawn=agno --carry=1 --metres=14000 --kmh=400|user_x23" "b23f|F23drive|400|$B --spawn=agno --metres=9000 --kmh=380|user_x23" \
 "b23p|S23|300|$B --plan=short|user_x23" "b22p|S22|300|$B --plan=short|user_x22"
