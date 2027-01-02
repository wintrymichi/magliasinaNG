import struct,sys,mmap
sys.argv=[sys.argv[0],'dump/G7_6_small.dmp','1']
src=open('../work/dmp.py').read().split("o=S[3][1]")[0]; exec(src)
o=S[3][1]; T=[struct.unpack_from('<IIIIQQIIII',b,o+4+48*i) for i in range(struct.unpack_from('<I',b,o)[0])]
t=T[0]; print(b[t[7]:t[7]+128].hex(' ',8)); print([hex(m[0])+' '+m[2] for m in mods][:4])
F=open('dump/G7_6_full.dmp','rb'); m=mmap.mmap(F.fileno(),0,access=mmap.ACCESS_READ)
n,rva=struct.unpack_from('<II',m,8); D={}
for i in range(n):
    a,s,q=struct.unpack_from('<III',m,rva+12*i); D[a]=(s,q)
cnt,base=struct.unpack_from('<QQ',m,D[9][1]); R=[]; p=D[9][1]+16
for i in range(cnt):
    s,z=struct.unpack_from('<QQ',m,p+16*i); R.append((s,z,base)); base+=z
R.sort()
def rd(a,n):
    i=bisect.bisect(R,(a,1<<62,0))-1; s,z,q=R[i]
    return m[q+a-s:q+a-s+n] if s<=a<s+z else b''
q=D[3][1]
for i in range(struct.unpack_from('<I',m,q)[0]):
    tid,_,_,_,teb,st,ss,sr,cs,cr=struct.unpack_from('<IIIIQQIIII',m,q+4+48*i)
    rsp=struct.unpack_from('<Q',m,cr+0x98)[0]; rip=struct.unpack_from('<Q',m,cr+0xf8)[0]
    top=struct.unpack('<Q',rd(teb+8,8))[0]; s=rd(rsp,min(top-rsp,60000)); fr=[]
    for k in range(0,len(s)-7,8):
        x=name(struct.unpack_from('<Q',s,k)[0])
        if x and not x.endswith('+0'): fr.append(x)
    ms=sorted({x.split('!')[0].split('+')[0] for x in fr})
    print("thread",i,tid,name(rip),len(s),ms[:8]); 
    if i in (0,2,31,35,49,52,3,4,5): print("    "+"\n    ".join(fr[:26]))
