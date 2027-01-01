cd TD_ROOT/work
go(){ if [ $(python idle.py) -gt 180 ]; then export PRIO=normal; else export PRIO=low; fi; echo "priority $PRIO"; python dietro4.py "$@" || exit 4; }
L="--plan=looks --quality=3 --weather=0 --time=3 --cap=60"
go "b14b|Lmag|400|$L --line=mag --spots=40,180,330,480,620|user_b7"
go "b14b|Llac|400|$L --line=lac --spots=30,120,220,330|user_b7"
for a in 0 4; do
 go "b14b|Fmag_aa$a|500|$L --line=mag --spots=180,480 --seq=0.02,0.25 --aa=$a|user_b7"
 go "b14b|Flac_aa$a|500|$L --line=lac --spots=30,220 --seq=0.02,0.25 --aa=$a|user_b7"
done
go "b14b|PN|300|--plan=rail --slow=25 --line=mag --quality=3 --relief=1 --shotnew=1|user_b7"
