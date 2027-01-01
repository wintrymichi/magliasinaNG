cd TD_ROOT/prova
N=TD_ROOT/prova/z16/set; O=TD_DISK_zone_14; B="--background=1"
U="user_z37/Roaming/Godot/app_userdata/Ticino Drive"; mkdir -p "$U" user_z37/Local; cp "user_x36/Roaming/Godot/app_userdata/Ticino Drive/"{driving,graphics,settings}.cfg "$U/"
[ -d user_o37 ] || cp -r user_z37 user_o37
n() { PACK=$N bash ../work/b22.sh "b37z|$1|$2|$B $3|user_z37"; }
o() { PACK=$O bash ../work/b22.sh "b37z|$1|$2|$B $3|user_o37"; }
N=TD_ROOT/prova/z16/set2; sleep 240
o OU 9000 "--traffic=0 --plan=tour"
n AR2 1800 "--traffic=0 --plan=left"
o OJ 9000 "--traffic=0 --plan=joins"
n AV2 1200 "--plan=cross --line=town --kmh=28 --seconds=420"
n AT3 2400 "--traffic=0 --plan=ten"; o OT3 2400 "--traffic=0 --plan=ten"
echo ALL
