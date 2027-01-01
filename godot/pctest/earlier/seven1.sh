. TD_ROOT/env.sh
till() { while [ $(date +%H%M%S) -lt $1 ]; do sleep 1; done; }
till 044505; date; tasklist | grep -iE "godot|ticinodr"
python $B/work/quits2.py 4 7; python $B/work/quits2.py 1 1,5,7
[ $(date +%H%M) -lt 0448 ] && python $B/work/fresh.py auto7 100 --plan=blows --kinds=vehicle --time=3 
[ $(date +%H%M%S) -lt 044845 ] && python $B/work/fresh.py casa7 70 --plan=blows --kinds=house --time=3
date; tasklist | grep -iE "godot|ticinodr"
