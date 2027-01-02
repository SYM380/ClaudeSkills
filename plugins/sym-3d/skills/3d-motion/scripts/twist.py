"""腕のひねりの崩れを測る。輪切りごとの回転を面の点から当てはめ、となり合う輪切りの間で、骨の軸まわりに何度ねじれるか（細さ＝太さの半径 1 つぶんの長さあたり）と、輪切りの面積がどれだけ痩せるかを返す"""
import numpy as np,math
def fit(A,B): a,b=A-A.mean(0),B-B.mean(0); U,_,V=np.linalg.svd(a.T@b); D=np.diag([1,1,np.sign(np.linalg.det(V.T@U.T))]); return V.T@D@U.T
def about(R,d): # 回転 R のうち、軸 d まわりのひねり（度）
    w=math.sqrt(max(0,1+np.trace(R)))/2; 
    if w<1e-3: return 180.
    v=np.array([R[2,1]-R[1,2],R[0,2]-R[2,0],R[1,0]-R[0,1]])/(4*w); return (math.degrees(2*math.atan2(v@d,w))+180)%360-180
class Arm:
    def __init__(s,P0,wt,sh,el,wr,ha,n=(7,8)): # P0：腕の全部品の点（元の姿勢、左だけ）。wt：腕の骨に付いている重み
        s.P0=P0; L1,L2=np.linalg.norm(el-sh),np.linalg.norm(wr-el); d1,d2=(el-sh)/L1,(wr-el)/L2; b=(d1+d2)/np.linalg.norm(d1+d2); low=(P0-el)@b>0
        u=np.where(low,L1+(P0-el)@d2,(P0-sh)@d1); ax=np.where(low[:,None],el+np.outer((P0-el)@d2,d2),sh+np.outer((P0-sh)@d1,d1)); rr=np.linalg.norm(P0-ax,axis=1); s.L1=L1; c=np.r_[np.linspace(.25*L1,.88*L1,n[0]),np.linspace(L1+.12*L2,L1+1.06*L2,n[1])]; h=.55*max(np.diff(c)); s.bins=[]
        for x in c:
            i=np.flatnonzero((abs(u-x)<h)&(wt>.5)); 
            if len(i)>=8: s.bins.append((x,i,d2 if x>L1 else d1,float(np.median(rr[i]))))
        s.name=lambda x:f'肩から肘の {x/L1*100:.0f}%' if x<L1 else f'肘から手首の {(x-L1)/L2*100:.0f}%'
    def __call__(s,P):
        R=[fit(s.P0[i],P[i]) for _,i,_,_ in s.bins]; tw=[]; ar=[]
        for (x,i,d,r),(x1,j,d1,r1),A,B in zip(s.bins,s.bins[1:],R,R[1:]):
            if x<s.L1<x1: tw.append((about(A.T@B,(d+d1)/np.linalg.norm(d+d1)),x,x1,min(r,r1))); continue
            tw.append((about(A.T@B,d),x,x1,min(r,r1)))
        for (x,i,d,r),A in zip(s.bins,R):
            f=lambda V,k:(lambda q:q[0]*q[1])(np.linalg.svd((V-V.mean(0))@(np.eye(3)-np.outer(k,k)),compute_uv=False)[:2]); ar.append((f(P[i],A@d)/f(s.P0[i],d),x))
        m=max(tw,key=lambda q:abs(q[0])*q[3]/(q[2]-q[1])); a=min(ar); return dict(rate=abs(m[0])*m[3]/(m[2]-m[1]),at=s.name((m[1]+m[2])/2),total=sum(q[0] for q in tw),area=a[0],thin=s.name(a[1]),each=[round(q[0]) for q in tw])
