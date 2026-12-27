"""巻き付けの部品集：四角形の格子（Cage）を作り、元の形の表面に巻き付けて、細分化つきの物にする。題材ごとに書く組み立てのスクリプトから import して使う。
座標は全高=1（x=本人の左, y=前が−, z=上）。"""
import bpy,bmesh,os,math,pickle,numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
def target(*names,sharp=38): # 元の形（1つ以上の物）：穴をふさぎ、粗い面をなめらかにしてから使う（角は残す）
    b=bmesh.new(); [b.from_mesh(bpy.data.objects[n].data) for n in names]; bmesh.ops.holes_fill(b,edges=[e for e in b.edges if e.is_boundary],sides=0); bmesh.ops.recalc_face_normals(b,faces=b.faces); cr=b.edges.layers.float.new('crease_edge')
    for e in b.edges:
        if len(e.link_faces)==2 and e.calc_face_angle(0)>math.radians(sharp): e[cr]=1
    me=bpy.data.meshes.new('t'); b.to_mesh(me); b.free(); t=bpy.data.objects.new('t',me); bpy.context.scene.collection.objects.link(t); m=t.modifiers.new('s','SUBSURF'); m.levels=m.render_levels=1 if len(me.polygons)>1500 else 2; dg=bpy.context.evaluated_depsgraph_get(); r=bpy.data.meshes.new_from_object(t.evaluated_get(dg)); bpy.data.objects.remove(t); return tree(r)
def verts(*names): return np.array([v.co[:] for n in names for v in bpy.data.objects[n].data.vertices])
def tree(me): return BVHTree.FromPolygons([v.co.copy() for v in me.vertices],[p.vertices[:] for p in me.polygons])
def section(T,c,u,w,n,skip=None,far=False,m=360,detail=24): # 中心 c から放射状に当てて輪郭を取り、u の向きから w の向きへ等間隔に n 点
    c,u,w=Vector(c),Vector(u),Vector(w); r=[]
    for k in range(m):
        a=2*math.pi*k/m; d=u*math.cos(a)+w*math.sin(a); h=T.ray_cast(c+d*.4,-d) if far else T.ray_cast(c,d); r.append((h[0]-c).length if h[0] and not(skip and skip(d)) else np.nan)
    r=np.array(r); ok=~np.isnan(r); i=np.arange(m); r=np.interp(i,i[ok],r[ok],period=m); f=np.fft.rfft(r); f[detail:]=0; r=np.fft.irfft(f,m) # 細かい凹凸を落とす
    p=np.array([(c+(u*math.cos(2*math.pi*k/m)+w*math.sin(2*math.pi*k/m))*r[k])[:] for k in range(m)]); return even(p,n)
def even(p,n): p=np.asarray(p,float); q=np.r_[p,p[:1]]; s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]; x=np.linspace(0,s[-1],n+1)[:-1]; return np.c_[tuple(np.interp(x,s,q[:,k]) for k in range(q.shape[1]))] # 2 次元の輪郭にも使える
def path(p,n): p=np.asarray(p,float); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; x=np.linspace(0,s[-1],n+1); return np.c_[tuple(np.interp(x,s,p[:,k]) for k in range(p.shape[1]))]
class Cage: # 点を名前で持つ格子
    def __init__(s): s.k={}; s.p=[]; s.f=[]; s.fix=set(); s.cr=set(); s.cw={}
    def v(s,key,pos=None,fix=False):
        if key not in s.k: s.k[key]=len(s.p); s.p.append(None)
        i=s.k[key]
        if pos is not None: s.p[i]=np.array(pos,float)
        if fix: s.fix.add(i)
        return i
    def face(s,*ks): s.f.append(tuple(s.v(k) for k in ks))
    def bridge(s,a,b): n=len(a); [s.face(a[i],a[(i+1)%n],b[(i+1)%n],b[i]) for i in range(n)]
    def put(s,ks,ps,fix=False): [s.v(k,p,fix) for k,p in zip(ks,ps)]
    def crease(s,ks,closed=True): s.cr|={frozenset((s.k[a],s.k[b])) for a,b in zip(ks,ks[1:]+(ks[:1] if closed else []))}
    def soft(s,ks,ws): # 途中で終わる折り目：端へ向けて弱める。急に終わらせると、そこで面が折れて見える
        for a,b,w in zip(ks,ks[1:],ws): e=frozenset((s.k[a],s.k[b])); s.cr.add(e); s.cw[e]=w
    def nb(s):
        N=[set() for _ in s.p]
        for f in s.f:
            for a,b in zip(f,f[1:]+f[:1]): N[a].add(b); N[b].add(a)
        n=len(s.p); L=np.zeros((n,n)); 
        for i,x in enumerate(N): L[i,list(x)]=1/max(len(x),1)
        return L
    def fill(s): # 位置の決まっていない点を、まわりから補間する
        L=np.eye(len(s.p))-s.nb(); un=[i for i,p in enumerate(s.p) if p is None]; kn=[i for i,p in enumerate(s.p) if p is not None]
        if un: x=np.linalg.solve(L[np.ix_(un,un)],-L[np.ix_(un,kn)]@np.array([s.p[i] for i in kn])); [s.p.__setitem__(i,q) for i,q in zip(un,x)]
        s.P=np.array(s.p); F=np.array(s.f); s.F=F
    def normals(s): P,F=s.P,s.F; n=np.cross(P[F[:,2]]-P[F[:,0]],P[F[:,3]]-P[F[:,1]]); N=np.zeros_like(P); [np.add.at(N,F[:,k],n) for k in range(4)]; return N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
    def orient(s): # 面を外向きにそろえる
        b=bmesh.new(); vs=[b.verts.new(p) for p in s.P]; [b.faces.new([vs[i] for i in f]) for f in s.f]; bmesh.ops.recalc_face_normals(b,faces=b.faces); b.verts.index_update(); s.f=[tuple(v.index for v in f.verts) for f in b.faces]; s.F=np.array(s.f)
        if (np.cross(s.P[s.F[:,2]]-s.P[s.F[:,0]],s.P[s.F[:,3]]-s.P[s.F[:,1]])*(s.P[s.F].mean(1)-s.P.mean(0))).sum()<0: s.f=[f[::-1] for f in s.f]; s.F=np.array(s.f)
        b.free()
    def facing(s,T): # 巻き付け先の面が裏返っていると、吸い付きだけが黙って効かなくなり、形がしぼむ
        q=[h[1].dot(Vector(m))>0 for p,m in zip(s.P[::3],s.normals()[::3]) if (h:=T.find_nearest(Vector(p)))[0]]
        if q and np.mean(q)<.35: print(f'RESULT 警告：巻き付け先の面が裏返しかもしれない（同じ向きの点 {np.mean(q)*100:.0f}%）')
    def wrap(s,T,n=60,lam=.5,free=(),mirror=None,near=.03):
        s.fill(); s.orient(); s.facing(T); L=s.nb(); mv=np.array([i for i in range(len(s.P)) if i not in s.fix]); free=set(free); snap=[i for i in mv if i not in free]
        for it in range(n):
            N=s.normals(); d=L@s.P-s.P; 
            if it>n*.2: d-=N*(d*N).sum(1,keepdims=True) # 後半は面に沿ってだけ動かす
            s.P[mv]+=d[mv]*lam; N=s.normals()
            for i in snap:
                p=Vector(s.P[i]); q=Vector(N[i]); h=T.find_nearest(p)
                if h[0] is None: continue
                if h[1].dot(q)<.25: c=[x for x in T.find_nearest_range(p,near) if x[1].dot(q)>.25]; h=min(c,key=lambda x:x[3]) if c else None
                if h: s.P[i]=h[0][:]
            if mirror: s.sym(mirror)
        if free: s.fair(sorted(free))
    def sym(s,mirror):
        if not hasattr(s,'mm'): s.mm=np.array([s.k[mirror(k)] for k in s.k])
        s.P=(s.P+s.P[s.mm]*[-1,1,1])/2
    def fair(s,ix): # 指定した点を、まわりの曲がり具合から張り直す
        L=np.eye(len(s.P))-s.nb(); B=L@L; o=[i for i in range(len(s.P)) if i not in set(ix)]; s.P[ix]=np.linalg.solve(B[np.ix_(ix,ix)],-B[np.ix_(ix,o)]@s.P[o])
    def extra(s,ring,steps,tag,c=None): # 縁から内側へ折り込む。steps=(中心へ寄せる量, 動かす向き)
        base=[s.k[k] for k in ring]; P0=s.P[base]; c=P0.mean(0); prev=ring
        for j,(g,d) in enumerate(steps):
            v=c-P0; l=np.linalg.norm(v,axis=1,keepdims=True); q=P0+v/l*g+np.array(d); ks=[(tag,j,i) for i in range(len(ring))]; [s.v(k) for k in ks]; s.P=np.r_[s.P,q]; s.bridge(prev,ks); prev=ks
        return prev
def box(nx,ny): return [(i,0) for i in range(nx)]+[(nx,j) for j in range(ny)]+[(i,ny) for i in range(nx,0,-1)]+[(0,j) for j in range(ny,0,-1)]
def turn(l,x): i=l.index(x); return l[i:]+l[:i]
X,Y,Z=(1,0,0),(0,1,0),(0,0,1); F_=(0,-1,0); C={}; MAT={}
def material(name,rgb,rough=.75,metal=0): # rough ざらつき、metal 金属。題材の素材に合わせて渡す。rgb は 0〜255（画面で見たい色）
    m=bpy.data.materials.new(name); q=[(c/255/12.92 if c/255<=.04045 else ((c/255+.055)/1.055)**2.4) for c in rgb]+[1]; m.diffuse_color=q; m.use_nodes=True; n=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); n.inputs['Base Color'].default_value=q; n.inputs['Roughness'].default_value=rough; n.inputs['Metallic'].default_value=metal; MAT[name]=m
def make(name,c,P,col,flip=False,sub=1,smooth=True): # smooth=False で面を平らに見せる。sub=0 で細分化なし
    f=[x[::-1] for x in c.f] if flip else c.f; me=bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in P],[],f); b=bmesh.new(); b.from_mesh(me); b.edges.ensure_lookup_table(); cr=b.edges.layers.float.new('crease_edge')
    bmesh.ops.recalc_face_normals(b,faces=b.faces)
    for e in b.edges:
        k=frozenset(v.index for v in e.verts)
        if k in c.cr: e[cr]=c.cw.get(k,.9)
    b.to_mesh(me); b.free(); return finish(name,me,col,sub,smooth=smooth)
def ev(o): dg=bpy.context.evaluated_depsgraph_get(); dg.update(); return bpy.data.meshes.new_from_object(o.evaluated_get(dg))
def finish(name,me,col,sub=1,fit=3,smooth=True):
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); me.materials.clear(); me.materials.append(MAT[col]); [setattr(p,'use_smooth',smooth) for p in me.polygons]
    if sub:
        m=o.modifiers.new('Subdivision','SUBSURF'); m.levels=m.render_levels=1; m.use_limit_surface=False; want=[v.co.copy() for v in me.vertices]; E_=np.array([x for a in me.edges for x in (a.vertices[:],a.vertices[:][::-1])]); w_=np.array([v[:] for v in want]); l_=np.linalg.norm(w_[E_[:,0]]-w_[E_[:,1]],axis=1); el=np.bincount(E_[:,0],l_,len(want))/np.maximum(np.bincount(E_[:,0],minlength=len(want)),1)
        for _ in range(fit):
            e=ev(o); d=np.array([(want[i]-e.vertices[i].co)[:] for i in range(len(want))])
            for _ in range(2): d=(d+(np.bincount(E_[:,0],d[E_[:,1],0],len(d))[:,None]*[1,0,0]+np.bincount(E_[:,0],d[E_[:,1],1],len(d))[:,None]*[0,1,0]+np.bincount(E_[:,0],d[E_[:,1],2],len(d))[:,None]*[0,0,1])/np.maximum(np.bincount(E_[:,0],minlength=len(d)),1)[:,None])/2 # 戻す量をならし、とがりを防ぐ
            for i,v in enumerate(me.vertices): # 1点が動く量は、まわりの辺の 1 割まで
                q=v.co+Vector(d[i])*.6-want[i]; v.co=want[i]+q*min(1,.10*el[i]/max(q.length,1e-9))
            me.update(); bpy.data.meshes.remove(e)
    return o
