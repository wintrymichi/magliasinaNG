# RAM "what-if" overlays for the v3.3 level (2026-12-19, thread "Far girare il Malcantone con 16 GB di RAM"):
# four tiny mods (json only) that each take one thing out of the level, to measure in the game how much RAM it costs.
# python3 make_overlays.py <unpacked v3.3 zips> <out folder>
import os, json, glob, zipfile, sys
R=sys.argv[1]; L='levels/magliaso_pura'; OUT=sys.argv[2].rstrip('/')+'/'
os.makedirs(OUT, exist_ok=True)
files=sorted(glob.glob(f'{R}/{L}/main/**/items.level.json', recursive=True))
DECOR=('vineyards/','roads/markings/','buildings/relief/','buildings/details/','props/street_life/','props/shopfronts/',
       'props/delineators/','props/photo_details/')
def variant(name, fn, extra=None):
    z=zipfile.ZipFile(OUT+name+'.zip','w',zipfile.ZIP_DEFLATED); n=0; ch=0
    for f in files:
        rel=os.path.relpath(f,R); out=[]; changed=False
        for line in open(f):
            if not line.strip(): continue
            o=json.loads(line); r=fn(o, rel)
            if r is None: changed=True; n+=1; continue
            if r is not o or r!=json.loads(line): changed=True
            out.append(json.dumps(r,separators=(',',':')))
        if changed:
            z.writestr(rel,'\n'.join(out)+'\n'); ch+=1
    if extra: ch+=extra(z)
    z.close(); print(name, 'removed', n, 'files', ch, os.path.getsize(OUT+name+'.zip'))
def nocol(o, rel):
    if o.get('class')!='TSStatic': return o
    if str(o.get('shapeName','')).endswith('_col.cdae'): return None
    if o.get('collisionType','Visible Mesh Final')!='None': o=dict(o, collisionType='None')
    return o
def noskin(o, rel):
    return None if o.get('class')=='TSStatic' and '/terrain_skin/' in str(o.get('shapeName','')) else o
def nodecor(o, rel):
    return None if o.get('class')=='TSStatic' and any(d in rel for d in DECOR) else o
def noveg(o, rel):
    return None if o.get('class')=='GroundCover' else o
def empty_forest(z):
    k=0
    for f in glob.glob(f'{R}/{L}/forest/*.forest4.json'):
        z.writestr(os.path.relpath(f,R),''); k+=1
    return k
variant('zz_ram_a_senza_collisioni', nocol)
variant('zz_ram_b_senza_scarpate', noskin)
variant('zz_ram_c_senza_decori', nodecor)
variant('zz_ram_d_senza_vegetazione', noveg, empty_forest)
