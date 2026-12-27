"""別に生成した部品を、全身の raw.blend の同じ部品と差し替える。大きさ・位置は設定画の寸法に合わせる。
blender -b --factory-startup --python swap.py -- <設定.json> <出力の raw.blend>
{"base":全身の raw.blend, "replace":"i04", "neck":"i05", "neck_z":高さ,          差し替える部品と、位置合わせの相手（中に入る物）
 "part":部品の raw.blend, "use":"i00", "part_neck":"i01", "part_neck_z":高さ,    使う部品と、その生成での位置合わせの相手。内側は、全体側の neck の形で抜く
 "z":[下端,上端], "width":横幅, "depth":奥行き, "grow":抜く形をふくらませる量, "voxel":張り直しの細かさ}   寸法は全高=1、設定画から測る"""
import bpy,bmesh,sys,json,numpy as np; from mathutils import Matrix,Vector
A=sys.argv[sys.argv.index('--')+1:]; C=json.load(open(A[0],encoding='utf8')); D=bpy.data
def co(o): return np.array([v.co[:] for v in o.data.vertices])
def mid_y(o,z,d): q=co(o); q=q[np.abs(q[:,2]-z)<d]; return (q[:,1].min()+q[:,1].max())/2
bpy.ops.wm.open_mainfile(filepath=C['base']); by=mid_y(D.objects[C['neck']],C['neck_z'],.01); hd=D.objects[C['neck']].data; hv=[tuple(v.co) for v in hd.vertices]; hf=[p.vertices[:] for p in hd.polygons]
bpy.ops.wm.open_mainfile(filepath=C['part']); u,k=D.objects[C['use']],D.objects[C['part_neck']]; ny=mid_y(k,C['part_neck_z'],.03)
v=co(u); hi=v[:,2].max(); h,e=np.histogram(v[:,2],400); fl=[z for z in e[:-1] if np.ptp(v[np.abs(v[:,2]-z)<.004][:,0] if (np.abs(v[:,2]-z)<.004).any() else [0])>.7*np.ptp(v[:,0])]; lo=min(fl) # 下端：幅がいちばん広い所まで続く高さ（内側の突起は数えない）
w,d=np.ptp(v[:,0]),np.ptp(v[:,1]); sz=(C['z'][1]-C['z'][0])/(hi-lo); sx,sy=C['width']/w,C['depth']/d; print('RESULT 下端',round(lo,4),'倍率 横 %.4f 奥行き %.4f 高さ %.4f'%(sx,sy,sz)) # 3 つが近いほど、設定画どおりの形
cx=(v[:,0].min()+v[:,0].max())/2; M=lambda y:Matrix.Translation((0,y,C['z'][0]))@Matrix.Diagonal((sx,sy,sz,1))@Matrix.Translation((-cx,-ny,-lo))
def solid(me,vox,off=0): # すき間のない立体に張り直す
    x=D.objects.new('s',me); bpy.context.scene.collection.objects.link(x); x.data.materials.clear()
    b=bmesh.new(); b.from_mesh(x.data); bmesh.ops.holes_fill(b,edges=[q for q in b.edges if q.is_boundary],sides=0); bmesh.ops.recalc_face_normals(b,faces=b.faces); b.to_mesh(x.data); b.free()
    m=x.modifiers.new('r','REMESH'); m.mode='VOXEL'; m.voxel_size=vox
    if off: m=x.modifiers.new('d','DISPLACE'); m.strength=off; m.mid_level=0
    return bake(x)
def bake(x): g=bpy.context.evaluated_depsgraph_get(); g.update(); me=D.meshes.new_from_object(x.evaluated_get(g)); x.modifiers.clear(); x.data=me; return x
um=u.data.copy(); um.transform(M(by)); hm=D.meshes.new('h'); hm.from_pydata(hv,[],hf); a,c=solid(um,C['voxel']),solid(hm,C['voxel'],C['grow'])
def minus(o,q): m=o.modifiers.new('b','BOOLEAN'); m.operation='DIFFERENCE'; m.solver='EXACT'; m.object=q; bake(o); D.objects.remove(q)
minus(a,c); bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,C['z'][0]-.5)); q=bpy.context.object; minus(a,q) # 下端より下を水平に切る
b=bmesh.new(); b.from_mesh(a.data); L=[]; seen=set() # いちばん大きなかたまりだけ残す
for f in b.faces:
    if f in seen: continue
    st=[f]; seen.add(f); g=[]
    while st:
        x=st.pop(); g.append(x)
        for ed in x.edges:
            for y in ed.link_faces:
                if y not in seen: seen.add(y); st.append(y)
    L.append(g)
L.sort(key=len); bmesh.ops.delete(b,geom=[f for g in L[:-1] for f in g],context='FACES'); b.to_mesh(a.data); b.free()
m=a.modifiers.new('r','REMESH'); m.mode='VOXEL'; m.voxel_size=C['voxel']; m=a.modifiers.new('s','SMOOTH'); m.factor=.5; m.iterations=C.get('smooth',3); bake(a); P=co(a); F=[p.vertices[:] for p in a.data.polygons]
bpy.ops.wm.open_mainfile(filepath=C['base']); me=D.meshes.new('n'); me.from_pydata([tuple(p) for p in P],[],F); o=D.objects[C['replace']]; [me.materials.append(x) for x in o.data.materials]; old=co(o); o.data=me; [setattr(p,'use_smooth',True) for p in me.polygons]
for n,q in (('前',old),('新',P)): print('RESULT',n,*(f'{x} {i:.4f}〜{j:.4f}' for x,i,j in zip('xyz',q.min(0),q.max(0))),'面',len(F) if n=='新' else '')
bpy.ops.wm.save_as_mainfile(filepath=A[1])
