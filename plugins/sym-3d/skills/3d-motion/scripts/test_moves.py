"""腕の付け根とひねりを見るための動きを足して、GLB に書き出す。歩きだけでは、腕を上げた形も、ひねりも見えない。
blender -b <rig.blend> --factory-startup --python test_moves.py -- <出力.glb> [range=range.json] [only=raise,stretch,clap]
raise：腕を横へ、前へ、ゆっくり上げる（途中の角度で止めて見る）  stretch：手のひらを上へ向けて伸びる  clap：頭の上で、手のひらを内へ向けて叩く（ひねりがいちばん大きい）
range：range_check.py が書いた json。その体が届く角度までにとどめる。頭の上へ届かない体では、clap と stretch を作らずに知らせる。続けて motion_check.py で全コマを見る"""
import bpy,sys,os,json,math,numpy as np; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import assist,glb_out; from mathutils import Matrix,Quaternion
A=sys.argv[sys.argv.index('--')+1:]; OUT=os.path.abspath(A[0]); K=dict(a.split('=',1) for a in A[1:]); ONLY=K.get('only','raise,stretch,clap').split(','); bpy.context.scene.render.fps=24
arm=next(x for x in bpy.data.objects if x.type=='ARMATURE'); B=arm.data.bones; MS=[x for x in bpy.data.objects if x.type=='MESH']; KB=[x.data.shape_keys for x in MS if x.data.shape_keys]
for a in bpy.data.actions: a.use_fake_user=True
for d in [arm,*KB]:
    if d.animation_data: d.animation_data.action=None
r=json.load(open(K['range'],encoding='utf8'))['range'] if 'range' in K else {}; lim=lambda k,v:r.get(k,{}).get('limit',v); SIDE,FWD,ELB=lim('腕を横へ',150),lim('腕を前へ',150),lim('肘',140)
un=lambda v:np.array(v)/np.linalg.norm(v); hd=lambda b:np.array(B[b].head_local); dr=lambda b:un(B[b].tail_local-B[b].head_local); ss=lambda t:np.clip(t,0,1)**2*(3-2*np.clip(t,0,1)); MM=np.diag([-1.,1,1]); rot=assist.axr; d0,f0=dr('upper_arm.L'),dr('forearm.L'); e0=math.degrees(math.acos(-d0[2]))
def armp(ph,e,a=0,b=0,w=0,v=0): # 向き ph（0＝横、90＝前）で真下から e 度まで上げ、上腕を a 度ひねり、肘を b 度曲げ、前腕で w 度ひねり、手首を v 度反らす
    h=np.array([math.cos(math.radians(ph)),-math.sin(math.radians(ph)),0]); D=rot(un(np.cross([0,0,-1],h)),e)@rot(un(np.cross(d0,[0,0,-1])),e0); U=rot(D@d0,a)@D; F=U@rot([1,0,0],-b); return U,F,F@rot(f0,w)@rot([0,1,0],-v)
def both(U,F,H): o={'upper_arm.L':U,'forearm.L':F,'hand.L':H}; return {**o,**{k[:-1]+'R':MM@v@MM for k,v in o.items()}}
def bake(name,Rs,step=1): # 姿勢の並びを、骨と補正の両方へ焼く
    act=bpy.data.actions.new(name); act.use_fake_user=True; arm.animation_data_create().action=act; last={}
    for k in KB: d=k.animation_data_create(); d.action=act; d.action_slot=next((s for s in act.slots if s.target_id_type=='KEY' and s.name_display==k.name),None) or act.slots.new('KEY',k.name)
    for i,R in enumerate(Rs):
        assist.set_pose(arm,R)
        for p in arm.pose.bones:
            q=p.rotation_quaternion.copy(); q=-q if p.name in last and q.dot(last[p.name])<0 else q; p.rotation_quaternion=q; last[p.name]=q; f=1+i*step
            p.keyframe_insert('rotation_quaternion',frame=f); p.keyframe_insert('location',frame=f); p.keyframe_insert('scale',frame=f)
        for x in KB: [y.keyframe_insert('value',frame=1+i*step) for y in x.key_blocks[1:]]
    print('RESULT 動きを足した：'+name)
if 'raise' in ONLY:
    for nm,ax,top,t0 in (('腕を横へ上げる',(0,1,0),min(150,SIDE),e0),('腕を前へ上げる',(1,0,0),min(150,FWD),0)): bake(f'{nm}（{top:.0f} 度まで、1 秒で 30 度）',[{}]+[assist.arm_to(B,ax,t) for t in np.arange(t0+2.5,top+.1,2.5)],2) # 横は真下から測った角度。元の姿勢の角度から始める（それより下げると、腕が胴に入る）
UP=SIDE>=130 and ELB>=70 # 頭の上へ届く体か
if not UP: print(f'RESULT 作らない 伸びと拍手：腕が横へ {SIDE:.0f} 度、肘が {ELB:.0f} 度までなので、頭の上へ届かない')
if UP and 'stretch' in ONLY:
    s,Rs=min(158,SIDE-2),[]
    for k in range(145):
        u=k/24; v=ss((u-.4)/2) if u<2.4 else 1 if u<3.8 else ss((5.8-u)/2); R=both(*armp(0,e0+(s-e0)*v,-90*v,min(55,ELB-5)*v,90*v,75*v)); g=rot([1,0,0],-6*v); Rs.append({**{a:g@x for a,x in R.items()},**{n:rot([1,0,0],-c*v) for n,c in(('spine',3),('chest',6),('neck',8),('head',10))}})
    bake('手のひらを上へ伸び',Rs)
if UP and 'clap' in ONLY:
    HO=max(MS,key=lambda x:sum(g.weight for v in x.data.vertices for g in v.groups if x.vertex_groups[g.group].name=='hand.L')); HT=max((x.matrix_world@v.co).z for x in MS for v in x.data.vertices); E=min(150,SIDE-2)
    def hand(): bpy.context.view_layer.update(); m=HO.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); g=HO.vertex_groups['hand.L'].index; return np.array([v.co[:] for v in m.vertices if sum(x.weight for x in v.groups if x.group==g)>.9])
    assist.set_pose(arm,{}); q=hand(); q=q[(q-hd('hand.L'))@f0>0]; n0=np.linalg.svd(q-q.mean(0))[2][2]; n0=un(n0-f0*(n0@f0)); n0*=-np.sign(n0[0]) # 手のひらの向き：手のいちばん薄い向きで、体の側
    def target(phi): z=rot([0,1,0],phi)@un([0,-.12,1]); p=rot([0,1,0],phi)@np.array([-1.,0,0]); p=un(p-z*(p@z)); return np.stack([z,p,np.cross(z,p)],1)@np.stack([f0,n0,np.cross(f0,n0)],1).T # 指先は上、手のひらは内
    AA={ph:min((float((armp(ph,E+6,a,90)[1]@f0)[0]),a) for a in range(-150,31,5))[1] for ph in(6,20,35,50,65,80)} # 肘を曲げたとき、前腕が真ん中へ向かう上腕の回し方
    def pose(s,b,phi,ph,e_): # s：下ろした姿勢 0 → 上げた姿勢 1
        U,F,_=armp(ph*s,e0+(e_-e0)*s,AA[ph]*s,b*s); K_=armp(ph,e_,AA[ph],b)[1].T@target(phi); w=assist.about(K_,f0); w=w-360 if w>90 else w; W=rot(f0,w).T@K_; qq=Matrix(W.tolist()).to_quaternion(); qq=-qq if qq.w<0 else qq; R=both(U,F,F@rot(f0,w*s)@np.array(Quaternion().slerp(qq,s).to_matrix())); R.update(neck=rot([1,0,0],6*s),head=rot([1,0,0],8*s)); return R,w,math.degrees(2*math.acos(min(1,abs(qq.w))))
    def gap(b,*k): R,w,wr=pose(1,b,*k); assist.set_pose(arm,R); q=hand(); return float(q[:,0].min()),float(q[:,2].min()),w,wr
    best=None # 手が頭の上で合う姿勢を探す。腕の向き、高さ、指先の傾き、肘の曲げ
    for ph in AA:
        for e_ in(E,E+6,E+12,E+18):
            if e_>SIDE-1+(8 if ph>=35 else 0): continue
            for phi in(0,-12,-24):
                for b in range(30,min(127,int(ELB)),8): x,z,w,wr=gap(b,phi,ph,e_); c=abs(x)/HT*1500+(ph-6)*.25+(e_-E)*.25+abs(phi)*.25+max(0,wr-55)*.6+max(0,abs(w)-72)*1.5+max(0,HT*1.04-z)/HT*700; best=min(best or (9e9,),(c,b,phi,ph,e_))
    _,bc,phi,ph,e_=best; lo,hi=bc-9,min(ELB,bc+14)
    for _ in range(9): b=(lo+hi)/2; lo,hi=(b,hi) if gap(b,phi,ph,e_)[0]>.0008*HT else (lo,b)
    bc=(lo+hi)/2; g=gap(bc,phi,ph,e_)
    if g[0]>.02*HT: print(f'RESULT 作らない 拍手：手が合わない（すき間 {g[0]/HT*100:.1f}%、全高比）')
    else:
        print(f'RESULT 拍手の姿勢：腕 {e_:.0f} 度、肘 {bc:.0f} 度、前腕のひねり {g[2]:.0f} 度、手首 {g[3]:.0f} 度'); bo=max(5,bc-42); Rs=[]
        for k in range(24*7+1):
            t=k/24; s=ss((t-.3)/1.4) if t<5.2 else ss((6.6-t)/1.4); x=(t-1.7)/.7%1 if 1.7<=t<5.2 else 0; c=ss(x/.42) if x<.42 else 1 if x<.5 else ss((1-x)/.5); Rs.append(pose(s,bo+(bc-bo)*c,phi+12*(1-c),ph,e_-10*(1-c))[0]) # 5 回打つ。閉じる方を速く
        bake('頭の上で手を叩く',Rs)
assist.set_pose(arm,{}); glb_out.export(OUT,{'Walk':'歩き'})
