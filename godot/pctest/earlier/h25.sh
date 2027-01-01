cd TD_ROOT/prova; S=../work/b22.sh
while [ "$(grep -c '^==' out/b_24.txt)" -lt 8 ]; do sleep 3; done
bash $S "b24p|S24|300|--traffic=1 --background=1 --plan=short|user_x24" "b23p|S23b|300|--traffic=1 --background=1 --plan=short|user_x23"
for n in 1 2; do for b in 24 25; do bash $S "b${b}p|V${b}_$n|500|--background=1 --traffic=0 --slow=25 --plan=fronts|user_x$b"; done; done
