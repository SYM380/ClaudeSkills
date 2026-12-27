"""歩きの道具を使わない動きの検査（題材を問わない）。 blender -b <動きの入った .blend> --factory-startup --python parts_check.py -- [部品A:部品B …]
全コマで測る：もぐり（A の点が B の内側へ入る深さ。始めのコマより増えた分）、離れ（A と B のいちばん近い距離。増えると、隠れていた端が見える）、
部品ごとの自分との交差と伸び縮み、くり返しのつなぎ目（始めと終わりの位置と速さの差）。組を省くと、どこかのコマで触れる部品どうしを全部見る（一瞬だけ触れる速い動きは、組を書いて渡す）。長さは全高に対する %。
比べる相手は始めのコマなので、始めのコマでのもぐりも出す。見るのは、今選ばれている動き 1 つ。
もぐりは閉じた形で正しい。開いた形では目安。数字のあと、必ず動いているところを見る"""
import bpy,sys,numpy as np; from mathutils.bvhtree import BVHTree
A=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []; sc=bpy.context.scene; a,b=sc.frame_start,sc.frame_end; M=[o for o in bpy.data.objects if o.type=='MESH' and not o.hide_render]
def grab():
    dg=bpy.context.evaluated_depsgraph_get(); r={}
    for o in M: e=o.evaluated_get(dg); m=e.to_mesh(); m.transform(o.matrix_world); r[o.name]=(np.array([v.co[:] for v in m.vertices]),[p.vertices[:] for p in m.polygons],np.array([k.vertices[:] for k in m.edges])); e.to_mesh_clear()
    return r
def at(f): sc.frame_set(f); return grab()
tree=lambda m:BVHTree.FromPolygons(m[0].tolist(),m[1]); R=at(a); H=max(m[0][:,2].max() for m in R.values())-min(m[0][:,2].min() for m in R.values()); T0={n:tree(m) for n,m in R.items()}; pc=100/H
def pair(P,T): # もぐりの深さ、いちばん近い距離
    d,g=0.,9e9
    for p in P[::max(1,len(P)//3000)]:
        c,n,_,l=T.find_nearest(p.tolist())
        if c is None: continue
        g=min(g,l); d=max(d,l if (np.array(c)-p)@np.array(n)>0 else 0)
    return d,g
PR=[tuple(x.split(':')) for x in A if ':' in x]
if not PR: # 1 周から 24 コマを選び、どこかで触れる組を全部見る
    s=set()
    for f in sorted({round(x) for x in np.linspace(a,b,24)}): m=at(f); T={n:tree(x) for n,x in m.items()}; s|={(x,y) for x in m for y in m if x!=y and len(m[x][0])<=len(m[y][0]) and T[x].overlap(T[y])}
    PR=sorted(s)
S0={k:pair(R[k[0]][0],T0[k[1]]) for k in PR}; print('RESULT 見る組',PR or 'なし（触れている部品がない）','コマ',a,'〜',b)
sink={k:(0,a) for k in PR}; gap={k:(0,a) for k in PR}; cx={n:(0,a) for n in R}; st={n:[1,1] for n in R}; L=lambda m:np.linalg.norm(m[0][m[2][:,0]]-m[0][m[2][:,1]],axis=1); L0={n:np.maximum(L(m),1e-9) for n,m in R.items()}
for f in range(a,b+1):
    m=at(f); T={n:tree(x) for n,x in m.items()}
    for k in PR: d,g=pair(m[k[0]][0],T[k[1]]); sink[k]=max(sink[k],(d-S0[k][0],f)); gap[k]=max(gap[k],(g-S0[k][1],f))
    for n,x in m.items():
        q=L(x)/L0[n]; st[n]=[min(st[n][0],q.min()),max(st[n][1],q.max())]
        if q.max()-q.min()>1e-3: F=x[1]; cx[n]=max(cx[n],(sum(1 for i,j in T[n].overlap(T[n]) if i<j and not set(F[i])&set(F[j])),f)) # 変形する部品だけ
for k in PR: print(f'RESULT {k[0]}→{k[1]} 始めのもぐり {S0[k][0]*pc:.2f}% もぐりの増え {sink[k][0]*pc:.2f}%（{sink[k][1]}コマ） 離れの増え {gap[k][0]*pc:.2f}%（{gap[k][1]}コマ）')
for n in R: print(f'RESULT {n} 伸び縮み {st[n][0]:.2f}〜{st[n][1]:.2f} 倍 自分との交差 {cx[n][0]}'+(f'（{cx[n][1]}コマ）' if cx[n][0] else ''))
if b-a>2:
    p,q,r,s=at(a),at(a+1),at(b-1),at(b); far=lambda x,y:max(np.linalg.norm(x[n][0]-y[n][0],axis=1).max() for n in R)*pc
    v=max(np.linalg.norm((q[n][0]-p[n][0])-(s[n][0]-r[n][0]),axis=1).max() for n in R)*pc; print(f'RESULT つなぎ目 始めと終わりの差 {far(p,s):.2f}% 1 コマの動きの差 {v:.2f}%（いちばん動く所。くり返す動きでは、どちらもほぼ 0 にする）')
