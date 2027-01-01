cd TD_ROOT/prova; until grep -q "^ALL\|^STOP" out/b_34b.txt; do sleep 3; done
PACK=TD_ROOT/luganoMixG bash ../work/b22.sh "b34p|S34G2|600|--background=1 --traffic=1 --plan=shops|user_x34"; echo ALL
