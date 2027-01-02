"""付いている動きを全部のコマで見て、腕と脚のねじれ・細り・食い込み・急な回転を捕まえる。どこで作ったリグでも、骨の名前が違っても使える。
blender -b --factory-startup --python motion_check.py -- <.glb か .blend> <出力の頭> [act=動きの名前] [mesh=部品名,…] [step=2] [bones=upper_arm.L:骨の名前,…] [strict=0]
骨の名前は、よくある呼び方から自動で当てる。当たらない物だけ bones= で教える
ねじれ：腕や脚を輪切りにし、となりの輪切りと何度ずれるか（太さの半径 1 つぶんの長さあたり）。骨の回転ではなく、布の点の動きから測るので、補助の骨の作り方に関係なく使える
細り：輪切りの面積が、元の何 % に減るか。食い込み：同じ部品の中で、元の姿勢では離れていた面どうしが交差した数。急な回転：1 コマ（24 分の 1 秒）で骨が回る角度"""
import bpy,sys,os,re,math,json,numpy as np; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from twist import Arm; from bulge import limbs; from mathutils.bvhtree import BVHTree
A=sys.argv[sys.argv.index('--')+1:]; SRC,OUT=A[:2]; K=dict(a.split('=',1) for a in A[2:]); TWIST,THIN,CROSS,SPIN,STRAIGHT=(float(K.get(k,v)) for k,v in(('twist',60),('thin',.7),('cross',20),('spin',18),('straight',.15)))
if SRC.endswith('.blend'): bpy.ops.wm.open_mainfile(filepath=SRC)
else: [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]; bpy.ops.import_scene.gltf(filepath=SRC)
sc=bpy.context.scene; fps=sc.render.fps/sc.render.fps_base; WORD=dict(hips='hips pelvis hip',chest='upperchest chest spine2 spine02 spine3',upper_arm='upperarm uparm arm',forearm='forearm lowerarm fore elbow',hand='hand wrist',thigh='thigh upleg upperleg',shin='shin calf lowerleg leg knee',foot='foot ankle')
def guess(names): # 骨の名前を、よくある呼び方から当てる
    r={}
    for n in names:
        b=re.sub(r'\.\d{3}$','',re.sub(r'^.*:','',n)); m=re.match(r'(?i)^(left|right)[_. ]?(.+)$',b) or None; side=(m[1][0].upper() if m else None); core=m[2] if m else b
        if not m:
            m=re.match(r'^(.*?)[_. -]([lLrR])(?:eft|ight)?(?:[_.]\d+)?$',b) or re.match(r'^()([lr])[_.]',b)
            if m: side=m[2].upper(); core=m[1] or b[2:]
        core=re.sub(r'[^a-z0-9]','',core.lower().replace('mixamorig',''))
        for k,ws in WORD.items():
            for p,w in enumerate(ws.split()):
                if core==w: key=k if k in('chest','hips') else f'{k}.{side}' if side else None; key and (key not in r or p<r[key][0]) and r.__setitem__(key,(p,n))
    return {k:v[1] for k,v in r.items()}
USER=dict(x.split(':',1) for x in K.get('bones','').split(',') if ':' in x); RES=[]; bad=[]; I3=lambda M:np.linalg.svd(M)[0]@np.linalg.svd(M)[2]
def run(arm,act,MS,own):
    B=arm.data.bones; N={**guess(sorted(own)),**USER}; h=lambda k:np.array(B[N[k]].head_local); par={k:B[N[k]] for k in N}
    need=[f'{b}.{s}' for s in 'LR' for b in('upper_arm','forearm','hand','thigh','shin','foot')]; miss=[k for k in need if k not in N]
    if miss: print('RESULT 未検査 骨の名前が分からない：',' '.join(miss),'（bones= で教える）')
    arm.animation_data_create(); tr=[(t,t.mute) for t in arm.animation_data.nla_tracks]; [setattr(t,'mute',True) for t,_ in tr]; arm.animation_data.action=act
    if hasattr(act,'slots') and act.slots: arm.animation_data.action_slot=next((s for s in act.slots if s.target_id_type=='OBJECT' and s.name_display==arm.name),next((s for s in act.slots if s.target_id_type=='OBJECT'),None))
    def key(o): # 補正（モーフ）も、同じ動きの物に合わせる
        k=o.data.shape_keys
        if k and k.animation_data: k.animation_data.action=act; k.animation_data.action_slot=next((s for s in act.slots if s.target_id_type=='KEY' and s.name_display==k.name),next((s for s in act.slots if s.target_id_type=='KEY'),None))
    [key(o) for o in MS]
    def grab():
        bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); r=[]
        for o in MS: e=o.evaluated_get(dg); m=e.to_mesh(); P=np.empty(len(m.vertices)*3); m.vertices.foreach_get('co',P); T=np.array(arm.matrix_world.inverted()@o.matrix_world); r.append((P.reshape(-1,3)@T[:3,:3].T+T[:3,3],[tuple(p.vertices) for p in m.polygons])); e.to_mesh_clear()
        return r
    arm.data.pose_position='REST'; km=[(o.data.shape_keys,[k.value for k in o.data.shape_keys.key_blocks]) for o in MS if o.data.shape_keys]; mu=[(o.data.shape_keys.animation_data) for o in MS if o.data.shape_keys]
    for o in MS:
        if o.data.shape_keys: o.show_only_shape_key=True; o.active_shape_key_index=0
    R=grab(); P0=np.concatenate([r[0] for r in R]); H=P0[:,2].max()-P0[:,2].min(); WT=[]
    for o in MS:
        dg=bpy.context.evaluated_depsgraph_get(); e=o.evaluated_get(dg); m=e.to_mesh(); g={x.index:x.name for x in o.vertex_groups}; WT.append([{g[x.group]:x.weight for x in v.groups if x.group in g} for v in m.vertices]); e.to_mesh_clear()
    arm.data.pose_position='POSE'
    for o in MS:
        if o.data.shape_keys: o.show_only_shape_key=False
    lim={}
    for nm,(a,b,c) in dict(腕=('upper_arm','forearm','hand'),脚=('thigh','shin','foot')).items():
        for s in 'LR':
            k=[f'{x}.{s}' for x in(a,b,c)]
            if any(x in miss for x in k): continue
            J=[h(x) for x in k]; L1=np.linalg.norm(J[1]-J[0]); dist=lambda p,u,v:np.linalg.norm(p-u-(v-u)*np.clip((p-u)@(v-u)/((v-u)@(v-u)),0,1)); fam={x.name for x in B if x.name in own and min(dist(np.array(x.head_local),J[0],J[1]),dist(np.array(x.head_local),J[1],J[2]))<.2*L1}|{N[x] for x in k}; fam|={x.name for x in B if x.parent and x.parent.name in fam and x.head_local.x*J[0][0]>0}
            wt=np.array([sum(w for n,w in d.items() if n in fam) for W in WT for d in W]); sg=np.sign(J[0][0]) or 1; M=np.array([sg,1,1]); tip=J[2]; wt=np.where(P0[:,0]*sg>.25*abs(J[0][0]),wt,0); lim[nm+('左' if s=='L' else '右')]=(Arm(P0*M,wt,*(x*M for x in J),tip*M,n=(7,7)),M,J,k)
    def weld(P,F): _,i=np.unique(np.round(P/(H*1e-5)).astype(int),axis=0,return_inverse=True); i=i.ravel(); return [{int(i[v]) for v in f} for f in F] # 模様の継ぎ目で二重になった点を 1 つと数える（隣の面を交差と数えないため）
    FW=[weld(P,F) for P,F in R]
    def cross(P,F,S): # 離れていた面どうしの交差
        t=BVHTree.FromPolygons(P.tolist(),F); r=set()
        for i,j in t.overlap(t):
            if i<j and not S[i]&S[j]: r|={i,j}
        return r
    X0=[cross(P,F,S) for (P,F),S in zip(R,FW)]; TOP=[[max(d,key=d.get) if d else '' for d in W] for W in WT]; rows=[]; last={}; f0,f1=map(float,act.frame_range); st=float(K.get('step','2'))*max(1,round(fps/24)); w=dict(twist=[],thin=[],cross=[],spin=[],straight=[])
    hip=N.get('hips',B[0].name)
    for f in np.arange(f0,f1+1e-6,max(1,round(fps/24))):
        sc.frame_set(int(f),subframe=f%1); t=(f-f0)/fps; inv=np.array(arm.pose.bones[N.get('chest',hip)].matrix)[:3,:3]
        for k in need:
            if k in miss: continue
            p=arm.pose.bones[N[k]]; Q=I3(inv).T@I3(np.array((p.matrix@B[N[k]].matrix_local.inverted()).to_3x3()))
            if k in last: w['spin'].append((math.degrees(math.acos(max(-1,min(1,(np.trace(last[k].T@Q)-1)/2)))),t,k))
            last[k]=Q
        if round((f-f0)/max(1,round(fps/24)))%int(float(K.get('step','2'))): continue
        G=grab(); P=np.concatenate([g[0] for g in G]); hm=np.array(arm.pose.bones[hip].matrix@B[hip].matrix_local.inverted()); s_=np.cbrt(abs(np.linalg.det(hm[:3,:3]))); Pn=(P-hm[:3,3])@I3(hm[:3,:3])/s_ # 腰の動きと大きさを消す
        for nm,(a,M,J,k) in lim.items():
            r=a(Pn*M); w['twist'].append((r['rate'],t,nm+'の'+(r['at'] if nm[0]=='腕' else r['at'].replace('肩','股').replace('肘','膝').replace('手首','足首')))); w['thin'].append((r['area'],t,nm+'の'+(r['thin'] if nm[0]=='腕' else r['thin'].replace('肩','股').replace('肘','膝').replace('手首','足首'))))
            if nm[0]=='脚':
                big=max(range(len(MS)),key=lambda i:sum(d.get(N[k[1]],0) for d in WT[i])); n0=sum(len(r[0]) for r in R[:big]); j1=[(np.array(arm.pose.bones[N[x]].matrix.translation)-hm[:3,3])@I3(hm[:3,:3])/s_ for x in k]; v=limbs(R[big][0],Pn[n0:n0+len(R[big][0])],R[big][1],J,j1,H); v and w['straight'].append((v[0],t,nm+'の'+v[1]))
        for i,(q,F) in enumerate(G):
            c=list(cross(q,F,FW[i])-X0[i]); from collections import Counter; n=[x for x,_ in Counter(TOP[i][F[j][0]] for j in c).most_common(3)]; w['cross'].append((len(c),t,f'{MS[i].name} の、骨 {"・".join(n)} の布'))
    say=lambda ok,t:(print('RESULT','合格  ' if ok else '不合格',t),ok or bad.append(t)); sec=lambda k,bad_:len({q[1] for q in w[k] if bad_(q[0])})/max(1,len({q[1] for q in w[k]}))*100; d={}
    for k,nm,f,lim_,pick,fmt in(('twist','ねじれの集中',lambda v:v<=TWIST,TWIST,max,lambda v:f'{v:.0f} 度'),('thin','いちばん細い所',lambda v:v>=THIN,THIN,min,lambda v:f'元の {v*100:.0f}%'),('cross','食い込み',lambda v:v<=CROSS,CROSS,max,lambda v:f'{v} 面'),('straight','脚のまっすぐさ（骨からのずれ、半径に対して）',lambda v:v<=STRAIGHT,STRAIGHT,max,lambda v:f'{v*100:.0f}%'),('spin','急な回転（1 コマ）',lambda v:v<=SPIN,SPIN,max,lambda v:f'{v:.0f} 度')):
        if not w[k]: continue
        v=pick(w[k]); d[k]=dict(worst=round(float(v[0]),3),t=round(v[1],2),at=v[2],bad=round(sec(k,lambda x:not f(x)))); say(f(v[0]),f'{act.name} {nm}：{fmt(v[0])}（{v[1]:.1f} 秒、{v[2]}。目安 {fmt(lim_)}）'+(f'。外れたコマ {d[k]["bad"]}%' if not f(v[0]) else ''))
    RES.append(dict(arm=arm.name,act=act.name,**d))
for arm in [o for o in bpy.data.objects if o.type=='ARMATURE']:
    MS=[o for o in bpy.data.objects if o.type=='MESH' and not o.hide_render and any(m.type=='ARMATURE' and m.object==arm for m in o.modifiers) and ('mesh' not in K or o.name in K['mesh'].split(','))]
    G=[] # 1 つの骨組みに何人も入っているときは、同じ骨を使う部品ごとに分ける
    nb=[re.sub(r'\.\d{3}$','',b.name) for b in arm.data.bones]; many=len(set(nb))<len(nb)
    for o in MS:
        u={o.vertex_groups[g.group].name for v in o.data.vertices for g in v.groups if g.weight>.01}&{b.name for b in arm.data.bones}; c=[x for x in G if x[0]&u or not many]; G=[x for x in G if x not in c]+[(set.union(u,*(x[0] for x in c)),sum((x[1] for x in c),[])+[o])]
    for u,m in G:
        print('RESULT 調べる部品',' '.join(o.name for o in m[:6]),'…' if len(m)>6 else ''); [run(arm,a,m,u) for a in bpy.data.actions if ('act' not in K or a.name.startswith(K['act'])) and a.frame_range[1]>a.frame_range[0]]
json.dump(dict(result=RES,bad=bad),open(OUT+'.json','w',encoding='utf8'),ensure_ascii=False,indent=1); print('RESULT 総合',f'不合格 {len(bad)} 件' if bad else '合格'); sys.stdout.flush(); bad and K.get('strict','1')=='1' and sys.exit(1)
