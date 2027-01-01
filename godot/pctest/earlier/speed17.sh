. ./go.sh
for l in mag lac; do for q in 3 2; do for b in b14b b17; do
 go "$b|S1_${l}_q${q}_$b|240|--plan=rail --slow=25 --line=$l --quality=$q|user_b7"
done; done; done
