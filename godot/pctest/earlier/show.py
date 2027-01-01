import bpy, sys
from mathutils import Matrix, Vector
D=r"TD_ROOT\repo\godot\cars"
if D not in sys.path: sys.path.insert(0,D)
for o in list(bpy.data.objects): bpy.data.objects.remove(o,do_unlink=True)
for l in list(bpy.data.libraries): bpy.data.libraries.remove(l)
for i,car in enumerate(("compatta","sportiva","rally")):
    with bpy.data.libraries.load(r"TD_ROOT\work"+"\\"+car+".blend") as (a,b): b.objects=[n for n in a.objects]
    col=bpy.data.collections.new(car); bpy.context.scene.collection.children.link(col)
    root=bpy.data.objects.new(car,None); col.objects.link(root); root.location=((i-1)*2.7,0,0)
    paint={"compatta":(.40,.012,.010,1),"sportiva":(.012,.055,.22,1),"rally":(.34,.37,.34,1)}[car]
    ms={}
    for o in b.objects:
        if o is None or o.type!="MESH": continue
        col.objects.link(o)
        for s in o.material_slots:
            m=s.material
            if m and m.name.split(".")[0] in ("paint","rim") and (m.name.split(".")[0]=="paint" or car=="rally"):
                k=m.name.split(".")[0]
                if k not in ms:
                    ms[k]=m.copy(); n=ms[k].node_tree.nodes.get("Principled BSDF")
                    if n: n.inputs["Base Color"].default_value=paint if k=="paint" else (.40,.25,.10,1)
                s.material=ms[k]
        n=o.name.split(".")[0]
        if n in ("wheel","caliper"):
            for j in range(4):
                q=o if j==3 else o.copy()
                if j<3: col.objects.link(q)
                s=1 if j%2 else -1; z=-1.3 if j<2 else 1.3
                q.parent=root
                q.matrix_local=Matrix.Translation((.77*s,-z,.32))@(Matrix.Rotation(0 if s>0 else 3.14159265,4,"Z") if n=="wheel" else Matrix.Diagonal((s,1,1,1)))
        elif o.parent is None: o.parent=root
bpy.ops.object.select_all(action="DESELECT")
for w in bpy.context.window_manager.windows:
    for a in w.screen.areas:
        if a.type=="VIEW_3D":
            sp=a.spaces.active; sp.shading.type="MATERIAL"; sp.overlay.show_overlays=False
            r=sp.region_3d; r.view_perspective="PERSP"; r.view_location=(0,0,.6); r.view_distance=6.5
            r.view_rotation=(Vector((-.45,1,.35))).to_track_quat("Z","Y")
for l in list(bpy.data.libraries): bpy.data.libraries.remove(l)
result={"n":len(bpy.data.objects)}
