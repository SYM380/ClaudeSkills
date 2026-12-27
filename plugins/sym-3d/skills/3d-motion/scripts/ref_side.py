"""二足の参考動画の最初のコマの元。造形を真横（正面が画面の左）から撮り、奥の脚を濃く塗り、両脚を少し前後へ開いて、左右を見分けられるようにする。
blender -b <造形.blend> --factory-startup --python ref_side.py -- <出力.png> <脚と靴の部品名,…> <脚の付け根の高さ（全高=1）>   続けて first_frame.py で余白を付ける（四つ足は quad/ref_still.py）"""
import bpy,sys; from mathutils import Vector
A=sys.argv[sys.argv.index('--')+1:]; k=float(A[2]); sc=bpy.context.scene; ms=[o for o in bpy.data.objects if o.type=='MESH']; H=max((o.matrix_world@Vector(c)).z for o in ms for c in o.bound_box)
for o in [bpy.data.objects[n] for n in A[1].split(',')]:
    if o.data.users>1: o.data=o.data.copy()
    n=len(o.data.materials); dk=[]
    for m in list(o.data.materials): d=m.copy(); c=m.diffuse_color; d.diffuse_color=(c[0]*.35,c[1]*.35,c[2]*.35,1); o.data.materials.append(d)
    M=o.matrix_world; I=M.inverted()
    for p in o.data.polygons:
        q=M@p.center
        if q.x<0 and q.z<k*H: p.material_index+=n
    for v in o.data.vertices:
        w=M@v.co; t=max(0,min(1,(k*H-w.z)/(k*H))); w.y+=.10*H*t*(-1 if w.x>0 else 1)*min(1,abs(w.x)/(.03*H)); v.co=I@w
sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.studio_light='paint.sl'; sh.color_type='MATERIAL'; sc.view_settings.view_transform='Standard'; sc.world=bpy.data.worlds.new('w'); sc.world.color=(.80,.80,.80); sh.background_type='WORLD'; sc.render.resolution_x=1100; sc.render.resolution_y=1400
for o in ms: [setattr(q,'levels',max(1,q.levels)) for q in o.modifiers if q.type=='SUBSURF']
W=max(abs((o.matrix_world@Vector(c)).y) for o in ms for c in o.bound_box); cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); cam.data.type='ORTHO'; cam.data.ortho_scale=max(1.15*H,2.6*W*14/11); cam.location=(5*H,0,.5*H); cam.data.clip_end=50*H; cam.rotation_euler=Vector((1,0,0)).to_track_quat('Z','Y').to_euler(); sc.collection.objects.link(cam); sc.camera=cam; sc.render.filepath=A[0]; bpy.ops.render.render(write_still=True)
