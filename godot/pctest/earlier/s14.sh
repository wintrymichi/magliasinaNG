# FPS and card memory, build 14 relief off/on against build ten
cd TD_ROOT/work
go(){ python idle.py; if [ $(python idle.py) -gt 180 ]; then export PRIO=normal; else export PRIO=low; fi; echo "priority $PRIO"; python dietro4.py "$@" || exit 4; }
C="--plan=rail --slow=25"
n=1
for l in mag lac; do for q in 3 2; do
 go "b14|S${n}_${l}_q${q}_r0|240|$C --line=$l --quality=$q --relief=0|user_b7"
 go "b14|S${n}_${l}_q${q}_r1|240|$C --line=$l --quality=$q --relief=1|user_b7"
 go "b10c|S${n}_${l}_q${q}_ten|240|$C --line=$l --quality=$q|user_b7"
done; done
L="--plan=looks --quality=3 --weather=0 --time=3 --cap=60"
go "b14|Lmag|400|$L --line=mag --spots=40,180,330,480,620|user_b7"
go "b14|Llac|400|$L --line=lac --spots=30,120,220,330|user_b7"
for a in 0 4; do
 go "b14|Fmag_aa$a|500|$L --line=mag --spots=180,480 --seq=0.02,0.25 --aa=$a|user_b7"
 go "b14|Flac_aa$a|500|$L --line=lac --spots=30,220 --seq=0.02,0.25 --aa=$a|user_b7"
done
n=2
for l in mag lac; do for q in 3 2; do
 go "b14|S${n}_${l}_q${q}_r0|240|$C --line=$l --quality=$q --relief=0|user_b7"
 go "b14|S${n}_${l}_q${q}_r1|240|$C --line=$l --quality=$q --relief=1|user_b7"
 go "b10c|S${n}_${l}_q${q}_ten|240|$C --line=$l --quality=$q|user_b7"
done; done
