"""1 面ずつ別に作った図を、題材の高さと足元をそろえて横一列の 1 枚にする。続けて cut.py で切り分けて測る。
python -X utf8 row.py <出力.png> <front.png> <side.png> <back.png> …   高さが違って見える面（開いた状態、真上）は混ぜない"""
import sys,numpy as np; from PIL import Image
from cut import figures
out,*F=sys.argv[1:]; H=1000; G=120; C=[]
for f in F:
    i=Image.open(f).convert('RGB'); a=np.asarray(i); v=figures(a,1)[0]; b=(v['x0'],v['y0'],v['x1'],v['y1']); s=H/(b[3]-b[1]); C.append(i.crop(b).resize((max(1,round((b[2]-b[0])*s)),H),Image.LANCZOS)); bg=tuple(int(x) for x in np.median(a[:8].reshape(-1,3),0)); print('RESULT',f,'題材',b,'倍率 %.3f'%s)
o=Image.new('RGB',(sum(c.width for c in C)+G*(len(C)+1),H+2*G),bg); x=G
for c in C: o.paste(c,(x,G)); x+=c.width+G
o.save(out)
