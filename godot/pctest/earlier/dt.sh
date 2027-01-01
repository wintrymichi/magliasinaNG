# the damage test for the three cars; a broken script ends it at once
cd TD_ROOT/work
for c in 0 1 2; do echo "--- car $c"; bash test.sh damage_test --car=$c > ../prova/out/dt$c.log 2>&1 & p=$!
 for i in $(seq 130); do sleep 2; kill -0 $p 2>/dev/null || break; grep -q "SCRIPT ERROR" ../prova/out/dt$c.log && { echo BROKEN; break; }; done
 grep -E "SCRIPT|FAIL|passed|failed" ../prova/out/dt$c.log | head; grep -q "SCRIPT ERROR" ../prova/out/dt$c.log && { wait $p; exit 1; }; done
