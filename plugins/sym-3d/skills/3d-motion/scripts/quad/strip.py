"""動画の連続コマを番号付きで並べ、1 周の長さも測る。 python -X utf8 strip.py <動画> <始めのコマ> <枚数> <出力.png> [1 行の枚数=6]
1 周は、体の輪郭と色が何コマ後に同じ絵に戻るか（足の順番に関係なく測れる。走りのように足が重なる動き用）"""
import sys,av,numpy as np; from PIL import Image,ImageDraw
V,a,n,O=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]; c=int(sys.argv[5]) if len(sys.argv)>5 else 6
F=[f.to_image().convert('RGB') for f in av.open(V).decode(video=0)]; X=np.array([np.asarray(f.resize((184,136),Image.BOX)).astype(float) for f in F]); m=len(X); X=X[15:]; D=[(np.abs(X[p:]-X[:-p]).mean(),p) for p in range(5,48)]; d=np.array([v for v,_ in D])
lo=[(round(D[i][0],2),D[i][1]) for i in range(1,len(D)-1) if d[i]<d[i-1] and d[i]<=d[i+1]]; print('RESULT',V,m,'コマ くり返しの候補（差, コマ数）',lo,'平均の差',round(d.mean(),2))
A=np.array([np.asarray(f).astype(int) for f in F]); bg=np.median(A[:,:8].reshape(-1,3),0); M=np.abs(A-bg).max(3)>24; B=np.array([(lambda r,q:(q[0],r[0],q[-1],r[-1]))(np.flatnonzero(k.sum(1)>3),np.flatnonzero(k.sum(0)>3)) for k in M]); fl=int(np.percentile(B[:,3],95)); print('RESULT 床からいちばん低い点まで（px）',(fl-B[a:a+n,3]).tolist()); w,h=F[0].size
x0,x1,y0=max(0,B[a:a+n,0].min()-8),min(w,B[a:a+n,2].max()+8),max(0,B[a:a+n,1].min()-8); W=round(1920/c); H=round(W*(fl+12-y0)/(x1-x0)); o=Image.new('RGB',(W*c,H*-(-n//c)))
for e in range(n):
    if a+e>=m: break
    t=F[a+e].crop((x0,y0,x1,fl+12)).resize((W,H)); q=ImageDraw.Draw(t); q.line([(0,H-12*W/(x1-x0)),(W,H-12*W/(x1-x0))],fill=(220,120,120)); q.text((6,6),str(a+e),fill=(255,0,0)); o.paste(t,(e%c*W,e//c*H))
o.save(O)
