# $1 = first|series|nolayer|fps
cd TD_ROOT/prova; export FREE=1 QUIET=45; IFS=$'\n'
S="--plan=rail --time=3 --line=mag --full=1 --amount=0 --pin=1 --long=120"; D="PRE=--rendering-driver d3d12"; A=()
case $1 in
first) QUIET=280; A=("nove|D9_0|300|$S||$D");;
series) for i in $(seq 1 40); do A+=("nove|D9_$i|170|$S||$D"); done;;
nolayer) for i in $(seq 1 40); do A+=("nove|N9_$i|170|$S||DISABLE_RTSS_LAYER=1|DISABLE_VULKAN_OBS_CAPTURE=1"); done;;
fps) for x in "D|$D" "V|"; do for l in lac mag; do A+=("nove|P${x%%|*}_$l|200|--plan=rail --time=3 --line=$l --full=1 --amount=2 --kmh=60||${x#*|}" "nove|Q${x%%|*}_$l|200|--plan=rail --time=3 --line=$l --full=1 --amount=0 --kmh=60 --pairs=1 --long=120||${x#*|}"); done; done;;
esac
[ $1 = fps ] || python ../work/loaded.py > out/loaded_$1.txt &
python ../work/otto4.py 1 "${A[@]}" > out/d3d_$1.txt 2>&1
