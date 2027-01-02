from PIL import Image,ImageDraw
import glob
n=sorted(f[3:-6] for f in glob.glob("AU_*_a.jpg")); print(len(n))
for s in "ac":
    for p in range(4):
        o=Image.new("RGB",(2560,1800)); d=ImageDraw.Draw(o)
        for i,z in enumerate(n[p*20:p*20+20]):
            x,y=(i%4)*640,(i//4)*360
            o.paste(Image.open(f"AU_{z}_{s}.jpg").resize((640,360)),(x,y)); d.text((x+8,y+6),z,fill=(255,0,0))
        o.save(f"tour_{s}{p}.jpg",quality=88)
