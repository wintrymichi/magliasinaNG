cd TD_ROOT/prova; until grep -q "^ALL\|^STOP" out/b_36.txt; do sleep 3; done
bash ../work/b22.sh "b36e|T36b|400|--background=1 --traffic=0 --plan=seats2|user_x36"; echo ALL
