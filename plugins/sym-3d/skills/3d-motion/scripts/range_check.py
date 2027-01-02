"""骨とウェイトの合否を、動きを付ける前に調べる。 blender -b <rig.blend> --factory-startup --python range_check.py -- <出力の頭> [cfg=設定.json（check の need を読む）] [need=腕を横へ:120,肘:110 …] [shots=0] [anim=1]
止まった姿勢で：ウェイトの形式、関節が太さの真ん中にあるか、漏れ（骨から見えない布に付いたウェイト）、追従しない点
関節を 1 つずつ 5 度刻みで曲げて：自分との交差、ほかの部品とのめり込み（全部の組。設定は要らない）、関節と前腕の太さ、腕を上げたときの首から肩の線
体の形の限界：離れた部品（頭と腕、向かい合う腕と胴など）に当たる手前の角度。作りの不良ではない。need はこれを超えて求めない。動きを付けるときの上限になる（<出力の頭>.json の limit）
anim=1：.blend に付いている動きを、全コマ・全部の部品の組で調べる（可動域の検査の代わりに）
人の骨（thigh upper_arm …）と四つ足の骨（upper_F lower_H …）に対応"""
import bpy,sys,os,math,json,numpy as np; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from assist import set_pose,rot; from bulge import measure,limbs,midway; from twist import Arm
from mathutils.bvhtree import BVHTree
A=sys.argv[sys.argv.index('--')+1:]; OUT=A[0]; K=dict(a.split('=',1) for a in A[1:] if '=' in a); sc=bpy.context.scene; arm=next(o for o in bpy.data.objects if o.type=='ARMATURE'); ACT=arm.animation_data.action if arm.animation_data else None; arm.animation_data_clear(); arm.data.pose_position='POSE'; SKA=[(o.data.shape_keys,o.data.shape_keys.animation_data.action if o.data.shape_keys.animation_data else None) for o in bpy.data.objects if o.type=='MESH' and o.data.shape_keys]; [k.animation_data_clear() for k,_ in SKA]; B=arm.data.bones
M={o.name:o for o in bpy.data.objects if o.type=='MESH' and not o.hide_render and any(m.type=='ARMATURE' for m in o.modifiers)}; un=lambda v:np.array(v)/np.linalg.norm(v); hd=lambda n:np.array(B[n].head_local); tl=lambda n:np.array(B[n].tail_local); I=np.eye(3)
def grab():
    bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); r={}
    for n,o in M.items():
        e=o.evaluated_get(dg); m=e.to_mesh(); v=np.empty(len(m.vertices)*3); m.vertices.foreach_get('co',v); r[n]=(v.reshape(-1,3),[tuple(p.vertices) for p in m.polygons]); e.to_mesh_clear()
    return r
set_pose(arm,{}); R0=grab(); H=max(v[:,2].max() for v,_ in R0.values()); tree=lambda m:BVHTree.FromPolygons(m[0].tolist(),m[1]); T0={n:tree(m) for n,m in R0.items()}; FC={n:np.array([v[list(f)].mean(0) for f in F]) for n,(v,F) in R0.items()}; FS={n:[set(f) for f in F] for n,(v,F) in R0.items()}
bad=[]; say=lambda ok,t:(print('RESULT',('合格  ' if ok else '不合格'),t),ok or bad.append(t))
# ── 1. ウェイト
W={}; names=[b.name for b in B]
for n,o in M.items():
    w=np.zeros((len(o.data.vertices),len(names))); gi={g.index:names.index(g.name) for g in o.vertex_groups if g.name in names}
    for i,v in enumerate(o.data.vertices):
        for g in v.groups:
            if g.group in gi: w[i,gi[g.group]]=g.weight
    W[n]=w
no=sum(int((w.sum(1)<1e-4).sum()) for w in W.values()); ov=sum(int(((w>.004).sum(1)>4).sum()) for w in W.values()); ns=sum(int((abs(w.sum(1)-1)>.02).sum()) for w in W.values()); say(no+ov+ns==0,f'ウェイト：抜け {no} 点、骨 5 本以上 {ov} 点、合計が 1 でない {ns} 点')
for w in W.values():
    for a,t in (('forearm',('fore_t1','fore_t2','fore_t3')),): # ひねりの骨の分は、元の骨の受け持ちとして数える
        for s in 'LR':
            for k in t: f'{k}.{s}' in names and np.add(w[:,names.index(f'{a}.{s}')],w[:,names.index(f'{k}.{s}')],out=w[:,names.index(f'{a}.{s}')])
# ── 2. 関節の位置、漏れ、追従
def ring(n,c,d): # c を通り d に直角な断面で、c にいちばん近い輪の 中心と半径
    P,F=R0[n]; t=(P-c)@d; X={}; adj={}; seen=set(); best=None
    for f in F:
        h=[]
        for a,b in zip(f,f[1:]+f[:1]):
            if (t[a]>0)!=(t[b]>0): k=(min(a,b),max(a,b)); X[k]=P[a]+(P[b]-P[a])*t[a]/(t[a]-t[b]); h.append(k)
        if len(h)==2: adj.setdefault(h[0],[]).append(h[1]); adj.setdefault(h[1],[]).append(h[0])
    u=un(np.cross(d,[.3,.9,.1])); w=np.cross(d,u)
    for s in adj:
        L=[]; k=s
        while k is not None and k not in seen: seen.add(k); L.append(k); k=next((j for j in adj[k] if j not in seen),None)
        if len(L)<6: continue
        Q=np.array([X[j] for j in L])-c; x,y=Q@u,Q@w; x1,y1=np.roll(x,-1),np.roll(y,-1); cr=x*y1-x1*y; a=cr.sum()/2
        if abs(a)<1e-7*H*H: continue
        o=math.hypot(((x+x1)*cr).sum()/(6*a),((y+y1)*cr).sum()/(6*a)); r=math.sqrt(abs(a)/math.pi)
        if o<2*r and (best is None or r-o>best[1]-best[0]): best=(o,r) # いちばん外側の布を選ぶ
    return best
QUAD='upper_F.L' in B; CH=[(f'upper_{t}.L',f'lower_{t}.L',f'paw_{t}.L',{'F':'前脚','H':'後ろ脚'}[t]) for t in 'FH'] if QUAD else [('upper_arm.L','forearm.L','hand.L','腕'),('thigh.L','shin.L','foot.L','脚')]
side=lambda b:b[:-1]+'R'; HELP={'upper_arm.L':['shoulder_h.L','elbow_h.L'],'forearm.L':['elbow_h.L'],'thigh.L':['hip_h.L','knee_h.L'],'shin.L':['knee_h.L']}; GI={}
for up,lo,en,nm in CH:
    c=hd(lo); d=un(un(c-hd(up))+un(tl(lo)-c)); O_=sorted((n for n in M if W[n][:,[names.index(lo),names.index(up)]].sum()>1),key=lambda n:-W[n][:,names.index(lo)].sum()-W[n][:,names.index(up)].sum()*.5); main,r=next(((n,q) for n in O_ if (q:=ring(n,c,d))),(O_[0],None)) # 重みの多い順に、関節の所で輪切りにできる部品を選ぶ（手だけが別の大きな部品でも、袖を見る）
    if r is None: say(False,f'{nm}の曲がる関節（{lo} の根元）が、{main} の中にない'); continue
    say(r[0]/r[1]<=.2,f'{nm}の曲がる関節：{main} の断面の中心からのずれ 半径の {r[0]/r[1]*100:.0f}%（20% まで）')
    P=R0[main][0]; t=(P-c)@d; rr=np.linalg.norm(P-c-np.outer(t,d),axis=1); GI[lo]=(main,np.flatnonzero((abs(t)<.25*r[1])&(rr<1.6*r[1])))
    leak=lag=tot=0; fam=[b for b in (up,lo,en) if b in B]; fam+=[h for b in fam for h in HELP.get(b,[]) if h in B]; fx=[names.index(b) for b in fam if b not in('shoulder_h.L','hip_h.L')]; base=np.array([v.co[:] for v in M[main].data.vertices]); wf=W[main][:,fx].sum(1); a0,a1=hd(up),hd(lo); ax=a1-a0; L2=np.linalg.norm(ax); u=(base-a0)@ax/L2**2
    w2=W[main][:,[names.index(b) for b in [lo,en]+HELP.get(lo,[]) if b in names]].sum(1); a2=tl(lo); own=lambda q,p,n:T0[main].ray_cast(q.tolist(),un(p-q).tolist(),float(np.linalg.norm(p-q))*.93)[0] is None or un(p-q)@n>0 # 骨の側から見て表に出る面＝自分の布。裏から当たる面＝向かいの布
    nr=np.array([v.normal[:] for v in M[main].data.vertices])
    for i,p in enumerate(base):
        if p[0]<0: continue
        if wf[i]>.3 and u[i]<1: leak+=not own(a0+ax*min(1,max(.05,u[i])),p,nr[i])
        v=(p-a1)@(a2-a1)/((a2-a1)@(a2-a1))
        for lo_,k,q,w in ((.7,u[i],a0+ax*u[i],wf[i]),(.3,v,a1+(a2-a1)*v,w2[i])):
            if lo_<k<.9 and np.linalg.norm(p-q)<1.5*r[1] and own(q,p,nr[i]) and (p-q)@nr[i]>0: tot+=1; lag+=w<.5
    say(leak<=.005*len(base),f'{nm}のウェイトの漏れ：{main} の、骨から見えない布 {leak} 点'); say(lag<=.05*max(tot,1),f'{nm}に付いてこない布：{main} の {lag}/{tot} 点')
# ── 3. 可動域
X,Y,Z=(1,0,0),(0,1,0),(0,0,1); SW=[]
def add(nm,f,top,need,start=0): SW.append((nm,f,top,need,start))
if QUAD:
    for t,n in (('F','前脚'),('H','後ろ脚')):
        down=[f'{b}_{t}' for b in ('upper','lower','paw','toe')]; J=C=None
        add(f'{n}を前へ',lambda a,d=down:{f'{b}.{s}':rot(X,-a) for b in d for s in 'LR'},60,30); add(f'{n}を後ろへ',lambda a,d=down:{f'{b}.{s}':rot(X,a) for b in d for s in 'LR'},60,30)
        sg=1 if (hd(f'lower_{t}.L')-(hd(f'upper_{t}.L')+hd(f'paw_{t}.L'))/2)[1]<0 else -1; add(f'{n}を曲げる',lambda a,d=down[1:],g=sg:{f'{b}.{s}':rot(X,g*a) for b in d for s in 'LR'},90,45)
else:
    d=B['upper_arm.L'].tail_local-B['upper_arm.L'].head_local; a0=math.degrees(math.atan2(d.x,-d.z)); AR=('upper_arm','forearm','hand')
    add('腕を横へ',lambda a:{f'{b}.{s}':rot(Y,-g*(a-a0)) for b in AR for s,g in (('L',1),('R',-1))},165,120,a0); add('腕を前へ',lambda a:{f'{b}.{s}':rot(X,-a) for b in AR for s in 'LR'},150,90); add('腕を後ろへ',lambda a:{f'{b}.{s}':rot(X,a) for b in AR for s in 'LR'},60,30)
    fx=un(tl('forearm.L')-hd('forearm.L')); add('前腕をひねる',lambda a:{f'{b}.{s}':rot(fx*[g,1,1],g*a) for b in AR[1:] for s,g in (('L',1),('R',-1))},90,80)
    e_=un(tl('upper_arm.L')-hd('upper_arm.L')); S9=rot(Y,-(90-a0)) # 腕を真横へ上げ、肩から手首まで使って手のひらを上へ返す
    add('腕を広げ手のひらを上へ',lambda a:{k:v for s,g in (('L',1),('R',-1)) for k,v in (lambda u,f:{f'upper_arm.{s}':u,f'forearm.{s}':f,f'hand.{s}':f})(*(lambda U,F:(U,F) if g>0 else (np.diag([-1.,1,1])@U@np.diag([-1.,1,1]),np.diag([-1.,1,1])@F@np.diag([-1.,1,1])))(rot(S9@e_,-a/2)@S9,rot(S9@e_,-a/2)@S9@rot(fx,-a/2))).items()},180,160)
    add('肘',lambda a:{f'{b}.{s}':rot(X,-a) for b in AR[1:] for s in 'LR'},150,105); LG=('thigh','shin','foot','toe')
    add('ももを前へ',lambda a:{f'{b}.{s}':rot(X,-a) for b in LG for s in 'LR'},120,75); add('ももを後ろへ',lambda a:{f'{b}.{s}':rot(X,a) for b in LG for s in 'LR'},45,25); add('膝',lambda a:{f'{b}.{s}':rot(X,a) for b in LG[1:] for s in 'LR'},150,90)
    add('座る',lambda a:{**{f'thigh.{s}':rot(X,-a) for s in 'LR'},**{f'{b}.{s}':rot(X,min(90,a*1.25)-a) for b in LG[1:] for s in 'LR'}},90,75)
    add('脚を前後に開く',lambda a:{f'{b}.{s}':rot(X,-a if s=='L' else a/2) for b in LG for s in 'LR'},75,50)
    add('脚を横へ開く',lambda a:{f'{b}.{s}':rot(Y,-g*a) for b in LG for s,g in (('L',1),('R',-1))},90,40); add('足首を伸ばす',lambda a:{f'{b}.{s}':rot(X,a) for b in LG[2:] for s in 'LR'},60,30)
    add('上体を前へ',lambda a:{'spine':rot(X,a/2),'chest':rot(X,a)},60,30); add('上体を反らす',lambda a:{'spine':rot(X,-a/2),'chest':rot(X,-a)},45,15)
add('首をひねる',lambda a:{'neck':rot(Z,a/2),'head':rot(Z,a)},75,45); add('首を前へ',lambda a:{'neck':rot(X,a/2),'head':rot(X,a)},45,20)
ND={**{s[0]:s[3] for s in SW},**(json.load(open(K['cfg'],encoding='utf8')).get('check',{}).get('need',{}) if 'cfg' in K else {}),**{k:float(v) for k,v in (x.split(':') for x in K.get('need','').split(',') if ':' in x)}}
def hits(m,T,a,b): # 交差している面の組。元の姿勢でも交差していた所の近くは数えない
    o=T[a].overlap(T[b])
    if a==b: o=[(i,j) for i,j in o if i<j and not FS[a][i]&FS[a][j]]
    if not o: return []
    z=Z0.get((a,b)); i=np.array([x[0] for x in o])
    if z is not None: i=i[(((FC[a][i][:,None]-z[None])**2).sum(2).min(1)>(.02*H)**2)]
    return i
Z0={}; NM=list(M); PR=[(a,b) for i,a in enumerate(NM) for b in NM[i:]]
for a,b in PR:
    i=hits(R0,T0,a,b)
    if len(i): z=FC[a][np.unique(i)]; Z0[(a,b)]=z[::max(1,len(z)//400)]
size=lambda v:(lambda s:s[0]*s[1])(np.linalg.svd(v-v.mean(0),compute_uv=False)[:2]); REP={}; BONE={'肘':'forearm.L','膝':'shin.L','前脚を曲げる':'lower_F.L','後ろ脚を曲げる':'lower_H.L'}
HAIR=[n for n in M if 'head' in names and W[n][:,names.index('head')].sum()>.3*len(W[n])]
NECKP=[n for n in M if 'neck' in names and W[n][:,names.index('neck')].sum()>.5 and W[n][:,names.index('head')].sum()>1]
FOOT=[n for n in M if 'foot.L' in names and W[n][:,[names.index(f'{b}.{s}') for b in ('foot','toe') for s in 'LR']].sum()>.5*len(W[n])]
SKIRT=[n for n in M if any(b.startswith('skirt') and W[n][:,names.index(b)].sum()>1 for b in names)]
def deep(m,T,a,b,i): # めり込みの深さ。交差した面の点が、相手の内側へ入った長さ
    d=0.
    for k in {v for f in np.unique(i) for v in m[a][1][f]}:
        p=m[a][0][k]; c,n,_,l=T[b].find_nearest(p.tolist())
        if (np.array(c)-p)@np.array(n)>0: d=max(d,l)
    return d/H
ADJ={}
def facing(n,o): # 自分どうしの交差のうち、元の姿勢で向かい合っていただけの面（腕と胴の脇など。表面づたいには遠い）
    if n not in ADJ:
        P,F=R0[n]; ad=[{} for _ in P]
        for f in F:
            for a,b in zip(f,f[1:]+f[:1]): d=float(np.linalg.norm(P[a]-P[b])); ad[a][b]=d; ad[b][a]=d
        ADJ[n]=ad
    import heapq; P,F=R0[n]; ad=ADJ[n]; lim=.06*H; r=[]; by={}
    for i,j in o: by.setdefault(i,[]).append(j)
    for i,js in by.items():
        if min(float(np.linalg.norm(FC[n][i]-FC[n][j])) for j in js)>.06*H: r+=[False]*len(js); continue
        D={v:0. for v in F[i]}; h=[(0.,v) for v in F[i]]
        while h:
            d,v=heapq.heappop(h)
            if d>D[v]: continue
            for w,l in ad[v].items():
                if d+l<lim and d+l<D.get(w,9e9): D[w]=d+l; heapq.heappush(h,(d+l,w))
        r+=[not any(v in D for v in F[j]) for j in js]
    return np.array(r),[(i,j) for i,js in by.items() for j in js]
def look(f,a,nm): # hard：作りの不良。soft：離れた部品に当たっただけ（体の形の限界）
    R=f(a); R is None or set_pose(arm,R); m=grab(); T={n:tree(x) for n,x in m.items()}; hard=[]; soft=[]; red={}
    for p in PR:
        if nm in('ももを前へ','ももを後ろへ','膝','脚を横へ開く','脚を前後に開く','座る') and (p[0] in SKIRT)!=(p[1] in SKIRT): continue
        i=hits(m,T,*p)
        if len(i)<=6: continue
        c=FC[p[0]][i]; at='・'.join(f'{v/H:.2f}' for v in np.abs(c).mean(0)*[1,0,1]+[0,c[:,1].mean(),0])
        if p[0]==p[1]:
            n=p[0]; o=[(a_,b_) for a_,b_ in T[n].overlap(T[n]) if a_<b_ and not FS[n][a_]&FS[n][b_] and a_ in set(i.tolist())]; fc,o=facing(n,o); V,F_=m[n]
            if fc.mean()>.8: # 布どうしが触れただけ。浅い重なりは見えないので許す
                dp=0.
                for a_,b_ in o: q=V[list(F_[b_])]; k=un(np.cross(q[1]-q[0],q[2]-q[0])+1e-12); dp=max(dp,float(min(.03*H,-((V[list(F_[a_])]-q.mean(0))@k).min())))
                if dp>.006*H: soft.append(f'{n} の腕や脚が、自分の胴に当たる（深さ {dp/H*100:.1f}%、x・y・z {at}）'); red.setdefault(n,set()).update(int(x) for x in i)
                continue
            hard.append(f'{p[0]} が自分と交差（{len(i)} 面、x・y・z {at}）')
        else:
            d=max(deep(m,T,*p,i),deep(m,T,p[1],p[0],np.array([x[1] for x in T[p[0]].overlap(T[p[1]]) if x[0] in set(i.tolist())])))
            if d<(.004 if p[0] in HAIR or p[1] in HAIR else .01 if nm in('動き','足首を伸ばす') and (p[0] in FOOT)!=(p[1] in FOOT) else .005 if nm=='動き' and not (p[0] in NECKP or p[1] in NECKP) else .0008): continue # 髪は服に乗る物、裾と靴は触れ合う物なので、浅い重なりは許す。首と襟は、わずかでも見える
            near=np.median([T0[p[1]].find_nearest(x.tolist())[3] for x in c[::max(1,len(c)//60)]])<.03*H; (hard if near else soft).append(f'{p[0]} が {p[1]} に{"めり込む" if near else "当たる"}（深さ {d*100:.1f}%、x・y・z {at}）')
        red.setdefault(p[0],set()).update(int(x) for x in i)
    b=BONE.get(nm)
    if b in GI: n,i=GI[b]; g=size(m[n][0][i])/size(R0[n][0][i]); g<.65 and hard.append(f'関節が元の {g*100:.0f}% に痩せる')
    return hard,soft,red
if SKIRT: print('RESULT 未検査 脚とスカートのめり込み：スカートは歩きの中でだけ動く。歩きの check.py で見る')
if K.get('anim'): # 付けた動きの全コマを、全部の部品の組で見る
    arm.animation_data_create().action=ACT; [setattr(k.animation_data_create(),'action',v) for k,v in SKA if v]; f0,f1=map(int,ACT.frame_range); rows=[]
    def go(f): sc.frame_set(f)
    for f in range(f0,f1+1,max(1,(f1-f0)//int(K.get('max','120')))):
        h,s_,_=look(go,f,'動き'); h+s_ and rows.append((f,h+s_))
    for f,w in rows[:6]: print(f'RESULT 不合格 {ACT.name} {f} コマ：'+'、'.join(w[:3]))
    print('RESULT 動きの全コマ',f'不合格 {len(rows)} コマ（{f0}〜{f1} のうち）。体の形の限界（可動域の検査）を超えていないか、先に見る' if rows else f'合格（{f0}〜{f1} コマ）'); sys.stdout.flush(); sys.exit(1 if rows and K.get('strict','1')=='1' else 0)
def winding(): # 腕のねじれが 1 か所に集まっていないか。輪切りごとの布の回り方と細り（twist.py）
    Q=[n for n in M if W[n][:,[names.index(b) for b in ('upper_arm.L','forearm.L','hand.L')]].sum()>5]; ix=[names.index(b) for b in ('upper_arm.L','forearm.L','hand.L','shoulder_h.L','elbow_h.L') if b in names]; P0,wt=np.concatenate([R0[n][0] for n in Q]),[]
    for n in Q: # 細分化で増えた点は、いちばん近い元の点の重みを使う
        from mathutils.kdtree import KDTree
        v=M[n].data.vertices; k=KDTree(len(v)); [k.insert(x.co,i) for i,x in enumerate(v)]; k.balance(); w=W[n][:,ix].sum(1); wt+=[w[k.find(p.tolist())[1]] if p[0]>0 else 0 for p in R0[n][0]]
    return Q,Arm(P0,np.array(wt,float),hd('upper_arm.L'),hd('forearm.L'),hd('hand.L'),tl('hand.L'))
TWQ=None if QUAD else winding(); TW=('前腕をひねる','腕を広げ手のひらを上へ')
# 体の形が許す角度（body）：離れた部品に当たる手前まで。作りの良し悪しではないので、必要な角度はこれを超えて求めない。動きを付けるときの上限にもなる
for nm,f,top,need,st in SW:
    need=ND[nm]; ok=st; why=[]; body=None; a=st
    for a in range(int(st//5*5)+5,int(max(top,need))+1,5):
        why,soft,_=look(f,a,nm)
        if nm in TW and not why:
            m=grab(); q=TWQ[1](np.concatenate([m[n][0] for n in TWQ[0]])); REP['ねじれ '+nm]=dict(at=a,rate=round(q['rate']),area=round(q['area'],2))
            if q['area']<.7: why=[f"{q['thin']} が元の {q['area']*100:.0f}% に細る"]
            elif q['rate']>60: why=[f"ねじれが {q['at']} に集まる（太さの半径 1 つぶんで {q['rate']:.0f} 度。60 度まで）"]
        if why: break
        if soft: body=(a,soft); break
        ok=a
    want=need; need=min(need,ok) if body else need; REP[nm]=dict(limit=round(ok),need=round(need),want=round(want),why=why,touch=body)
    say(ok>=need,f'{nm} {ok:.0f} 度まで（必要 {need:.0f} 度）'+(f'。{a:.0f} 度で '+'、'.join(why[:3]) if why else ''))
    if body: print('RESULT 体の形の限界',f'{nm} は {ok:.0f} 度まで。{body[0]} 度で '+'、'.join(body[1][:2])+('。動きが届かないので、別の姿勢に変える' if want>ok else ''))
if not QUAD: # 腕を上げたとき、首から肩の線も上を向くか。人の体は、腕 3 度につき肩 1 度（30 度から先）
    sh=hd('upper_arm.L'); pts=[]; body=[n for n in M if n not in HAIR and W[n][:,[names.index(b) for b in ('chest','spine')]].sum()>1]
    for x in np.linspace(.45,.95,11)*sh[0]:
        h=[(T0[n].ray_cast((x,sh[1],9),(0,0,-1)),n) for n in body]; h=[(c[0].z,n,c) for c,n in h if c[0] is not None]
        if h: z,n,c=max(h,key=lambda q:q[0]); k=list(R0[n][1][c[2]]); w=1/(np.linalg.norm(R0[n][0][k]-np.array(c[0]),axis=1)+1e-6); pts.append((n,k,w/w.sum()))
    def line(m): p=np.array([w@m[n][0][k] for n,k,w in pts]); return np.degrees(np.arctan2(np.diff(p[:,2]),np.diff(p[:,0])))
    a=min(120,REP['腕を横へ']['limit']); set_pose(arm,SW[0][1](a)); l0,l1=line(R0),line(grab()); up=float(np.median(l1-l0)) if len(pts)>3 else 0; go=(a-30)/3*.8; REP['肩の線']=dict(at=a,turn=round(up),need=round(go),slope=[round(float(np.median(l0))),round(float(np.median(l1)))])
    if go>5: say(up>=go,f'首から肩の線：腕 {a:.0f} 度で {up:.0f} 度上を向く（{go:.0f} 度以上。元の傾き {np.median(l0):.0f} 度 → {np.median(l1):.0f} 度。足りなければ、肩が潰れて見える）')
if not QUAD: # 腕を上げたとき、胸が膨らまないか。骨が腕の真ん中を通ったままか（通っていなければ、肩の関節の位置が体とずれている）
    wn=lambda b:max(M,key=lambda n:W[n][:,names.index(b)].sum()); n=wn('upper_arm.L'); bd=max((x for x in M if x not in HAIR),key=lambda x:W[x][:,[names.index(b) for b in ('chest','spine')]].sum()); a=min(150,REP['腕を横へ']['limit']); set_pose(arm,SW[0][1](a)); m=grab(); pb=arm.pose.bones['upper_arm.L']; r=measure(R0[n][0],m[n][0],m[n][1],(hd('upper_arm.L'),tl('upper_arm.L')),(np.array(pb.head),np.array(pb.tail)),H,None if n==bd else (R0[bd][0],m[bd][0],m[bd][1]))
    if r:
        REP['胸の膨らみ']=dict(at=a,width=round(r[0],2),root=round(r[1],2),off=round(r[2],2)); say(r[0]<=1.12,f'胸の膨らみ：腕 {a:.0f} 度で、{bd} の胴の幅が元の {r[0]*100:.0f}%（112% まで）'); say(r[1]<=1.25,f'腕の付け根の太さ：腕 {a:.0f} 度で、{"肘" if n==bd else "元"}の {r[1]*100:.0f}%（125% まで）'); say(r[2]<=.25,f'上げた腕の真ん中を骨が通るか：ずれ 太さの半径の {r[2]*100:.0f}%（25% まで。超えたら、肩の関節の位置を、joints_sheet.py の絵で見直す）')
        if True: # 途中の角度（7.5 度刻み、横と前）。上腕の下側の厚みを、上げきったときと比べる
            from assist import arm_to
            def ps(ax,t): set_pose(arm,arm_to(B,ax,t)); g=grab(); return g[n][0] if n==bd else np.vstack([g[n][0],g[bd][0]])
            k0=len(R0[n][0]); FF=R0[n][1] if n==bd else [*R0[n][1],*[tuple(i+k0 for i in f) for f in R0[bd][1]]]; PP=R0[n][0] if n==bd else np.vstack([R0[n][0],R0[bd][0]])
            set_pose(arm,{}); bpy.context.view_layer.update(); g,pt=midway(ps,PP,FF,lambda b:np.array(arm.pose.bones[b].head),H,{'横':a,'前':min(150,REP['腕を前へ']['limit'])},None if n==bd else R0[n][1]); set_pose(arm,{}); REP['途中の付け根']={k:[round(v[0],2),float(v[1])] for k,v in g.items()}
            for k,v in g.items(): say(v[0]<=1.2,f'上げる途中の付け根の太さ：腕を{k}へ {v[1]:.0f} 度で、上げきったときの {v[0]*100:.0f}%（120% まで。超えたら、途中の角度で脇に布がたまっている）')
            say(pt[0]<=.003,f'上げる途中の脇の高さ：{pt[1]:.0f} 度で、いちばん高かった所から {pt[0]*100:.1f}% 下がる（全高比 0.3% まで）')
        if n!=bd: # 別の袖：胴の中に隠れていた端が、腕を上げても出てこないか。肩の関節より先の下側は、腕を上げれば出て当然なので数えない
            def out(q,T): c,nn,_,l=T.find_nearest(q.tolist()); return -l if (q-np.array(c))@np.array(nn)<0 else l
            hid=[i for i,q in enumerate(R0[n][0]) if out(q,T0[bd])<-.002*H and (q-hd('upper_arm.L'))@(tl('upper_arm.L')-hd('upper_arm.L'))<0]; T=tree(m[bd]); g=max((out(m[n][0][i],T) for i in hid),default=0)/H; REP['袖の付け根']=round(g,4); say(g<=.012,f'袖の付け根：腕 {a:.0f} 度で、胴に隠れていた端が {g*100:.1f}% 外へ出る（1.2% まで。全高比）')
    else: print('RESULT 未検査 胸の膨らみ：腕と胴の断面が測れない')
if not QUAD and 'hand.L' in B: # 手が別の部品のとき、手のひら側と甲側へ 70 度曲げて、手が袖を突き抜けないか
    wn=lambda b:max(M,key=lambda n:W[n][:,names.index(b)].sum()); hn,sn=wn('hand.L'),wn('forearm.L')
    if hn!=sn:
        cr=lambda m:{a for a,_ in tree(m[hn]).overlap(tree(m[sn]))}; c0=cr(R0); w=(0,0)
        for t in (-70,70): set_pose(arm,{'hand.L':rot(Y,t)}); w=max(w,(len(cr(grab())-c0),t))
        set_pose(arm,{}); REP['手と袖']=w[0]; say(w[0]<=4,f'手と袖口：手首を 70 度曲げると、手の {w[0]} 面が袖を突き抜ける（4 面まで。超えたら、手首の関節が袖口の中にある）')
if not QUAD: # 座る・歩く姿勢で、腿とすねがホースのように曲がらず、棒のまま動くか
    n=max(M,key=lambda n:W[n][:,names.index('shin.L')].sum()); jn=lambda f:[np.array(f(B[b] if f is not PH else arm.pose.bones[b])) for b in ('thigh.L','shin.L','foot.L')]; PH=lambda b:b.head; RH=lambda b:b.head_local; w=(0,'')
    for th,kn in ((min(90,REP['ももを前へ']['limit']),min(90,REP['膝']['limit'])),(25,min(60,REP['膝']['limit']))): set_pose(arm,{**{f'thigh.{s}':rot(X,-th) for s in 'LR'},**{f'{b}.{s}':rot(X,kn-th) for b in LG[1:] for s in 'LR'}}); m=grab()[n]; w=max(w,limbs(R0[n][0],m[0],m[1],jn(RH),jn(PH),H) or (0,''))
    if w[1]: REP['脚のまっすぐさ']=dict(off=round(w[0],2),at=w[1]); say(w[0]<=.15,f'腿とすねのまっすぐさ：{w[1]} の所で、骨から太さの半径の {w[0]*100:.0f}% ずれる（15% まで。超えると、脚がくねって見える）')
if not QUAD: # 曲げた関節の先（肘の頭、膝の皿）の厚みが残るか。前後の骨だけで曲げると、90 度で 7 割ほどに痩せる。間を向く補助の骨があれば 9 割前後残る
    from bulge import secs
    for nm,a_,b_,c_,sg,ch in (('肘','upper_arm.L','forearm.L','hand.L',-1,AR[1:]),('膝','thigh.L','shin.L','foot.L',1,LG[1:])):
        t_=min(90,REP[nm]['limit']); n=max(M,key=lambda n:W[n][:,names.index(b_)].sum()); h=[hd(x) for x in (a_,b_,c_)]; near=lambda P,c,d:min(secs(P,R0[n][1],c,d),key=lambda l:np.linalg.norm(l[0]-c),default=None); q0=near(R0[n][0],h[1],un(h[2]-h[0])); set_pose(arm,{f'{x}.{s}':rot(X,sg*t_) for x in ch for s in 'LR'}); m=grab()[n][0]; k=[np.array(arm.pose.bones[x].head) for x in (a_,b_,c_)]; q1=near(m,k[1],un(un(k[1]-k[0])+un(k[2]-k[1])))
        if not q0 or not q1 or t_<60 or np.linalg.norm(q0[0]-h[1])>q0[1]: print(f'RESULT 未検査 曲げた{nm}の厚み：断面が測れない'); continue
        o=un(un(k[1]-k[0])-un(k[2]-k[1])); v=float(((q1[2]-k[1])@o).max()/((q0[2]-h[1])@np.array([0,-sg,0.])).max()); REP[f'曲げた{nm}の厚み']=dict(at=t_,keep=round(v,2)); say(v>=.8,f'曲げた{nm}の先の厚み：{t_:.0f} 度で元の {v*100:.0f}%（80% 以上。足りなければ、関節に、前後の骨の中間を向く補助の骨を足す）')
json.dump(dict(range=REP,bad=bad),open(OUT+'.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
# ── 4. 必要な角度での姿を撮る。交差した面は赤
if K.get('shots')!='0':
    sc.render.engine=K.get('engine','BLENDER_WORKBENCH'); sc.view_settings.view_transform='Standard'; sc.world=sc.world or bpy.data.worlds.new('w'); sc.world.color=(.6,.6,.6); sc.render.resolution_x,sc.render.resolution_y=360,440
    if sc.render.engine=='BLENDER_WORKBENCH': sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'; sh.show_cavity=True; sh.background_type='WORLD'
    else: sc.cycles.samples=8; l=bpy.data.objects.new('l',bpy.data.lights.new('l','SUN')); l.data.energy=3; l.rotation_euler=(.9,.2,.5); sc.collection.objects.link(l)
    cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); cam.data.type='ORTHO'; sc.collection.objects.link(cam); sc.camera=cam; red=bpy.data.materials.new('red'); red.diffuse_color=(1,0,.1,1); red.use_nodes=True; red.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(1,0,.1,1)
    for i,(nm,f,*_) in enumerate(SW):
        *_,rd=look(f,REP[nm]['need'],nm); ex=[]; az=math.radians(0 if nm=='腕を横へ' or '首をひねる'==nm else 65); cam.location=(4*H*math.sin(az),-4*H*math.cos(az),.5*H); cam.rotation_euler=(math.pi/2,0,az); cam.data.ortho_scale=1.25*H*(1.3 if QUAD else 1)
        for n,fs in rd.items(): # 変形後の、交差した面だけを少し浮かせて重ねる
            m=grab()[n]; me=bpy.data.meshes.new('x'); c=m[0]; v=[]; q=[]
            for k in fs: p=c[list(m[1][k])]; nn=un(np.cross(p[1]-p[0],p[2]-p[0])+1e-12); q.append(list(range(len(v),len(v)+len(p)))); v+=(p+nn*.003*H).tolist()
            me.from_pydata(v,[],q); me.materials.append(red); o=bpy.data.objects.new('x',me); sc.collection.objects.link(o); ex.append(o)
        sc.render.filepath=f'{OUT}_{i}.png'; bpy.ops.render.render(write_still=True); [bpy.data.objects.remove(o) for o in ex]
print('RESULT 総合',f'不合格 {len(bad)} 件' if bad else '合格'); sys.stdout.flush()
if bad and K.get('strict','1')=='1': sys.exit(1)
