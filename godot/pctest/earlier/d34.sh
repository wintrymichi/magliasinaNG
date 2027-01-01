cd TD_ROOT/prova
B="--background=1 --traffic=0 --plan=dark"
bash ../work/b22.sh "b34p|D34|900|$B|user_x34"
R=$(grep -a "DARK roads" out/o_D34.log | grep -o "\[.*\]" | tr -d '[] '); echo "roads $R"; [ -n "$R" ] || { echo STOP; exit; }
bash ../work/b22.sh "b33q|D33|600|$B --roads=$R|user_x33"; echo ALL
