"""関節を、絵を見て打つための台紙。正面（x・z）と真横（y・z）を、全高=1 の目盛り付きで並べる。
blender -b <造形.blend か rig.blend> --factory-startup --python joints_sheet.py -- <出力.png> [joints=設定.json] [x0,x1,z0,z1 の切り抜き zoom=-.3,.3,.45,1]
joints を渡すと、書いた関節を重ねる（打ったあとの確かめ）。rig.blend なら、入っている骨を重ねる"""
import sys,bpy,json,math,os,tempfile; from mathutils import Vector
A=sys.argv[sys.argv.index('--')+1:]; out=A[0]; K=dict(a.split('=',1) for a in A[1:]); s=bpy.context.scene
for x in list(s.objects):
    if x.type in('CAMERA','LIGHT'): bpy.data.objects.remove(x)
M=[o for o in s.objects if o.type=='MESH' and not o.hide_render]; arm=next((o for o in s.objects if o.type=='ARMATURE'),None)
if arm: arm.animation_data_clear(); arm.data.pose_position='REST'
H=max((o.matrix_world@Vector(v)).z for o in M for v in o.bound_box); x0,x1,z0,z1=map(float,K.get('zoom','-.32,.32,0,1.02').split(',')); PX=int(K.get('px','1300')); k=PX/(z1-z0); W=round((x1-x0)*k)
s.render.engine='CYCLES'; s.cycles.samples=8; s.cycles.max_bounces=1; s.cycles.use_denoising=False; s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=W,PX,100; s.view_settings.view_transform='Standard'
w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; n=w.node_tree.nodes['Background']; n.inputs[0].default_value=(1,1,1,1); n.inputs[1].default_value=.7
l=bpy.data.objects.new('l',bpy.data.lights.new('l','SUN')); l.data.energy=1.8; l.rotation_euler=(.8,.3,.4); s.collection.objects.link(l); c=bpy.data.objects.new('c',bpy.data.cameras.new('c')); s.collection.objects.link(c); s.camera=c; c.data.type='ORTHO'; c.data.ortho_scale=max(x1-x0,z1-z0)*H
from PIL import Image,ImageDraw,ImageFont
J=json.load(open(K['joints'],encoding='utf8'))['joints'] if 'joints' in K else None; CH=['hips spine chest neck head top','neck shoulder elbow wrist hand','hips hip knee ankle ball toe']; ims=[]; f=ImageFont.load_default(20)
for side in(0,1):
    r=math.pi/2*side; q=Vector((math.sin(r),-math.cos(r),0)); u=Vector((math.cos(r),math.sin(r),0)); cx=(x0+x1)/2*H; c.location=u*cx+q*H*4+Vector((0,0,(z0+z1)/2*H)); c.rotation_euler=q.to_track_quat('Z','Y').to_euler(); p=os.path.join(tempfile.gettempdir(),f'js{os.getpid()}.png'); s.render.filepath=p; bpy.ops.render.render(write_still=True)
    im=Image.open(p).convert('RGB'); im=Image.blend(im,Image.new('RGB',im.size,'white'),.35); D=ImageDraw.Draw(im); X=lambda v:(v-x0)*k; Z=lambda v:(z1-v)*k; st=.05 if z1-z0>.6 else .02
    for i in range(math.ceil(x0/st),int(x1/st)+1): D.line([X(i*st),0,X(i*st),PX],fill=(0,0,0) if i==0 else (150,150,150)); D.text((X(i*st)+2,2),f'{i*st:.2f}',fill=(0,0,160),font=f)
    for i in range(math.ceil(z0/st),int(z1/st)+1): D.line([0,Z(i*st),W,Z(i*st)],fill=(150,150,150)); D.text((2,Z(i*st)),f'{i*st:.2f}',fill=(160,0,0),font=f)
    g=lambda v:(X(v[1] if side else v[0]),Z(v[2]))
    seg=[[J[n] for n in q.split() if n in J] for q in CH] if J else [[b.head_local/H,b.tail_local/H] for b in arm.data.bones if '_h.' not in b.name and b.name!='root'] if arm else []
    for q in seg:
        D.line([g(v) for v in q],fill=(20,60,220),width=4)
        for v in q: a=g(v); D.ellipse([a[0]-6,a[1]-6,a[0]+6,a[1]+6],fill=(230,0,90))
    ims.append(im)
O=Image.new('RGB',(W*2+20,PX),'black'); [O.paste(im,(i*(W+20),0)) for i,im in enumerate(ims)]; O.save(out); print('RESULT',out,'左：正面（x・z）、右：真横（前が左、y・z）')
