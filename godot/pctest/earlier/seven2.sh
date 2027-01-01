. TD_ROOT/env.sh
till() { while [ $(date +%H%M%S) -lt $1 ]; do sleep 1; done; }
free() { for i in $(seq 90); do tasklist | grep -qiE "godot_v|ticinodrive" || break; sleep 2; done; }
till 050510; free; date
[ -d $B/prova/fresh_casa7 ] || python $B/work/fresh.py casa7 100 --plan=blows --kinds=house --time=3
free; python $B/work/fresh.py primo7 100 --plan=first --time=3
free; python $B/work/fresh.py notte7 100 --plan=first --time=6
till 051002; free; date
P="python $B/work/prova.py"
$P border 160 -- --time=3 --full=1 --amounts=0,2,4 --seconds=20; free
$P free 170 -- --time=3 --full=1 --seconds=40 --amount=2; free
$P free 170 -- --time=3 --full=1 --seconds=40 --amount=4; free
$P race 420 -- --time=3 --full=1 --line=105 --kmh=60 --amount=2
date; tasklist | grep -iE "godot|ticinodr"
