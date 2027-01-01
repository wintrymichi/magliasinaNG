# everything with the 87 new packs, build 36; waits for the packs
cd TD_ROOT/prova
N=TD_ROOT/prova/z16/set; b() { bash ../work/b22.sh "$@"; }
until [ $(grep -c "^ok .*pck" z16/get.txt) = 94 ]; do grep -q "^BAD\|^DONE" z16/get.txt && ! [ $(grep -c "^ok .*pck" z16/get.txt) = 94 ] && { echo STOP; exit 1; }; sleep 3; done; mkdir -p z16/set; for f in z16/dl/*.pck; do ln -f $f z16/set/; done; ls z16/set | wc -l
export PACK=$N
b "b36z|ZS|300|--background=1 --plan=start|user_z16"
b "b36z|ZS2|300|--background=1 --plan=start|user_z16"
b "b36z|ZT|1500|--background=1 --traffic=0 --plan=ten|user_z16"
PACK=TD_GAME/zones b "b36z|OT|1500|--background=1 --traffic=0 --plan=ten|user_x36"
b "b36z|ZF|500|--background=1 --traffic=0 --plan=shops|user_z16"
PACK=TD_GAME/zones b "b36z|OF|500|--background=1 --traffic=0 --plan=shops|user_x36"
b "b36z|ZN|500|--background=1 --traffic=0 --plan=nights --mists=0|user_z16"
PACK=TD_GAME/zones b "b36z|ON|500|--background=1 --traffic=0 --plan=nights --mists=0|user_x36"
b "b36z|ZC|700|--background=1 --plan=cross --line=a2 --kmh=100 --seconds=420|user_z16"
b "b36z|ZV|700|--background=1 --plan=cross --line=town --kmh=45 --seconds=420|user_z16"
b "b36z|ZJ|3000|--background=1 --traffic=0 --plan=joins|user_z16"
b "b36z|ZU|3000|--background=1 --traffic=0 --plan=tour|user_z16"
PACK=TD_GAME/zones b "b36z|OU|3000|--background=1 --traffic=0 --plan=tour|user_x36"
echo ALL
