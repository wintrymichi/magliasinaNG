cd TD_ROOT/prova; until grep -q "^ALL\|^STOP" out/b_35.txt; do sleep 3; done
python ../work/gap.py; mkdir -p out/posto
P='TD_ROOT\repo\godot\game'
python ../work/dietro_repo.py "$P|posto|420|res://tests/car_place.tscn -- --mute=1 --rumble=0 --packages=TD_GAME/zones --spawn=magliaso_paese --out=TD_ROOT/prova/out/posto --cars=0,1,2 --hours=13.4,20.7,23.5 --views=driver,chase,rear|user_repo"; echo POSTO
