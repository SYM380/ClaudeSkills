"""連続コマを撮る。 blender -b rig.blend --factory-startup --python film.py -- <出力先> <名前> <方位> <枚数> [中心の高さ 写す幅（全高=1）] [at=x,y（中心から外れた所へ寄る）]"""
import bpy,math,sys
from mathutils import Vector
A=sys.argv[sys.argv.index('--')+1:]; AT=[float(v) for v in next((a[3:] for a in A if a[:3]=='at='),'0,0').split(',')]; A=[a for a in A if a[:3]!='at=']; OUT,NM,AZ,K=A[0],A[1],float(A[2]),int(A[3]); sc=bpy.context.scene; N=sc.frame_end; H=max((o.matrix_world@Vector(c)).z for o in bpy.data.objects if o.type=='MESH' for c in o.bound_box)
sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'; sh.show_cavity=True; sc.view_settings.view_transform='Standard'; sc.world=sc.world or bpy.data.worlds.new('w'); sc.world.color=(.9,.9,.9); sh.background_type='WORLD'
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); cam.data.type='ORTHO'; sc.collection.objects.link(cam); sc.camera=cam; a=math.radians(AZ-90); el=math.radians(4); d=Vector((math.cos(a)*math.cos(el),math.sin(a)*math.cos(el),math.sin(el))); z,s=(float(A[4]),float(A[5])) if len(A)>5 else (.5,1.08)
cam.location=Vector((AT[0]*H,AT[1]*H,z*H))+d*8; cam.rotation_euler=d.to_track_quat('Z','Y').to_euler(); cam.data.ortho_scale=s*H; sc.render.resolution_x,sc.render.resolution_y=340,560
for i in range(K): sc.frame_set(1+round(i*N/K)); sc.render.filepath=f'{OUT}/{NM}_{i}.png'; bpy.ops.render.render(write_still=True)
