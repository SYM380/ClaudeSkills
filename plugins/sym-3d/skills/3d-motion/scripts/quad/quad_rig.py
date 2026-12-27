"""四つ足の骨入れ・ウェイト・歩き。 blender -b <造形.blend> --factory-startup --python quad_rig.py -- <設定.json> <出力先フォルダ>
造形.blend は実寸（m）、足もとが z=0、頭が −y、胴・頭・4 本の脚は 1 つの部品（設定の body）。
設定.json：height 実寸 / joints 関節（高さ=1、左側だけ書く）/ parts ほかの部品をどの骨に付けるか / weights ならす範囲 / gaits 動きごとの数字（名前がそのまま動きの名前になる）
動きの 2 つの書き方：bob・nod などの数字（歩き）、curves＝1 周を等分した表と path＝空中の足の通り道（走りなど）
仕組み：足の裏を一定の速さで後ろへ送り（滑らない）、脚の角度は 2 本の骨の逆算で決める。胴は、肩と腰を別々に上下・ひねりさせ、背骨がその間をつなぐ"""
import bpy,json,math,os,sys,numpy as np
from mathutils import Vector,Quaternion
from mathutils.bvhtree import BVHTree
A=sys.argv[sys.argv.index('--')+1:]; C=json.load(open(A[0],encoding='utf8')); OUT=A[1]; S=C['height']; J={k:Vector(v)*S for k,v in C['joints'].items()}; WT=C['weights']; os.makedirs(OUT,exist_ok=True)
tau=2*math.pi; X,Y,Z=Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)); sc=bpy.context.scene; sc.render.fps=C.get('fps',24); M={o.name:o for o in bpy.data.objects if o.type=='MESH'}; mir=lambda v:Vector((-v.x,v.y,v.z)); LEGS=[('F','L'),('F','R'),('H','L'),('H','R')]
# ── 骨：root → body（胴の真ん中）→ 腰 hips と 胸 chest。脚の付け根の骨 girdle は、肩甲骨のように少しだけ上下する
BONES=[('root',Vector((0,0,0)),Vector((0,0,.08*S)),None),('body',J['mid'],J['mid']+Vector((0,0,.12*S)),'root'),('hips',J['mid'],J['hips'],'body'),('chest',J['mid'],J['chest'],'body'),('neck',J['chest'],J['head'],'chest'),('head',J['head'],J['top'],'neck')]
for t,s in LEGS:
    f=(lambda v:v) if s=='L' else mir; a,b,c,d,e=[f(J[f'{t}{k}']) for k in ('root','mid','ankle','ball','toe')]
    BONES+=[(f'girdle_{t}.{s}',a+Vector((0,0,.07*S)),a,'chest' if t=='F' else 'hips'),(f'upper_{t}.{s}',a,b,f'girdle_{t}.{s}'),(f'lower_{t}.{s}',b,c,f'upper_{t}.{s}'),(f'paw_{t}.{s}',c,d,f'lower_{t}.{s}'),(f'toe_{t}.{s}',d,e,f'paw_{t}.{s}')]
TL=[Vector(p)*S for p in C.get('tail',[])]; BONES+=[(f'tail{i+1}',TL[i],TL[i+1],f'tail{i}' if i else 'hips') for i in range(len(TL)-1)]
if 'ear' in C:
    a,b=[Vector(p)*S for p in C['ear']]; BONES+=[('ear.L',a,b,'head'),('ear.R',mir(a),mir(b),'head')]
ad=bpy.data.armatures.new('rig'); arm=bpy.data.objects.new('rig',ad); sc.collection.objects.link(arm); bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode='EDIT')
for n,h,t,p in BONES: b=ad.edit_bones.new(n); b.head=h; b.tail=t; b.parent=ad.edit_bones[p] if p else None; b.use_deform=n!='root'
bpy.ops.object.mode_set(mode='OBJECT'); HEAD={n:h.copy() for n,h,_,_ in BONES}; TAIL={n:t.copy() for n,_,t,_ in BONES}; PAR={n:p for n,_,_,p in BONES}
# ── ウェイト
def ss(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def bodyw(P): # P は高さ=1
    x,y,z=P.T; W={}; fr,bk=C['joints']['Froot'][1],C['joints']['Hroot'][1]; my=(fr+bk)/2; belly=WT['belly']; legs=np.zeros(len(P))
    for t,s in LEGS:
        q=1 if s=='L' else -1; r=C['joints'][f'{t}root']; side=ss(q*x,*WT['inner']); near=(y<my) if t=='F' else (y>=my); up=1-ss(z,belly-.03,r[2]+.03)
        d=np.where(t=='F',y-WT['Fback'],WT['Hfront']-y); fall=np.where(z<belly-.05,1,1-ss(d,0,WT['along'])) # 腹のほうへは、だんだん効かなくする
        front=np.where(t=='F',1-ss(r[1]-WT['chestpad']-y,0,.10),1.) if t=='F' else 1.
        k=up*side*near*np.where(z<belly-.05,1,fall*front); g=k*ss(z,belly,r[2]) # 付け根の骨は、脚の上のほうだけ
        legs+=k; m,an=C['joints'][f'{t}mid'],C['joints'][f'{t}ankle']; lo=1-ss(z,m[2]-WT['knee'],m[2]+WT['knee']); pw=1-ss(z,an[2]-WT['ankle'],an[2]+WT['ankle']); by=C['joints'][f'{t}ball'][1]; to=pw*ss(-y,-by-WT['toe'],-by+WT['toe'])
        W[f'girdle_{t}.{s}']=g; W[f'upper_{t}.{s}']=(k-g)*(1-lo); W[f'lower_{t}.{s}']=(k-g)*(lo-pw); W[f'paw_{t}.{s}']=(k-g)*(pw-to); W[f'toe_{t}.{s}']=(k-g)*to
    n=np.array(WT['neck_n']); n=n/np.linalg.norm(n); d=(np.stack([y,z],1)-np.array(WT['neck_at']))@n; hd=ss(d,*WT['head_w']); nk=ss(d,*WT['neck_w']); m=C['joints']['mid'][1]; w=WT['spine']; hp=ss(y,m-w*.15,m+w); ch=ss(-y,-m-w*.15,-m+w); rest=1-legs
    W['head']=rest*hd; W['neck']=rest*(nk-hd).clip(0); b=rest*(1-np.maximum(hd,nk)); W['hips']=b*hp; W['chest']=b*ch; W['body']=b*(1-hp-ch).clip(0); return W
def put(o,K,w):
    w=np.where(w>.004,w,0); w=w/w.sum(1,keepdims=True)
    for j,k in enumerate(K):
        i=np.flatnonzero(w[:,j]>0)
        if len(i): g=o.vertex_groups.new(name=k); [g.add([int(a)],float(w[a,j]),'REPLACE') for a in i]
    o.parent=arm; m=o.modifiers.new('Armature','ARMATURE'); m.object=arm
BD=M[C['body']]; P=np.array([v.co[:] for v in BD.data.vertices]); W=bodyw(P/S); BK=list(W); BW=np.array([W[k] for k in BK]).T; e=np.array([x.vertices[:] for x in BD.data.edges]); deg=np.maximum(np.bincount(e.ravel(),minlength=len(P)),1)[:,None]
for _ in range(WT['relax']): a=np.zeros_like(BW); np.add.at(a,e[:,0],BW[e[:,1]]); np.add.at(a,e[:,1],BW[e[:,0]]); BW=(BW+a/deg)/2
BW/=BW.sum(1,keepdims=True); put(BD,BK,BW); FA=[p.vertices[:] for p in BD.data.polygons]; TR=BVHTree.FromPolygons(P.tolist(),FA)
for n,o in M.items():
    if o==BD: continue
    kd=C['parts'].get(n) or sys.exit(f'部品 {n} を、設定の parts に書く（body＝胴に貼り付く / head / tail / ear）'); Q=np.array([v.co[:] for v in o.data.vertices])
    if kd=='body': # 胴の面に貼り付く小さな部品：いちばん近い面のウェイトをそのまま使う（ずれて埋まらない）
        w=[]
        for p in Q: _,_,i,_=TR.find_nearest(p.tolist()); v=list(FA[i]); u=1/(np.linalg.norm(P[v]-p,axis=1)+1e-5)**2; w.append((BW[v]*u[:,None]).sum(0)/u.sum())
        put(o,BK,np.array(w))
    elif kd=='tail':
        T=np.array([p[:] for p in TL]); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(T,axis=0),axis=1))]; best=np.full(len(Q),9.); u=np.zeros(len(Q)); N_=len(T)-1
        for i in range(N_): d=T[i+1]-T[i]; t=np.clip((Q-T[i])@d/(d@d),None if i==0 else 0,None if i==N_-1 else 1); r=np.linalg.norm(Q-T[i]-t[:,None]*d,axis=1); m=r<best; best[m]=r[m]; u[m]=(s[i]+t*(s[i+1]-s[i]))[m]
        k=[ss(u,s[i]-(s[1]-s[0])*.6,s[i]+(s[1]-s[0])*.6) for i in range(N_)]; put(o,['hips']+[f'tail{i+1}' for i in range(N_)],np.stack([1-k[0]]+[k[i]-(k[i+1] if i+1<N_ else 0) for i in range(N_)],1))
    elif kd=='ear': z=Q[:,2]/S; k=ss(-z,-C['ear_z'][1],-C['ear_z'][0]); put(o,['head','ear.'+n[-1]],np.stack([1-k,k],1))
    else: put(o,[kd],np.ones((len(Q),1)))
# ── 姿勢：世界の向きで決めた回転を、骨の持つ値に直す
q=lambda ax,deg:Quaternion(ax,math.radians(deg))
def pose(R,LOC):
    F={}
    for n,_,_,p in BONES:
        F[n]=R[n] if n in R else (F[p] if p else Quaternion()); r=arm.pose.bones[n]; B=r.bone.matrix_local.to_quaternion(); k=B.inverted()@((F[p].inverted() if p else Quaternion())@F[n])@B; r.rotation_mode='QUATERNION'
        if k.dot(r.rotation_quaternion)<0: k.negate()
        r.rotation_quaternion=k; r.location=B.inverted()@((F[p].inverted() if p else Quaternion())@LOC[n]) if n in LOC else Vector()
def her(p0,p1,v0,v1,t): return p0*(2*t**3-3*t*t+1)+v0*(t**3-2*t*t+t)+p1*(3*t*t-2*t**3)+v1*(t**3-t*t)
def table(K): x=np.arange(240)/240; f=np.fft.rfft(np.interp(x,*zip(*K))); y=np.fft.irfft(f*np.exp(-(np.arange(len(f))/9)**2),240); y=np.r_[y,y[:1]]; return lambda p:float(np.interp((p%1)*240,np.arange(241),y))
def wave(v): # 1 周を等分した表 → なめらかな曲線（細かい揺れは落とす）
    f=np.fft.rfft(np.array(v,float)); n=len(v); k=np.arange(len(f)); f=f*np.exp(-(k/4.2)**4); return lambda p:float((f[0].real+2*sum((f[j]*np.exp(2j*np.pi*j*p)).real for j in range(1,min(len(f),(n+1)//2))))/n)
class Leg: # 1 本ぶんの足の軌道。左右は同じ形なので左で作る
    def __init__(s,t):
        s.t=t; s.ST=G[t]['stance']; s.pit=table(G[t]['pitch']); s.an=J[t+'ankle']; s.ball=J[t+'ball']; s.root=J[t+'root']; s.L1=(J[t+'mid']-s.root).length; s.L2=(s.an-J[t+'mid']).length; s.bend=-1 if C['bend'][t]=='forward' else 1
        v=P[(P[:,2]<.10*S)&(P[:,0]>0)&(np.abs(P[:,1]-s.an.y)<.17*S)]; so=v[v[:,2]<.012*S]; s.v=v; s.heel=Vector((s.an.x,so[:,1].max(),0)); s.toe=Vector((s.an.x,so[:,1].min(),0)); s.b0=Vector((s.an.x,s.ball.y,0)); s.m=v[:,1]<s.ball.y
    def low(s,th,toe): # 足の裏のいちばん低い点（足首から見た高さ）
        a,b=math.radians(-th),math.radians(-th-toe); d=s.v-np.array(s.an); h=d[:,1]*math.sin(a)+d[:,2]*math.cos(a); g=np.array(s.ball-s.an); e=s.v-np.array(s.ball); h[s.m]=(g[1]*math.sin(a)+g[2]*math.cos(a)+e[:,1]*math.sin(b)+e[:,2]*math.cos(b))[s.m]; return h.min()
    def contact(s,pp,th): # ＋＝つま先上げ
        piv=s.heel if th>0 else s.b0; r=q(X,-th)@(s.an-piv); return Vector((s.an.x,piv.y+r.y+STR*(pp-G[s.t]['front']),-s.low(th,max(0,-th)*G['toe'])))
    def at(s,p): # p=0 で着地
        p%=1; th=s.pit(p); ST=s.ST
        if p<=ST: return s.contact(p,th),th,max(0,-th)*G['toe']
        if 'path' in G[s.t]: # 空中の通り道：[着地からの時間, 前へ, 床からの高さ]（高さ=1）。前後の端は接地の動きにそのままつなぐ
            e=1e-3; y=lambda k:(s.an.y-s.contact(k,0).y)/S; K=[(ST,y(ST),0.)]+[tuple(k) for k in G[s.t]['path']]+[(1.,y(0),0.)]; m=[((y(ST)-y(ST-e))/e,(K[1][2])/(K[1][0]-ST)*1.0)]+[tuple((K[i+1][j]-K[i-1][j])/(K[i+1][0]-K[i-1][0]) for j in (1,2)) for i in range(1,len(K)-1)]+[((y(e)-y(0))/e,-K[-2][2]/(1-K[-2][0]))]
            i=max(j for j in range(len(K)-1) if K[j][0]<=p); h=K[i+1][0]-K[i][0]; t=(p-K[i][0])/h; g=lambda j:K[i][j]*(2*t**3-3*t*t+1)+m[i][j-1]*h*(t**3-2*t*t+t)+K[i+1][j]*(3*t*t-2*t**3)+m[i+1][j-1]*h*(t**3-t*t); toe=max(0,-th)*G['toe']*max(0,1-(p-ST)/.12)
            return Vector((s.an.x,s.an.y-g(1)*S,-s.low(th,toe)+max(0,g(2))*S)),th,toe
        u=(p-ST)/(1-ST); e=1e-3; a0,a1=s.contact(ST,s.pit(ST)),s.contact(0,s.pit(0)); v0=(a0-s.contact(ST-e,s.pit(ST-e)))/e*(1-ST); v1=(s.contact(e,s.pit(e))-a1)/e*(1-ST); a=her(a0,a1,v0,v1,u); toe=max(0,-th)*G['toe']*max(0,1-(p-ST)/.12)
        a.z=max(a.z,-s.low(th,toe)+G[s.t]['lift']*S*math.sin(math.pi*u)**1.5); return a,th,toe
REACH={'F':[],'H':[]}; STRE={'F':[],'H':[]}
def walk(f,DR):
    p=f/N+G.get('shift',0); a=tau*p; R={}; LOC={}; PH=G['phase']; CV={k:v(p) for k,v in CU.items()}; c=lambda ph,k=1:math.cos(k*(a+tau*ph)); s_=lambda ph,k=1:math.sin(k*(a+tau*ph)) # ph：左後ろの着地からの位相
    fh,ff=-PH['HL'],-PH['FL']; yh,yf=G['yaw']['H']*c(fh),G['yaw']['F']*c(ff); rh,rf=G['roll']['H']*s_(fh),G['roll']['F']*s_(ff) # 着地で前に出る側へひねり、支えている側が高くなる
    if CV: # 測った曲線で動かす：胴の真ん中の高さ、胸と腰それぞれの傾き（＋＝頭側が上がる）
        LOC['body']=Vector((G['sway']*S*s_(fh),-CV.get('body_fwd',0)*S,CV['body_z']*S)); R['body']=q(X,-(CV['chest_up']+CV['hips_up'])/2); R['hips']=q(Z,-yh)@q(Y,-rh)@q(X,-CV['hips_up']); R['chest']=q(Z,-yf)@q(Y,-rf)@q(X,-CV['chest_up']); R['neck']=q(Z,-yf*.4)@q(X,-(CV['chest_up']+CV['head_up'])/2); R['head']=q(Z,-yf*.1)@q(Y,G['tilt']*s_(ff))@q(X,-CV['head_up'])
    else:
        zh=-DR['H']*S-G['bob']['H']*S*c(-G['low_at']['H'],2); zf=-DR['F']*S-G['bob']['F']*S*c(-G['low_at']['F'],2) # low_at：左後ろの着地から何周目で、いちばん沈むか（半周ごと）
        lh,lf=J['Hroot'].y-J['mid'].y,J['Froot'].y-J['mid'].y; t=lh/(lh-lf); pit=math.degrees(math.atan2(zh-zf,lh-lf)); LOC['body']=Vector((G['sway']*S*s_(fh),0,zh*(1-t)+zf*t)) # 腰と肩の高さの差は、胴の傾きで作る
        b=q(X,pit); 
        R['body']=q(Z,-(yh-0)*.0)@b; R['hips']=q(Z,-yh)@q(Y,-rh)@b; R['chest']=q(Z,-yf)@q(Y,-rf)@b
        nod=G['nod']*c(-G['nod_at'],2); R['neck']=q(Z,-yf*.4)@q(Y,-rf*.4)@q(X,nod*.6+pit*.4); R['head']=q(Z,-yf*.1)@q(Y,G['tilt']*s_(ff))@q(X,nod)
    for t,s in LEGS:
        l=LG[t]; sg=1 if s=='L' else -1; ph=PH[t+s]; an,th,toe=l.at(p-ph); an=Vector((an.x*sg,an.y,an.z)); par='chest' if t=='F' else 'hips'; r0=l.root if sg>0 else mir(l.root); u=((p-ph)%1-l.ST)/(1-l.ST); up=G[t].get('lift',0)*S*G['girdle']*math.sin(math.pi*u)**2 if u>0 else 0
        rt=J['mid']+LOC['body']+R[par]@(r0-J['mid'])+Vector((0,0,up)); LOC[f'girdle_{t}.{s}']=Vector((0,0,up)); d=an-rt; D=d.length; TL_=l.L1+l.L2; e=min(max(D,TL_*G[t].get('bend_min',G.get('bend_min',.93))),TL_*G['reach']); st=D-e; REACH[t].append(e/TL_); STRE[t].append(D/e-1); d.normalize(); real=an; D=e; fw=Vector((0,l.bend,0)); fw=(fw-d*d.dot(fw)).normalized(); ca=(l.L1**2+D*D-l.L2**2)/(2*l.L1*D); kn=rt+d*(l.L1*ca)+fw*(l.L1*math.sqrt(max(0,1-ca*ca))); an=rt+d*D; LOC[f'lower_{t}.{s}']=d*st*.5; LOC[f'paw_{t}.{s}']=d*st*.5 # 曲げきれない分は、ひざと足首の 2 か所に分けて伸び縮みで受ける（短い脚が折れたりつぶれたりしない）
        R[f'girdle_{t}.{s}']=R[par]; U,Lo=f'upper_{t}.{s}',f'lower_{t}.{s}'; R[U]=(TAIL[U]-HEAD[U]).rotation_difference(kn-rt); R[Lo]=(TAIL[Lo]-HEAD[Lo]).rotation_difference(an-kn); R[f'paw_{t}.{s}']=q(X,-th); R[f'toe_{t}.{s}']=q(X,-th-toe)
    F=R['hips']; T=G['tail'] # しっぽ：先ほど遅れてついてくる
    if CV:
        for i in range(len(TL)-1): R[f'tail{i+1}']=q(X,-CU['tail_back'](p-T['lag']*i)*T['share'][i])@q(Y,T['side']*s_(fh-T['lag']*i))
    else:
      for i in range(len(TL)-1): F=F@q(Y,T['side']*s_(fh-T['lag']*i))@q(X,-T['back']*c(-T['back_at']-T['lag']*i,2)); R[f'tail{i+1}']=F
    if 'ear' in C:
        for s,sg in (('L',1),('R',-1)):
          if CV: R['ear.'+s]=R['head']@q(Y,-sg*max(0,CV['ear_out']))@q(X,CV['ear_back'])
          else: E=G['ear']; R['ear.'+s]=R['head']@q(Y,-sg*E['out']*(1+c(ff-E['lag'],2))/2)@q(X,E['swing']*s_(ff-E['lag'],2)) # 外へだけ開く（頭にめり込まない）
    return R,LOC
arm.animation_data_create(); INFO={}
for NM,G in C['gaits'].items():
    N=G['frames']; STR=G['stride']*S; LG={t:Leg(t) for t in 'FH'}; CU={k:wave(v) for k,v in G.get('curves',{}).items()}; DR=G.get('drop'); [v.clear() for v in (*REACH.values(),*STRE.values())]
    act=bpy.data.actions.new(NM); act.use_fake_user=True; arm.animation_data.action=act
    for f in range(N+1):
        R,LOC=walk(f%N,DR); pose(R,LOC)
        for b in arm.pose.bones:
            b.keyframe_insert('rotation_quaternion',frame=f+1)
            if b.name in LOC: b.keyframe_insert('location',frame=f+1)
    for cb in act.layers[0].strips[0].channelbags:
        for fc in cb.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR' # GLB と同じつなぎ方。コマの間の検査が、画面で見える動きと一致する
    for t in 'FH': print(f"RESULT {NM} {'前脚' if t=='F' else '後ろ脚'} 曲げ伸ばし {min(REACH[t])*100:.1f}〜{max(REACH[t])*100:.1f}%（100%＝まっすぐ） 伸び縮み {min(STRE[t])*100:+.1f}〜{max(STRE[t])*100:+.1f}%")
    print(f'RESULT {NM} 1 周 {N} コマ 進む距離 {STR*100:.1f}cm 速さ {STR/N*sc.render.fps*100:.0f}cm/s'); INFO[NM]=dict(N=N,STR=STR,ST={t:G[t]['stance'] for t in 'FH'},phase={k:v-G.get('shift',0) for k,v in G['phase'].items()})
first=next(iter(INFO)); arm.animation_data.action=bpy.data.actions[first]; sc.frame_start,sc.frame_end=1,INFO[first]['N']; sc.frame_set(1); json.dump(INFO,open(f'{OUT}/gaits.json','w'))
bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/rig.blend'); bpy.ops.export_scene.gltf(filepath=f'{OUT}/rig.glb',export_format='GLB',export_apply=True,export_animation_mode='ACTIONS',export_anim_slide_to_zero=True,export_frame_range=False,export_force_sampling=True,export_optimize_animation_size=False)
