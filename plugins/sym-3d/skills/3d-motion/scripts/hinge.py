"""部品の開閉・回転を付ける（骨は使わない）。原点を軸に少しずつ回し、ほかの部品と当たり始める角度を調べてから、開く → 止まる → 閉じる を打って GLB にする。
blender -b <造形.blend> --factory-startup --python hinge.py -- <動かす部品[,一緒に動く部品…]> <軸 x|y|z> <角度> <出力の頭> [open=秒 hold=秒 step=調べる刻み name=動きの名前]
角度は度。±で向きが変わる。360 なら同じ速さで 1 周する（くり返し用）。1 つ目の部品の原点が回転の軸に置いてあること。当たるときは、書き出さずに止まる（force=1 で書き出す）
閉じた姿勢で既に触れている部品は「もとから触れている」と出す。そこは当たりとして数えないので、絵で確かめる"""
import bpy,bmesh,sys,math,numpy as np; from mathutils import Matrix; from mathutils.bvhtree import BVHTree
A=sys.argv[sys.argv.index('--')+1:]; K=dict(a.split('=') for a in A if '=' in a); A=[a for a in A if '=' not in a]; N=A[0].split(','); ax={'x':0,'y':1,'z':2}[A[1]]; G=float(A[2]); OUT=A[3]; f=lambda k,d:float(K.get(k,d)); sc=bpy.context.scene; FPS=24; sc.render.fps=FPS
D=bpy.data.objects; top=D[N[0]]; R0=top.rotation_euler.copy(); bpy.context.view_layer.update()
for n in N[1:]: o=D[n]; m=o.matrix_world.copy(); o.parent=top; o.matrix_parent_inverse=top.matrix_world.inverted(); o.matrix_world=m
def tree(o):
    dg=bpy.context.evaluated_depsgraph_get(); e=o.evaluated_get(dg); b=bmesh.new(); b.from_mesh(e.to_mesh()); b.transform(o.matrix_world); t=BVHTree.FromBMesh(b); b.free(); e.to_mesh_clear(); return t
def pose(g): r=R0.copy(); r[ax]+=math.radians(g); top.rotation_euler=r; bpy.context.view_layer.update()
mv=[D[n] for n in N]; rest=[o for o in D if o.type=='MESH' and o not in mv and not o.hide_render]; RT={o.name:tree(o) for o in rest}
def hits(): return {(a.name,n):len(tree(a).overlap(t)) for a in mv for n,t in RT.items()}
base=hits(); print('RESULT もとから触れている',[k for k,v in base.items() if v] or 'なし'); st=f('step',3); bad=None
for g in [*np.arange(st,abs(G),st),abs(G)]:
    pose(math.copysign(g,G)); h=[k for k,v in hits().items() if v and not base[k]]
    if h: bad=(round(float(g),1),h); break
print('RESULT 当たり',f'{bad[0]} 度で {bad[1]}' if bad else f'なし（{abs(G):.0f} 度まで {st:g} 度刻み）'); pose(0)
if bad and not K.get('force'): sys.exit(0)
o_,h_=round(f('open',1)*FPS),round(f('hold',1)*FPS); keys=[(0,0),(o_,G)] if abs(G)>=360 else [(0,0),(o_,G),(o_+h_,G),(2*o_+h_,0),(2*o_+2*h_,0)]
for t,g in keys: pose(g); top.keyframe_insert('rotation_euler',frame=t)
act=top.animation_data.action; act.name=K.get('name','Open' if abs(G)<360 else 'Turn')
for l in act.layers:
    for s in l.strips:
        for b in s.channelbags:
            for c in b.fcurves:
                for p in c.keyframe_points: p.interpolation='LINEAR' if abs(G)>=360 else 'SINE'; p.easing='EASE_IN_OUT'
sc.frame_start,sc.frame_end=0,keys[-1][0]; sc.frame_set(0)
bpy.ops.export_scene.gltf(filepath=OUT+'.glb',export_format='GLB',export_apply=True,export_animation_mode='ACTIONS',export_anim_slide_to_zero=True,export_force_sampling=True); bpy.ops.wm.save_as_mainfile(filepath=OUT+'.blend'); print('RESULT 書き出し',OUT+'.glb',sc.frame_end/FPS,'秒')
