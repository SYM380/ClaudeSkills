"""腕を上げた姿の「正解の形」を、骨の位置と、腕を下ろした体の寸法だけから作る（距離の式）。correct.py が、布の頂点をこの面へ寄せる。
胴：腕を下ろしたときの幅のまま（腕を上げても太らない）。前後の厚みは、その姿勢の体の真ん中の断面から取る。
腕：付け根から手首へ、ふくらまずに細くなる筒。肩：首元から腕へ斜めに渡る帯。3 つを丸くつなぐ"""
import numpy as np
def smin(a,b,k): h=np.maximum(k-abs(a-b),0)/k; return np.minimum(a,b)-h*h*k/4
def cone(P,A,B,ra,rb): d=B-A; t=np.clip((P-A)@d/(d@d),0,1); return np.linalg.norm(P-A-t[:,None]*d,axis=1)-(ra+(rb-ra)*t)
def prof(P,E,lo,hi,n=40,hw=.02): # 体の真ん中（x=0 の近く）の前と後ろの線
    a,b=P[E[:,0]],P[E[:,1]]; zs=np.linspace(lo,hi,n); f=[]; g=[]
    for z in zs:
        m=(a[:,2]-z)*(b[:,2]-z)<0; t=((z-a[m,2])/(b[m,2]-a[m,2]))[:,None]; c=a[m]+t*(b[m]-a[m]); c=c[abs(c[:,0])<hw]; f.append(c[:,1].min() if len(c) else np.nan); g.append(c[:,1].max() if len(c) else np.nan)
    f,g=map(np.array,(f,g)); ok=~np.isnan(f); s=lambda v:np.convolve(np.pad(np.interp(zs,zs[ok],v[ok]),2,mode='edge'),np.ones(5)/5,'valid'); return zs,s(f),s(g)
def auto(P0,E,F,B,c={}): # c：設定の form。角度と割合（t0 t1 t2 ok）はそのままの値、長さ（k kt r an）は自動で決まった値の何倍か。形を決める寸法を、骨の位置と、腕を下ろした体から測る。長さの単位は、S＝肩の関節の、体の真ん中からの距離 ÷ .144（式の係数を決めた体で S=1 になる割り方。ほかの体では、肩幅に比例して変わる）
    from mathutils.bvhtree import BVHTree; from mathutils import Vector; from bulge import armpit
    h=lambda b:np.array(B[b].head_local); sh,el,wr=h('upper_arm.L'),h('forearm.L'),h('hand.L'); S=sh[0]/.144; T=BVHTree.FromPolygons(P0.tolist(),F); H=P0[:,2].max()
    def rad(c,d): # 筒の太さ：芯から 12 方向へ線を出して、布に当たる距離の中央値
        d=d/np.linalg.norm(d); u=np.cross(d,[0,1,0]); u/=np.linalg.norm(u); v=np.cross(d,u); r=[T.ray_cast(Vector(c),Vector(u*np.cos(a)+v*np.sin(a)))[3] for a in np.arange(12)*np.pi/6]; r=[x for x in r if x]; return float(np.median(r)) if r else None
    re=rad(el,wr-sh) or .054*S; rw=rad(el+.8*(wr-el),wr-el) or .8*re; px,pz=(armpit(P0,F,sh,el,H) or (sh[0]*1.09,sh[2]-.108*S)); lo=max(P0[:,2].min(),h('hips')[2])
    nk=h('neck'); k=abs(np.hypot(P0[:,0],P0[:,1]-nk[1]+.012*S)-.08*S)<.012*S; k&=(abs(P0[:,0])>.06*S)&(P0[:,2]>sh[2])&(P0[:,2]<nk[2]+.03*S); zt=float(np.percentile(P0[k,2],85)) if k.sum()>3 else nk[2]-.013*S # 襟のすぐ外の、肩の上の高さ。襟の低い服でも、ここから腕へ渡す
    cn={}; [cn.__setitem__((min(a,b),max(a,b)),cn.get((min(a,b),max(a,b)),0)+1) for f in F for a,b in zip(f,f[1:]+f[:1])]; co=[v for q,n in cn.items() if n==1 for v in q if P0[v,2]>sh[2] and abs(P0[v,0])<sh[0]]; ex=max(0,(float(abs(P0[co,0]).max()) if co else .045*S)-.045*S) # 襟ぐりが広い分。首までつながった体（jn）では、首のまわりを広くぼかす
    o=dict(S=S,top=zt+.002*S-nk[2],hem=lo,pit0=pz-.018*S,amax=px+.008*S,m0=lo+.03*S,t0=40,t1=75,ok=.75,t2=100,zp=sh[2]-.036*S,an=.05*S+ex,et=2.6,n=2.9,f0=.15,r=(.85*re,.96*re,.96*re,rw),nr=.085*S+ex,nw=.09*S,nz=-.05*S,tr=.03*S,nx=.035*S+ex,tu=.55,k=.125*S,kt=.07*S,ai=.018*S); o['as']=.1; jn=not co; jn and o.update(nr=.095*S,nw=.145*S,nx=.05*S,an=.06*S); o.update({k:v if k in('t0','t1','t2','ok','et','n','f0','tu','as') else tuple(np.multiply(o[k],v)) if k=='r' else o[k]*v for k,v in c.items()}); print('RESULT 上げた形の寸法',{k:np.round(v,3).tolist() for k,v in o.items()}); return o
class Body:
    def __init__(s,P0,E,c):
        s.P0=P0; s.E=E; s.c=c; a,b=P0[E[:,0]],P0[E[:,1]]; s.zs=np.linspace(c['hem'],c['pit0'],14); s.w=[]
        for z in s.zs: # 胴の幅：腕を下ろした体の、脇より下の断面（袖は除く）
            m=(a[:,2]-z)*(b[:,2]-z)<0; t=((z-a[m,2])/(b[m,2]-a[m,2]))[:,None]; q=a[m]+t*(b[m]-a[m]); x=abs(q[:,0]); x=x[x<c['amax']]; s.w.append(x.max() if len(x) else np.nan)
        s.w=np.array(s.w); k=~np.isnan(s.w); s.w=np.interp(s.zs,s.zs[k],s.w[k])
    def at(s,P,sh,el,wr,neck,open_=1): # その姿勢の形
        c=s.c; zs,f,g=prof(P,s.E,c['hem'],neck[2]+.005*c['S'],hw=.02*c['S']); up=np.clip((((el-sh)[2])/np.linalg.norm(el-sh)+.2)/.9,0,1); zp=c['zp']; top=neck[2]
        def d(Q):
            q=Q.copy(); q[:,0]=np.sqrt(q[:,0]**2+1e-8); z=q[:,2]; yf,yb=np.interp(z,zs,f),np.interp(z,zs,g); b=(yb-yf)/2; y=q[:,1]-(yb+yf)/2; t=np.clip((z-zp)/(top-zp),0,1); a0=np.interp(z,s.zs,s.w); e=c['et']; a=c['an']+(a0-c['an'])*np.maximum(1-t**e,0)**(1/e); n=c['n']
            r=((q[:,0]/a)**n+(abs(y)/b)**n)**(1/n); D=(r-1)*np.minimum(a,b); D=np.maximum(D,z-top)
            mid=sh+.5*(el-sh); R=c['r']; A=cone(q,sh+c['as']*(el-sh)+np.array([-c['ai'],0,0])*up,mid,R[0],R[1]); A=smin(A,cone(q,mid,el,R[1],R[2]),.002*c['S']); A=smin(A,cone(q,el,wr,R[2],R[3]),.004*c['S'])
            N=np.array([c['nx'],neck[1],top-c['tr']]); T=cone(q,N,sh+c['tu']*(el-sh),c['tr'],R[1]*.6); return smin(smin(D,A,c['k']*open_),T,c['kt']*open_)
        return d
def grad(d,Q,h=2e-3): return np.stack([d(Q+h*e)-d(Q-h*e) for e in np.eye(3)],1)/(2*h)
def fit(P,E,deg,M,d,it=160): # M の重みで、面をならしながら形へ寄せる
    for i in range(it):
        q=np.zeros_like(P); np.add.at(q,E[:,0],P[E[:,1]]); np.add.at(q,E[:,1],P[E[:,0]]); P=P+.5*M[:,None]*(q/deg-P); k=M>1e-4; G=grad(d,P[k]); v=d(P[k]); P=P.copy(); P[k]-=(M[k]*v/np.maximum((G**2).sum(1),.15)*min(1,.3+i/60))[:,None]*G
    return P
