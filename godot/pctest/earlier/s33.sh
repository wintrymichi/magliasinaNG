cd TD_ROOT/prova; until grep -q "^ALL\|^STOP" out/b_33l.txt; do sleep 3; done
S=../work/b22.sh; B="--background=1 --traffic=1 --plan=shops"; D=TD_ROOT
PACK=$D/luganoMixF bash $S "b33q|S33F1|600|$B|user_x33"; grep -q "shop views \[\[" out/o_S33F1.log || { echo STOP; exit; }
for r in C1:luganoMix F2:luganoMixF C2:luganoMix; do PACK=$D/${r#*:} bash $S "b33q|S33${r%:*}|600|$B|user_x33"; done; echo ALL
