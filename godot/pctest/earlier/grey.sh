cd TD_ROOT/work; . ./go.sh
go "b18|G0new|600|--plan=grey|user_m1"
export PACK=TD_GAME_zone_vecchie
go "b18|G0old|600|--plan=grey|user_m2"
unset PACK
bash s18.sh > ../prova/out/b_S18.txt 2>&1
