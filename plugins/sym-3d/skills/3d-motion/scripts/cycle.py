"""参考動画の 1 周の長さ・切り出す所・かかとの着地を調べる。 python cycle.py <動画> [確かめる絵.png]
1 周＝「何コマ後に同じ絵に戻るか」。かかとの着地＝左右の足がいちばん離れるコマのうち、手前の足（明るい色）が前に出ているほう（絵で確かめる）。間隔がばらつく動画は、歩く速さが途中で変わっている"""
import sys,av,numpy as np; from PIL import Image,ImageDraw
c=av.open(sys.argv[1]); fps=float(c.streams.video[0].average_rate); I=[f.to_image() for f in c.decode(video=0)]; h=208; F=np.array([np.asarray(i.convert('RGB').resize((round(i.width*h/i.height),h))) for i in I]).astype(float); n=len(F); bg=np.median(F[:,:4].reshape(-1,3),0); M=np.abs(F-bg).sum(3)>60
r=np.flatnonzero(M.any((0,2))); lo=slice(int(r[0]+(r[-1]-r[0])*.88),r[-1]+1); w=np.array([(lambda x:np.ptp(x) if len(x) else 0)(np.flatnonzero(m[lo].any(0))) for m in M]); pk=[i for i in range(2,n-2) if w[i]==w[max(0,i-6):i+7].max()]
pk=[i for j,i in enumerate(pk) if j==0 or i-pk[j-1]>4]; L=sorted((np.abs(F[a]-F[a+p]).mean(),a,p) for k,x in enumerate(pk) if x>=20 for y in pk[k+2:k+3] for p in range(y-x-1,y-x+2) for a in range(max(12,x-3),min(n-p,x+p)))
print('RESULT 足がいちばん開くコマ',pk,'間隔',np.diff(pk)); [print(f'RESULT 切り出し {a} から {p} コマ（{p/fps:.2f}秒） つなぎ目の差 {e:.2f}') for e,a,p in L[:3]]; s=L[0]; best=s[2]
if len(sys.argv)>2:
    k=[i for i in pk if s[1]-2<=i<=s[1]+best+4][:6]; W,H=I[0].width//2,I[0].height//2; o=Image.new('RGB',(W*len(k),H))
    for j,i in enumerate(k): t=I[i].resize((W,H)); ImageDraw.Draw(t).text((8,8),str(i),fill=(255,0,0)); o.paste(t,(j*W,0))
    o.save(sys.argv[2])
