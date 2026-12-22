"""Check that every bullet of the old CLAUDE.md landed in the new docs: keywords (numbers, code, identifiers)."""
# Usage (from the repo root): python3 docs/tools/check_claude_split.py [git ref of the old CLAUDE.md]
import re,sys,json,subprocess,glob,collections
REF = sys.argv[1] if len(sys.argv) > 1 else "cb77755"  # main before the split
old=subprocess.run(['git','show',REF+':CLAUDE.md'],capture_output=True,text=True).stdout
PC_RE=r'DESKTOP-[A-Z0-9]+'  # PC names, replaced in the new docs (mapping in docs/pc_locali.md, not in git)
new='\n'.join(open(f).read() for f in ['CLAUDE.md']+sorted(glob.glob('docs/**/*.md',recursive=True)) if 'pc_locali' not in f)
norm=lambda t: re.sub(r'\s+',' ',t)
newn=norm(new)
def keys(t):
    t=re.sub(PC_RE,'',t)
    k=set(re.findall(r'`([^`]+)`',t))
    k|=set(re.findall(r'-?\d+(?:[.,]\d+)*',t))
    k|=set(re.findall(r'\b[A-Za-z_][A-Za-z0-9]*(?:[._/][A-Za-z0-9_*<>-]+)+',t))
    k|=set(re.findall(r'\b[A-Za-z]*[_][A-Za-z0-9_]+\b',t))
    k|=set(re.findall(r'\b[A-Z]{2,}[A-Z0-9_]*\b',t))
    return {norm(x) for x in k if len(x)>1}
sec='(intro)';items=[];cur=None
for l in old.split('\n'):
    if l.startswith('## '): sec=l[3:];continue
    if l.startswith('- ') or (l.strip() and not l.startswith(' ') and not l.startswith('#')):
        cur=[sec,l];items.append(cur)
    elif l.startswith('  ') and cur: cur[1]+='\n'+l
stat=collections.OrderedDict();bad=[]
for s,t in items:
    ks=keys(t);miss=[k for k in ks if k not in newn]
    a=stat.setdefault(s,[0,0,0]);a[0]+=1;a[1]+=len(ks);a[2]+=len(miss)
    if miss: bad.append((s,t[:90].replace('\n',' '),miss))
print(f"{'section':70} items keywords missing")
for s,(n,k,m) in stat.items(): print(f"{s[:70]:70} {n:5} {k:8} {m:7}")
print('TOTAL items',sum(v[0] for v in stat.values()),'keywords',sum(v[1] for v in stat.values()),'missing',sum(v[2] for v in stat.values()))
for b in bad: print('MISSING',b)
# second check: is each item there word for word (after the PC names are replaced)?
def anon(t):
    t=re.sub(r"the laptop "+PC_RE,"the laptop",t)
    t=re.sub(r"(on|On) "+PC_RE,lambda m:m.group(1)+" the main PC",t)
    return re.sub(PC_RE,"the main PC",t)
verb=sum(1 for s,t in items if norm(anon(t)) in newn)
print('items word for word:',verb,'of',len(items))
for s,t in items:
    if norm(anon(t)) not in newn: print('  edited/merged:',s[:30],'|',t[:80].replace('\n',' '))
