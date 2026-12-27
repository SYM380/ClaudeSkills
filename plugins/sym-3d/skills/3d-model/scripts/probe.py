"""普通の写真では見えないずれを、色分けして撮る。
blender -b <造形.blend> --factory-startup --python probe.py -- <出力の頭> <見方> [方位,仰角,中心の高さ,幅 …] [part=A,B] [hide=C,D] [to=E,F | src=raw.blend] [max=.02] [at=x,y]
見方：color  そのままの色（part= や hide= で、髪の下の顔など隠れた所を見る）
      flat   影なしの色。compare.py に渡して、設定画と色の境目を比べるときに使う
      normal 面の向きを色にする。なだらかな所は色もなだらかに変わり、へこみ・こぶ・段は色の乱れになる
      gap    すき間を色にする。to= の部品、または src= の元の形までの距離。灰＝ぴったり、黄→赤＝外へ離れている、水→青＝中へもぐっている。max は色が振り切れる距離（全高=1）
高さと幅は全高=1。角度を省くと、look.py と同じ 4 方向（0 正面、1 斜め、2 真横、3 背面）。part= を省くと全部の部品"""
import bpy,sys,math,numpy as np; from mathutils import Vector; from mathutils.bvhtree import BVHTree
A=sys.argv[sys.argv.index('--')+1:]; K=dict(a.split('=',1) for a in A if '=' in a); A=[a for a in A if '=' not in a]; OUT,MODE=A[:2]; S=[tuple(map(float,a.split(','))) for a in A[2:]] or [(0,0,.5,1.3),(35,8,.5,1.4),(90,0,.5,1.3),(180,0,.5,1.3)]
sc=bpy.context.scene; D=bpy.data; L=lambda k:[n for n in K.get(k,'').split(',') if n]; dg=bpy.context.evaluated_depsgraph_get(); AL=[o for o in sc.objects if o.type=='MESH' and not o.hide_render]
for n in L('part')+L('hide')+L('to'):
    if n not in D.objects: sys.exit(f'RESULT 部品 {n} がない。ある部品：{[o.name for o in AL]}')
def real(o): m=D.meshes.new_from_object(o.evaluated_get(dg)); m.transform(o.matrix_world); return m
def tree(ms): V,F=[],[]; [(F.extend([tuple(i+len(V) for i in p.vertices) for p in m.polygons]),V.extend([tuple(v.co) for v in m.vertices])) for m in ms]; return BVHTree.FromPolygons(V,F)
if MODE not in ('color','flat','normal','gap'): sys.exit('RESULT 見方は color flat normal gap のどれか')
ALL={o.name:real(o) for o in AL}; H=max(v.co.z for m in ALL.values() for v in m.vertices); show=[n for n in ALL if (not L('part') or n in L('part')) and n not in L('hide')]
if MODE=='gap':
    if K.get('src'):
        with D.libraries.load(K['src']) as (a,b): b.objects=[n for n in a.objects if n[0]=='i']
        ms=[]
        for o in b.objects: m=o.data.copy(); m.transform(o.matrix_world); ms.append(m)
        T={n:tree(ms) for n in show[:1]}; T={n:T[show[0]] for n in show}; k=1/H
    else: T={n:tree([ALL[q] for q in (L('to') or ALL) if q!=n]) for n in show}; k=1
    mx=float(K.get('max',.02))
    for n in show:
        m=ALL[n]; d=np.zeros(len(m.vertices))
        for i,v in enumerate(m.vertices):
            p=v.co*k; c,nr,_,l=T[n].find_nearest(p); d[i]=0 if c is None else l*(1 if (p-c)@nr>=0 else -1)
        if k==1: d/=H
        t=np.clip(d/mx,-1,1)[:,None]; g=np.array([.55,.55,.55]); q=np.where(t>0,np.where(t<.5,g+(np.array([1,.8,.05])-g)*t*2,np.array([1,.8,.05])+(np.array([.8,0,0])-np.array([1,.8,.05]))*(t*2-1)),np.where(t>-.5,g+(np.array([.1,.75,1])-g)*-t*2,np.array([.1,.75,1])+(np.array([0,.05,.8])-np.array([.1,.75,1]))*(-t*2-1)))
        while m.color_attributes: m.color_attributes.remove(m.color_attributes[0])
        a=m.color_attributes.new('gap','FLOAT_COLOR','POINT'); a.data.foreach_set('color',np.c_[q,np.ones(len(q))].astype('f').ravel()); m.color_attributes.active_color=a
        i,j=d.argmax(),d.argmin(); pos=lambda i:tuple(round(x/H,2) for x in m.vertices[i].co); print(f'RESULT {n} 離れ 最大 {d[i]*100:.1f}% {pos(i)} もぐり 最大 {-min(0,d[j])*100:.1f}% {pos(j)} ずれの中央値 {np.median(np.abs(d))*100:.2f}%（全高比）')
for o in list(sc.objects): D.objects.remove(o)
for n in show: o=D.objects.new(n,ALL[n]); [setattr(p,'use_smooth',True) for p in ALL[n].polygons] if MODE in ('normal','gap') else None; sc.collection.objects.link(o)
sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sc.view_settings.view_transform='Standard'; sc.world=D.worlds.new('w'); sc.world.color=(.9,.9,.9); sh.background_type='WORLD'; sc.render.resolution_x=sc.render.resolution_y=560
if MODE=='normal': sh.light='MATCAP'; sh.studio_light='check_normal+y.exr'; sh.color_type='SINGLE'; sh.single_color=(1,1,1)
else: sh.light='FLAT' if MODE=='flat' else 'STUDIO'; sh.color_type='VERTEX' if MODE=='gap' else 'MATERIAL'; sh.show_cavity=MODE=='color'
at=[float(v) for v in K.get('at','0,0').split(',')]; cam=D.objects.new('c',D.cameras.new('c')); cam.data.type='ORTHO'; cam.data.clip_end=50*H; sc.collection.objects.link(cam); sc.camera=cam
for i,(az,el,z,s) in enumerate(S): a,e=math.radians(az-90),math.radians(el); d=Vector((math.cos(a)*math.cos(e),math.sin(a)*math.cos(e),math.sin(e))); cam.location=Vector((at[0]*H,at[1]*H,z*H))+d*5*H; cam.rotation_euler=d.to_track_quat('Z','Y').to_euler(); cam.data.ortho_scale=s*H; sc.render.filepath=f'{OUT}_{i}.png'; bpy.ops.render.render(write_still=True)
