cd TD_ROOT/work; R=wintrymichi/magliasinaNG
sed -i 's/|ti_1_0_textures\\.zip|zones\\.json//' get16.py
rm -rf ../luganoC
for i in $(seq 90); do n=$(gh release view godot-ticino-16-prova -R $R --json assets -q '.assets[]|select(.state=="uploaded")|.name' | grep -c '^textures_.*pck$'); [ "$n" -gt 0 ] && break; sleep 20; done
sleep 30; python get16.py godot-ticino-16-prova TD_ROOT/luganoC || exit 1
ls -la ../luganoC
cd TD_ROOT/prova; S=../work/b22.sh; B="--background=1 --traffic=0"; T="--background=1 --traffic=1"; F="--carry=1 --least=8 --kmh=90 --metres=1400 --box=33,14,37,18"
L=TD_ROOT/lugano
PACK=${L}C bash $S "b30p|K30C1|400|$B --plan=case|user_x30" "b30f|E30C1|240|$B $F|user_x30"
echo FIRST
PACK=${L}B bash $S "b30p|K30B1|400|$B --plan=case|user_x30" "b30f|E30B1|240|$B $F|user_x30"
PACK=${L}C bash $S "b30p|K30C2|400|$B --plan=case|user_x30" "b30f|E30C2|240|$B $F|user_x30" "b30p|T30C|400|$T --plan=case|user_x30" "b30f|U30C|240|--background=1 --traffic=1 $F|user_x30"
PACK=${L}B bash $S "b30p|K30B2|400|$B --plan=case|user_x30" "b30f|E30B2|240|$B $F|user_x30"
echo ALL
