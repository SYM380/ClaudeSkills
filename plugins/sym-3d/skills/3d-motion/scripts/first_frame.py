"""設定画の横向きの絵に余白を足し、動画の最初のコマを作る。 python first_frame.py <side.png> <出力.png> [幅:高さ=18:23] [題材の高さの割合=.84]
動画の生成ツールは、極端に細長い画像を渡すと横に引き伸ばす（MiniMax H3 は 9:21〜21:9 の外）。題材ぎりぎりの切り抜きを渡さない。
18:23 は、H3 の 480p の縦長（576×736）と同じ比率。3:4 で渡すと必ず横に 5% 伸びた。横長の題材は 4:3。
python first_frame.py check <動画> <最初の画像>   題材の「幅÷高さ」を、渡した画像と動画の 1 コマ目で比べる（違えば作り直す）"""
import sys,numpy as np; from PIL import Image
def box(i): a=np.asarray(i.convert('RGB')).astype(int); m=np.abs(a-np.median(a[:6].reshape(-1,3),0)).sum(2)>60; r=np.flatnonzero(m.sum(1)>2); c=np.flatnonzero(m.sum(0)>2); return c[0],r[0],c[-1]+1,r[-1]+1
A=sys.argv[1:]
if A[0]=='check':
    import av; f=next(av.open(A[1]).decode(video=0)).to_image(); g=lambda i:(lambda b:(b[2]-b[0])/(b[3]-b[1]))(box(i)); p,q=g(Image.open(A[2])),g(f); print(f'RESULT 幅÷高さ 画像 {p:.3f} 動画 {q:.3f} 比 {q/p:.2f}','' if abs(q/p-1)<.04 else '← 比率が変わっている'); sys.exit(int(abs(q/p-1)>=.04))
i=Image.open(A[0]).convert('RGB'); w,h=map(int,(A[2] if len(A)>2 else '18:23').split(':')); k=float(A[3]) if len(A)>3 else .84; b=box(i); m=8; c=i.crop((max(0,b[0]-m),max(0,b[1]-m),min(i.width,b[2]+m),min(i.height,b[3]+m))); H=1024; W=round(H*w/h/32)*32; s=H*k/(b[3]-b[1]); c=c.resize((round(c.width*s),round(c.height*s)),Image.LANCZOS)
o=Image.new('RGB',(W,H),tuple(int(v) for v in np.median(np.asarray(i)[:6].reshape(-1,3),0))); o.paste(c,((W-c.width)//2,round(H*(1-k)*.45)-round(m*s))); o.save(A[1]); print('RESULT',o.size,'題材',round((b[2]-b[0])*s),'x',round((b[3]-b[1])*s))
