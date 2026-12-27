"""骨入れ・ウェイト・歩き。 blender -b <造形.blend> --factory-startup --python rig.py -- <設定.json> <出力先フォルダ>
造形.blend は実寸（m）、足もとが z=0、前が −y、左右の部品は _L / _R で終わる名前（靴は Shoe_L / Shoe_R）。
設定.json：height 実寸 / joints 関節の位置（全高=1）/ parts 部品名→種類（top pants skirt leg head hair hand shoe、suit＝胴と脚が 1 枚の服、sleeve＝胴に差し込んだ別の袖、tail、ear＝頭の上の耳、face＝頭に固定）/ walk 歩きの数字。
歩き：足の接地点を一定の速さで後ろへ送り（滑らない）、股と膝の角度は 2 本の骨の逆算で決める（膝は必ず前に曲がる）"""
import bpy,json,math,os,sys,numpy as np
from mathutils import Vector,Quaternion
A=sys.argv[sys.argv.index('--')+1:]; C=json.load(open(A[0],encoding='utf8')); OUT=A[1]; S=C['height']; J={k:Vector(v)*S for k,v in C['joints'].items()}; G=C['walk']
os.makedirs(OUT,exist_ok=True); tau=2*math.pi; X,Y,Z=Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)); sc=bpy.context.scene; sc.render.fps=24
M={o.name:o for o in bpy.data.objects if o.type=='MESH'}; KIND={**C.get('parts',{})}; mir=lambda v:Vector((-v.x,v.y,v.z))
# ── 骨
BONES=[('root',Vector((0,0,0)),Vector((0,0,.08*S)),None),('hips',J['hips'],J['spine'],'root'),('spine',J['spine'],J['chest'],'hips'),('chest',J['chest'],J['neck'],'spine'),('neck',J['neck'],J['head'],'chest'),('head',J['head'],J['top'],'neck')]
for s,f in (('L',lambda v:v),('R',mir)):
    BONES+=[(f'thigh.{s}',f(J['hip']),f(J['knee']),'hips'),(f'shin.{s}',f(J['knee']),f(J['ankle']),f'thigh.{s}'),(f'foot.{s}',f(J['ankle']),f(J['ball']),f'shin.{s}'),(f'toe.{s}',f(J['ball']),f(J['toe']),f'foot.{s}'),
            (f'upper_arm.{s}',f(J['shoulder']),f(J['elbow']),'chest'),(f'forearm.{s}',f(J['elbow']),f(J['wrist']),f'upper_arm.{s}'),(f'hand.{s}',f(J['wrist']),f(J['hand']),f'forearm.{s}')]
TL=[Vector(v)*S for v in C.get('tail',[])] # しっぽ：根元から先への点の列
BONES+=[(f'tail{i+1}',a,b,f'tail{i}' if i else 'hips') for i,(a,b) in enumerate(zip(TL,TL[1:]))]
if 'ear' in C: BONES+=[(f'ear.{s}',f(Vector(C['ear'][0])*S),f(Vector(C['ear'][1])*S),'head') for s,f in (('L',lambda v:v),('R',mir))]
SK=C.get('skirt') # スカート：前後左右の 4 本。脚が裾に当たる分だけ外へ押す（太ももの回転に引かせると裾がめくれ上がる）
if SK:
    for s,x in (('L',.055),('R',-.055)):
        for t,y in (('f',SK['front']),('b',SK['back'])): h=Vector((x,y*.8,SK['top']))*S; BONES.append((f'skirt_{t}.{s}',h,Vector((x,y,SK['hem']))*S,'hips'))
ad=bpy.data.armatures.new('rig'); arm=bpy.data.objects.new('rig',ad); sc.collection.objects.link(arm); bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode='EDIT')
for n,h,t,p in BONES: b=ad.edit_bones.new(n); b.head=h; b.tail=t; b.parent=ad.edit_bones[p] if p else None; b.use_deform=n!='root'
bpy.ops.object.mode_set(mode='OBJECT'); HEAD={n:h.copy() for n,h,_,_ in BONES}; TAIL={n:t.copy() for n,_,t,_ in BONES}
# ── ウェイト：骨の列に沿った位置で決め、関節の前後でなめらかに渡す。最後に面のつながりでならす
def ss(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def chain(P,names,widths): # 関節 i の前後 width でとなりの骨へ渡す
    W={}; left=np.ones(len(P))
    for i,n in enumerate(names):
        if i+1<len(names):
            a=HEAD[names[i+1]]; d=((TAIL[n]-HEAD[n]).normalized()+(TAIL[names[i+1]]-a).normalized()).normalized(); k=ss((P-np.array(a))@np.array(d),-widths[i]*S,widths[i]*S); W[n]=left*(1-k); left=left*k
        else: W[n]=left
    return W
def weights(name,P):
    z=P[:,2]/S; x=P[:,0]/S; kd=KIND.get(name)
    if kd in('head','face'):
        k=ss(z,*C['neck_z']) if kd=='head' else np.ones(len(P)); return {'neck':1-k,'head':k}
    if kd=='hair': k=ss(z,*C['hair_z']); return {'chest':1-k,'head':k}
    if kd in('hand','shoe'):
        s=name[-1]
        if kd=='hand': h=HEAD[f'hand.{s}']; k=ss((P-np.array(h))@np.array((TAIL[f'hand.{s}']-h).normalized()),-.004*S,.016*S); return {f'forearm.{s}':1-k,f'hand.{s}':k}
        k=ss(-P[:,1],-J['ball'].y-.016*S,-J['ball'].y+.016*S); u=ss(z,*C['stub_z']); u=u*ss(P[:,1],J['ball'].y-.004*S,J['ankle'].y-.016*S) if C.get('stub_back') else u; return {f'shin.{s}':u,f'foot.{s}':(1-k)*(1-u),f'toe.{s}':k*(1-u)}
    if kd=='tail': n=[f'tail{i+1}' for i in range(len(TL)-1)]; return chain(P,n,[C['tail_w']]*len(n))
    if kd=='ear': s=name[-1]; h=np.array(HEAD[f'ear.{s}']); k=ss((P-h)@np.array((TAIL[f'ear.{s}']-HEAD[f'ear.{s}']).normalized()),0,C['ear_w']*S); return {'head':1-k,f'ear.{s}':k}
    if kd=='sleeve': # 根元は胴の中。肩より上は胸に付ける
        s=name[-1]; h,e=np.array(HEAD[f'upper_arm.{s}']),np.array(TAIL[f'forearm.{s}']); t=(P-h)@((e-h)/np.linalg.norm(e-h)); k=ss(t,-C['shoulder_w'][0]*S,C['shoulder_w'][1]*S)
        return {'chest':1-k,**{n:w*k for n,w in chain(P,[f'upper_arm.{s}',f'forearm.{s}'],[C['elbow_w']]).items()}}
    if kd=='suit': # 胴（腰・背・胸・首）と、股で左右に分かれる脚（もも・すね・足）
        W=chain(P,['hips','spine','chest'],C['spine_w']); nk=ss(z,*C['collar_z']); W['neck']=W['chest']*nk; W['chest']=W['chest']*(1-nk); h=J['hip'].z/S; by=C.get('belly',[0,.01,.02]); dn=by[0]*(1-ss(np.abs(x),by[1],by[2])); k=ss(-z,-h-C['hip_w'][0]+dn,-h+C['hip_w'][1]+dn*.45); W={n:w*(1-k) for n,w in W.items()}
        for s,q in (('L',1),('R',-1)):
            for n,w in chain(P,[f'thigh.{s}',f'shin.{s}',f'foot.{s}'],[C['knee_w'],C['ankle_w']]).items(): W[n]=w*k*ss(q*x,-C['split'],C['split'])
        return W
    if kd=='leg': s=name[-1]; return chain(P,[f'thigh.{s}',f'shin.{s}',f'foot.{s}'],[C['knee_w'],C.get('ankle_w',.012)])
    if kd=='skirt': # 上は腰、裾へ向かって専用の骨に少しずつ渡す
        y=P[:,1]/S-(SK['front']+SK['back'])/2; k=np.clip((SK['top']-z)/(SK['top']-SK['hem']),0,1); l=ss(x,-.07,.07); f,b_=k*ss(-y,.0,.07),k*ss(y,.0,.07); return {'hips':1-f-b_,'skirt_f.L':f*l,'skirt_f.R':f*(1-l),'skirt_b.L':b_*l,'skirt_b.R':b_*(1-l)}
    if kd=='pants':
        W={}; h=J['hip'].z/S; k=ss(-z,-h-C['hip_w'][0],-h+C['hip_w'][1])
        for s,q in (('L',1),('R',-1)):
            for n,w in chain(P,[f'thigh.{s}',f'shin.{s}'],[C['knee_w']]).items(): W[n]=w*k*ss(q*x,-.004,.004)
        W['hips']=1-k; return W
    if kd=='top':
        W=chain(P,['hips','spine','chest'],[.05,.05]); nk=ss(z,*C['collar_z'])*(np.abs(x)<.06); c=W['chest']; W['chest']=c*(1-nk); W['neck']=c*nk; tot=np.zeros(len(P)); add={}
        for s,q in (('L',1),('R',-1)):
            h,e=np.array(HEAD[f'upper_arm.{s}']),np.array(TAIL[f'forearm.{s}']); d=(e-h)/np.linalg.norm(e-h); t=(P-h)@d; r=np.linalg.norm(P-h-np.outer(t,d),axis=1); r[t<0]=0
            k=ss(t,-C['shoulder_w'][0]*S,C['shoulder_w'][1]*S)*(1-ss(r,C['arm_r'][0]*S,C['arm_r'][1]*S))*(q*x>.03); tot+=k
            for n,w in chain(P,[f'upper_arm.{s}',f'forearm.{s}'],[C['elbow_w']]).items(): add[n]=w*k
        return {**{n:w*(1-tot) for n,w in W.items()},**add}
    raise SystemExit(f'部品 {name} の種類が分からない。設定の parts に書く')
for n,o in M.items():
    me=o.data; P=np.array([v.co[:] for v in me.vertices]); W=weights(n,P); K=list(W); w=np.array([W[k] for k in K]).T; e=np.array([x.vertices[:] for x in me.edges]); deg=np.maximum(np.bincount(e.ravel(),minlength=len(P)),1)[:,None]
    for _ in range(C['relax'].get(n,0)): a=np.zeros_like(w); np.add.at(a,e[:,0],w[e[:,1]]); np.add.at(a,e[:,1],w[e[:,0]]); w=(w+a/deg)/2
    w/=w.sum(1,keepdims=True)
    for j,k in enumerate(K):
        g=o.vertex_groups.new(name=k)
        for i in np.flatnonzero(w[:,j]>.004): g.add([int(i)],float(w[i,j]),'REPLACE')
    o.parent=arm; m=o.modifiers.new('Armature','ARMATURE'); m.object=arm # 細分化 → 骨 の順（書き出した GLB と同じ変形になる）
# ── 姿勢：世界の向きで決めた回転を、骨の持つ値に直す
def q(ax,deg): return Quaternion(ax,math.radians(deg))
def pose(R,hips,LOC={}): # R：骨ごとの、元の姿勢からの回転（世界の向き）。書いていない骨は親と同じ
    F={}
    for n,_,_,p in BONES:
        F[n]=R[n] if n in R else (F[p] if p else Quaternion()); r=arm.pose.bones[n]; B=r.bone.matrix_local.to_quaternion(); d=(F[p].inverted() if p else Quaternion())@F[n]; r.rotation_mode='QUATERNION'; k=B.inverted()@d@B
        if k.dot(r.rotation_quaternion)<0: k.negate()
        r.rotation_quaternion=k; r.location=B.inverted()@hips if n=='hips' else B.inverted()@(F[p].inverted()@LOC[n]) if n in LOC else Vector()
def turn(a,b): return a.rotation_difference(b)
L1,L2=(J['knee']-J['hip']).length,(J['ankle']-J['knee']).length; _s=[v.co.y for v in M['Shoe_L'].data.vertices if v.co.z<.010*S]; HEEL=Vector((J['ankle'].x,max(_s),0)); BALL=Vector((J['ball'].x,J['ball'].y,0)); ANK=J['ankle']; REACH=[]
N,ST,STR=G['frames'],G['stance'],G['stride']*S
def her(p0,p1,v0,v1,t): return p0*(2*t**3-3*t*t+1)+v0*(t**3-2*t*t+t)+p1*(3*t*t-2*t**3)+v1*(t**3-t*t)
_x=np.arange(240)/240; _f=np.fft.rfft(np.interp(_x,*zip(*G['pitch']))); _y=np.fft.irfft(_f*np.exp(-(np.arange(len(_f))/9)**2),240); _y=np.r_[_y,_y[:1]] # 足の傾きの表を丸い曲線に
pitch=lambda p:float(np.interp((p%1)*240,np.arange(241),_y))
_v=np.array([v.co[:] for v in M['Shoe_L'].data.vertices if v.co.z<.05*S]); _t=_v[:,1]<BALL.y
def low(th,toe): # 靴底のいちばん低い点（足首から見た高さ）。床に沈まず浮かないように、足首の高さをこれで決める
    a,b=math.radians(-th),math.radians(-th-toe); d=_v-np.array(ANK); h=d[:,1]*math.sin(a)+d[:,2]*math.cos(a); e=_v-np.array(J['ball']); g=np.array(J['ball']-ANK); h[_t]=(g[1]*math.sin(a)+g[2]*math.cos(a)+e[:,1]*math.sin(b)+e[:,2]*math.cos(b))[_t]; return h.min()
def foot(p): # p=0 でかかとが着く。戻り値：足首の位置（横は元のまま）, 足の傾き（＋＝つま先上げ）, つま先の曲がり
    p%=1; th=pitch(p)
    def contact(pp,th):
        piv=HEEL if th>0 else BALL; r=q(X,-th)@(ANK-piv); return Vector((ANK.x,-G['front']*STR+STR*pp+piv.y-HEEL.y+r.y,-low(th,max(0,-th)*G['toe'])))
    if p<=ST: return contact(p,th),th,max(0,-th)*G['toe']
    u=(p-ST)/(1-ST); e=1e-3; a0,a1=contact(ST,pitch(ST)),contact(0,pitch(0)); v0=(a0-contact(ST-e,pitch(ST-e)))/e*(1-ST); v1=(contact(e,pitch(e))-a1)/e*(1-ST); a=her(a0,a1,v0,v1,u); a.z+=G['lift']*S*math.sin(math.pi*u)**2; toe=max(0,-th)*G['toe']*max(0,1-(p-ST)/.12)
    a.z=max(a.z,G['clear']*S*math.sin(math.pi*u)-low(th,toe)) # 振り出す足が床をこすらない
    return a,th,toe
def walk(f,DROP=None):
    DROP=drop if DROP is None else DROP
    p=f/N; a=tau*p; R={}; LOC={}; c2=math.cos(2*a-tau*G['bob_phase']*2)
    hips=Vector((G['sway']*S*math.sin(a+tau*.02),G['lean_y']*S,-DROP*S-G['bob']*S*c2)); yaw=G['pelvis_yaw']*math.cos(a); roll=G['pelvis_roll']*math.sin(a)
    R['hips']=q(Z,-yaw)@q(Y,roll)@q(X,G['tilt']); R['spine']=q(Z,yaw*.2)@q(Y,-roll*.3)@q(X,G['tilt']*.8); R['chest']=q(Z,G['chest_yaw']*math.cos(a))@q(Y,-roll*.5)@q(X,G['tilt']*.6+.6*c2); R['neck']=q(Z,G['chest_yaw']*.4*math.cos(a))@q(X,1); R['head']=q(X,G.get('nod',.8)*math.cos(2*a-tau*G['bob_phase']*2-.6))@q(Y,G.get('head_roll',0)*math.sin(a-.5))
    for i in range(len(TL)-1): R[f'tail{i+1}']=R['hips']@q(Z,G['tail_yaw'][i]*math.cos(a-.9*(i+1)))@q(X,G['tail_bob'][i]*math.cos(2*a-.8*(i+1))) # しっぽ：先ほど遅れて大きく振れる
    if 'ear' in C:
        for s,sg in (('L',1),('R',-1)): R[f'ear.{s}']=R['head']@q(X,G['ear_bob']*math.cos(2*a-1.6))
    for s,sg,ph in (('L',1,0),('R',-1,.5)): # L：a=0 で左かかと着地
        an,th,toe=foot(p+ph); an.x*=sg; h=J['hips']+hips+R['hips']@((J['hip'] if sg>0 else mir(J['hip']))-J['hips']); d=an-h; D=d.length; REACH.append(D/(L1+L2)); D=min(D,(L1+L2)*.9995); d.normalize(); fw=(Vector((0,-1,0))+d*d.y).normalized(); ca=(L1*L1+D*D-L2*L2)/(2*L1*D); kn=h+d*(L1*ca)+fw*(L1*math.sqrt(max(0,1-ca*ca))); an=h+d*D
        if SK: # 裾の高さでの脚の前後の面と、スカートの前後の面を比べ、はみ出す分だけなめらかに押す
            hz=SK['hem']*S+hips.z; t=min(1,(h.z-hz)/(h.z-kn.z)); y=h.y+(kn.y-h.y)*t; g=SK['gap']*S; soft=lambda v:g*math.log(1+math.exp(v/g))
            LOC[f'skirt_f.{s}']=Vector((0,-soft((SK['front']*S+hips.y)-(y-SK['leg'][0]*S)+g),0)); LOC[f'skirt_b.{s}']=Vector((0,soft((y+SK['leg'][1]*S)-(SK['back']*S+hips.y)+g),0))
        R[f'thigh.{s}']=turn(TAIL[f'thigh.{s}']-HEAD[f'thigh.{s}'],kn-h); R[f'shin.{s}']=turn(TAIL[f'shin.{s}']-HEAD[f'shin.{s}'],an-kn); R[f'foot.{s}']=q(X,-th); R[f'toe.{s}']=q(X,-th-toe)
        c=lambda lag:math.cos(a+tau*(ph-G['arm_lag']-lag)); in_=q(Y,sg*G['arm_in']); sw=G['arm_swing']*c(0)+G['arm_back']; el=G['elbow']+G['elbow_swing']*(1-c(.04))/2 # 腕は同じ側の脚と反対に振る。＋＝後ろ
        R[f'upper_arm.{s}']=R['chest']@q(X,sw)@in_; R[f'forearm.{s}']=R['chest']@q(X,sw-el)@in_; R[f'hand.{s}']=R['chest']@q(X,sw-el-3+4*c(.12))@in_
    return R,hips,LOC
lo,hi=-.02,.12 # 腰の高さ：脚がいちばん伸びる瞬間に、長さの reach 倍になるところ（中腰にも、突っ張りにもならない）
for _ in range(18):
    drop=(lo+hi)/2; REACH.clear(); [walk(f) for f in range(N)]
    if max(REACH)>G['reach']: lo=drop
    else: hi=drop
arm.animation_data_create(); act=bpy.data.actions.new('Walk'); arm.animation_data.action=act
for f in range(N+1):
    pose(*walk(f%N))
    for b in arm.pose.bones:
        b.keyframe_insert('rotation_quaternion',frame=f+1)
        if b.name=='hips' or b.name[:5]=='skirt': b.keyframe_insert('location',frame=f+1)
sc.frame_start,sc.frame_end=1,N
print(f"RESULT 脚の伸び 最大 {max(REACH)*100:.1f}% 最小 {min(REACH)*100:.1f}%（100%＝まっすぐ） 腰を下げた量 {drop*S*1000:.0f}mm 1歩 {STR/2:.2f}m 速さ {STR/N*24:.2f}m/s")
json.dump(dict(N=N,STR=STR,ST=ST),open(f'{OUT}/walk.json','w'))
bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/rig.blend')
bpy.ops.export_scene.gltf(filepath=f'{OUT}/rig.glb',export_format='GLB',export_apply=True,export_vertex_color='ACTIVE',export_all_vertex_colors=False,export_animation_mode='ACTIONS',export_anim_slide_to_zero=True,export_frame_range=False,export_force_sampling=True,export_optimize_animation_size=False)
