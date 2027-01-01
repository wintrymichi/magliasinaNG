# build 17 against build eleven. "bash s17.sh first" = the short starts; "rest" = everything else
cd TD_ROOT/work; . ./go.sh
U=user_b7; Q="--quality=3 --weather=0 --time=3"; N="--lake=0 --mist=0 --smoke=0 --motion_blur=0 --focus=0 --exposure=0 --film=0 --road=0"
if [ "$1" = first ]; then
go "b17|F0|240|--plan=plain --quality=3 $N --slow=25|$U"
go "b17|F1|240|--plan=plain --quality=3 $N --motion_blur=1 --slow=25|$U"
go "b17|F2|240|--plan=plain --quality=3 --slow=25|$U"
exit; fi
bash speed17.sh
AG="--plan=place_look --tile=25,16 --local=127,281,-141 --to=-0.4,0.9 --weather=3 --time=2 --grass=4 --woods=2"
go "b17|G17|240|$AG|$U"
go "b17|GS|400|--plan=seams --weather=3 --time=2|$U"
go "b17|GU|500|--plan=under --quality=3 --weather=3 --time=2|$U"
go "b17|GUs|500|--plan=under --quality=3 --weather=0 --time=3|$U"
go "b17|GP|300|--plan=planter $Q --line=lac --at=120|$U"
go "b17|GN|400|--plan=new_things --quality=3 --line=mag|$U"
sed 's/^cd .*//; s/^\. .*//; s/"b15|/"b17|/; /|E0|/d; /S1_/,$d; /^for l/,$d' s15.sh > s17e.sh; . ./s17e.sh
