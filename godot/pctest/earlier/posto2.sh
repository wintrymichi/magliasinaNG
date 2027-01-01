cd TD_ROOT/prova; until grep -q "^ALL" out/b_e37.txt; do sleep 3; done
python ../work/gap.py; mkdir -p out/posto2
python ../work/dietro_repo.py 'TD_ROOT\repo\godot\game|posto2|420|res://tests/car_place.tscn -- --mute=1 --rumble=0 --packages=TD_GAME/zones --spawn=magliaso_paese --out=TD_ROOT/prova/out/posto2 --cars=0,1 --hours=6.1,13.4,20.7,21.6,23.5 --views=driver|user_repo'; echo POSTO
