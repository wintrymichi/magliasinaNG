import struct,sys,collections,bisect
f=open(sys.argv[1],'rb'); b=f.read()
n,rva=struct.unpack_from('<II',b,8); S={}
for i in range(n):
    t,s,o=struct.unpack_from('<III',b,rva+12*i); S[t]=(s,o)
o=S[4][1]; mods=[]
for i in range(struct.unpack_from('<I',b,o)[0]):
    base,size=struct.unpack_from('<QI',b,o+4+108*i); nr=struct.unpack_from('<I',b,o+4+108*i+20)[0]; l=struct.unpack_from('<I',b,nr)[0]
    mods.append((base,size,b[nr+4:nr+4+l].decode('utf-16le').split('\\')[-1]))
mods.sort()
def exports(path):
    try: d=open(path,'rb').read()
    except: return []
    pe=struct.unpack_from('<I',d,60)[0]; ns=struct.unpack_from('<H',d,pe+6)[0]; os_=struct.unpack_from('<H',d,pe+20)[0]; ex=struct.unpack_from('<I',d,pe+24+112)[0]
    sec=[struct.unpack_from('<IIII',d,pe+24+os_+40*i+8) for i in range(ns)]
    def off(r):
        for vs,va,rs,ro in sec:
            if va<=r<va+max(vs,rs): return r-va+ro
    if not ex or off(ex) is None: return []
    e=off(ex); nn=struct.unpack_from('<I',d,e+24)[0]; fa,na,oa=[off(x) for x in struct.unpack_from('<III',d,e+28)]; out=[]
    for i in range(nn):
        q=off(struct.unpack_from('<I',d,na+4*i)[0]); nm=d[q:d.index(b'\0',q)].decode('latin1'); od=struct.unpack_from('<H',d,oa+2*i)[0]; out.append((struct.unpack_from('<I',d,fa+4*od)[0],nm))
    return sorted(out)
X={}
def name(a):
    i=bisect.bisect(mods,(a,1<<62,''))-1
    if i<0 or a>=mods[i][0]+mods[i][1]: return None
    base,_,m=mods[i]
    if m not in X: X[m]=exports('C:/Windows/System32/'+m) if not m.lower().startswith('ticino') else []
    r=a-base; e=X[m]; j=bisect.bisect(e,(r,chr(1<<16)))-1
    return m+('!'+e[j][1]+'+%x'%(r-e[j][0]) if e and j>=0 and r-e[j][0]<0x2000 else '+%x'%r)
o=S[3][1]; seen=collections.OrderedDict()
for i in range(struct.unpack_from('<I',b,o)[0]):
    tid,sus,pc,pr,teb,st,ss,sr,cs,cr=struct.unpack_from('<IIIIQQIIII',b,o+4+48*i)
    rip=struct.unpack_from('<Q',b,cr+0xf8)[0]; rsp=struct.unpack_from('<Q',b,cr+0x98)[0]
    fr=[name(rip)]
    for q in range(max(0,rsp-st),ss-7,8):
        x=name(struct.unpack_from('<Q',b,sr+q)[0])
        if x and not x.endswith('+0') and len(fr)<int(sys.argv[2]): fr.append(x)
    seen.setdefault(tuple(fr),[]).append((i,tid))
for fr,t in seen.items(): print(len(t),'threads',t[:3],'\n   ','\n    '.join(map(str,fr)))
print("=== main and biggest stacks")
for i in range(struct.unpack_from('<I',b,o)[0]):
    tid,sus,pc,pr,teb,st,ss,sr,cs,cr=struct.unpack_from('<IIIIQQIIII',b,o+4+48*i)
    rsp=struct.unpack_from('<Q',b,cr+0x98)[0]
    if i==0 or i in map(int,sys.argv[3:]):
        print("thread",i,tid,"stack",hex(st),ss,"rsp",hex(rsp),"rsp-st",rsp-st)
        c=0
        for q in range(0,ss-7,8):
            x=name(struct.unpack_from('<Q',b,sr+q)[0])
            if x and c<60: print("   ",x); c+=1
