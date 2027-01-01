cd TD_ROOT/work; . ./go.sh
# michi is about to play: wait for the game to come and go, at most 12 minutes
for i in $(seq 144); do tasklist | grep -qi ticinodrive && break; sleep 5; done
go "b14b|PN|300|--plan=rail --slow=25 --line=mag --quality=3 --relief=1 --shotnew=1|user_b7"
export PACK=TD_ROOT/zone14
go "b14b|N14|300|--plan=rail --slow=25 --line=lac --quality=3|user_b7"
go "b14b|N14L|400|--plan=looks --quality=3 --weather=0 --time=3 --cap=60 --line=lac --spots=30,120,220,330|user_b7"
go "b14b|N14J|400|--plan=jump --quality=3|user_b7"
unset PACK
bash s15.sh
