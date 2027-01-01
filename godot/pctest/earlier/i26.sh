cd TD_ROOT/prova; S=../work/b22.sh; B="--traffic=1 --background=1"
bash $S "b26p|H26|300|$B --plan=hours|user_x26" "b26p|L26both|400|$B --plan=breaks --do=both --times=6|user_x26" "b26p|S26|300|$B --plan=short|user_x26" "b26p|Q26a|120|$B --plan=quick|user_x26" "b26p|Q26b|120|$B --plan=quick|user_cold26" "b26p|Q26c|120|$B --plan=quick|user_x26"
