import sys
from PIL import Image
out,cols,w,*fs=sys.argv[1:]
cols=int(cols);w=int(w)
ims=[Image.open(f).convert("RGB") for f in fs]
h=round(ims[0].height*w/ims[0].width)
r=(len(ims)+cols-1)//cols
s=Image.new("RGB",(cols*w,r*h))
for i,m in enumerate(ims): s.paste(m.resize((w,h),Image.LANCZOS),((i%cols)*w,(i//cols)*h))
s.save(out)
