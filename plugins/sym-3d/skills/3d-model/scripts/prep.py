"""Tripo の FBX/GLB を読み、全高=1・足元 z=0・正面 −y にそろえ、つながった「かたまり」ごとに物を分けて番号を振る。
blender -b --factory-startup --python prep.py -- <model.fbx> <作業フォルダ> [--yaw 角度|auto]   → raw.blend（i00, i01, …）と isl_XX.png、寸法の一覧"""
import bpy,bmesh,sys,math,numpy as np
from mathutils import Vector,Matrix
src,W=sys.argv[sys.argv.index('--')+1:][:2]; sc=bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
(bpy.ops.import_scene.fbx if src.lower().endswith('.fbx') else bpy.ops.import_scene.gltf)(filepath=src)
b=bmesh.new()
for o in [o for o in bpy.data.objects if o.type=='MESH']: o.data.transform(o.matrix_world); b.from_mesh(o.data)
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bmesh.ops.remove_doubles(b,verts=b.verts,dist=1e-6); v=np.array([p.co[:] for p in b.verts]); lo,hi=v.min(0),v.max(0); H=hi[2]-lo[2]
# 正面は、足元（下 3%）が上（8〜25%）より張り出している側。Tripo は設定画の正面を +x か −y に向けて返す
yaw=sys.argv[sys.argv.index('--yaw')+1] if '--yaw' in sys.argv else None
if yaw not in (None,'auto'): yaw=float(yaw)
else:
    auto=yaw
    q=lambda a,c:v[(v[:,2]>=lo[2]+a*H)&(v[:,2]<lo[2]+c*H)][:,:2]; m=lambda p:(p.max(0)+p.min(0))/2; d=m(q(0,.03))-m(q(.08,.25)); k=int(np.abs(d).argmax()); yaw={(0,1):-90,(0,-1):90,(1,1):180,(1,-1):0}.get((k,int(np.sign(d[k]))),0) if abs(d[k])>.01*H else 0; print('RESULT 正面の向き 張り出し',d.round(3),'→ 回す角度',yaw,'（足先のある題材での見当）' if abs(d[k])>.01*H else '張り出しがなく、向きは分からない。絵を見て --yaw で指定')
    if auto is None: yaw=0; print('RESULT 回さずに出した。絵を見て、正面が手前（1 枚目）でなければ --yaw <角度> を付けてもう一度')
b.transform(Matrix.Rotation(math.radians(yaw),4,'Z')); v=np.array([p.co[:] for p in b.verts]); lo,hi=v.min(0),v.max(0); b.transform(Matrix.Scale(1/H,4)@Matrix.Translation((-(lo[0]+hi[0])/2,-(lo[1]+hi[1])/2,-lo[2])))
seen=set(); G=[]
for f in b.faces:
    if f in seen: continue
    st=[f]; seen.add(f); g=[]
    while st:
        c=st.pop(); g.append(c)
        for e in c.edges:
            for w in e.link_faces:
                if w not in seen: seen.add(w); st.append(w)
    G.append(g)
G.sort(key=lambda g:-sum(f.calc_area() for f in g)); mt=bpy.data.materials.new('i'); mt.diffuse_color=(.25,.5,.85,1); O=[]
for i,g in enumerate(G):
    vs={}; [vs.setdefault(x,len(vs)) for f in g for x in f.verts]; me=bpy.data.meshes.new(f'i{i:02d}'); me.from_pydata([x.co[:] for x in vs],[],[[vs[x] for x in f.verts] for f in g]); me.materials.append(mt); [setattr(p,'use_smooth',True) for p in me.polygons]; o=bpy.data.objects.new(f'i{i:02d}',me); sc.collection.objects.link(o); O.append(o)
    p=np.array([x.co[:] for x in vs]); l,h=p.min(0),p.max(0); print('RESULT',o.name,'面',len(g),*(f'{n} {a:.3f}〜{c:.3f}' for n,a,c in zip('xyz',l,h)))
b.free(); bpy.ops.wm.save_as_mainfile(filepath=f'{W}/raw.blend')
sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'; sh.show_cavity=True; sc.view_settings.view_transform='Standard'; sc.world=bpy.data.worlds.new('w'); sc.world.color=(.9,.9,.9); sh.background_type='WORLD'; sc.render.resolution_x=sc.render.resolution_y=300
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); cam.data.type='ORTHO'; sc.collection.objects.link(cam); sc.camera=cam
def shot(name,az,el,c,s): a,e=math.radians(az-90),math.radians(el); d=Vector((math.cos(a)*math.cos(e),math.sin(a)*math.cos(e),math.sin(e))); cam.location=Vector(c)+d*5; cam.rotation_euler=d.to_track_quat('Z','Y').to_euler(); cam.data.ortho_scale=s; sc.render.filepath=f'{W}/isl_{name}.png'; bpy.ops.render.render(write_still=True)
A_=np.ptp(np.array([v.co[:] for o in O for v in o.data.vertices]),0); wide=max(A_)*1.05 # 横に長い物も収まるように
for k,az in enumerate((0,90,180)): shot(f'0all{k}',az,0,(0,0,.5),wide)
for o in O:
    for x in O: x.hide_render=x is not o
    p=np.array([v.co[:] for v in o.data.vertices]); shot(o.name,30,15,(p.min(0)+p.max(0))/2,max(float(np.linalg.norm(np.ptp(p,0))),.01))
