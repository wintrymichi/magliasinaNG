from PIL import Image
R=r"TD_ROOT\shots"
w=Image.new("RGB",(2040,1680)); i=0
for c in ("compatta","sportiva","rally"):
    for v,b in (("front",(400,280,1420,840)),("rear",(380,260,1400,820))):
        w.paste(Image.open(f"{R}/real/{c}_{v}_16.5.png").crop(b),((i%2)*1020,(i//2)*560)); i+=1
w.save(R+"/crop.png")
