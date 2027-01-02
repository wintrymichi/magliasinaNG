. TD_ROOT/env.sh
till() { while [ $(date +%H%M%S) -lt $1 ]; do sleep 1; done; }
till 023312; python $B/work/prova.py slope 60 -- --time=3
till 023510; nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader; tasklist | grep -iE "godot|ticinodr"
python $B/work/prova.py fps2 150 -- --time=3 --full=1 --seconds=40; cp $B/prova/out/fps2_001.jpg $B/prova/out/f1.jpg
python $B/work/prova.py fps2 150 -- --time=3 --full=1 --seconds=40; tasklist | grep -iE "godot|ticinodr"; date
