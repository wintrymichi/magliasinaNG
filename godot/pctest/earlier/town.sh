cd TD_ROOT/work
while :; do python gap.py || exit 3
 export PRIO=normal; [ $(python idle.py) -gt 180 ] || export PRIO=low; echo "priority $PRIO"
 python dietro_x.py "b20p|X20town|900|--traffic=1 --background=1 --plan=town|user_x20" > ../prova/out/b_town.txt; c=$?; [ $c = 6 ] || [ $c = 3 ] || break; done
cut -c1-330 ../prova/out/b_town.txt
