"""連続コマを撮る。 blender -b rig.blend --factory-startup --python film.py -- <出力先> <名前> <方位> <枚数> [中心の高さ 写す幅（全高=1）] [動きの名前]"""
import bpy,math,sys
from mathutils import Vector
A=sys.argv[sys.argv.index('--')+1:]; OUT,NM,AZ,K=A[0],A[1],float(A[2]),int(A[3]); sc=bpy.context.scene; ob=bpy.data.objects['rig']; ac=bpy.data.actions[A[6]] if len(A)>6 else ob.animation_data.action; ob.animation_data.action=ac; ob.animation_data.action_slot=ac.slots[0]; N=round(ac.frame_range[1])-1; H=max((o.matrix_world@Vector(c)).z for o in bpy.data.objects if o.type=='MESH' for c in o.bound_box)
sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'; sh.show_cavity=True; sc.view_settings.view_transform='Standard'; sc.world=sc.world or bpy.data.worlds.new('w'); sc.world.color=(.9,.9,.9); sh.background_type='WORLD'
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); cam.data.type='ORTHO'; sc.collection.objects.link(cam); sc.camera=cam; a=math.radians(AZ-90); el=math.radians(4); d=Vector((math.cos(a)*math.cos(el),math.sin(a)*math.cos(el),math.sin(el))); z,s=(float(A[4]),float(A[5])) if len(A)>5 else (.5,1.32)
cam.location=Vector((0,0,z*H))+d*8; cam.rotation_euler=d.to_track_quat('Z','Y').to_euler(); cam.data.ortho_scale=s*H; sc.render.resolution_x,sc.render.resolution_y=480,400
for i in range(K): sc.frame_set(int(1+i*N/K),subframe=(i*N/K)%1); sc.render.filepath=f'{OUT}/{NM}_{i}.png'; bpy.ops.render.render(write_still=True)
