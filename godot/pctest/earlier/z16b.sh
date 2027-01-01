cd TD_ROOT/prova; until grep -q "^ALL" out/b_z16.txt; do sleep 3; done
U="user_z16c/Roaming/Godot/app_userdata/Ticino Drive"; mkdir -p "$U" user_z16c/Local; cp "user_x36/Roaming/Godot/app_userdata/Ticino Drive/"{driving,graphics,settings}.cfg "$U/"
export PACK=TD_ROOT/prova/z16/set
bash ../work/b22.sh "b36z|ZS3|600|--background=1 --plan=start|user_z16c" "b36z|ZS4|300|--background=1 --plan=start|user_z16c"; echo ALL
