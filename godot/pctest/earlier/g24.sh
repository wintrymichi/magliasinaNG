cd TD_ROOT/prova; S=../work/b22.sh; B="--traffic=1 --background=1"
bash ../work/f23.sh > out/b_23f.txt 2>&1
bash $S "b24p|L24both|400|$B --plan=breaks --do=both --times=6|user_x24" "b24p|H24hard|300|$B --plan=hard|user_x24" "b24p|X24fx|300|$B --plan=fx|user_cold24" "b24p|H24|300|$B --plan=hours|user_x24"
for n in 1 2; do for k in A B; do PACK=TD_ROOT/lugano$k bash $S "b24p|G$k$n|500|--background=1 --traffic=0 --slow=25 --plan=lugano|user_x24"; done; done
