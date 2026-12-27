"""形の部品：どんな題材にも使う、面の組み方の要素。cage.py の続き（使うときは from shapes import *）。座標は全高=1（前が −y、上が z）。
寸法・点の数・細かさは題材ごとに決めて渡す。初めの値は「動く値」で、勧める値ではない。

T は巻き付け先（target('i00') などで作る）。戻り値は Cage で、make(名前,c,c.P,色の名前) で物になる
tube   高さの列で輪切りにする筒（縦に伸びる形）／loft 芯の線に沿う筒（曲がる・先が細る形）
cores  枝のある形の芯を枝ごとに求める（tube・loft・spine は枝のない形用）
blob   小さなかたまり／dome 円い盛り上がり／plate 薄い皿の形／line 細い線
insert 格子の四角い穴に、輪郭に沿う輪を差し込む／capgrid 輪をマス目でふさぐ／lattice 箱の格子
piece  元の形から一部を取り出す／cleaned 溝や余計な出っ張りをならす／limit 細分化で痩せた形を戻す
bake   細分化を確定して元の形に吸い付け直す／report 検査の数字／save 書き出し"""
from cage import *
import heapq
from collections import defaultdict
def flip(P): return P*[-1,1,1]
def half(V,z,d=.012,xmax=9): q=V[(np.abs(V[:,2]-z)<d)&(np.abs(V[:,0])<xmax)]; return np.abs(q[:,0]).max()
def tube(T,rows,n,at,fix_ends=True,hem=None,shape=None,iters=40): # 筒。rows 高さの列（下→上）、at(z)=芯の (x,y)、hem=(布の厚み, 裏地を何段目まで張るか)、shape(z)=芯からの倍率
    c=Cage(); ks=lambda q:[('U',q,i) for i in range(n)]
    for q,z in enumerate(rows): c.put(ks(q),section(T,(*at(z),z),F_,X,n),fix_ends and q in(0,len(rows)-1)); q and c.bridge(ks(q-1),ks(q))
    c.wrap(T,iters)
    if shape:
        for q,z in enumerate(rows): ix=[c.k[k] for k in ks(q)]; m=np.array([*at(z),0]); c.P[ix]=(c.P[ix]-m)*[shape(z)]*1+m-(np.array([0,0,1])*(c.P[ix]*(shape(z)-1)))
    if hem: # 裏地は、表の列を布の厚みだけ内側へ縮めて写す（まっすぐ持ち上げると、すぼまる形では外へ飛び出す）
        c.crease(ks(0)); prev=ks(0)
        for j in range(hem[1]+1):
            z=rows[j]; p=c.P[[c.k[k] for k in ks(j)]]; m=np.array([*at(z),0]); r=np.linalg.norm((p-m)[:,:2],axis=1)[:,None]; q=p.copy(); q[:,:2]-=(p-m)[:,:2]/r*hem[0]*(1 if j else .6); q[:,2]+=.0006 if j==0 else 0
            nk=[('Li',j,i) for i in range(n)]; [c.v(k) for k in nk]; c.P=np.r_[c.P,q]; c.bridge(prev,nk); prev=nk
    return c
def lattice(c,n,skip=()): # 箱の格子
    for ax in range(3):
        u,v=[a for a in range(3) if a!=ax]
        for e in (0,n[ax]):
            for i in range(n[u]):
                for j in range(n[v]):
                    if (ax,e,i,j) in skip: continue
                    q=[]
                    for a,b in ((0,0),(1,0),(1,1),(0,1)): k=[0]*3; k[ax]=e; k[u]=i+a; k[v]=j+b; q.append(('G',*k))
                    c.face(*q)
def ball(k,n): a=[2*k[1+i]/n[i]-1 for i in range(3)]; return np.array([a[i]*math.sqrt(1-a[(i+1)%3]**2/2-a[(i+2)%3]**2/2+(a[(i+1)%3]*a[(i+2)%3])**2/3) for i in range(3)]) # 箱の点を球へ
def blob(ce,r,n=(3,3,3),T=None,iters=12): # 小さなかたまり。T があれば巻き付ける
    c=Cage(); lattice(c,n); [c.v(k,np.array(ce)+ball(k,n)*r) for k in list(c.k)]; c.fill(); c.orient()
    if T: c.wrap(T,iters)
    return c
def skew(me,lim=30): # 格子のゆがみ：いちばん鋭い角が lim 度に満たない四角形の数。つなぎ方の取り違え・ねじれは、交差が 0 でもここに出る
    P=np.array([v.co[:] for v in me.vertices]); Q=P[np.array([p.vertices[:] for p in me.polygons if len(p.vertices)==4])]; a,b=np.roll(Q,1,1)-Q,np.roll(Q,-1,1)-Q; c=(a*b).sum(2)/np.maximum(np.linalg.norm(a,axis=2)*np.linalg.norm(b,axis=2),1e-12); m=np.degrees(np.arccos(np.clip(c,-1,1))).min(1); return int((m<lim).sum()),m.min()
def report(O,src={},scale=1): # 部品ごとの数字：面数、四角形の割合、自分との交差、ゆがんだ面、開いた縁、元の形とのずれ。src={部品名:(巻き付け先, 比べる点の数[, 元の形の点])}。元の形の点を渡すと、張り忘れた所（元の形から見たずれ）も出る
    tot=0
    for n,o in O.items():
        e=ev(o); e.calc_loop_triangles(); k=len(e.loop_triangles); tot+=k; b=bmesh.new(); b.from_mesh(e); b.faces.ensure_lookup_table(); T=BVHTree.FromBMesh(b); x=[(i,j) for i,j in T.overlap(T) if i<j and not set(b.faces[i].verts)&set(b.faces[j].verts)]; ctr=[tuple(round(a,3) for a in b.faces[i].calc_center_median()) for i,_ in x[:4]]; ar=np.array([p.area for p in o.data.polygons]); b.free()
        g=f" 元の形とのずれ {np.quantile([src[n][0].find_nearest(v.co)[3] for v in list(e.vertices)[:src[n][1]]],.9)*scale*1000:.1f}mm" if n in src else ''
        rim={}; [rim.__setitem__(ed_,rim.get(ed_,0)+1) for p in o.data.polygons for ed_ in p.edge_keys]; rim=sum(v==1 for v in rim.values()); g+=f' 開いた縁の辺 {rim}' if rim else ''
        if n in src and len(src[n])>2: V_=np.asarray(src[n][2]); V_=V_[::max(1,len(V_)//4000)]; r_=np.array([T.find_nearest(Vector(p))[3] for p in V_]); g+=f' 張り残し 最大 {r_.max()*scale*1000:.1f}mm（{tuple(V_[r_.argmax()].round(2).tolist())}）'
        print(f"RESULT {n}: 格子 {len(ar)} 四角形 {np.mean([len(p.vertices)==4 for p in o.data.polygons])*100:.0f}% 三角形 {k} 大きさのばらつき {ar.std()/ar.mean():.2f} 自分との交差 {len(x)}{ctr if x else ''} ゆがんだ面 {'%d（最小の角 %.0f 度）'%skew(o.data)}{g}"+(f' 使われていない点 {z}' if (z:=len(o.data.vertices)-len({v for p in o.data.polygons for v in p.vertices})) else ''))
    print('RESULT 合計 三角形',tot)
def bake(o,T,keep=-1,near=.012): # 細分化 1 段を確定し、増えた点も元の形 T に吸い付ける。格子の粗い所と細かい所の差で出る面のよれが消える（面数は同じ）。keep より低い点は動かさない
    m=ev(o); cage=o.data; cage.name=o.name+'_cage'; cage.use_fake_user=True; o.modifiers.clear(); o.data=m; P=np.array([v.co[:] for v in m.vertices]); E=np.array([e.vertices[:] for e in m.edges]); D=np.zeros_like(P)
    for i,v in enumerate(m.vertices):
        h=T.find_nearest(v.co)
        if P[i,2]>keep and h[1].dot(v.normal)>.5 and h[3]<near: D[i]=np.array(h[0])-P[i]
    k=np.maximum(np.bincount(E.ravel(),minlength=len(P)),1); D=D*.6+.4*np.stack([(np.bincount(E[:,0],D[E[:,1],j],len(P))+np.bincount(E[:,1],D[E[:,0],j],len(P)))/k for j in range(3)],1)
    [setattr(v,'co',P[i]+D[i]) for i,v in enumerate(m.vertices)]; m.update(); q=o.modifiers.new('Subdivision','SUBSURF'); q.levels=0; q.render_levels=1; return o
def save(O,W,name,scale): # 作業用（全高=1）と、実寸の .blend / .glb
    [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o not in list(O.values())] # 下書きの形（i00 など）を混ぜない。raw.blend には残っている
    bpy.ops.wm.save_as_mainfile(filepath=f'{W}/parts.blend')
    for n,o in O.items(): o.data.transform(Matrix.Scale(scale,4)); o.data.name=n
    os.makedirs(f'{W}/out',exist_ok=True); bpy.ops.export_scene.gltf(filepath=f'{W}/out/{name}.glb',export_format='GLB',export_apply=True); bpy.ops.wm.save_as_mainfile(filepath=f'{W}/{name}.blend')
def unit(v): v=np.array(v,float); return v/np.linalg.norm(v)
def soft(P,n,closed=True): # 点の列をならす
    P=np.array(P,float)
    for _ in range(n):
        if closed: P=(np.roll(P,1,0)+2*P+np.roll(P,-1,0))/4
        else: P[1:-1]=(P[:-2]+2*P[1:-1]+P[2:])/4
    return P
def raw(name): m=bpy.data.objects[name].data; return np.array([v.co[:] for v in m.vertices]),[p.vertices[:] for p in m.polygons]
def spine(name,n,hint=(0,0,1),ends=None): # 芯の線。根元＝開いた縁。縁がなければ hint の向きにいちばん遠い端
    V,F=raw(name); G=defaultdict(dict); C=defaultdict(int)
    for f in F:
        for a,b in zip(f,f[1:]+f[:1]): l=np.linalg.norm(V[a]-V[b]); G[a][b]=G[b][a]=l; C[frozenset((a,b))]+=1
    root={i for e,k in C.items() if k==1 for i in e}
    if len(root)<10: # 縁がない：いちばん長い向きの、hint 側の端
        ax=np.linalg.svd(V-V.mean(0),full_matrices=False)[2][0]; ax=ax*np.sign(ax@unit(hint)); s=V@ax; root=set(np.flatnonzero(s>s.max()-.03*np.ptp(s)).tolist())
    D=np.full(len(V),np.inf); q=[(0.,i) for i in root]; D[list(root)]=0; heapq.heapify(q)
    while q:
        d,i=heapq.heappop(q)
        if d>D[i]: continue
        for j,l in G[i].items():
            if d+l<D[j]: D[j]=d+l; heapq.heappush(q,(d+l,j))
    ok=np.isfinite(D); mx=D[ok].max(); tip=V[ok][D[ok].argmax()]; c=[V[list(root)].mean(0)]
    for a,b in zip(np.linspace(0,.9,10)[:-1],np.linspace(0,.9,10)[1:]): c.append(V[ok&(D>=a*mx)&(D<=b*mx)].mean(0))
    c=soft(np.array(c+[tip]),4,False); return path(c,n)
def cores(name,step=.025,least=8): # 枝のある形の芯。底からの道のりで輪切りにし、かたまりごとの重心をつなぐ。戻り値：枝ごとの dict（pts 芯の点の列、up 分かれた元の番号、at 分かれた道のり）
    V,F=raw(name); G=defaultdict(dict)
    for f in F:
        for a,b in zip(f,f[1:]+f[:1]): G[a][b]=G[b][a]=float(np.linalg.norm(V[a]-V[b]))
    D=np.full(len(V),np.inf); s=np.flatnonzero(V[:,2]<V[:,2].min()+.004); D[s]=0; q=[(0.,int(i)) for i in s]; heapq.heapify(q)
    while q:
        d,i=heapq.heappop(q)
        if d>D[i]: continue
        for j,l in G[i].items():
            if d+l<D[j]: D[j]=d+l; heapq.heappush(q,(d+l,j))
    ok=np.isfinite(D); lv=np.where(ok,D/step,-1).astype(int); C=[]
    for L in range(lv.max()+1):
        S=set(np.flatnonzero(lv==L).tolist()); gs=[]
        while S:
            st=[S.pop()]; g=set(st)
            while st:
                for j in G[st.pop()]:
                    if j in S: S.discard(j); st.append(j); g.add(j)
            if len(g)>=least: gs.append(g)
        own=[]
        for g in gs: nb={j for i in g for j in G[i]}; own.append(next((k for k,c in enumerate(C) if nb&c['last']),None))
        new=[]
        for g,k in zip(gs,own):
            m=V[list(g)].mean(0)
            if k is not None and own.count(k)==1: C[k]['last']=g; C[k]['pts'].append(m)
            else: new.append(dict(last=g,pts=[m],up=k,at=L*step))
        C+=new
    for i,c in enumerate(C): c['pts']=np.array(c['pts']); del c['last']; print('RESULT 芯',i,'元',c['up'],'分かれた道のり',round(c['at'],3),'点',len(c['pts']),c['pts'][0].round(3),'→',c['pts'][-1].round(3))
    return C
def capgrid(c,ring,nx,ny,tag,off=0): # 輪を nx×ny のマス目でふさぐ
    b=box(nx,ny); g=dict(zip(b[off:]+b[:off],ring)); t=lambda i,j:g.get((i,j),(tag,i,j)); [c.face(t(i,j),t(i+1,j),t(i+1,j+1),t(i,j+1)) for i in range(nx) for j in range(ny)]; return [(tag,i,j) for i in range(1,nx) for j in range(1,ny)]
def loft(name,rings,n=8,side=X,hint=(0,0,1),T=None,cut=(.06,.90),iters=12,near=.02,open_root=False,at=None,straight=False): # n は 4 の倍数。at=輪を置く位置の列（0〜1）
    T=T or target(name)
    if straight: # まっすぐな筒：軸に直角に輪切りにする。平らな端の縁を根元と取り違えない
        V_=raw(name)[0]; m=V_.mean(0); ax=np.linalg.svd(V_-m,full_matrices=False)[2][0]; ax=ax*np.sign(ax@unit(hint)); q=(V_-m)@ax; P=np.array([m+ax*x for x in np.linspace(q.max(),q.min(),60)])
    else: P=spine(name,60,hint)
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; s/=s[-1]; c=Cage(); rk=lambda q:[('U',q,i) for i in range(n)]; t=np.array(at) if at is not None else np.linspace(*cut,rings); w0=unit(side); V=raw(name)[0]
    for q,a in enumerate(t):
        p=np.array([np.interp(a,s,P[:,k]) for k in range(3)]); e=.16; d=unit([np.interp(min(1,a+e),s,P[:,k])-np.interp(max(0,a-e),s,P[:,k]) for k in range(3)]); u=unit(w0-d*(w0@d)); w=np.cross(d,u); w0=u
        for _ in range(2): p=section(T,p,u,w,48).mean(0)
        c.put(rk(q),section(T,p,u,w,n)); q and c.bridge(rk(q-1),rk(q))
    if not open_root: capgrid(c,rk(0),n//4,n//4,'a')
    e=capgrid(c,rk(len(t)-1),n//4,n//4,'b'); c.fill(); m=c.P[[c.k[k] for k in rk(len(t)-1)]].mean(0); k_=[c.k[k] for k in e]; c.P[k_]=c.P[k_]*.3+P[-1]*.7; c.p=[p for p in c.P]
    if n==8: c.fix.add(c.k[('b',1,1)]); c.p[c.k[('b',1,1)]]=c.P[c.k[('b',1,1)]]=np.array(T.find_nearest(Vector(P[-1]))[0][:])
    if open_root: c.fix|={c.k[k] for k in rk(0)}
    if iters: c.wrap(T,iters,near=near)
    c.rk=rk; c.t=t; return c
def frame(d,up): d=unit(d); v=unit(np.array(up)-d*(np.array(up)@d)); return unit(np.cross(v,d)),v,d # 見る向き d（手前向き）、上 v、横 u
def outline(T,ce,fr,m=360,rmax=.3): # d の側から見た外形
    u,v,d=fr; r=[]
    for k in range(m):
        a=2*math.pi*k/m; e=u*math.cos(a)+v*math.sin(a); R=np.linspace(0,rmax,240); hit=[i for i in range(240) if T.ray_cast(Vector(ce+e*R[i]+d*.6),Vector(-d))[0]]; r.append(R[max(hit)] if hit else np.nan)
    r=np.array(r); return np.c_[np.cos(np.arange(m)*2*math.pi/m)*r,np.sin(np.arange(m)*2*math.pi/m)*r]
def plate(T,ce,fr,nx,ny,rings=(.86,),marks=None,iters=10,inner=None,hold=False,lip=.97,corner=(45,135,225,315),near=.02,smooth=6,depth=None): # 表：外形→rings の輪→マス目、裏：外形→マス目。corner=マス目の角を置く角度、marks={段:線の高さ v}
    u,v,d=fr; ce=np.array(ce,float); O=soft(outline(T,ce,fr),smooth); ang=np.degrees(np.unwrap(np.arctan2(O[:,1],O[:,0]))); i=[int(np.abs((ang-a+180)%360-180).argmin()) for a in corner]; seg=lambda a,b,n:path(np.r_[O[a:],O[:b+1]] if b<=a else O[a:b+1],n)[:-1]
    def side(a,b,rev): # 左右の辺：marks の高さで段をそろえる
        q=np.r_[O[a:],O[:b+1]] if b<=a else O[a:b+1]
        if not marks: return path(q,ny)[:-1]
        (j,h),=marks.items(); k=int(np.abs(q[:,1]-h).argmin()); lo,hi=(j,ny-j) if not rev else (ny-j,j); return np.r_[path(q[:k+1],lo)[:-1],path(q[k:],hi)[:-1]]
    # 角は 右上, 左上, 左下, 右下。輪は右下から反時計回り：右の辺（下→上）、上の辺、左の辺（上→下）、下の辺
    def round_(O_):
        nonlocal O; O=O_; ang=np.degrees(np.arctan2(O[:,1]-O[:,1].mean(),O[:,0]-O[:,0].mean())); i=[int(np.abs((ang-a+180)%360-180).argmin()) for a in corner]; return np.r_[side(i[3],i[0],False),seg(i[0],i[1],nx),side(i[1],i[2],True),seg(i[2],i[3],nx)]
    O0=O; R=np.r_[side(i[3],i[0],False),seg(i[0],i[1],nx),side(i[1],i[2],True),seg(i[2],i[3],nx)]; b=[(nx,j) for j in range(ny)]+[(k,ny) for k in range(nx,0,-1)]+[(0,j) for j in range(ny,0,-1)]+[(k,0) for k in range(nx)]
    if inner is not None: Ri=round_(soft(inner,2)); rings=(1,); O=O0
    c=Cage(); Q={}
    for p,x in zip(b,R): Q[('E',*p)]=x*lip
    prev=[('E',*p) for p in b]
    for q,f in enumerate(rings): ks=[('R',q,*p) for p in b]; [Q.__setitem__(k,x*f) for k,x in zip(ks,R if inner is None else Ri)]; c.bridge(prev,ks); prev=ks
    for tag,ring in (('F',prev),('B',[('E',*p) for p in b])):
        g=dict(zip(b,ring)); t=lambda i,j:g.get((i,j),(tag,i,j)); [c.face(t(i,j),t(i+1,j),t(i+1,j+1),t(i,j+1)) for i in range(nx) for j in range(ny)]
        nxt={k:[] for k in [(i,j) for i in range(1,nx) for j in range(1,ny)]}; z={p:Q[g[p]] for p in b}; z.update({p:np.zeros(2) for p in nxt})
        for _ in range(200):
            for p in nxt: z[p]=(z[(p[0]+1,p[1])]+z[(p[0]-1,p[1])]+z[(p[0],p[1]+1)]+z[(p[0],p[1]-1)])/4
        for p in nxt: Q[(tag,*p)]=z[p]
    def cast(x,s): h=T.ray_cast(Vector(ce+u*x[0]+v*x[1]+d*.6*s),Vector(-d*s))[0]; return (np.array(h[:])-ce)@d if h else None
    for k,x in Q.items():
        a,b_=cast(x,1),cast(x,-1)
        if k[0]=='E': y=None if a is None else (a+b_)/2
        else: y=a if k[0] in 'FR' else b_
        if depth and k[0]=='B': y=max(y,a-depth) if y is not None else None
        c.v(k,None if y is None else ce+u*x[0]+v*x[1]+d*y)
    c.fill(); c.b=b; c.Q=Q
    if hold: c.fix|={i for k,i in c.k.items() if k[0] in('E','R')}
    iters and c.wrap(T,iters,near=near); return c
def dome(rx,rz,h,back=.5,n=4): # 円い盛り上がり：外周 4n 点。手前が −y
    c=Cage(); b=box(n,n); a=[math.atan2(j-n/2,i-n/2) for i,j in b]; prev=None
    for q,(f,y) in enumerate(((.80,back*h),(1.0,0),(.82,-.62*h),(.56,-.9*h))): ks=[('R',q,i) for i in range(4*n)]; c.put(ks,[(rx*f*math.cos(x),y,rz*f*math.sin(x)) for x in a]); prev and c.bridge(prev,ks); prev=ks
    capgrid(c,prev,n,n,'F'); capgrid(c,[('R',0,i) for i in range(4*n)],n,n,'B'); c.fill()
    for k,i in c.k.items():
        if k[0]=='F': r=math.hypot(c.P[i][0]/rx,c.P[i][2]/rz); c.P[i][1]=-h*math.sqrt(max(0,1-r*r*.6))
    c.orient(); return c
def insert(c,hole,curve,scale=(1,),tag='I'): # hole=四角い穴の縁の点の名前（box の順）、curve(k,f)=輪郭上の k 番目の点を f 倍した位置。最後の輪の内側はマス目
    prev=hole
    for q,f in enumerate(scale): ks=[(tag,q,i) for i in range(len(hole))]; c.put(ks,[curve(i,f) for i in range(len(hole))]); c.bridge(prev,ks); prev=ks
    return prev
def line(pts,r,n=6,name='line'): # 細い筒。両端は細く閉じる
    P=np.array(pts,float); c=Cage(); L=len(P); D_=np.diff(P,axis=0); D_/=np.linalg.norm(D_,axis=1,keepdims=True); w0=np.eye(3)[np.abs(D_).max(0).argmin()] # 線と平行になる軸を選ぶと、そこで筒がねじれる
    for q in range(L):
        d=unit(P[min(q+1,L-1)]-P[max(q-1,0)]); u=unit(w0-d*(w0@d)); w=np.cross(d,u); k=r*(.45 if q in(0,L-1) else 1); ks=[('U',q,i) for i in range(n)]; c.put(ks,[P[q]+(u*math.cos(2*math.pi*i/n)+w*math.sin(2*math.pi*i/n))*k for i in range(n)]); q and c.bridge([('U',q-1,i) for i in range(n)],ks)
    for q in (0,L-1): c.face(*[('U',q,i) for i in (0,1,2,3)]); c.face(*[('U',q,i) for i in (3,4,5,0)])
    c.fill(); c.orient(); return c
def dup(c,m=(-1,1,1)): # 左右に写す（面の向きは make が直す）
    return c.P*np.array(m)
def split(cages): # 複数の格子を 1 つの物にまとめる
    c=Cage(); P=[]; n=0
    for i,a in enumerate(cages):
        P.append(a.P); c.f+=[tuple(x+n for x in f) for f in a.f]; c.cr|={frozenset(x+n for x in e) for e in a.cr}; c.cw.update({frozenset(x+n for x in e):w for e,w in a.cw.items()}); n+=len(a.P)
    c.P=np.concatenate(P); c.p=list(c.P); return c
def limit(c,T,n=4,lam=.9,keep=(),cap=.006): # 細分化すると痩せるので、細分化したあとの形が T に合うように格子の点を外へ出す
    MAT.setdefault('skin',bpy.data.materials.new('tmp')); keep=set(keep)
    for _ in range(n):
        o=make('tmp',c,c.P,'skin'); m=o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); E=np.array([v.co[:] for v in m.vertices])[:len(c.P)]; bpy.data.objects.remove(o); D=np.zeros_like(c.P)
        for i,e in enumerate(E):
            h=T.find_nearest(Vector(e))[0]
            if h is not None and i not in keep: d=np.array(h[:])-e; l=np.linalg.norm(d); D[i]=d*min(1,cap/max(l,1e-9))
        c.P=c.P+D*lam
    return c
def fill_grooves(me,mask,n=45,after=8): # 溝を埋める：へこんでいる所だけを外へ動かす。mask(P)=対象の点
    P=np.array([v.co[:] for v in me.vertices]); E=np.array([e.vertices[:] for e in me.edges]); F=np.array([p.vertices[:] for p in me.polygons]); k=np.bincount(E.ravel(),minlength=len(P)).astype(float); w=mask(P).astype(float)[:,None]
    def mean(A): return np.stack([(np.bincount(E[:,0],A[E[:,1],j],len(A))+np.bincount(E[:,1],A[E[:,0],j],len(A)))/k for j in range(3)],1)
    for _ in range(6): w=np.minimum(w,mean(np.repeat(w,3,1))[:,:1]) # 境目は弱く
    def nrm(): n=np.cross(P[F[:,2]]-P[F[:,0]],P[F[:,3]]-P[F[:,1]]); N=np.stack([sum(np.bincount(F[:,c],n[:,j],len(P)) for c in range(4)) for j in range(3)],1); return N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
    for i in range(n+after):
        N=nrm(); d=mean(P)-P; h=(d*N).sum(1,keepdims=True); t=d-h*N; P=P+w*(t*.5+N*(np.maximum(h,0) if i<n else h*.6))
    [setattr(v,'co',p) for v,p in zip(me.vertices,P)]; me.update()
def cleaned(names,cut,mask,voxel=.006,n=45): # cut(P)=切り落とす所。穴をふさいでから細かい均一な面にし、溝とふさいだ跡をならす
    b=bmesh.new(); [b.from_mesh(bpy.data.objects[n].data) for n in names]; P=np.array([v.co[:] for v in b.verts]); z=cut(P); hit=np.where(z)[0]; b.verts.ensure_lookup_table(); bmesh.ops.delete(b,geom=[b.verts[i] for i in hit],context='VERTS'); bmesh.ops.remove_doubles(b,verts=b.verts,dist=1e-5); bmesh.ops.holes_fill(b,edges=[e for e in b.edges if e.is_boundary],sides=0); bmesh.ops.triangulate(b,faces=b.faces); bmesh.ops.recalc_face_normals(b,faces=b.faces)
    me=bpy.data.meshes.new('t'); b.to_mesh(me); b.free(); o=bpy.data.objects.new('t',me); bpy.context.scene.collection.objects.link(o); m=o.modifiers.new('r','REMESH'); m.mode='VOXEL'; m.voxel_size=voxel; r=ev(o); bpy.data.objects.remove(o); fill_grooves(r,mask,n,n//2); print('RESULT ならした元の形 点',len(r.vertices)); return r
def piece(name,sel): # 元の形から一部だけを取り出し、穴をふさいで巻き付けの元にする
    b=bmesh.new(); b.from_mesh(bpy.data.objects[name].data); P=np.array([v.co[:] for v in b.verts]); z=~sel(P); b.verts.ensure_lookup_table(); bmesh.ops.delete(b,geom=[b.verts[i] for i in np.where(z)[0]],context='VERTS'); me=bpy.data.meshes.new('t'); b.to_mesh(me); b.free(); return tree(me),P[~z]
def hit(T,o,d): h=T.ray_cast(Vector([float(x) for x in o]),Vector([float(x) for x in d]).normalized())[0]; return np.array(h[:]) if h else None
