"""保存した .blend の全部品を検査する（寸法から組んだ物、1 つに集めた物に使う）。 blender -b <造形.blend> --factory-startup --python check_parts.py
部品ごとの三角形の数、自分との交差、開いた縁と、原点の位置を出す"""
import sys,os; sys.dont_write_bytecode=True; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from shapes import *
O={o.name:o for o in bpy.data.objects if o.type=='MESH' and not o.hide_render}; report(O)
for n,o in O.items(): print('RESULT',n,'原点',[round(v,4) for v in o.matrix_world.translation],'大きさ',[round(v,4) for v in o.dimensions])
