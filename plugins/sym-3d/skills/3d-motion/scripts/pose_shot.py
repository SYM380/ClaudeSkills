"""気になる姿勢の 3D を、無地の背景で撮る（目標の絵づくりの元と、直したあとの見比べ）。同じ引数なら、いつでも同じカメラになる。
blender -b <rig.blend> --factory-startup --python pose_shot.py -- <出力の頭> pose=side:150 | pose=fwd:60 | pose=動きの名前@コマ  [view=0,35] [z=.45,1.3] [px=2048]
side／fwd：両腕を横か前へ、その角度まで。view：カメラの向き（0＝正面、90＝左手側）。z：写す高さ（全高=1）。<出力の頭>_0.png、_35.png … ができる"""
import bpy,sys,os,math; from mathutils import Vector; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import assist
A=sys.argv[sys.argv.index('--')+1:]; K=dict(a.split('=',1) for a in A[1:]); sc=bpy.context.scene; arm=next(o for o in bpy.data.objects if o.type=='ARMATURE'); MS=[o for o in bpy.data.objects if o.type=='MESH' and not o.hide_render]; KB=[o.data.shape_keys for o in MS if o.data.shape_keys]; H=max((o.matrix_world@Vector(c)).z for o in MS for c in o.bound_box); p=K.get('pose','side:150')
if '@' in p: # 動きのコマ
    n,f=p.rsplit('@',1); a=bpy.data.actions[n]
    for d,ty in [(arm,'OBJECT')]+[(k,'KEY') for k in KB]:
        s=[s for s in a.slots if s.target_id_type==ty]; s=next((x for x in s if x.name_display==d.name),s[0] if s else None); v=d.animation_data_create(); v.action=a if s else None
        if s: v.action_slot=s
    sc.frame_set(int(f))
else:
    for d in [arm,*KB]:
        if d.animation_data: d.animation_data.action=None
    ax,t=p.split(':'); assist.set_pose(arm,assist.arm_to(arm.data.bones,dict(side=(0,1,0),fwd=(1,0,0))[ax],max(1,float(t))))
for o in list(sc.objects):
    if o.type in('CAMERA','LIGHT'): bpy.data.objects.remove(o)
z0,z1=map(float,K.get('z','.45,1.3').split(',')); px=int(K.get('px','2048')); sc.render.engine='CYCLES'; sc.cycles.samples=int(K.get('samples','24')); sc.cycles.use_denoising=False; sc.render.resolution_x=sc.render.resolution_y=px; sc.render.resolution_percentage=100; sc.view_settings.view_transform='Standard'
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.85,.85,.85,1); w.node_tree.nodes['Background'].inputs[1].default_value=.75; l=bpy.data.objects.new('l',bpy.data.lights.new('l','SUN')); l.data.energy=1.6; l.data.angle=.2; l.rotation_euler=(.8,.25,.35); sc.collection.objects.link(l)
c=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera=c; c.data.type='ORTHO'; c.data.ortho_scale=(z1-z0)*H; c.data.clip_end=20*H
for v in K.get('view','0,35').split(','): r=math.radians(float(v)); q=Vector((math.sin(r),-math.cos(r),0)); c.location=q*5*H+Vector((0,0,(z0+z1)/2*H)); c.rotation_euler=q.to_track_quat('Z','Y').to_euler(); sc.render.filepath=f'{os.path.abspath(A[0])}_{v}.png'; bpy.ops.render.render(write_still=True); print('RESULT',sc.render.filepath)
