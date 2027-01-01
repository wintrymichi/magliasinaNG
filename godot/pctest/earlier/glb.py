import json,struct,sys
for f in sys.argv[1:]:
    b=open(f,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); a=j['accessors']
    tot={}
    mats=set()
    for x in j['nodes']:
        m=j['meshes'][x['mesh']]; t=0; lo=[9]*3; hi=[-9]*3; nv=0
        for p in m['primitives']:
            t+=a[p['indices']]['count']//3; q=a[p['attributes']['POSITION']]; nv+=q['count']; lo=[min(u,v) for u,v in zip(lo,q['min'])]; hi=[max(u,v) for u,v in zip(hi,q['max'])]; mats.add(j['materials'][p['material']]['name'])
        if x['name'].startswith('body') or 'fl' in x['name']: print(x['name'],t,'points',nv,[round(v,3) for v in lo+hi],x.get('translation'),x.get('rotation'),x.get('scale'))
    print(len(j['nodes']),sorted(mats),{k for x in j['meshes'] for p in x['primitives'] for k in p['attributes']},len(b))
