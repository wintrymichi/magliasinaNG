. TD_ROOT/env.sh
till() { while [ $(date +%H%M%S) -lt $1 ]; do sleep 1; done; }
till 032008; nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader; tasklist | grep -iE "godot|ticinodr"
python $B/work/prova.py border 200 -- --time=3 --full=1 --amounts=0,2,4,0,4 --seconds=20
python $B/work/prova.py free 150 -- --time=3 --full=1 --seconds=40
for i in 1 2; do python $B/work/prova.py fps2 150 -- --time=3 --full=1 --seconds=40; done
python $B/work/prova.py free 150 -- --time=3 --full=1 --amount=0 --seconds=40
tasklist | grep -iE "godot|ticinodr"; date
