cd TD_ROOT/prova; until grep -q "^ALL\|^STOP" out/b_33s.txt && grep -q "files$" out/mixG.txt; do sleep 3; done
S=../work/b22.sh; B="--background=1 --traffic=1 --plan=shops"; D=TD_ROOT
PACK=$D/luganoMixG bash $S "b33q|S33G1|600|$B|user_x33"; echo G1
PACK=$D/luganoMixG bash $S "b34p|S34G1|600|$B|user_x34"
PACK=$D/luganoMixG bash $S "b33q|S33G2|600|$B|user_x33"; echo ALL
