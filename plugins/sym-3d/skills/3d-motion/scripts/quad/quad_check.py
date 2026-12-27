"""四つ足の全コマ検査。 blender -b rig.blend --factory-startup --python quad_check.py -- <出力先> <設定.json> <動きの名前>
胴（頭と脚を含む 1 枚）の自分との交差・伸び縮み・体積、足の滑り、床への沈みと浮き、脚の曲がる向き、ほかの部品と胴の重なりの増え方、口や足先の筋が埋まらないか、つなぎ目の飛び"""
import bpy,json,sys,math,numpy as np
from mathutils.bvhtree import BVHTree
OUT=sys.argv[sys.argv.index('--')+1]; C=json.load(open(sys.argv[sys.argv.index('--')+2],encoding='utf8')); NM=sys.argv[sys.argv.index('--')+3]; I=json.load(open(f'{OUT}/gaits.json'))[NM]; N,STR,ST=I['N'],I['STR'],I['ST']; H=C['height']; B=C['body']; sc=bpy.context.scene; arm=bpy.data.objects['rig']; M={o.name:o for o in bpy.data.objects if o.type=='MESH'}
arm.animation_data.action=bpy.data.actions[NM]; arm.animation_data.action_slot=arm.animation_data.action.slots[0]
def grab():
    dg=bpy.context.evaluated_depsgraph_get(); r={}
    for n,o in M.items(): e=o.evaluated_get(dg); m=e.to_mesh(); r[n]=(np.array([v.co[:] for v in m.vertices]),[p.vertices[:] for p in m.polygons]); e.to_mesh_clear()
    return r
tree=lambda m:BVHTree.FromPolygons(m[0].tolist(),m[1])
def selfx(m,t): F=m[1]; return [(i,j) for i,j in t.overlap(t) if i<j and not set(F[i])&set(F[j])]
def vol(m): P,F=m; q=np.array(F); a,b,c,d=[P[q[:,k]] for k in range(4)]; return (np.einsum('ij,ij->i',a,np.cross(b,c))+np.einsum('ij,ij->i',a,np.cross(c,d))).sum()/6
def out(P,T): # 胴の面から外へ何 mm（−＝埋まっている）
    d=[]
    for p in P: h=T.find_nearest(p.tolist()); d.append((p-np.array(h[0]))@np.array(h[1]))
    return np.array(d)*1000
arm.data.pose_position='REST'; bpy.context.view_layer.update(); R0=grab(); arm.data.pose_position='POSE'; T0=tree(R0[B]); P0=R0[B][0]; E=np.array([x.vertices[:] for x in M[B].data.edges]); L=lambda P:np.linalg.norm(P[E[:,0]]-P[E[:,1]],axis=1); l0=L(P0); V0=vol(R0[B]); A0=np.array([np.linalg.norm(np.cross(P0[f[2]]-P0[f[0]],P0[f[3]]-P0[f[1]]))/2 for f in R0[B][1]])
J=C['joints']; sole={}; PH=I['phase']; bn=arm.pose.bones
for t in 'FH':
    for s,g in (('L',1),('R',-1)): sole[t+s]=np.flatnonzero((P0[:,2]<.006*H)&(P0[:,0]*g>0)&(np.abs(P0[:,1]-J[t+'ankle'][1]*H)<.17*H))
IN={n:[i for i in range(len(R0[n][0]))] for n in M if C['parts'].get(n)=='body' or n in ('Mouth',)}; b0={n:out(R0[n][0],T0) for n in IN}
print('RESULT 元の姿勢 胴の自己交差',len(selfx(R0[B],T0)),'胴に入る深さmm',{n:round(-out(R0[n][0],T0).min(),1) for n in M if n!=B and C['parts'][n] in ('ear','tail')}); half=[]; hx=[]; rows=[]; where=[]; sl=[]; kn={k:[] for k in 'FH'}; prev=None; st=[]; mv=[]
for f in range(1,N+2):
    if f>1: # コマとコマの間：つなぎは直線なので、ここで床に沈んだり面が交差したりしないか
        sc.frame_set(f-1,subframe=.5); m=grab(); half.append((round(min(v[0][:,2].min() for v in m.values())*1000,2),f-.5)); hx.append((len(selfx(m[B],tree(m[B]))),f-.5))
    sc.frame_set(f); m=grab(); P=m[B][0]; T=tree(m[B]); x=selfx(m[B],T); r={'f':f,'胴の自己交差':len(x)}; where+=[(f,(P0[list(m[B][1][i])].mean(0)/H).round(2).tolist()) for i,_ in x[:3]]
    for n in M:
        if n!=B and C['parts'][n] in ('ear','tail'): r[f'{n} が胴に入る深さmm']=round(max(0,-(out(m[n][0],T)).min()),1)
    for n in IN: d=out(m[n][0],T); r[f'{n} の出かた の減りmm']=round(max(0,b0[n].max()-d.max()),2)
    l=L(P)/l0; k=l0>.006*H; st.append((l[k].max(),f,(P0[E[k][l[k].argmax()]].mean(0)/H).round(2).tolist(),l[k].min(),(P0[E[k][l[k].argmin()]].mean(0)/H).round(2).tolist()))
    a=np.array([np.linalg.norm(np.cross(P[q[2]]-P[q[0]],P[q[3]]-P[q[1]]))/2 for q in m[B][1]])/A0; r['面積の最小（元=1）']=round(a.min(),2); r['面積の最大']=round(a.max(),2); r['体積（元=1）']=round(vol(m[B])/V0,3); gr=[]; air=[]
    for k,i in sole.items():
        p=((f-1)/N-PH[k])%1; z=P[i,2].min()*1000
        if p<=ST[k[0]]: gr.append(z)
        else: air.append(z)
        if prev is not None and 1/N<p<=ST[k[0]]-.02: j=i[(P[i,2]<.004*H)&(prev[i,2]<.004*H)]; sl+=[(round(np.abs((P[j]-prev[j])@np.array([[1,0],[0,1],[0,0]])-[0,STR/N]).max()*1000,2),f,k)] if len(j) else []
        u,w=[(bn[f'{q}_{k[0]}.{k[1]}'].tail-bn[f'{q}_{k[0]}.{k[1]}'].head).normalized() for q in ('upper','lower')]; kn[k[0]].append(math.degrees(math.atan2(u.y*w.z-u.z*w.y,u.dot(w))))
    r['着いている足の床からの高さmm 低']=round(min(gr,default=0),2); r['同 高']=round(max(gr,default=0),2); r['浮いている足のいちばん低い高さmm']=round(min(air,default=0),1); r['全体の最低点mm']=round(min(v[0][:,2].min() for v in m.values())*1000,2); r['着いている足の数']=len(gr); rows.append(r)
    if prev is not None: mv.append((np.linalg.norm(P-prev,axis=1).max()*1000,f))
    else: P1=P
    prev=P
print('RESULT コマの間 最低点mm',min(half),'自己交差',max(hx)); print('RESULT つなぎ目の差 mm',round(np.abs(prev-P1).max()*1000,3),'1コマの最大の動き mm',tuple(round(v,1) for v in max(mv))); print('RESULT 接地中の足の滑り 最大 mm/コマ',max(sl)); print(f"RESULT ひじの角度（−＝後ろに曲がる） {min(kn['F']):.0f}〜{max(kn['F']):.0f}  ひざの角度（＋＝前に曲がる） {min(kn['H']):.0f}〜{max(kn['H']):.0f}")
a=max(st); b=min(st,key=lambda q:q[3]); print(f'RESULT 伸び 最大 {a[0]:.2f} 倍（{a[1]}コマ {a[2]}） 縮み 最小 {b[3]:.2f} 倍（{b[1]}コマ {b[4]}）')
for k in rows[0]:
    if k!='f': v=[r[k] for r in rows]; print('RESULT',k,'最小',min(v),'最大',max(v),'コマ',rows[int(np.argmax(v))]['f'])
if where: print('RESULT 交差の場所（コマ, 元の姿勢での位置）',where[:12])
