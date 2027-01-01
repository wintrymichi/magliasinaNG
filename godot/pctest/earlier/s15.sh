# effects of build 15, one after the other
cd TD_ROOT/work
. ./go.sh
Q="--quality=3 --weather=0 --time=3"
go "b15|E0|240|--plan=plain --quality=3 --slow=25|user_b7"
go "b15|E0f|240|--plan=menu_focus --quality=3 --cap=60|user_b7"
go "b15|E1l|400|--plan=laps $Q --line=lac --a=30 --b=230 --kmh=60 --at=60 --list=;lake=1;;lake=1|user_b7"
go "b15|E1|400|--plan=stand $Q --line=lac --spots=30,220 --yaw=60 --pitch=-3 --sweep=lake=1 --list=;lake=1;|user_b7"
go "b15|E2|400|--plan=stand --quality=3 --weather=0 --time=4 --line=mag --spots=40,330,480 --yaw=sun --list=;mist=1;mist=2;|user_b7"
go "b15|E2l|400|--plan=laps --quality=3 --weather=0 --time=4 --line=mag --a=60 --b=460 --kmh=100 --at=330 --list=;mist=1;mist=2;|user_b7"
go "b15|E3|400|--plan=laps $Q --line=mag --a=40 --b=440 --kmh=100 --at=60 --list=;motion_blur=1;motion_blur=2;;film=1;film=2;;exposure=1;focus=2;;road=1;road=2;|user_b7"
go "b15|E4|500|--plan=slide $Q --line=mag --list=a,70,1,-,smoke=0;b,70,1,-,smoke=1;c,70,1,-,smoke=2;d,60,0,GRAVEL,smoke=0;e,60,0,GRAVEL,smoke=1;f,60,0,GRAVEL,smoke=2;g,90,0,-,road=2;h,90,0,-,smoke=2/road=2|user_b7"
go "b15|E6|400|--plan=eye $Q --line=a2 --from=6500 --long=1200 --kmh=100 --more=exposure=1 --cap=60|user_b7"
go "b15|E60|400|--plan=eye $Q --line=a2 --from=6500 --long=1200 --kmh=100 --more=exposure=0 --cap=60|user_b7"
go "b15|E4o|300|--plan=slide $Q --order=1 --line=mag --list=b,70,1,-,smoke=1;c,70,1,-,smoke=2;e,60,0,GRAVEL,smoke=2|user_b7"
for l in mag lac; do for q in 3 2; do
 go "b15|S1_${l}_q${q}_15|240|--plan=rail --slow=25 --line=$l --quality=$q|user_b7"
done; done
