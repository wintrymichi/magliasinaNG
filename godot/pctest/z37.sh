# build 37 with the 87 new packs (N) and, from the same disk, with the packs of version 14 (O)
cd TD_ROOT/prova
N=TD_ROOT/prova/z16/set; O=TD_DISK_zone_14; B="--background=1"
U="user_z37/Roaming/Godot/app_userdata/Ticino Drive"; mkdir -p "$U" user_z37/Local; cp "user_x36/Roaming/Godot/app_userdata/Ticino Drive/"{driving,graphics,settings}.cfg "$U/"
[ -d user_o37 ] || cp -r user_z37 user_o37
n() { PACK=$N bash ../work/b22.sh "b37z|$1|$2|$B $3|user_z37"; }
o() { PACK=$O bash ../work/b22.sh "b37z|$1|$2|$B $3|user_o37"; }
n A1 900 "--plan=start"; n A2 400 "--plan=start"; n A3 400 "--plan=start"; n A4 400 "--plan=start"
n AT 2400 "--traffic=0 --plan=ten"
n AP 900 "--traffic=0 --plan=pale"; n AB 900 "--traffic=0 --plan=beam"; n AS 900 "--traffic=0 --plan=seats2"; n AR 600 "--traffic=0 --plan=band"; n AE 600 "--traffic=0 --plan=edge"
n AF 900 "--traffic=0 --plan=shops"; o OF 900 "--traffic=0 --plan=shops"; n AN 900 "--traffic=0 --plan=nights --mists=0"; o ON 900 "--traffic=0 --plan=nights --mists=0"
o OT 2400 "--traffic=0 --plan=ten"
n AC 1200 "--plan=cross --line=a2 --kmh=100 --seconds=420"; n AV 1200 "--plan=cross --line=town --kmh=45 --seconds=420"
mkdir -p z16/set2; for f in z16/set/*.pck; do cp "$f" z16/set2/; done; echo COPIED; N=TD_ROOT/prova/z16/set2
n AT2 2400 "--traffic=0 --plan=ten"
n AU 9000 "--traffic=0 --plan=tour"; n AJ 9000 "--traffic=0 --plan=joins"; o OU 9000 "--traffic=0 --plan=tour"
o OU 9000 "--traffic=0 --plan=tour"
n AR2 1800 "--traffic=0 --plan=left"
o OJ 9000 "--traffic=0 --plan=joins"
n AV2 1200 "--plan=cross --line=town --kmh=28 --seconds=420"
n AT3 2400 "--traffic=0 --plan=ten"; o OT3 2400 "--traffic=0 --plan=ten"
echo ALL
