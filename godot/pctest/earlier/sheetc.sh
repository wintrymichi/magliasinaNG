# sheet.sh <out.jpg> <columns> <width> files...: pictures side by side
o=$1; c=$2; w=$3; shift 3; n=$#; i=(); f=""; k=0
for x in "$@"; do i+=(-i "$x"); f+="[$k:v]crop=1100:560:250:240,scale=$w:-2,setsar=1[v$k];"; l+="[v$k]"; k=$((k+1)); done
h=$((w*560/1100/2*2)); lay=""; for ((k=0;k<n;k++)); do lay+="${lay:+|}$((k%c*w))_$((k/c*h))"; done
nice -n 19 /d/Deep-Live-Cam/ffmpeg/ffmpeg -y -loglevel error "${i[@]}" -filter_complex "$f${l}xstack=inputs=$n:layout=$lay:fill=black" -frames:v 1 -q:v 3 "$o"
