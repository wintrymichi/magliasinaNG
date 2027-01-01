cd TD_ROOT/prova
R="--plan=rail --kmh=60 --amount=2 --full=1"; F="--plan=rail --kmh=120 --amount=0 --full=1 --line=lac"
python ../work/otto.py 1 "nove|R9l1|110|$R --line=lac" "otto2|R8l1|110|$R --line=lac" "nove|R9l2|110|$R --line=lac --wait=0.5" "otto2|R8l2|110|$R --line=lac --wait=0.5" \
 "nove|R9m1|130|$R --line=mag --long=680" "otto2|R8m1|130|$R --line=mag --long=680" "nove|R9m2|130|$R --line=mag --long=680 --wait=0.5" "otto2|R8m2|130|$R --line=mag --long=680 --wait=0.5" \
 "nove|R9l3|110|$R --line=lac" "nove|R9m3|130|$R --line=mag --long=680" "nove|R9f|90|$F --wait=0.5" "otto2|R8f|90|$F --wait=0.5" "nove|J9b|200|--plan=jump" "nove|J9c|200|--plan=jump" "otto2|J8b|200|--plan=jump" > out/n2.txt 2>&1
IFS=$'\n'; A=(); for i in $(seq 1 10); do A+=("esci9|L$i|60|"); done
python ../work/otto.py 2 "${A[@]}" > out/n3.txt 2>&1
