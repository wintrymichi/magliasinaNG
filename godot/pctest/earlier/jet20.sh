# the export itself flies the tour, then stands with the car; other runs of the kind: <tag|options>
cd TD_ROOT/work; T=TD_ROOT/prova; export PACK=TD_GAME/zones
printf '[application]\n\nrun/main_scene="%s/tour20/jet_tour.tscn"\n' $T > ../prova/b20/override.cfg
for r in "X20tour|--spawn=agno --shots=$T/out/jet" "X20car|--spawn=agno --car=1"; do
 while :; do python gap.py || exit 3
  export PRIO=normal; [ $(python idle.py) -gt 180 ] || export PRIO=low
  echo "priority $PRIO"; python dietro_x.py "b20|${r%%|*}|420|--traffic=1 --background=1 --size=2560x1440 ${r#*|}|user_x20"; c=$?; [ $c = 6 ] || [ $c = 3 ] || break; done; done
