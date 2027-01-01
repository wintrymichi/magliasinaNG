cd TD_ROOT/work; . ./go.sh
O="--plan=spot"
go "b18|L1new|700|$O --switches=1|user_m1"
export PACK=TD_GAME_zone_vecchie
go "b18|L1old|300|$O|user_m2"
unset PACK
go "b18|L2new|300|$O|user_m1"
export PACK=TD_GAME_zone_vecchie
go "b18|L2old|300|$O|user_m2"
