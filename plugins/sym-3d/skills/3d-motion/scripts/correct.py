"""腕を上げた姿勢の補正。骨の動きだけで残る崩れ（胸の膨らみ、脇のつれ、肩のくぼみ）を、角度に応じて混ぜる形（シェイプキー）で直す。rig.py が使う。
正しい形：腕を上げた姿勢で布をならし、元の姿勢にあった細かい凹凸だけを戻した形。それを元の姿勢に引き戻してキーにする
KEYS の名前は「向き＋角度.左右」。どれだけ混ぜるかは assist.py の mix() が、腕の向きから決める。GLB ではモーフとして書き出され、そのまま再生できる"""
import bpy,numpy as np; from assist import set_pose,rot,KEYS,arm_to
RG=1.0; ARM=(0,.35) # 丸める範囲（上腕の長さの何倍まで）／腕のどこからどこまでで、丸めをやめるか（上腕の長さの割合）
def limit4(ob):
    for v in ob.data.vertices: # 細分化で混ざった骨を、GLB の上限の 4 本に戻す
        g=sorted(((x.weight,x.group) for x in v.groups),reverse=True); c=g[4][0] if len(g)>4 else 0; s=sum(w-c for w,_ in g[:4])
        for w,i in g: ob.vertex_groups[i].add([v.index],(w-c)/s,'REPLACE') if w>c and (w,i) in g[:4] else ob.vertex_groups[i].remove([v.index])
def build(ob,arm,it=12,rnd=(0,0),form=None): # rnd＝(手放す割合, 脇のまわりだけ足すならしの回数)。腕を下ろしたときの脇のくぼみと角を、腕を上げた形へ持ち込まない
    B=arm.data.bones; bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active=ob; set_pose(arm,{})
    for m in list(ob.modifiers):
        if m.type!='ARMATURE': bpy.ops.object.modifier_apply(modifier=m.name)
    limit4(ob)
    me=ob.data; n=len(me.vertices); P0=np.array([v.co[:] for v in me.vertices]); E=np.array([e.vertices[:] for e in me.edges]); F=[tuple(p.vertices) for p in me.polygons]; deg=np.maximum(np.bincount(E.ravel(),minlength=n),1)[:,None]; cnt={}
    for f in F:
        for x,y in zip(f,f[1:]+f[:1]): k=(min(x,y),max(x,y)); cnt[k]=cnt.get(k,0)+1
    pin=np.zeros(n,bool); pin[[v for k,c in cnt.items() if c==1 for v in k]]=True # 裾と袖口は動かさない
    nb=np.zeros(n,int); nb[E[:,0]]=E[:,1]; nb[E[:,1]]=E[:,0]; fa=np.array([f if len(f)==4 else (*f[:3],f[2]) for f in F if len(f)<5])
    def sm(P):
        for _ in range(it): q=np.zeros_like(P); np.add.at(q,E[:,0],P[E[:,1]]); np.add.at(q,E[:,1],P[E[:,0]]); P=np.where(pin[:,None],P,(P+q/deg)/2)
        return P
    def sm2(P,w,n): # 重み w の所だけならす（縮みを戻しながら）
        for i in range(abs(n)):
            for lam in((.5,-.52) if n>0 else (.5,)): q=np.zeros_like(P); np.add.at(q,E[:,0],P[E[:,1]]); np.add.at(q,E[:,1],P[E[:,0]]); P=P+lam*w[:,None]*(q/deg-P)
        return P
    def fr(P):
        N=np.zeros_like(P); c=np.cross(P[fa[:,2]]-P[fa[:,0]],P[fa[:,3]]-P[fa[:,1]]); [np.add.at(N,fa[:,i],c) for i in range(4)]; N/=np.linalg.norm(N,axis=1)[:,None]+1e-12; T=P[nb]-P; T-=N*(T*N).sum(1)[:,None]; T/=np.linalg.norm(T,axis=1)[:,None]+1e-12; return np.stack([T,np.cross(N,T),N],2)
    off=np.einsum('nji,nj->ni',fr(sm(P0)),P0-sm(P0)); W={}
    for v in me.vertices:
        for g in v.groups:
            k=ob.vertex_groups[g.group].name
            if k in B: W.setdefault(k,np.zeros(n))[v.index]=g.weight
    tot=np.maximum(sum(W.values()),1e-9); sh,el=(np.array(getattr(B['upper_arm.L'],k)) for k in('head_local','tail_local')); L=np.linalg.norm(el-sh); q=P0.copy(); q[:,0]=abs(q[:,0]); m=np.clip((1.25*L-np.linalg.norm(q-sh,axis=1))/(.4*L),0,1); m=m*m*(3-2*m)*np.clip(2-2*W.get('neck',np.zeros(n)),0,1)
    pt=np.array(B['pit_h.L'].head_local) if 'pit_h.L' in B else sh; y=np.linalg.norm((q-pt)*[1,.8,.8],axis=1)/L; rg=np.clip((RG-y)/(.55*RG),0,1); u_=(q-sh)@(el-sh)/L**2; aw=np.clip(sum(W.get(k+s,np.zeros(n)) for k in('upper_arm.','elbow_h.','forearm.') for s in 'LR'),0,1); f_=np.clip((u_-ARM[0])/(ARM[1]-ARM[0]),0,1); rg=rg*rg*(3-2*rg)*(~pin)*(1-f_*f_*(3-2*f_)*aw) # 腕は筒のまま残す（丸めると細る）
    if form is not None and form is not False:
        from shape import Body,fit,auto; form=auto(P0,E,F,B,form if isinstance(form,dict) else {}); S1=form['S']; body=Body(P0,E,form); s3=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); aw=sum(W.get(k+s,np.zeros(n)) for k in('forearm.','fore_t1.','fore_t2.','fore_t3.','hand.') for s in 'LR'); nk=np.array(B['neck'].head_local); wr_=np.array(B['hand.L'].head_local); qf=P0.copy(); qf[:,0]=abs(qf[:,0]); uf=(qf-el)@(wr_-el)/((wr_-el)@(wr_-el)); MF=np.where(aw>.02,1-s3((uf-form['f0'])/.65),s3((P0[:,2]-form['m0'])/(.12*S1))*s3((np.hypot(P0[:,0],P0[:,1]-nk[1]+.012*S1)-form['nr'])/form['nw']+9*(P0[:,2]<sh[2]+form['nz'])))*(~pin)*(1-s3(2*(W.get('head',np.zeros(n))+W.get('neck',np.zeros(n)))-.2)); m=np.maximum(m,MF) # 首と頭が同じ部品の体では、そこを動かさない
    ob.shape_key_add(name='Basis'); N0=fr(P0)[:,:,2]
    for nm,(ax,t) in KEYS.items():
        set_pose(arm,arm_to(B,ax,t)); bpy.context.view_layer.update(); T=sum((w/tot)[:,None,None]*np.array(arm.pose.bones[k].matrix@B[k].matrix_local.inverted())[None] for k,w in W.items()); P=np.einsum('nij,nj->ni',T[:,:3,:3],P0)+T[:,:3,3]; k_=min(1,max(0,(t-45)/60)); S_=sm(P); G_=np.einsum('nij,nj->ni',fr(S_),off*(1-rnd[0]*k_*rg)[:,None])+S_; G_=sm2(G_,rg*k_,int(rnd[1])) if rnd[1] else G_
        if form: hp=lambda b:np.array(arm.pose.bones[b].head); g0=G_; G_=fit(G_,E,deg,MF,body.at(P,hp('upper_arm.L'),hp('forearm.L'),hp('hand.L'),hp('neck')+[0,-.012*S1,form['top']+(-.011*S1-form['top'])*s3((t-75)/45)],min(1,max(form['ok'],(t-45)/max(1,form['t2']-45))))); x_=np.clip((t-form['t0'])/(form['t1']-form['t0']),0,1); G_=g0+(G_-g0)*x_*x_*(3-2*x_) # 上がりはじめは骨の動きのまま。脇が開いてから、上げた姿の形へ移る（細い角度で丸くつなぐと、脇に布がたまって付け根が膨らむ）
        D=G_-P
        U,s,V=np.linalg.svd(T[:,:3,:3]); r=np.einsum('nij,nj->ni',V.transpose(0,2,1)@(U.transpose(0,2,1)/np.maximum(s,.35)[:,:,None]),D); r*=m[:,None] # 逆向きに戻すとき、つぶれた所で飛び出さないように止める
        # 陰影：骨で回したあとに、その姿勢の本当の面の向きになる法線を、差として持たせる（glb_out.py が GLB のモーフの法線に書く）。これがないと、画面の法線は元の向きを骨で回しただけになり、脇で 100 度近くずれて、実際より強い折れに見える
        G=P+np.einsum('nij,nj->ni',T[:,:3,:3],r); Nt=fr(G)[:,:,2]; dn=np.einsum('nij,nj->ni',V.transpose(0,2,1)@(U.transpose(0,2,1)/np.maximum(s,.2)[:,:,None]),Nt); dn/=np.linalg.norm(dn,axis=1)[:,None]+1e-12; dn=(dn-N0)*np.clip(m*4,0,1)[:,None]
        for z,g in(('L',1),('R',-1)): a=me.attributes.new(f'mn_{nm}.{z}','FLOAT_VECTOR','POINT'); a.data.foreach_set('vector',(dn*np.clip(g*P0[:,0]/(.3*sh[0])+.5,0,1)[:,None]).astype(np.float32).ravel())
        for z,g in(('L',1),('R',-1)): k=ob.shape_key_add(name=f'{nm}.{z}'); k.data.foreach_set('co',(P0+r*np.clip(g*P0[:,0]/(.3*sh[0])+.5,0,1)[:,None]).ravel())
    set_pose(arm,{}); print(f'RESULT 腕を上げた補正：{ob.name} に {len(KEYS)*2} 個、いちばん大きい動き {abs(r).max()/P0[:,2].max()*100:.1f}%（全高比）')
