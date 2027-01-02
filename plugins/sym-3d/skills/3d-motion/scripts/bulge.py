"""腕を上げたときの、胸の膨らみ・腕の付け根の太さ・骨が腕の真ん中を通っているかを測る。range_check.py が使う"""
import math,numpy as np
def secs(P,F,c,d): # 断面の輪 [(中心,半径,点)]
    t=(P-c)@d; X={}; adj={}; out=[]; seen=set()
    for f in F:
        h=[]
        for a,b in zip(f,f[1:]+f[:1]):
            if (t[a]>0)!=(t[b]>0): k=(min(a,b),max(a,b)); X[k]=P[a]+(P[b]-P[a])*t[a]/(t[a]-t[b]); h.append(k)
        if len(h)==2: adj.setdefault(h[0],[]).append(h[1]); adj.setdefault(h[1],[]).append(h[0])
    u=np.cross(d,[.3,.9,.1]); u/=np.linalg.norm(u); w=np.cross(d,u)
    for s in adj:
        L=[]; k=s
        while k is not None and k not in seen: seen.add(k); L.append(k); k=next((j for j in adj[k] if j not in seen),None)
        if len(L)<6: continue
        Q=np.array([X[j] for j in L]); x,y=(Q-c)@u,(Q-c)@w; x1,y1=np.roll(x,-1),np.roll(y,-1); cr=x*y1-x1*y; a=cr.sum()/2
        if abs(a)>1e-9: out.append((c+u*((x+x1)*cr).sum()/(6*a)+w*((y+y1)*cr).sum()/(6*a),math.sqrt(abs(a)/math.pi),Q))
    return out
def armpit(P,F,sh,el,H): # 枝（腕）の輪が胴と分かれている、いちばん高い所
    r=None
    for z in np.arange(el[2]-.03*H,sh[2]+.02*H,.002*H):
        L=secs(P,F,np.array([0,0,z]),np.array([0,0,1.])); a=[l for l in L if l[0][0]>.02*H]; b=[l for l in L if abs(l[0][0])<.02*H and l[1]>.02*H]
        if a and b: r=((max(a,key=lambda l:l[1])[2][:,0].min()+max(l[2][:,0].max() for l in b))/2,z)
    return r
def trunk(P,F,zs,ax): # 高さごとの胴の幅
    r=[]
    for z in zs: L=[l for l in secs(P,F,np.array([0,0,z]),np.array([0,0,1.])) if abs(l[0][0])<.3*ax]; r.append(np.ptp(max(L,key=lambda l:l[1])[2][:,0]) if L else np.nan)
    return np.array(r)
def measure(P0,P,F,arm0,arm1,H,body=None): # arm0・arm1：元の姿勢と上げた姿勢での（肩, 肘）。body：袖が別の部品のとき、胴の（元の点, 上げた点, 面）。戻り値：胸の幅の倍率、付け根の太さの倍率、骨のずれ（半径に対して）
    sh,el=arm0; h,e=arm1; u=lambda v:v/np.linalg.norm(v); near=lambda P,c,d:min(secs(P,F,c,d),key=lambda l:np.linalg.norm(l[0]-c),default=None); ref=near(P0,el,u(el-sh))
    if body: B0,B,G=body; ax=sh[0]; zs=np.linspace(el[2],sh[2],6)
    else:
        r=armpit(P0,F,sh,el,H)
        if not r: return None
        (ax,az),B0,B,G=r,P0,P,F; lo=P0[abs(P0[:,0])<.3*ax][:,2].min(); lo=max(lo,az-.16*H); zs=np.linspace(lo+.15*(az-lo),az-.01*H,6)
    wd=float(np.nanmax(trunk(B,G,zs,ax)/trunk(B0,G,zs,ax))); rt=[]
    for k in (.4,.55,.7):
        c=h+(e-h)*k; l=near(P,c,u(e-h)); l0=near(P0,sh+(el-sh)*k,u(el-sh)) if body else ref # 別の袖は、もとから付け根が太いことがあるので、元の姿勢の同じ所と比べる
        if l and l0: o=float(np.linalg.norm(l[0]-c))/l[1]; rt.append((l[1]/l0[1],o))
    return (wd,max(x[0] for x in rt),max(x[1] for x in rt)) if rt else None
def limbs(P0,P,F,j0,j1,H): # j0・j1：元の姿勢と曲げた姿勢での（股, 膝, 足首）。腿とすねが、骨と一緒にまっすぐ動いているか。戻り値：ずれ（太さの半径に対して）と、その場所
    u=lambda v:v/np.linalg.norm(v); near=lambda P,c,d:min(secs(P,F,c,d),key=lambda l:np.linalg.norm(l[0]-c),default=None); r=near(P0,j0[1],u(j0[2]-j0[0])); best=(0,'')
    if not r: return None
    def fr(d): x=np.array([1.,0,0]); x=u(x-d*(x@d)); return np.stack([x,np.cross(d,x),d],1)
    for a,b,nm in ((0,1,'腿'),(1,2,'すね')):
        L=np.linalg.norm(j0[b]-j0[a]); lo,hi=(.45*L,L-r[1]) if a==0 else (r[1],.8*L) # 膝のまわり（太さの半径 1 つ分）と股のまわりは、曲がって当然なので見ない
        for x in np.linspace(lo,hi,5) if hi>lo else []:
            d0,d1=u(j0[b]-j0[a]),u(j1[b]-j1[a]); A,B=near(P0,j0[a]+d0*x,d0),near(P,j1[a]+d1*x,d1)
            if A and B and B[1]<1.6*r[1]: e=float(np.linalg.norm(fr(d1).T@(B[0]-j1[a]-d1*x)-fr(d0).T@(A[0]-j0[a]-d0*x)))/r[1]; best=max(best,(e,f'{nm}の {"股" if a==0 else "膝"}から {x/L*100:.0f}%'))
    return best

def midway(pose,P0,F,bone,H,top,Fs=None): # 腕を上げていく途中で、付け根に布がたまって膨らまないか。pose(向き,角度)→(点)、bone(名前)→今の関節の位置。上げきった形だけを見ると見落とす。袖が胴と別の部品なら、F は両方を合わせた面、Fs は袖だけの面
    from mathutils.bvhtree import BVHTree; from mathutils import Vector; out={}; pit=(0,0,0); hi=0; el0=bone('forearm.L'); r=armpit(P0,F,bone('upper_arm.L'),el0,H); x=r[0]+.01*H if r else None; sh0=bone('upper_arm.L')
    for nm,ax in (('横',(0,1,0)),('前',(1,0,0))):
        S=[]
        for t in np.arange(37.5 if ax[1] else 15,top[nm]+.1,7.5):
            P=pose(ax,float(t)); TA=BVHTree.FromPolygons(P.tolist(),F); T=BVHTree.FromPolygons(P.tolist(),Fs) if Fs else TA; sh,el=bone('upper_arm.L'),bone('forearm.L'); d=(el-sh)/np.linalg.norm(el-sh); n=d*d[2]-np.array([0,0,1.]); n/=np.linalg.norm(n)+1e-9
            S.append((t,[T.ray_cast(Vector(sh+u*(el-sh)),Vector(n))[3] or 9*H for u in (.6,.7,.8)]))
            if ax[1] and x:
                q=TA.ray_cast(Vector((x,(sh[1]+el[1])/2,el0[2]-.1*H)),Vector((0,0,1)))[0]
                if q: hi=max(hi,q.z); pit=max(pit,((hi-q.z)/H,t,0))
        e=S[-1][1]; w=(0,0)
        for t,v in S:
            for a,b in zip(v,e):
                if a<3*b: w=max(w,(a/b,t)) # 3 倍より遠いのは、まだ胴とつながっている所
        out[nm]=w
    return out,pit[:2]
