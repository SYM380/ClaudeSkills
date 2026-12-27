"""面の流れを測って撮る（元の形や、直す前の版と見比べる用）。 blender -b <造形.blend> --factory-startup --python flow.py -- <出力の頭> <物の名前,…|list> [名前の札] [at=x,y,z size=大きさ]（一部だけ大きく撮る）
赤＝3本しか集まらない点、青＝5本、黄＝6本以上（線の流れが切り替わる所）。画像は 正面・斜め・横・後ろ・上
<出力の頭>_*.png が格子、<出力の頭>_z*.png が縞の映り込み。縞が急に折れる所＝面が折れている所、よれる所＝こぶ。縞の読み方は references/surface.md"""
import bpy,sys,math,bmesh,numpy as np; from mathutils import Vector
from collections import Counter
A=sys.argv[sys.argv.index('--')+1:]; opt=dict(a.split('=') for a in A if '=' in a); A=[a for a in A if '=' not in a]
if A[1]=='list':
    for o in bpy.data.objects: print('RESULT',o.type,o.name,len(o.data.polygons) if o.type=='MESH' else '',[round(x,3) for x in o.dimensions],[m.type for m in o.modifiers],[c.name for c in o.users_collection])
    sys.exit()
def mesh(o): # 細分化などをかける前の格子を見る
    b=bmesh.new(); b.from_mesh(o.data); b.transform(o.matrix_world)
    mir=[m for m in o.modifiers if m.type=='MIRROR']
    if mir: # 片側だけの見本は両側にそろえる
        me=bpy.data.meshes.new('t'); b.to_mesh(me); b.free(); t=bpy.data.objects.new('t',me); bpy.context.scene.collection.objects.link(t); q=t.modifiers.new('m','MIRROR'); q.use_clip=True; q.merge_threshold=1e-4
        dg=bpy.context.evaluated_depsgraph_get(); dg.update(); b=bmesh.new(); b.from_mesh(bpy.data.meshes.new_from_object(t.evaluated_get(dg))); bpy.data.objects.remove(t)
    me=bpy.data.meshes.new(o.name+'_f'); b.to_mesh(me); b.free(); return me
def measure(name,me):
    P=np.array([v.co[:] for v in me.vertices]); F=[p.vertices[:] for p in me.polygons]; n=Counter(len(f) for f in F); val=Counter(); link={}
    for i,e in enumerate(me.edges):
        for v in e.vertices: val[v]+=1
    ef=Counter(k for p in me.polygons for k in p.edge_keys); rim={v for k,c in ef.items() if c==1 for v in k}; poles={v:c for v,c in val.items() if c!=4 and v not in rim}
    if not n[4]: print('RESULT',name,'面',len(F),'四角形がないので、縞だけを撮る'); return P,{}
    Q=np.array([f for f in F if len(f)==4]); q=P[Q]; d=np.roll(q,-1,1)-q; L=np.linalg.norm(d,axis=2)+1e-12; u=d/L[...,None]; ang=np.degrees(np.arccos(np.clip(-(u*np.roll(u,1,1)).sum(2),-1,1)))
    w=(L[:,0]+L[:,2])/2; h=(L[:,1]+L[:,3])/2; asp=np.maximum(w,h)/np.minimum(w,h)
    ar=np.array([p.area for p in me.polygons]); N=np.array([p.normal[:] for p in me.polygons]); by={}
    for p in me.polygons:
        for k in p.edge_keys: by.setdefault(k,[]).append(p.index)
    pr=np.array([v for v in by.values() if len(v)==2]); jump=np.maximum(ar[pr[:,0]],ar[pr[:,1]])/np.maximum(np.minimum(ar[pr[:,0]],ar[pr[:,1]]),1e-12); fold=np.degrees(np.arccos(np.clip((N[pr[:,0]]*N[pr[:,1]]).sum(1),-1,1)))
    c=Counter(min(x,6) for x in poles.values()); pc=lambda x,k:round(float(np.percentile(x,k)),2)
    # 特異点どうしの近さ（格子の何本分か）
    adj={}; [adj.setdefault(a,set()).add(b) or adj.setdefault(b,set()).add(a) for a,b in (e.vertices for e in me.edges)]; near=[]
    for s in poles:
        seen={s}; fr={s}; k=0
        while fr and k<12:
            k+=1; fr={y for x in fr for y in adj[x]}-seen; seen|=fr
            if any(y in poles for y in fr): break
        near.append(k)
    print('RESULT',name,dict(faces=len(F),quad=round(n[4]/len(F)*100,1),tri=n[3],ngon=sum(c for k,c in n.items() if k>4),p3=c[3],p5=c[5],p6=c[6],pole_gap=round(float(np.median(near)),1) if near else None,angle_off_med=pc(np.abs(ang-90).max(1),50),angle_off_95=pc(np.abs(ang-90).max(1),95),minang=round(float(ang.min()),1),aspect_med=pc(asp,50),aspect_95=pc(asp,95),jump_med=pc(jump,50),jump_95=pc(jump,95),fold_med=pc(fold,50),fold_95=pc(fold,95),fold_max=round(float(fold.max()),1)))
    if fold.max()>91: k=pr[np.argsort(-fold)[:5]]; print('RESULT   90 度を超えて折れた所',int((fold>91).sum()),'か所',[(tuple(np.round(np.mean([me.vertices[v].co[:] for v in me.polygons[i].vertices],0),3).tolist()),int(f)) for (i,_),f in zip(k,np.sort(fold)[::-1])])
    return P,poles
O=[bpy.data.objects[n] for n in A[1].split(',')]; M=[mesh(o) for o in O]; R=[measure((A[2]+':' if len(A)>2 else '')+o.name,m) for o,m in zip(O,M)]
KEEP=set(O)
for o in list(bpy.data.objects):
    if o not in KEEP: bpy.data.objects.remove(o)
sc=bpy.context.scene; allP=np.concatenate([r[0] for r in R]); lo,hi=allP.min(0),allP.max(0); C=Vector((lo+hi)/2); S=float((hi-lo).max())
if 'at' in opt: C=Vector(map(float,opt['at'].split(','))); S=float(opt['size'])
def mat(n,c): m=bpy.data.materials.new(n); m.diffuse_color=(*c,1); return m
base,black=mat('b',(.80,.80,.78)),mat('w',(.05,.05,.07)); pc={3:mat('3',(.85,.02,.02)),5:mat('5',(.02,.12,.9)),6:mat('6',(1,.65,0))}
ball=bpy.data.meshes.new('ball'); bb=bmesh.new(); bmesh.ops.create_icosphere(bb,subdivisions=2,radius=S*.0085); bb.to_mesh(ball); bb.free()
for m,(P,po) in zip(M,R):
    m.materials.clear(); m.materials.append(base); o=bpy.data.objects.new('o',m); sc.collection.objects.link(o)
    w=bpy.data.objects.new('w',m.copy()); w.data.materials.clear(); w.data.materials.append(black); sc.collection.objects.link(w); q=w.modifiers.new('w','WIREFRAME'); q.thickness=S*.0022; q.use_even_offset=False; q.offset=0
    for v,c in po.items():
        if np.abs(P[v]-np.array(C)).max()>S*.7: continue
        k=3 if c<=3 else min(c,6); d=ball.copy(); d.materials.append(pc[k]); b=bpy.data.objects.new('p',d); b.location=P[v]; sc.collection.objects.link(b)
sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'; sc.view_settings.view_transform='Standard'; sc.world=bpy.data.worlds.new('w'); sc.world.color=(1,1,1); sh.background_type='WORLD'; sc.render.resolution_x=sc.render.resolution_y=640
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); cam.data.type='ORTHO'; sc.collection.objects.link(cam); sc.camera=cam; cam.data.ortho_scale=S*1.12
LAT=[o for o in sc.objects if o not in KEEP and o!=cam]
for o in O: [setattr(p,'use_smooth',True) for p in o.data.polygons]; [setattr(m,k,3) for m in o.modifiers if m.type=='SUBSURF' for k in ('levels','render_levels')]
def mode(z): # 格子と縞を切り替える
    for o in LAT: o.hide_render=z
    for o in O: o.hide_render=not z
    sh.light='MATCAP' if z else 'STUDIO'; sh.color_type='SINGLE' if z else 'MATERIAL'; sh.single_color=(1,1,1)
    if z: sh.studio_light='check_reflection_vertical.exr'
for n,(az,el) in dict(front=(0,0),quarter=(40,10),side=(90,0),back=(180,0),top=(0,88)).items():
    a,e=math.radians(az-90),math.radians(el); d=Vector((math.cos(a)*math.cos(e),math.sin(a)*math.cos(e),math.sin(e))); cam.location=C+d*S*4; cam.data.clip_end=S*20; cam.rotation_euler=d.to_track_quat('Z','Y').to_euler(); 
    for z in (0,1): mode(z); sc.render.filepath=f"{A[0]}_{'z' if z else ''}{n}.png"; bpy.ops.render.render(write_still=True)
