cd TD_ROOT/prova; B="--traffic=1 --background=1"
bash ../work/b22.sh "b22p|M22menu|400|$B --plan=breaks --do=menu --times=8|user_x22" "b22p|T22mine|600|$B --plan=grass_fps|user_x22" "b22p|T22ultra|600|$B --plan=grass_fps --ultra=1|user_x22" "b22p|X22fx2|300|$B --plan=fx|user_x22" "b22p|X22fx3|300|$B --plan=fx|user_x22"
cd ../work; for x in R22fix1 R22fix2; do python gap.py; PRIO=normal python dietro_repo.py "TD_ROOT/prova/repo22/godot/game|$x|250|-- --mute=1 --rumble=0 --packages=TD_GAME/zones $B --tag=$x --plan=breaks --do=leap --times=5|user_r22" | grep "^=="; done
