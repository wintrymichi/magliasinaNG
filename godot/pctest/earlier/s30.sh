# fills the wait for pack 16's textures; leaves off when they are there, goes on once pack 16 is measured
cd TD_ROOT/prova; S=../work/b22.sh; B="--background=1 --traffic=0"; F="--carry=1 --least=8 --kmh=90 --metres=1400 --box=33,14,37,18"
there() { gh release view godot-ticino-16-prova -R wintrymichi/magliasinaNG --json assets -q '.assets[].name' | grep -q '^textures_.*pck$'; }
touch ../work/runlock
for r in P1 A2 P2; do
 if there; then rm -f ../work/runlock; until grep -q "^ALL" out/b_30v.txt; do sleep 15; done; fi
 if [ $r = A2 ]; then unset PACK; else export PACK=TD_ROOT/luganoA; fi
 bash $S "b30p|K30$r|400|$B --plan=case|user_x30"
 if there && [ -f ../work/runlock ]; then rm -f ../work/runlock; until grep -q "^ALL" out/b_30v.txt; do sleep 15; done; fi
 bash $S "b30f|E30$r|240|$B $F|user_x30"
done
rm -f ../work/runlock; until grep -q "^ALL" out/b_30v.txt; do sleep 15; done; unset PACK
bash $S "b30p|H30|300|--background=1 --traffic=1 --plan=hours|user_x30" "b30p|P30A1|500|$B --slow=14 --plan=lugano|user_x30"
echo END
