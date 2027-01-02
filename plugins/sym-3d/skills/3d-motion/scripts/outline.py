"""2 枚の絵の輪郭を重ねて、ずれを見る。元の 3D と目標の絵（手や頭が動いていないか）、目標の絵と直した 3D（はみ出しと不足）のどちらにも使う。
python outline.py <元.png> <比べる.png> <出力.png> [box=x0,y0,x1,y1 測る範囲（0〜1）] [rows=.3,.4,.5]
出力：比べる絵の上に、元の輪郭を青い線で重ねる。元だけにある所は水色、比べる絵だけにある所は橙。rows：その高さ（絵の上から 0〜1）での、いちばん外側の幅を測る
背景は無地であること。四隅の色を背景とみなす"""
import sys,numpy as np; from PIL import Image,ImageFilter
K=dict(a.split('=',1) for a in sys.argv[4:]); N=1024; L=[Image.open(f).convert('RGB').resize((N,N),Image.LANCZOS) for f in sys.argv[1:3]]
def fig(im): a=np.array(im).astype(int); e=np.r_[a[:20].reshape(-1,3),a[:,:20].reshape(-1,3),a[:,-20:].reshape(-1,3)]; m=np.abs(a-np.median(e,axis=0)).max(2)>18; return np.array(Image.fromarray((m*255).astype('uint8')).filter(ImageFilter.MedianFilter(5)))>0
A,B=map(fig,L); x0,y0,x1,y1=[int(float(v)*N) for v in K.get('box','0,0,1,1').split(',')]; w=np.zeros((N,N),bool); w[y0:y1,x0:x1]=True; o=np.array(L[1]).astype(float)
for m,c in((A&~B,(90,200,230)),(B&~A,(245,150,40))): o[m&w]=o[m&w]*.45+np.array(c)*.55
e=np.array(Image.fromarray((A*255).astype('uint8')).filter(ImageFilter.MaxFilter(5)))>0; o[e&~A]=(30,70,200); Image.fromarray(o.astype('uint8')).save(sys.argv[3]); u=(A|B)&w
print(f'RESULT 重なり {((A&B)&w).sum()/max(1,u.sum())*100:.1f}%  元だけ {(A&~B&w).sum()/max(1,(A&w).sum())*100:.1f}%  比べる絵だけ {(B&~A&w).sum()/max(1,(A&w).sum())*100:.1f}%')
for r in [float(v) for v in K.get('rows','').split(',') if v]:
    g=[np.flatnonzero((m&w)[int(r*N)]) for m in(A,B)]; d=[(int(q.max()-q.min()) if len(q) else 0) for q in g]; print(f'RESULT 高さ {r:.2f} の幅  元 {d[0]}  比べる絵 {d[1]}  差 {(d[1]-d[0])/max(1,d[0])*100:+.0f}%')
