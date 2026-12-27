"""設定画・直す前・直した後を、同じ向き・同じ大きさで 1 枚に並べ、輪郭の中のずれを色で示す。
python -X utf8 compare.py <出力.png> 名前=<設定画のフォルダ | 撮った絵の頭> 名前=… [crop=下,上[,左,右]] [tol=.01]
列は 正面・斜め・真横・背面。1 行目が見本（普通は設定画。斜めは設定画にないので空く）。絵の頭は look.py か probe.py の 4 方向。crop は写す範囲（高さは足元 0〜頭頂 1、左右は中心 0。全高=1）で、顔だけなら crop=.6,1
2 行目からは、見本とのずれの図を付ける：明るい所ほど、色の境目が tol（全高比）より大きくずれている。大きい所は場所も数字で出す
ずれの図は probe.py の flat（影なし）で撮った絵で見る。look.py の絵は光と影まで拾う。色の付いていない形（Tripo の元の形など）は、ずれの図を付けず並べるだけにする。ずれの図は探す手がかりで、直すかどうかは上の絵を見比べて決める"""
import sys,os,numpy as np; from PIL import Image,ImageDraw,ImageFont; from scipy import ndimage as nd
A=sys.argv[1:]; K=dict(a.split('=',1) for a in A[1:] if a.split('=',1)[0] in ('crop','tol')); R=[a.split('=',1) for a in A[1:] if a.split('=',1)[0] not in ('crop','tol')]; tol=float(K.get('tol',.01)); N=700; HW=round(N*.75)
c=[float(v) for v in K.get('crop','0,1').split(',')]; z0,z1=c[:2]; x0,x1=c[2:] if len(c)>2 else (-.55,.55)
COL=(('正面','front',0),('斜め',None,1),('真横','side',2),('背面','back',3)); PAD=round(.05*N)
def font(s):
    for f in ('C:/Windows/Fonts/meiryo.ttc','C:/Windows/Fonts/YuGothM.ttc','/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc','/System/Library/Fonts/Hiragino Sans GB.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'):
        if os.path.exists(f): return ImageFont.truetype(f,s)
    return ImageFont.load_default(s)
def load(src,face,i): # 題材の高さを N にそろえ、足元と左右の中心を合わせた絵と、題材の範囲
    p=f'{src}/{face}.png' if os.path.isdir(src) else f'{src}_{i}.png'
    if (os.path.isdir(src) and not face) or not os.path.exists(p): return None
    a=np.asarray(Image.open(p).convert('RGB')); m=np.abs(a.astype(int)-np.median(a[:6].reshape(-1,3),0)).sum(2)>14; m=nd.binary_opening(m); L,n=nd.label(~m); s=np.bincount(L.ravel()); q=s<m.size*1e-4; q[0]=False; m|=q[L]
    y=np.flatnonzero(m.sum(1)>1); x=np.flatnonzero(m.sum(0)>1); k=N/(y[-1]+1-y[0]); w=round((x[-1]+1-x[0])*k); f=lambda u,r:np.asarray(Image.fromarray(u[y[0]:y[-1]+1,x[0]:x[-1]+1]).resize((w,N),r))
    I=np.full((N+2*PAD,2*HW,3),238,np.uint8); M=np.zeros(I.shape[:2],bool); a,m=f(a,Image.LANCZOS),f((m*255).astype('uint8'),Image.BILINEAR)>127; g=max(0,(w-2*HW)//2); a,m=a[:,g:g+2*HW],m[:,g:g+2*HW]; o=HW-a.shape[1]//2; I[PAD:PAD+N,o:o+a.shape[1]][m]=a[m]; M[PAD:PAD+N,o:o+a.shape[1]]=m; return I,M
def slide(I,M,B): # 見本の輪郭といちばん重なる横位置へ
    b=max(range(-60,61,3),key=lambda d:(np.roll(M,d,1)&B).sum()); return np.roll(I,b,1),np.roll(M,b,1)
def diff(a,A_,b,B_): # 色を合わせてから、tol の範囲で動かしても消えない差だけを残す
    m=A_&B_; f=lambda i:np.stack([nd.gaussian_filter(i[...,k].astype(float),1.5) for k in range(3)],2); a,b=f(a),f(b); X=np.c_[b[m],np.ones(m.sum())]; W,*_=np.linalg.lstsq(X,a[m],rcond=None); b=np.clip(np.c_[b.reshape(-1,3),np.ones(b[...,0].size)]@W,0,255).reshape(b.shape); r=max(1,round(tol*N)); st=max(1,r//3); O=[(i,j) for i in range(-r,r+1,st) for j in range(-r,r+1,st) if i*i+j*j<=r*r]
    e=lambda p,q:np.min([np.abs(p-np.roll(q,o,(0,1))).max(2) for o in O],0); d=np.maximum(e(a,b),e(b,a)); d[~(A_|B_)]=0; return d
def plain(i,m): c=i[m].astype(float); c=c/(c.sum(1,keepdims=True)+30); return c.std(0).max()<.03 # 1 色だけの形
def heat(d,g): t=np.clip(d/90,0,1)[...,None]; base=np.repeat(g.mean(2,keepdims=True)*.35+30,3,2); c=np.where(t<.5,np.array([255,150,0])*t*2,np.array([255,150,0])+(np.array([255,255,160])-np.array([255,150,0]))*(t*2-1)); return np.clip(base*(1-np.minimum(1,t*1.6))+c*np.minimum(1,t*1.6),0,255).astype('uint8')
ya,yb=round(PAD+N*(1-z1)),round(PAD+N*(1-z0)); xa,xb=round(HW+x0*N),round(HW+x1*N); ya,xa=max(0,ya-(z1>=1)*PAD//2),max(0,xa); crop=lambda i:i[ya:yb+(z0<=0)*PAD//2,xa:min(xb,2*HW)]
rows=[]; ref=None
for r,(name,src) in enumerate(R):
    V=[load(src,f,i) for _,f,i in COL]; assert any(V),f'{src} に絵がない'
    if r==0: ref=V; rows.append((name,[v and v[0] for v in V])); continue
    if all(v is None or plain(*v) for v in V): rows.append((name,[None if v is None else (slide(*v,ref[k][1])[0] if ref[k] else v[0]) for k,v in enumerate(V)])); continue
    H=[]
    for k,v in enumerate(V):
        if v is None or ref[k] is None: H.append(None); continue
        V[k]=v=slide(*v,ref[k][1]); d=diff(*ref[k],*v); H.append(heat(d,v[0])); q=np.zeros_like(d); q[ya:yb,xa:xb]=d[ya:yb,xa:xb]; L,n=nd.label(nd.gaussian_filter(q,2)>45); P=sorted(((nd.sum(q,L,i),i) for i in range(1,n+1)),reverse=True)[:4]; print(f'RESULT {name} {COL[k][0]} ずれた面積 {(q>45).sum()/max(1,(ref[k][1]|v[1])[ya:yb,xa:xb].sum())*100:.1f}%',*[(lambda c:f'高さ {1-(c[0]-PAD)/N:.2f} 左右 {(c[1]-HW)/N:+.2f}')(nd.center_of_mass(L==i)) for s,i in P if (L==i).sum()>30],sep=' ／ ')
    rows+=[(name,[v and v[0] for v in V]),(name+' ずれ',H)]
use=[k for k in range(4) if any(I[k] is not None for _,I in rows)]; h,w=crop(np.zeros((N+2*PAD,2*HW))).shape; s=max(.5,min(1.6,420/h)); w,h=round(w*s),round(h*s); LW=150; o=Image.new('RGB',(LW+w*len(use),30+h*len(rows)),'white'); t=ImageDraw.Draw(o)
for j,k in enumerate(use): t.text((LW+w*j+8,4),COL[k][0],font=font(18),fill=(60,60,60))
for i,(n,I) in enumerate(rows):
    t.text((8,30+h*i+8),n,font=font(18),fill=(20,20,20))
    for j,k in enumerate(use):
        if I[k] is not None: o.paste(Image.fromarray(crop(I[k])).resize((w,h),Image.LANCZOS),(LW+w*j,30+h*i))
o.save(A[0]); print('RESULT',A[0],o.size)
