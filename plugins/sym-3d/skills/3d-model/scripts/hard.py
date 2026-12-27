"""平面・円・くり返しの多い形を、寸法から組む部品。単位 mm、X=正面から見て右、Y=奥（正面は −Y）、Z=上。使うときは from hard import *
start(色の表) で空の場面と材質を作る → solid（同じ点数の輪をつなぐ塊）turn（回転体）slab（縁を落とした板）→ cut（くり抜き）→ bevel（面取り）→ join（部品にまとめる。原点は動かす部品の回転軸に置く）
fr(方位,距離,高さ,傾き) は、外を向いた面の座標（u=右、v=上、h=外）を返す。輪は oct_（角を落とした四角）rnd（角丸）off（内側へ縮める）で作る。寸法はすべて題材から決めて渡す
順番の注意：くり抜きのあと面取り。面取りで三角形が増えなかったら、短い辺が残って面取りが消えている"""
import bpy,bmesh,math,numpy as np; from mathutils import Vector
rad=math.radians; M={}; SC=None
lin=lambda c:tuple((v/255/12.92 if v<=10 else ((v/255+.055)/1.055)**2.4) for v in c)
def start(MAT): # MAT={名前:((R,G,B),ざらつき,金属)}
    global SC
    bpy.ops.wm.read_homefile(use_empty=True,use_factory_startup=True); SC=bpy.context.scene # read_factory_settings は使わない（利用者の拡張機能を消す）
    for n,(c,r,m) in MAT.items(): a=M[n]=bpy.data.materials.new(n); a.use_nodes=True; a.diffuse_color=(*lin(c),1); b=a.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*lin(c),1); b.inputs['Roughness'].default_value=r; b.inputs['Metallic'].default_value=m
def save(name,out): # mm → m にして .blend と .glb
    import os
    for o in SC.objects:
        if o.type=='MESH': o.data.transform(__import__('mathutils').Matrix.Scale(.001,4)); o.location*=.001
    os.makedirs(out,exist_ok=True); bpy.ops.export_scene.gltf(filepath=f'{out}/{name}.glb',export_format='GLB',export_apply=True); bpy.ops.wm.save_as_mainfile(filepath=f'{out}/{name}.blend')
def solid(L,mat,name='p',cap=(True,True),closed=True,flip=False): # 同じ点数の輪をつないだ塊
    n=len(L[0]); v=[tuple(p) for l in L for p in l]; f=[]
    for i in range(len(L)-1):
        for j in range(n if closed else n-1): k=(j+1)%n; f.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
    if cap[0]: f.append(tuple(range(n))[::-1])
    if cap[1]: f.append(tuple((len(L)-1)*n+j for j in range(n)))
    me=bpy.data.meshes.new(name); me.from_pydata(v,[],f); me.materials.append(M[mat]); b=bmesh.new(); b.from_mesh(me); bmesh.ops.remove_doubles(b,verts=b.verts,dist=1e-5); bmesh.ops.recalc_face_normals(b,faces=b.faces); flip and bmesh.ops.reverse_faces(b,faces=b.faces); b.to_mesh(me); b.free(); o=bpy.data.objects.new(name,me); SC.collection.objects.link(o); return o
def bake(o): # 付けた加工を確定する
    bpy.context.view_layer.update(); me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data=me; return o
def cut(o,*C): # くり抜く。切り口には、くり抜く側の材質が付く
    for c in C: m=o.modifiers.new('c','BOOLEAN'); m.operation='DIFFERENCE'; m.object=c; m.solver='EXACT'; m.material_mode='TRANSFER'; bake(o); bpy.data.objects.remove(c)
    b=bmesh.new(); b.from_mesh(o.data); bmesh.ops.dissolve_degenerate(b,edges=b.edges,dist=.12); bmesh.ops.dissolve_limit(b,angle_limit=rad(.5),verts=b.verts,edges=b.edges,delimit={'MATERIAL'}); b.to_mesh(o.data); b.free(); return o
def bevel(o,w=.35,ang=28,seg=1): m=o.modifiers.new('b','BEVEL'); m.width=w; m.segments=seg; m.limit_method='ANGLE'; m.angle_limit=rad(ang); m.use_clamp_overlap=True; m.miter_outer='MITER_ARC'; return bake(o)
def join(name,O,origin=(0,0,0)):
    ms=[]; b=bmesh.new()
    for o in O:
        ix=[]
        for m in o.data.materials:
            if m not in ms: ms.append(m)
            ix.append(ms.index(m))
        k=len(b.faces); b.from_mesh(o.data); b.faces.ensure_lookup_table()
        for f in b.faces[k:]: f.material_index=ix[f.material_index] if ix else 0
        bpy.data.objects.remove(o)
    me=bpy.data.meshes.new(name); O=Vector(origin); bmesh.ops.translate(b,verts=b.verts,vec=-O); b.to_mesh(me); b.free(); [me.materials.append(m) for m in ms]; o=bpy.data.objects.new(name,me); o.location=O; SC.collection.objects.link(o); return o
def fr(az,d,z=0,tilt=0): # 外を向いた面の座標。az=0 が正面、90 が右。u=面を見て右、v=上、h=外
    a=rad(az); n=Vector((math.sin(a),-math.cos(a),0)); t=Vector((math.cos(a),math.sin(a),0)); q=rad(tilt); N=n*math.cos(q)+Vector((0,0,1))*math.sin(q); U=Vector((0,0,1))*math.cos(q)-n*math.sin(q); O=n*d+Vector((0,0,z)); return lambda u,v,h:O+t*u+U*v+N*h
def oct_(w,z0,z1,c): return [(-w+c,z0),(w-c,z0),(w,z0+c),(w,z1-c),(w-c,z1),(-w+c,z1),(-w,z1-c),(-w,z0+c)] # 角を落とした四角
def rnd(w,h,r,k=3,cx=0,cy=0): return [(cx+sx*(w-r)+r*math.cos(rad(a0+90*i/k)),cy+sy*(h-r)+r*math.sin(rad(a0+90*i/k))) for sx,sy,a0 in((1,-1,-90),(1,1,0),(-1,1,90),(-1,-1,180)) for i in range(k+1)]
def off(P,d): # 輪を内側へ d
    P=[Vector(p) for p in P]; n=len(P); A=sum(P[i-1].x*P[i].y-P[i].x*P[i-1].y for i in range(n)); s=1 if A>0 else -1; o=[]
    for i in range(n):
        a=(P[i]-P[i-1]).normalized(); b=(P[(i+1)%n]-P[i]).normalized(); na,nb=Vector((-a.y,a.x))*s,Vector((-b.y,b.x))*s; m=(na+nb); o.append(tuple(P[i]+m*(d*2/m.length_squared)))
    return o
def slab(T,P,H,mat,**k): return solid([[T(*q,h) for q in off(P,i)] for i,h in H],mat,**k) # H=[(内側へのずれ, 高さ),…]
def turn(T,prof,n,mat,ph=0,cap=(True,True),**k): return solid([[T(r*math.cos(rad(ph)+2*math.pi*i/n),r*math.sin(rad(ph)+2*math.pi*i/n),h) for i in range(n)] for r,h in prof],mat,cap=cap,**k)
