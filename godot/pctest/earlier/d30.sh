cd TD_ROOT/work; until grep -q "Q30b exit" ../prova/out/b_30p.txt; do sleep 5; done
python get16.py godot-ticino-16-prova-b TD_ROOT/luganoD || exit 1
mkdir -p ../luganoMixD; python mixD.py
cd TD_ROOT/prova; S=../work/b22.sh; B="--background=1 --traffic=1"; F="--carry=1 --least=8 --kmh=90 --metres=1400 --box=33,14,37,18"; M=TD_ROOT/luganoMix
for r in "D D1" " M3" "D D2"; do set -- $r; if [ $# = 2 ]; then p=${M}D; t=$2; else p=$M; t=$1; fi
 PACK=$p bash $S "b30p|K30$t|480|$B --plan=case|user_x30" "b30f|E30$t|300|$B $F|user_x30"; done
for t in M D; do p=$M; [ $t = D ] && p=${M}D; PACK=$p bash $S "b30p|L30$t|480|$B --plan=glide|user_x30"; done
for n in 1 2; do for t in D M; do p=$M; [ $t = D ] && p=${M}D; PACK=$p ENG=--gpu-profile bash $S "b30p|N30$t$n|420|$B --plan=four|user_x30"; done; done
echo ALL
