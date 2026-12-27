"""1 つのかたまりで返ってきた部品（上下に分けたい物）を、高さで 2 つに切り分ける。
blender -b <作業>/raw.blend --factory-startup --python split_part.py -- <部品 i00> <切る高さ（全高=1）> [中心からの幅。これより外（腕など）は切らない=9]   → raw.blend を上書き。切り取った下側は <部品>b になる
切る高さは、設定画の分かれ目から測る。切り口は開いたままなので、格子を巻くときに縁の始末を決める"""
import bpy,bmesh,sys
A=sys.argv[sys.argv.index('--')+1:]; o=bpy.data.objects[A[0]]; z=float(A[1]); w=float(A[2]) if len(A)>2 else 9.; q=o.copy(); q.data=o.data.copy(); q.name=A[0]+'b'; bpy.context.scene.collection.objects.link(q)
for x,low in ((q,True),(o,False)):
    b=bmesh.new(); b.from_mesh(x.data); bmesh.ops.delete(b,geom=[f for f in b.faces if ((c:=f.calc_center_median()).z<z and abs(c.x)<w)!=low],context='FACES'); b.to_mesh(x.data); b.free(); print('RESULT',x.name,'面',len(x.data.polygons))
bpy.ops.wm.save_mainfile()
