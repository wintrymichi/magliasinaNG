import subprocess,os
for f in ("ti_m1_2","ti_1_3","ti_1_m2","ti_m3_7","ti_1_5","textures_0"):
    for d in (r"TD_ROOT\prova\z16\set", r"TD_DISK_zone_14"):
        p=os.path.join(d,f+".pck"); r=subprocess.run(["fsutil","file","queryextents",p],capture_output=True,text=True)
        print(f,d[-12:],r.stdout.count("VCN"),"pieces",os.path.getsize(p)>>20,"MB",r.stdout[:80] if "VCN" not in r.stdout else "")
