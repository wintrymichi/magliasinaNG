cd TD_ROOT/prova; S=../work/b22.sh; B="--background=1 --traffic=0"; T="--background=1 --traffic=1"; F="--carry=1 --least=8 --kmh=90 --metres=1400 --box=33,14,37,18"; M=TD_ROOT/luganoMix
until grep -q "E30C1 exit" out/b_30v.txt; do sleep 5; done
PACK=$M bash $S "b30p|K30M1|420|$B --plan=case|user_x30" "b30f|E30M1|240|$B $F|user_x30"
echo FIRST
bash $S "b30p|K30A2|420|$B --plan=case|user_x30" "b30f|E30A2|240|$B $F|user_x30"
PACK=$M bash $S "b30p|K30M2|420|$B --plan=case|user_x30" "b30f|E30M2|240|$B $F|user_x30" "b30p|T30M|420|$T --plan=case|user_x30" "b30f|U30M|240|$T ${F}|user_x30"
echo SECOND
for n in 1 2; do PACK=$M ENG=--gpu-profile bash $S "b30p|G30M$n|150|$B --plan=passes|user_x30"; ENG=--gpu-profile bash $S "b30p|G30A$n|150|$B --plan=passes|user_x30"; done
PACK=$M bash $S "b30p|P30M1|500|$B --slow=14 --plan=lugano|user_x30" "b30p|H30M|300|$T --plan=hours|user_x30"
echo ALL
