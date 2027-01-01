import re
s=open(r"TD_ROOT\work\wave.py").read()
a=s.index("for w,want in"); b=s.index("    P,T=light.cut_skin")
open(r"TD_ROOT\work\wave3.py","w").write(s[:a]+"for w,want in ((12,v.budget[0]),):\n"+s[b:])
