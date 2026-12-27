"""仕上げのならし：形を変えずに、格子の点だけを面の上で滑らせて、線の間隔と向きをそろえる（スライドリラックス）。
blender -b <造形.blend> --factory-startup --python relax.py -- <出力.blend> [部品名,…] [n=20] [keep=35]
動かさない点：開いた縁、折り目、色の境目、keep 度より鋭い角。左右の部品も同じ計算なので対称のまま。骨を入れる前に使う
同じ名前の .glb も書き出す。交差やゆがみが増えた所、形が全高の 0.1% より動いた所は固定してやり直し、良くならない部品は元のまま残す"""
import bpy,sys,bmesh,numpy as np; from mathutils import Vector; from mathutils.bvhtree import BVHTree
A=sys.argv[sys.argv.index('--')+1:]; K=dict(a.split('=') for a in A if '=' in a); A=[a for a in A if '=' not in a]; N=int(K.get('n',20)); KEEP=np.radians(float(K.get('keep',35))); pick=A[1].split(',') if len(A)>1 else None
MS=[o for o in bpy.context.scene.objects if o.type=='MESH' and not o.hide_render]; H=max((o.matrix_world@Vector(c)).z for o in MS for c in o.bound_box)
def surf(o): # 仕上がりの面（細分化のあと）
    dg=bpy.context.evaluated_depsgraph_get(); dg.update(); m=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); P=np.array([v.co[:] for v in m.vertices]); t=BVHTree.FromPolygons([v.co[:] for v in m.vertices],[p.vertices[:] for p in m.polygons]); bpy.data.meshes.remove(m); return P,t
def score(m,Q): # 隣の面との大きさの差（95%）、四隅の角度の 90 度からのずれ（中央値）
    P=np.array([v.co[:] for v in m.vertices]); q=P[Q]; d=np.roll(q,-1,1)-q; u=d/(np.linalg.norm(d,axis=2)[...,None]+1e-12); ang=np.degrees(np.arccos(np.clip(-(u*np.roll(u,1,1)).sum(2),-1,1))); ar=np.array([p.area for p in m.polygons]); by={}
    for p in m.polygons:
        for k in p.edge_keys: by.setdefault(k,[]).append(p.index)
    pr=np.array([v for v in by.values() if len(v)==2]); j=np.maximum(ar[pr[:,0]],ar[pr[:,1]])/np.maximum(np.minimum(ar[pr[:,0]],ar[pr[:,1]]),1e-12); return np.percentile(j,95),np.median(np.abs(ang-90).max(1))
def cross(o): # 仕上がりの面が自分と交差している場所
    dg=bpy.context.evaluated_depsgraph_get(); dg.update(); m=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); b=bmesh.new(); b.from_mesh(m); bmesh.ops.triangulate(b,faces=b.faces); b.faces.ensure_lookup_table(); t=BVHTree.FromBMesh(b,epsilon=0); V=[{v.index for v in f.verts} for f in b.faces]; r=[b.faces[i].calc_center_median() for i,j in t.overlap(t) if i<j and not V[i]&V[j]]; b.free(); bpy.data.meshes.remove(m); return r
def low(P,Q): q=P[Q]; d=np.roll(q,-1,1)-q; u=d/(np.linalg.norm(d,axis=2)[...,None]+1e-12); return np.degrees(np.arccos(np.clip(-(u*np.roll(u,1,1)).sum(2),-1,1))).min(1) # 面ごとの最小の角
def put(o,P): o.data.vertices.foreach_set('co',P.ravel()); o.data.update()
done=back=0
for o in MS:
    if pick and o.name not in pick or len(o.data.polygons)<24: continue
    m=o.data; Q=np.array([p.vertices[:] for p in m.polygons if len(p.vertices)==4]); s=o.matrix_world.median_scale/H
    if len(Q)<len(m.polygons)*.9: print('RESULT',o.name,'四角形が少ないので、そのまま'); continue
    C0=np.array([v.co[:] for v in m.vertices]); b=bmesh.new(); b.from_mesh(m); b.verts.ensure_lookup_table(); cr=b.edges.layers.float.get('crease_edge'); fix=np.zeros(len(b.verts),bool)
    for e in b.edges:
        f=e.link_faces
        if len(f)!=2 or (cr and e[cr]>.01) or not e.smooth or f[0].material_index!=f[1].material_index or f[0].normal.angle(f[1].normal,0)>KEEP: fix[[v.index for v in e.verts]]=True
    nb=[[w.other_vert(v).index for w in v.link_edges] for v in b.verts]; TC=BVHTree.FromBMesh(b); b.free()
    if (~fix).sum()<4: continue
    P0,T0=surf(o); b0=score(m,Q); x0=len(cross(o)); l0=low(C0,Q); ok=False; why=''
    for turn in range(6): # 交差やゆがみが増えたら、その場所を固定してやり直す
        go=np.flatnonzero(~fix); P=C0.copy()
        for _ in range(N if len(go) else 0):
            X=P.copy()
            for i in go:
                h=TC.find_nearest(Vector(P[i]+(P[nb[i]].mean(0)-P[i])*.5))
                if h[0]: X[i]=h[0][:]
            P=X
        for _ in range(3): # 仕上がりの面が元と同じ位置に来るように、細分化で縮む分を戻す
            put(o,P); _,t=surf(o); D=np.zeros_like(P)
            for i in go: h=t.find_nearest(Vector(P[i])); D[i]=np.array(T0.find_nearest(h[0])[0])-np.array(h[0])
            P=P+D
        put(o,P); S,t=surf(o); far=np.array([T0.find_nearest(Vector(p))[3] for p in S])*s; dv=max(np.percentile(far,99),np.percentile([t.find_nearest(Vector(p))[3] for p in P0],99)*s); b1=score(m,Q); X=cross(o); l1=low(P,Q); bad=set(Q[(l1<30)&(l1<l0-1)].ravel())
        if len(X)>x0: bad|={int(np.linalg.norm(P-np.array(x),axis=1).argmin()) for x in X}
        if dv>1e-3: bad|={int(np.linalg.norm(P-S[i],axis=1).argmin()) for i in np.flatnonzero(far>1e-3)}
        if not bad and dv<=1e-3: ok=b1[0]<=b0[0]*1.02 and b1[1]<=b0[1]*1.02 and (b1[0]<b0[0]*.99 or b1[1]<b0[1]*.99); break
        bad|={j for i in bad for j in nb[i]}; fix[list(bad)]=True
    if ok: done+=1; print(f'RESULT {o.name} 大きさの差 {b0[0]:.2f}→{b1[0]:.2f} 角度のずれ {b0[1]:.1f}→{b1[1]:.1f}° 形のずれ {dv*100:.3f}% 固定した点 {fix.mean()*100:.0f}%')
    else: back+=1; put(o,C0)
print('RESULT ならした部品',done,'良くならないので元のままの部品',back); bpy.ops.wm.save_as_mainfile(filepath=A[0]); bpy.ops.export_scene.gltf(filepath=A[0].rsplit('.',1)[0]+'.glb',export_format='GLB',export_apply=True)
