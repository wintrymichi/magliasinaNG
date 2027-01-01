# $1 = first|series|nolayer|fps
cd TD_ROOT/prova; export FREE=1 QUIET=45; IFS=$'\n'
S="--plan=rail --time=3 --line=mag --full=1 --amount=0 --pin=1 --long=120"; D="PRE=--rendering-driver d3d12"; A=()
case $1 in
first) QUIET=280; A=("nove|D9_0|300|$S||$D");;
series) for i in $(seq 1 40); do A+=("nove|D9_$i|170|$S||$D"); done;;
nolayer) for i in $(seq 7 40); do A+=("nove|N9_$i|170|$S||DISABLE_RTSS_LAYER=1|DISABLE_VULKAN_OBS_CAPTURE=1"); done;;
fps) for x in "D|$D" "V|"; do for l in lac mag; do A+=("nove|P${x%%|*}_$l|200|--plan=rail --time=3 --line=$l --full=1 --amount=2 --kmh=60||${x#*|}" "nove|Q${x%%|*}_$l|200|--plan=rail --time=3 --line=$l --full=1 --amount=0 --kmh=60 --pairs=1 --long=120||${x#*|}"); done; done;;
plain) for i in $(seq 1 ${2:-30}); do A+=("undici|U_$i|170|$S --present=hasty"); done;;
plain9) for i in $(seq 1 40); do A+=("nove|V9_$i|170|$S"); done;;
t13) R="--plan=rail --time=3 --full=1 --amount=2 --kmh=60 --slow=25 --present=hasty"; A=("tredici|W1lac|200|$R --line=lac||$D" "tredici|W2lac|200|$R --line=lac||$D" "tredici|WJa|240|--plan=jump --time=3 --slow=40||$D" "tredici|WJb|240|--plan=jump --time=3 --slow=40||$D" "tredici|W1mag|200|$R --line=mag||$D" "tredici|WA2|800|--plan=far --kmh=160 --kmh2=220 --shots=500 --slow=50|user_m_int|$D");;
last) A=("dodici|J12a|240|--plan=jump --time=3 --slow=40||$D" "dodici|J12b|240|--plan=jump --time=3 --slow=40||$D" "dodici|T12_0|120|--plan=tremble --time=3||$D" "dodici|T12_2|120|--plan=tremble --time=3 --off=2||$D" "dodici|T12_4|120|--plan=tremble --time=3 --off=4||$D");;
t12a) R="--plan=rail --time=3 --full=1 --amount=2 --kmh=60 --slow=25 --present=hasty"; A=("dodici|T1lac|200|$R --line=lac||$D" "dodici|T1mag|200|$R --line=mag||$D" "dodici|T2lac|200|$R --line=lac||$D" "dodici|T2mag|200|$R --line=mag||$D");;
t12b) A=("dodici|FT2|700|--plan=far --kmh=160 --kmh2=220|user_m_int|$D");;
lug) R="--plan=rail --time=3 --full=1 --amount=2 --kmh=60 --slow=25 --present=hasty --line=lac"; A=("undici|S1lac|200|$R||$D" "undici|SVlac|200|$R");;
rest) R="--plan=rail --time=3 --full=1 --amount=2 --kmh=60 --slow=25 --present=hasty"; A=("undici|S2lac|200|$R --line=lac||$D" "undici|S1mag|200|$R --line=mag||$D" "undici|S2mag|200|$R --line=mag||$D" "undici|SVmag|200|$R --line=mag" "undici|FDi2|700|--plan=far --kmh=160 --kmh2=220|user_m_int|$D");;
slow) R="--plan=rail --time=3 --full=1 --amount=2 --kmh=60 --slow=25 --present=hasty"; for i in 1 2; do for l in lac mag; do A+=("undici|S$i$l|200|$R --line=$l||$D"); done; done; for l in lac mag; do A+=("undici|SV$l|200|$R --line=$l"); done;;
loaders) QUIET=60; for i in $(seq 1 40); do A+=("undici|L1_$i|400|$S --present=hasty --loaders=1"); done;;
a2) F="--plan=far --kmh=120 --kmh2=200"; A=("undici|FDi1|700|$F|user_m_int|$D" "undici|FDf1|700|$F|user_m_fin|$D" "undici|FDi2|700|--plan=far --kmh=160 --kmh2=220|user_m_int|$D");;
esac
[ $1 = fps ] || python ../work/loaded.py > out/lb_$1.txt &
python ../work/otto5.py 1 "${A[@]}" > out/b_$1.txt 2>&1
