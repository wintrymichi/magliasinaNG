cd TD_ROOT/prova; S=../work/b22.sh
bash $S "b24p|V24_2|500|--background=1 --traffic=0 --slow=25 --plan=fronts|user_x24" "b25p|V25_2|500|--background=1 --traffic=0 --slow=25 --plan=fronts|user_x25"
bash $S "b23f|F23e1|200|--background=1 --traffic=0 --spawn=agno --metres=9000 --kmh=400|user_a23" "b23f|F23e2|360|--background=1 --traffic=0 --spawn=agno --metres=15000 --kmh=400 --least=21|user_a23"
