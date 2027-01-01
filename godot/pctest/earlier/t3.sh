cd TD_ROOT/prova; until grep -q "^ALL" out/b_t2.txt; do sleep 3; done
bash ../work/b22.sh "b36e|W36|400|--background=1 --traffic=0 --plan=pale|user_x36"; echo ALL
