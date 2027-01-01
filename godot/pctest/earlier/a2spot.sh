# three times over the A2 spot at metre 7320, build ten; PRIO=normal unless michi uses the PC. Only on the coordinator's word that the PC is free.
cd TD_ROOT/work
F="--plan=far --from=6500 --long=1500 --kmh=215 --kmh2=220 --slow=50 --cap=60"
PRIO=${1:-normal} python dietro3.py "b10|Y1|200|$F|user_b7" "b10|Y2|200|$F|user_b7" "b10|Y3|200|$F|user_b7" > ../prova/out/b_Y.txt 2>&1
