"""関節の補助の骨の向きと、姿勢の付け方。rig.py（歩き）と range_check.py（可動域）が同じ規則を使う。
R は骨ごとの、元の姿勢からの回転（世界の向き、3x3）。dir0 は元の姿勢での骨の向き。
clavicle：腕が 30 度を超えて上がるほど、首元を支点に肩を上げる（人の体は、腕 3 度につき肩 1 度）。腕が真上に近いとき、首から肩の線が水平より end 度上を向く。前へ出した腕には少し前へ回す
shoulder_h elbow_h hip_h knee_h：前後の骨のちょうど中間を向き、関節のまわりの布を受け持つ。肘と膝は、曲げの 1/4 の角度で痩せる分だけ太らせる
普通の骨の動きとして書き出すので、GLB のままどこでも再生できる"""
import math,bpy,numpy as np
from mathutils import Matrix,Vector,Quaternion
m3=lambda q:np.array(q.to_matrix()); rot=lambda ax,d:np.array(Matrix.Rotation(math.radians(d),3,Vector(ax))); ang=lambda a,b:math.degrees(math.acos(max(-1,min(1,float(a@b)))))
def half(A,B,k=.5): q=Matrix((A.T@B).tolist()).to_quaternion(); q=-q if q.w<0 else q; return A@m3(Quaternion().slerp(q,k))
def slide(A,sh,cl,Rc,Ru,d): # 脇の底の行き先（胸の向きで見た、元の位置からのずれ）。胴の脇の線（上下）と、腕の下の線（腕の向き）が交わる所
    h=cl+Rc@(sh-cl); B=h+Ru@(A-sh); u=np.array([0,0,1.]); v=-Ru@d; L=np.linalg.norm(sh-A); N=np.c_[u,-v]; g=N.T@N+.01*np.eye(2); s,t=np.linalg.solve(g,N.T@(B-A)); s,t=(max(0,min(.9*L,float(x))) for x in(s,t)); return (A+s*u+B+t*v)/2-A
def axr(d,t): return np.array(Matrix.Rotation(math.radians(t),3,Vector(d)))
def short(a,b): # a を b へ向ける、いちばん短い回転
    return m3(Vector(a).rotation_difference(Vector(b)))
def about(R,d): # 回転 R のうち、軸 d まわりのひねり（度、−180〜180）
    q=Matrix(R.tolist()).to_quaternion(); return (math.degrees(2*math.atan2(Vector((q.x,q.y,q.z))@Vector(d),q.w))+180)%360-180
NF=3; EL=(30,75); SHARE=.5 # 前腕のひねりの骨の数／肘の曲げがこの角度までは上腕と前腕でひねりを分け合い、ここから先は分けない／分け合うときの上腕の取り分
def twist(C,U,F,H,du,df): # 肩から手首までのひねりを、骨の並びへ分ける。戻り値：上腕、ひねる前の前腕、前腕のひねりの骨（手首へ向かって少しずつ）
    a=C.T@U; t=about(short(du,a@du).T@a,du); k=max(0,min(1,(math.degrees(math.acos(max(-1,min(1,-float((a@du)@du)))))-8)/20)); t*=k*k*(3-2*k) # 元の向きの真反対では「ひねり 0」が決まらないので、そこへ近づくほど上腕に任せる
    def fore(U): # 曲げ（ちょうつがい）と、ひねりに分ける。手だけを回しても、前腕ごと回しても、合計が同じなら同じ形
        M=U.T@F; p=M@df; b=math.degrees(math.atan2(df[1]*p[2]-df[2]*p[1],df[1]*p[1]+df[2]*p[2])); X=axr((1,0,0),b); S=short(X@df,p)@X; return U@S,about(S.T@M,df)+about(F.T@H,df)
    F0,w=fore(U); g=max(0,min(1,(EL[1]-ang(U@du,F@df))/(EL[1]-EL[0]))); g=g*g*(3-2*g); q=SHARE*(t+w); x=abs(w)-90; v=g*(t-max(min(t,0),min(max(t,0),q)))-(0 if x<=0 else math.copysign(x,w)*.5)*g # 肘がほぼ伸びているときは、肘の向きが見えないので、上腕と前腕の間でもひねりをならす。曲がるほど、肘の向きを守る。腕を下げて手首だけ返したときに肩まで回らないよう、前腕から上腕へ渡すのは 90 度を超えた分だけ
    if abs(v)>1e-6: U=U@axr(du,-v); t-=v; F0,w=fore(U)
    return {'upper_arm':U,'forearm':F0,**{f'fore_t{i}':F0@axr(df,w*i/NF) for i in range(1,NF+1)}},t,w
def steady(RS,dir0,sigma=5,loop=True): # 動き全体（1 コマごとの R の並び）で、手首までのひねりの急な回り方をならす。腕の向きと肘の曲げは変えない。肘が伸びきる前後は、ひねりの向きが決まらず、1 コマで大きく回りやすい
    for s in 'LR':
        du,df=dir0[f'upper_arm.{s}'],dir0[f'forearm.{s}']; v=[]
        for R in RS: _,t,w=twist(R['chest'],R[f'upper_arm.{s}'],R[f'forearm.{s}'],R[f'hand.{s}'],du,df); v.append(t+w)
        v=np.degrees(np.unwrap(np.radians(v))); n=len(v); k=np.arange(-3*sigma,3*sigma+1); g=np.exp(-k**2/(2*sigma**2)); g/=g.sum(); i=np.arange(n)[:,None]+k; i=i%(n-1) if loop and abs(v[0]-v[-1])<5 else np.clip(i,0,n-1); d=(v[i]*g).sum(1)-v
        for R,x in zip(RS,d): R[f'hand.{s}']=R[f'hand.{s}']@axr(df,x)
    return RS
def assist(R,dir0,heads=None,end=28,start=30,fwd=14):
    out={}; sc={}; loc={}
    for s,sg in (('L',1),('R',-1)):
        C,U,F,P,T,K=[R[k] for k in ('chest',f'upper_arm.{s}',f'forearm.{s}','hips',f'thigh.{s}',f'shin.{s}')]; a=C.T@U@dir0[f'upper_arm.{s}']; e=math.degrees(math.acos(max(-1,min(1,-a[2])))); c=dir0[f'clavicle.{s}']; top=max(40,min(54,math.degrees(math.atan2(-c[2],abs(c[0])))+end)); t=max(0,min(1,(e-start)/120)); x=top*(.7*t+.3*t*t*(3-2*t))
        out[f'clavicle.{s}']=cl=C@rot((0,1,0),-sg*x)@rot((0,0,1),-sg*fwd*max(-.5,-float(a[1])))
        if heads and f'pit_h.{s}' in heads: out[f'pit_h.{s}']=C; loc[f'pit_h.{s}']=slide(*(np.array(heads[f'{k}.{s}'][:]) for k in('pit_h','upper_arm','clavicle')),C.T@cl,C.T@U,dir0[f'upper_arm.{s}'])*(1-.7*float(a[1]**2/max(1e-6,a[0]**2+a[1]**2)))
        if f'fore_t1.{s}' in dir0:
            T_,_,_=twist(C,U,F,R.get(f'hand.{s}',F),dir0[f'upper_arm.{s}'],dir0[f'forearm.{s}']); out.update({f'{n}.{s}':v for n,v in T_.items()}); U,F=T_['upper_arm'],T_['forearm']; out.setdefault(f'hand.{s}',R.get(f'hand.{s}',R[f'forearm.{s}']))
        for n,A,B,d,k in (('shoulder_h',cl,U,'upper_arm',0),('elbow_h',U,F,'forearm',1),('knee_h',T,K,'shin',1),('hip_h',P,T,'thigh',0)):
            d=dir0[f'{d}.{s}']; out[f'{n}.{s}']=half(A,B); sc[f'{n}.{s}']=1+k*(1/math.cos(math.radians(ang(A@d,B@d)/4))-1)
    return out,sc,loc
KEYS=dict(side45=((0,1,0),45),fwd45=((1,0,0),45),side68=((0,1,0),68),fwd68=((1,0,0),68),side90=((0,1,0),90),side120=((0,1,0),120),side150=((0,1,0),150),fwd90=((1,0,0),90),fwd150=((1,0,0),150)) # 補正の形を作る腕の姿勢（correct.py）
def arm_to(B,ax,t): # 両腕を、横へ（真下から t 度）か、前へ（元の姿勢から t 度）上げる
    d=B['upper_arm.L'].tail_local-B['upper_arm.L'].head_local; a0=math.degrees(math.atan2(d.x,-d.z)); return {f'{b}.{s}':rot(ax,-g*(t-a0) if ax[1] else -t) for b in ('upper_arm','forearm','hand') for s,g in (('L',1),('R',-1))}
def mix(arm,F): # いまの腕の向きから、補正をどれだけ混ぜるか。{キー名: 0〜1}
    B=arm.data.bones; out={}
    for s in 'LR':
        d0=np.array((B[f'upper_arm.{s}'].tail_local-B[f'upper_arm.{s}'].head_local).normalized()); d=F['chest'].T@F[f'upper_arm.{s}']@d0; D={k:arm_to(B,*v)[f'upper_arm.{s}']@d0 for k,v in KEYS.items()}
        w={k:(max(0,80-ang(v,d))/max(ang(v,d),.01))**2 for k,v in {**D,'':d0}.items()}; t=sum(w.values()) # 近い姿勢ほど強く（元の姿勢も数える）
        out.update({f'{k}.{s}':float(v/t) if t else 0. for k,v in w.items() if k})
    return out
def morph(arm,F,frame=None):
    K=[o.data.shape_keys for o in bpy.data.objects if o.type=='MESH' and o.data.shape_keys and 'fwd150.R' in o.data.shape_keys.key_blocks]
    if K:
        if frame is not None: # 骨と同じアクションに入れる。別にすると、GLB で別の動きになる
            for k in K:
                d=k.animation_data or k.animation_data_create(); c=arm.animation_data.action
                if d.action!=c: d.action=c; d.action_slot=next((s for s in c.slots if s.target_id_type=='KEY' and s.name_display==k.name),None) or c.slots.new('KEY',k.name)
        for n,v in mix(arm,F).items():
            for k in K: k.key_blocks[n].value=v; frame is None or k.key_blocks[n].keyframe_insert('value',frame=frame)
def set_pose(arm,R,hips=(0,0,0)): # 書いていない骨は親と同じ向き。補助の骨があれば自動で付ける
    B=arm.data.bones; par={b.name:(b.parent.name if b.parent else None) for b in B}; F={}
    for b in B: F[b.name]=R[b.name] if b.name in R else (F[par[b.name]] if par[b.name] else np.eye(3))
    sc={}; lc={}
    if 'clavicle.L' in B:
        ex,sc,lc=assist(F,{b.name:np.array((b.tail_local-b.head_local).normalized()) for b in B},{b.name:b.head_local for b in B}); F={}; R={**R,**ex}
        for b in B: F[b.name]=R[b.name] if b.name in R else (F[par[b.name]] if par[b.name] else np.eye(3))
    if 'clavicle.L' in B: morph(arm,F)
    for b in B:
        p=par[b.name]; q0=b.matrix_local.to_quaternion(); d=Matrix(((F[p].T if p else np.eye(3))@F[b.name]).tolist()).to_quaternion(); r=arm.pose.bones[b.name]; r.rotation_mode='QUATERNION'; r.rotation_quaternion=q0.inverted()@d@q0; r.location=q0.inverted()@Vector(hips) if b.name=='hips' else q0.inverted()@Vector(lc[b.name]) if b.name in lc else (0,0,0); v=sc.get(b.name,1); r.scale=(v,1,v)
