"""ビューアを試すための見本を作る（形の手本ではない）。 blender -b --factory-startup --python sample.py -- <出力フォルダ>
arm.glb：骨と動き 2 つ。box.glb：骨のない部品の開閉。どちらも、部品の一覧・色・ワイヤーフレーム・再生を確かめるためのもの"""
import bpy,sys,math
OUT=sys.argv[sys.argv.index('--')+1]; D=bpy.data; R=math.radians
def start(): bpy.ops.wm.read_homefile(use_empty=True,use_factory_startup=True); bpy.context.scene.render.fps=24
def mat(n,c):
    m=D.materials.new(n); m.use_nodes=True; b=next(x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=.6; return m
def done(n,m,w=.03):
    o=bpy.context.object; o.name=o.data.name=n; bpy.ops.object.transform_apply(location=False,rotation=True,scale=True); o.data.materials.append(m); b=o.modifiers.new('b','BEVEL'); b.width=w; b.segments=2; bpy.ops.object.modifier_apply(modifier='b'); bpy.ops.object.shade_auto_smooth(); [bpy.ops.object.modifier_apply(modifier=q.name) for q in list(o.modifiers)]; return o
def box(n,p,s,m): bpy.ops.mesh.primitive_cube_add(size=1,location=p,scale=s); return done(n,m)
def cyl(n,p,r,h,m,rot=(0,0,0),r2=None): bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=r,radius2=r if r2 is None else r2,depth=h,location=p,rotation=rot); return done(n,m,.015)
def out(n): bpy.ops.export_scene.gltf(filepath=f'{OUT}/{n}.glb',export_format='GLB',export_animation_mode='NLA_TRACKS',export_anim_slide_to_zero=True)
def key(o,path,rows,i=-1):
    for f,v in rows: setattr(o,path,v) if i<0 else getattr(o,path).__setitem__(i,v); o.keyframe_insert(path,index=i,frame=f)
def strip(o,name,end): a=o.animation_data.action; a.name=name; t=o.animation_data.nla_tracks.new(); t.name=name; t.strips.new(name,0,a); o.animation_data.action=None
start(); c1,c2,c3=mat('Blue',(.10,.28,.62)),mat('Yellow',(.95,.62,.10)),mat('Gray',(.55,.57,.60))
P=[(cyl('Base',(0,0,.06),.32,.12,c3),'base'),(box('Lower',(0,0,.44),(.12,.12,.6),c1),'lower'),(cyl('Joint',(0,0,.76),.1,.2,c3,(0,R(90),0)),'lower'),(box('Upper',(0,0,1.05),(.1,.1,.48),c1),'upper'),(cyl('Shade',(0,-.1,1.36),.24,.26,c2,(R(-60),0,0),.09),'head')]
a=D.armatures.new('Rig'); rig=D.objects.new('Rig',a); bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active=rig; bpy.ops.object.mode_set(mode='EDIT'); last=None
for n,z0,z1 in (('base',0,.14),('lower',.14,.76),('upper',.76,1.3),('head',1.3,1.5)): b=a.edit_bones.new(n); b.head,b.tail=(0,0,z0),(0,0,z1); b.parent=last; last=b
bpy.ops.object.mode_set(mode='OBJECT')
for o,b in P: o.vertex_groups.new(name=b).add(range(len(o.data.vertices)),1,'REPLACE'); o.parent=rig; o.modifiers.new('a','ARMATURE').object=rig
B=rig.pose.bones
for b in B: b.rotation_mode='XYZ'
def clip(name,end,moves):
    for bone,ax,rows in moves: key(B[bone],'rotation_euler',[(f,R(v)) for f,v in rows],ax)
    strip(rig,name,end)
    for b in B: b.rotation_euler=(0,0,0)
clip('Nod',48,[('lower',0,[(0,0),(24,18),(48,0)]),('upper',0,[(0,0),(24,-40),(48,0)]),('head',0,[(0,0),(12,14),(24,0),(36,-14),(48,0)])])
clip('Turn',72,[('base',1,[(0,0),(18,45),(54,-45),(72,0)]),('head',0,[(0,0),(36,16),(72,0)])]); out('arm')
start(); c1,c2,c3=mat('Green',(.12,.42,.32)),mat('Cream',(.90,.82,.66)),mat('Metal',(.55,.57,.60))
for n,p,s,m in (('Bottom',(0,0,.03),(.9,.6,.06),c1),('Front',(0,-.27,.27),(.9,.06,.42),c1),('Back',(0,.27,.27),(.9,.06,.42),c1),('Left',(.42,0,.27),(.06,.48,.42),c1),('Right',(-.42,0,.27),(.06,.48,.42),c1)): box(n,p,s,m)
bpy.ops.object.select_all(action='SELECT'); bpy.context.view_layer.objects.active=D.objects['Bottom']; bpy.ops.object.join(); D.objects['Bottom'].name='Body'
cyl('Ball',(0,0,.22),.16,.32,c2); lid=box('Lid',(0,0,.52),(.94,.64,.07),c2); bpy.context.scene.cursor.location=(0,.32,.485); bpy.ops.object.origin_set(type='ORIGIN_CURSOR'); knob=cyl('Knob',(0,-.34,.52),.05,.06,c3,(R(90),0,0)); knob.parent=lid; knob.matrix_parent_inverse=lid.matrix_world.inverted()
key(lid,'rotation_euler',[(0,0),(24,R(-100)),(48,R(-100)),(72,0)],0); strip(lid,'Open',72); D.objects['Ball'].name='Roll'; out('box')
