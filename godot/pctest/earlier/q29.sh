cd TD_ROOT/prova; S=../work/b22.sh; B="--background=1 --traffic=0"; export PACK=TD_ROOT/luganoB
bash $S "b29p|W29|400|$B --plan=case|user_x29"
for n in 1 2; do for k in plain early small; do o=""; [ $k = plain ] || o="--many=$k"
ENG=--gpu-profile bash $S "b29p|G29$k$n|150|$B --plan=passes $o|user_x29"; done; done
bash $S "b29p|K29B1|400|$B --plan=case|user_x29" "b29p|K29B2|400|$B --plan=case|user_x29"
for n in 1 2; do bash $S "b29p|P29B$n|500|$B --slow=14 --plan=lugano|user_x29"; done
