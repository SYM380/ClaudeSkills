"""服の自己交差が、体のどこで起きるか（check.py で交差が出たときに使う）（元の姿勢での位置で数える）。 blender -b rig.blend --factory-startup --python where.py -- <部品名>"""
import bpy,sys,numpy as np; from collections import Counter; from mathutils.bvhtree import BVHTree
A=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []; n=A[0]; sc=bpy.context.scene; arm=bpy.data.objects['rig']; o=bpy.data.objects[n]
def g():
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m=e.to_mesh(); r=np.array([v.co[:] for v in m.vertices]),[p.vertices[:] for p in m.polygons]; e.to_mesh_clear(); return r
arm.data.pose_position='REST'; bpy.context.view_layer.update(); R,F=g(); arm.data.pose_position='POSE'; C=np.array([R[list(f)].mean(0) for f in F])
for f in range(1,sc.frame_end+1):
    sc.frame_set(f); V,_=g(); t=BVHTree.FromPolygons(V.tolist(),F); p=[(i,j) for i,j in t.overlap(t) if i<j and not set(F[i])&set(F[j])]
    if p: print('RESULT',f,len(p),Counter((tuple(np.round(C[i]/.03).astype(int)*3),tuple(np.round(C[j]/.03).astype(int)*3)) for i,j in p).most_common(3),'cm')
