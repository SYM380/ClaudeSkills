"""二足の歩き専用の全コマ検査（ほかの動きは parts_check.py）。 blender -b rig.blend --factory-startup --python check.py -- <出力先> <設定.json>
設定の check：cloth 自分との交差と伸びを見る服 / hands 手と重なってはいけない部品 / cover [[外, 内, 高さ, 高さの上限]…] 内側の部品のその高さの範囲が、外の部品から飛び出していないか / hair [髪, 服]（髪が頭に固定なら省く）
/ sink [[部品, 相手, 低い側, 高い側]…] 元の姿勢でその高さ（全高=1）にある部品の点が、相手にもぐる深さ（別の袖と胴、しっぽと胴、頭と袖など）
/ peek [[部品, 相手, 低い側, 高い側]…] 逆に、その範囲の点が相手の外へ出る量（つなぎの服の足首と靴など）。元の姿勢より増えた分を見る"""
import bpy,json,sys,math,numpy as np
from mathutils.bvhtree import BVHTree
OUT=sys.argv[sys.argv.index('--')+1]; I=json.load(open(f'{OUT}/walk.json')); Q=json.load(open(sys.argv[sys.argv.index('--')+2],encoding='utf8'))['check']; CL=Q['cloth']; N,STR=I['N'],I['STR']; sc=bpy.context.scene; arm=bpy.data.objects['rig']; M={o.name:o for o in bpy.data.objects if o.type=='MESH'}
def grab():
    dg=bpy.context.evaluated_depsgraph_get(); r={}
    for n,o in M.items(): e=o.evaluated_get(dg); m=e.to_mesh(); r[n]=(np.array([v.co[:] for v in m.vertices]),[p.vertices[:] for p in m.polygons],np.array([x.vertices[:] for x in m.edges])); e.to_mesh_clear()
    return r
arm.data.pose_position='REST'; bpy.context.view_layer.update(); R0=grab(); arm.data.pose_position='POSE'; H=max(v[0][:,2].max() for v in R0.values())
def tree(m): return BVHTree.FromPolygons(m[0].tolist(),m[1])
def selfx(m): t=tree(m); F=m[1]; return sum(1 for i,j in t.overlap(t) if i<j and not set(F[i])&set(F[j]))
def cross(a,b): return len(tree(a).overlap(tree(b)))
def inside(P,T): # 面の内側なら＋の深さ
    d=[]
    for p in P: h=T.find_nearest(p.tolist()); d.append(-(p-np.array(h[0]))@np.array(h[1]))
    return np.array(d)
def poke(m,out,inn,lo,hi=9): # 内側の点から外へ光線を出し、外の部品に当たらなければ飛び出し
    z=R0[inn][0][:,2]/H; T=tree(m[out]); P=m[inn][0][(z>lo)&(z<hi)]; c=m[out][0].mean(0); d=0
    for p in P:
        v=p-c; v[2]=0; v/=np.linalg.norm(v)
        if T.ray_cast(p.tolist(),v.tolist())[0] is None: d=max(d,T.find_nearest(p.tolist())[3] if T.ray_cast(p.tolist(),(-v).tolist())[0] else 0) # どちらにも当たらない＝裾より下に出ただけ
    return round(d*1000,1)
print('RESULT 元の姿勢 自分との交差',{n:selfx(R0[n]) for n in CL},'手と服',sum(cross(R0[f'Hand_{s}'],R0[k]) for s in 'LR' for k in Q['hands']),'飛び出しmm',{f'{c[1]}→{c[0]}':poke(R0,*c) for c in Q['cover']})
def sunk(m): return {**{f'{a}→{b} のぞきmm':round(max(0,-inside(m[a][0][(R0[a][0][:,2]/H>=lo)&(R0[a][0][:,2]/H<=hi)&(R0[a][0][:,0]*R0[b][0][:,0].mean()>=0)],tree(m[b])).min())*1000,1) for a,b,lo,hi in Q.get('peek',[])},**{f'{a}→{b} もぐりmm':round(max(0,inside(m[a][0][(R0[a][0][:,2]/H>=lo)&(R0[a][0][:,2]/H<=hi)],tree(m[b])).max())*1000,1) for a,b,lo,hi in Q.get('sink',[])}}
if Q.get('sink') or Q.get('peek'): print('RESULT 元の姿勢',sunk(R0))
rows=[]; kn=[]; st=[]; slide=[]; prev=None
for f in range(1,N+1):
    sc.frame_set(f); m=grab(); r={'f':f,**{f'{n} の自己交差':selfx(m[n]) for n in CL},'手と服の交差':sum(cross(m[f'Hand_{s}'],m[k]) for s in 'LR' for k in Q['hands']),**{f'{c[1]}→{c[0]} 飛び出しmm':poke(m,*c) for c in Q['cover']},**sunk(m),**({'髪が服にもぐるmm':round(max(0,inside(m[Q['hair'][0]][0],tree(m[Q['hair'][1]])).max())*1000,1)} if Q.get('hair') else {}),'靴と靴の交差':cross(m['Shoe_L'],m['Shoe_R'])}
    if 'Leg_L' in m: r['脚と脚の交差']=cross(m['Leg_L'],m['Leg_R'])
    r['床からの高さmm']=round(min(m[f'Shoe_{s}'][0][:,2].min() for s in 'LR')*1000,1); rows.append(r)
    for n in CL: e=m[n][2]; L=lambda P:np.linalg.norm(P[e[:,0]]-P[e[:,1]],axis=1); l=L(m[n][0])/L(R0[n][0]); st.append((n,f,l.max(),l.min()))
    for s in 'LR':
        a,b=[(arm.pose.bones[f'{k}.{s}'].tail-arm.pose.bones[f'{k}.{s}'].head).normalized() for k in ('thigh','shin')]; kn.append(math.degrees(math.atan2(a.y*b.z-a.z*b.y,a.dot(b))))
    cur={s:m[f'Shoe_{s}'][0] for s in 'LR'}
    for s in 'LR' if prev else '':
        q=((f-2)/N+(s=='R')*.5)%1 # 接地中のコマだけ
        if q+1/N>I['ST']-.01: continue
        i=np.flatnonzero((cur[s][:,2]<.002*H)&(prev[s][:,2]<.002*H))
        if len(i): slide.append((round(abs((cur[s][i,1]-prev[s][i,1]).mean()-STR/N)*1000,1),f,s))
    prev=cur
print(f'RESULT 膝の角度（＋＝前に曲がる） {min(kn):.1f}〜{max(kn):.1f}'); print('RESULT 接地中の足の滑り 最大 mm/コマ',max(slide))
for n in CL: z=[x for x in st if x[0]==n]; a=max(z,key=lambda x:x[2]); b=min(z,key=lambda x:x[3]); print(f'RESULT {n} 伸び 最大 {a[2]:.2f} 倍（{a[1]}コマ） 縮み 最小 {b[3]:.2f} 倍（{b[1]}コマ）')
if Q.get('hair'): R0H=round(max(0,inside(R0[Q['hair'][0]][0],tree(R0[Q['hair'][1]])).max())*1000,1); print('RESULT 元の姿勢で髪が服にもぐる mm',R0H)
for k in rows[0]:
    if k!='f': v=[r[k] for r in rows]; print('RESULT',k,'最小',min(v),'最大',max(v),'コマ',rows[int(np.argmax(np.abs(v)))]['f'])
