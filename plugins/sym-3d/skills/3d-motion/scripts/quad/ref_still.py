"""参考動画の最初のコマの元：真横（頭が画面の左）から撮り、奥の脚だけ濃く塗って左右を見分けられるようにする。
blender -b <造形.blend> --factory-startup --python ref_still.py -- <出力.png> <胴の部品名> <脚の付け根の高さ>（高さは全高=1）"""
import bpy,sys; from mathutils import Vector
A=sys.argv[sys.argv.index('--')+1:]; o=bpy.data.objects[A[1]]; k=float(A[2]); sc=bpy.context.scene; H=max((x.matrix_world@Vector(c)).z for x in bpy.data.objects if x.type=='MESH' for c in x.bound_box)
b=o.data.materials[0]; m=b.copy(); c=b.diffuse_color; m.diffuse_color=(c[0]*.50,c[1]*.42,c[2]*.38,1); o.data.materials.append(m)
for p in o.data.polygons:
    if p.center.x<-.02*H and p.center.z<k*H: p.material_index=len(o.data.materials)-1
ym=sum(v.co.y for v in o.data.vertices if v.co.z<.02*H)/max(1,sum(v.co.z<.02*H for v in o.data.vertices)) # 前脚と後ろ脚の境
for x in [o]+[q for q in bpy.data.objects if q.name[:3]=='Toe']: # 4 本とも見えるように、脚を少し前後へずらす（右前と左後ろを前へ）
    for v in x.data.vertices:
        t=max(0,min(1,(k*H-v.co.z)/(k*H))); v.co.y+=.085*H*t*(1 if (v.co.x>0)==(v.co.y<ym) else -1)*min(1,abs(v.co.x)/(.04*H))
sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.studio_light='paint.sl'; sh.color_type='MATERIAL'; sc.view_settings.view_transform='Standard'; sc.view_settings.exposure=.35; sc.world=bpy.data.worlds.new('w'); sc.world.color=(.80,.80,.80); sh.background_type='WORLD'; sc.render.resolution_x=1400; sc.render.resolution_y=1200
for x in bpy.data.objects: [setattr(q,'levels',max(1,q.levels)) for q in x.modifiers if q.type=='SUBSURF']
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); cam.data.type='ORTHO'; cam.data.ortho_scale=1.35*H; cam.location=(5,0,.5*H); cam.rotation_euler=Vector((1,0,0)).to_track_quat('Z','Y').to_euler(); sc.collection.objects.link(cam); sc.camera=cam; sc.render.filepath=A[0]; bpy.ops.render.render(write_still=True)
