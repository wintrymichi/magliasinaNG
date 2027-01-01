cd TD_ROOT/prova; true
S=../work/b22.sh; B="--background=1 --traffic=1 --plan=shops"; D=TD_ROOT
PACK=$D/luganoMixF bash $S "b33q|S33F1|600|$B|user_x33"; grep -q "SPOT shops1 h6" out/o_S33F1.log || { echo STOP; exit; }
for r in C1:luganoMix F2:luganoMixF C2:luganoMix; do PACK=$D/${r#*:} bash $S "b33q|S33${r%:*}|600|$B|user_x33"; done; echo ALL
