. TD_ROOT/env.sh
for k in "$@"; do bl --python $B/work/try_traffic.py -- $k front2,rear2,front,in 0 save 2>&1 | grep "triang\|Error\|wide\|line " & done; wait
python - "$@" <<'P'
import sys
from PIL import Image
K=sys.argv[1:]; w=Image.new("RGB",(1920,540*len(K)))
for i,k in enumerate(K):
    try: w.paste(Image.open(r"TD_ROOT\shots\traffic_%s.png"%k).resize((960*1,540)).resize((960,540)),(0,540*i))
    except Exception as e: print(e)
    for j,v in enumerate(("side","front1")): pass
    w.paste(Image.open(r"TD_ROOT\shots\t_%s_in.png"%k).resize((960,540)),(960,540*i))
w.save(r"TD_ROOT\shots\three.png")
P
