"""glb_out.py : 複数の動きを 1 つの GLB に書き出す。
Blender の ACTIONS 方式は、形の補正（シェイプキー）の動きを「いま選ばれている動き」の分しか出さない。
動きごとに同じ名前の NLA トラックを骨と形の両方へ置き、NLA_TRACKS 方式で出したうえで、抜けがないかを数える。
使い方: from glb_out import export; export('out.glb')  または  blender -b x.blend --python glb_out.py -- out.glb"""
import sys,bpy,json,struct
def normals(o): # 補正（モーフ）に、correct.py が求めた法線の差を書き足す。GLB の点は、元の位置で Blender の点と対応づける
    import numpy as np; from mathutils.kdtree import KDTree
    d=open(o,'rb').read(); n=struct.unpack('<I',d[12:16])[0]; j=json.loads(d[20:20+n]); b=bytearray(d[28+n:]); done=0
    for m in j['meshes']:
        nm=m.get('extras',{}).get('targetNames',[])
        if not any(p.get('targets') for p in m['primitives']): continue
        ob=next((x for x in bpy.data.objects if x.type=='MESH' and x.data.shape_keys and all(x.data.attributes.get('mn_'+k) for k in nm) and nm),None)
        if not ob: continue
        V=np.empty(len(ob.data.vertices)*3,np.float32); ob.data.vertices.foreach_get('co',V); V=V.reshape(-1,3); kd=KDTree(len(V)); [kd.insert(v,i) for i,v in enumerate(V)]; kd.balance(); A={}
        for k in nm: a=np.empty(len(V)*3,np.float32); ob.data.attributes['mn_'+k].data.foreach_get('vector',a); A[k]=a.reshape(-1,3)
        for p in m['primitives']:
            a=j['accessors'][p['attributes']['POSITION']]; v=j['bufferViews'][a['bufferView']]; P=np.frombuffer(bytes(b),np.float32,a['count']*3,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3); h=[kd.find((q[0],-q[2],q[1])) for q in P.tolist()]; ix=np.array([x[1] for x in h]); assert max(x[2] for x in h)<1e-4,'点が対応しない'
            for k,t in zip(nm,p['targets']):
                q=A[k][ix]; q=np.stack([q[:,0],q[:,2],-q[:,1]],1).astype('<f4'); b+=b'\0'*(-len(b)%4); j['bufferViews'].append(dict(buffer=0,byteOffset=len(b),byteLength=q.nbytes,target=34962)); b+=q.tobytes(); j['accessors'].append(dict(bufferView=len(j['bufferViews'])-1,componentType=5126,count=len(q),type='VEC3')); t['NORMAL']=len(j['accessors'])-1; done+=1
    if not done: return
    b+=b'\0'*(-len(b)%4); j['buffers'][0]['byteLength']=len(b); s=json.dumps(j,ensure_ascii=False,separators=(',',':')).encode(); s+=b' '*(-len(s)%4); open(o,'wb').write(struct.pack('<III',0x46546C67,2,28+len(s)+len(b))+struct.pack('<II',len(s),0x4E4F534A)+s+struct.pack('<II',len(b),0x004E4942)+bytes(b)); print('@ 補正の法線',done,'個')
def export(o,names=None):
    names=names or {}; H=[x for x in bpy.data.objects if x.type=='ARMATURE']+[x.data.shape_keys for x in bpy.data.objects if x.type=='MESH' and x.data.shape_keys]; acts=list(bpy.data.actions); need={}
    for h in H:
        d=h.animation_data_create(); d.action=None; [d.nla_tracks.remove(t) for t in list(d.nla_tracks)]
        for a in acts:
            ty='KEY' if h.id_type=='KEY' else 'OBJECT'; s=[q for q in a.slots if q.target_id_type==ty]; s=next((q for q in s if q.name_display==h.name),s[0] if len(s)==1 else None)
            if not s: continue
            n=names.get(a.name,a.name); t=d.nla_tracks.new(); t.name=n; st=t.strips.new(n,int(a.frame_range[0]),a); st.action_slot=s
            if ty=='KEY': need[n]=need.get(n,0)+1
    for x in [x for x in bpy.data.objects if x.type=='MESH' and not x.data.shape_keys]: # 形の補正を持つ部品があると、書き出しでは修飾が効かない。細分化は先に当てる
        bpy.context.view_layer.objects.active=x
        for m in [m.name for m in x.modifiers if m.type!='ARMATURE']: bpy.ops.object.modifier_apply(modifier=m)
    bpy.ops.export_scene.gltf(filepath=o,export_format='GLB',export_apply=False,export_morph=True,export_morph_normal=False,export_morph_animation=True,export_vertex_color='ACTIVE',export_animation_mode='NLA_TRACKS',export_anim_slide_to_zero=True,export_frame_range=False,export_force_sampling=True,export_optimize_animation_size=False)
    normals(o); d=open(o,'rb').read(); j=json.loads(d[20:20+struct.unpack('<I',d[12:16])[0]]); got={a['name']:sum(c['target']['path']=='weights' for c in a['channels']) for a in j['animations']}; bad=[n for n in need if got.get(n,0)<1]
    print('@ 書き出し',o,got,'抜けなし' if not bad else f'不合格：補正の動きが抜けた {bad}'); assert not bad,bad
if __name__=='__main__': export(sys.argv[sys.argv.index('--')+1])
