cd TD_ROOT/prova; S=../work/b22.sh; L=TD_ROOT/lugano
bash $S "b24p|V24_2|500|--background=1 --traffic=0 --slow=25 --plan=fronts|user_x24" "b25p|V25_2|500|--background=1 --traffic=0 --slow=25 --plan=fronts|user_x25"
for n in 1 2; do for k in A B; do PACK=$L$k bash $S "b27p|P27$k$n|500|--background=1 --traffic=0 --slow=14 --plan=lugano|user_x27"; done; done
for n in 1 2; do for k in A B; do PACK=$L$k bash $S "b27f|D27$k$n|240|--background=1 --traffic=0 --slow=14 --carry=1 --least=8 --kmh=90 --metres=1400 --box=33,14,37,18|user_x27"; done; done
bash $S "b23f|F23e1|200|--background=1 --traffic=0 --spawn=agno --metres=9000 --kmh=400|user_a23" "b23f|F23e2|360|--background=1 --traffic=0 --spawn=agno --metres=15000 --kmh=400 --least=21|user_a23"
