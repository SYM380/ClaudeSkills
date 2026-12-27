"""四つ足の参考動画から、足の運びを測る。 python -X utf8 gait.py <動画> <出力の頭>
前提：真横（頭が画面の左）、白い背景、奥の脚は濃い色（ref_still.py で作った最初のコマ）。
4 本それぞれの足先の前後の位置と高さをコマごとに読み、1 周の長さ・着地の順番・着いている割合・歩幅（体の高さ=1）を出す。
<頭>.png＝足の位置と高さのグラフ、<頭>_frames.png＝1 周分のコマ、<頭>.json＝数字"""
import sys,json,av,numpy as np; from PIL import Image,ImageDraw
A=sys.argv; c=av.open(A[1]); fps=float(c.streams.video[0].average_rate); F=np.array([f.to_ndarray(format='rgb24') for f in c.decode(video=0)]).astype(float); n,h,w=F.shape[:3]
bg=np.median(F[:,:12].reshape(-1,3),0); M=np.abs(F-bg).max(3)>24
r=np.flatnonzero((M[0].sum(1)>3)); top,bot=r[0],r[-1]; H=bot-top; x=np.flatnonzero(M[0].sum(0)>3); mid=(x[0]+x[-1])/2; print(f'RESULT {n} コマ {fps:.0f}fps 体の高さ {H}px 幅 {x[-1]-x[0]}px')
# 手前（明るい）と奥（濃い）は、明るさだけでは影と混ざる。最初のコマの足先の色を 2 つに分け、「青÷赤」と明るさの両方で近いほうに入れる
R=np.stack([F[...,2]/np.maximum(F[...,0],1)*400,F.sum(3)/3],3); R=np.array([[np.array(Image.fromarray(r[...,j].astype('float32')).resize((w//4,h//4),Image.BOX).resize((w,h))) for j in (0,1)] for r in R]).transpose(0,2,3,1)
s=R[:int(n*.05)+1,int(bot-.10*H):bot-3][M[:int(n*.05)+1,int(bot-.10*H):bot-3]]; k=np.array([np.percentile(s,8,axis=0),np.percentile(s,75,axis=0)])
for _ in range(40): g=np.linalg.norm(s[:,None]-k,axis=2).argmin(1); k=np.array([s[g==j].mean(0) for j in (0,1)])
k=k[k[:,1].argsort()]; print('RESULT 奥の脚（色味 明るさ）',k[0].round(),'手前',k[1].round())
near=((R-k[0])**2).sum(3)>((R-k[1])**2).sum(3); 
from PIL import ImageFilter
def opened(m,k): i=Image.fromarray((m*255).astype('uint8')); return np.asarray(i.filter(ImageFilter.MinFilter(k)).filter(ImageFilter.MaxFilter(k)))>127
kk=int(.045*H)|1; far=np.array([opened(M[i]&~near[i],kk) for i in range(n)]); near=np.array([opened(M[i]&~far[i],kk) for i in range(n)]) # 縁の細い影は、手前の脚に戻す
X=np.full((4,n),np.nan); Z=X.copy() # 手前後ろ・手前前・奥後ろ・奥前
for i in range(n):
    for j,(ne,fr) in enumerate(((1,0),(1,1),(0,0),(0,1))):
        m=(near[i] if ne else far[i]).copy(); m[:int(bot-.13*H)]=0; q=np.flatnonzero(m.sum(0)>.012*H)
        if not len(q): continue
        g=[v for v in np.split(q,np.flatnonzero(np.diff(q)>3)+1) if len(v)>.05*H] # 足先のかたまり。頭の側の端が前足、しっぽの側の端が後ろ足（前足が胴の真ん中を越えても混ざらない）
        g=[v for v in g if (v.mean()<mid if fr else v.mean()>mid)]
        if not g: continue
        v=g[0] if fr else g[-1]; y=np.flatnonzero(m[:,v[0]:v[-1]+1].sum(1)>.03*H)
        if len(y): Z[j,i]=(bot-y[-1])/H; X[j,i]=(mid-v[0])/H # つま先の位置、前が＋
N=['左後ろ(手前)','左前(手前)','右後ろ(奥)','右前(奥)']
def ok(a): i=np.arange(n); g=~np.isnan(a); return np.interp(i,i[g],a[g])
X=np.array([ok(a) for a in X]); sm=lambda a:np.convolve(np.pad(a,2,'edge'),np.ones(5)/5,'valid'); Y=np.array([sm(a) for a in X]); s0=int(n*.15)
Q=Y[:2,s0:]-Y[:2,s0:].mean(1,keepdims=True); m=Q.shape[1]; ac=[sum((q[p:]*q[:m-p]).sum()/((q[p:]**2).sum()*(q[:m-p]**2).sum())**.5 for q in Q)/2 for p in range(1,int(m*.7))]
P=[p+1 for p in range(8,len(ac)-1) if ac[p]>ac[p-1] and ac[p]>=ac[p+1] and ac[p]>.8*max(ac[8:])]; P=P[0] if P else int(np.argmax(ac[8:])+9); print(f'RESULT 1 周 {P} コマ（{P/fps:.2f} 秒） 似かた {ac[P-1]:.2f}')
out={'period':P,'fps':fps,'legs':{}}
for j,a in enumerate(Y): # 着地＝いちばん前に出たコマ、離れる＝いちばん後ろ
    pk=[i for i in range(3,n-3) if a[i]==a[max(0,i-P//3):i+P//3+1].max()]; pk=[q for e,q in enumerate(pk) if q>9 and (e==0 or q-pk[e-1]>3)]; lo=[i for i in range(3,n-3) if a[i]==a[max(0,i-P//3):i+P//3+1].min()]
    st=[min([l for l in lo if l>q],default=np.nan)-q for q in pk]; amp=np.median([a[q] for q in pk])-np.median([a[q] for q in lo]); lift=np.nanmax(Z[j,s0:])-np.nanmin(Z[j,s0:])
    print(f'RESULT {N[j]} 着地 {pk} 間隔 {np.diff(pk).tolist()} 着いている割合 {np.nanmedian(st)/P:.2f} 前後の幅 {amp:.3f} 上げる高さ {lift:.3f} 位置 {np.median(a):+.3f}'); out['legs'][N[j]]={'land':[int(v) for v in pk],'stance':float(np.nanmedian(st)/P),'reach':float(amp),'lift':float(lift)}
z=out['legs'][N[0]]['land']; 
for j in range(1,4): d=[min(((q-p)%P)/P for p in z) for q in out['legs'][N[j]]['land']] if z else []; ph=np.angle(np.mean(np.exp(2j*np.pi*np.array(d))))/2/np.pi%1 if d else np.nan; print(f'RESULT 左後ろから {N[j]} までの遅れ {ph:.2f} 周'); out['legs'][N[j]]['phase']=float(ph)
json.dump(out,open(A[2]+'.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
W,V=1400,640; g=Image.new('RGB',(W,V),'white'); d=ImageDraw.Draw(g); C=[(200,60,40),(240,150,40),(40,80,190),(60,170,200)]; lo,hi=Y.min(),Y.max()
for i in range(0,n,10): d.line([(i*W/n,0),(i*W/n,V)],fill=(230,230,230)); d.text((i*W/n+2,2),str(i),fill=(120,120,120))
for j in range(4): d.line([(i*W/n,430-(Y[j,i]-lo)/(hi-lo)*400) for i in range(n)],fill=C[j],width=3); d.line([(i*W/n,630-ok(Z[j])[i]*1200) for i in range(n)],fill=C[j],width=2)
g.save(A[2]+'.png'); s1=max(s0,int(n*.3)); K=[min(n-1,s1+round(i*P/8)) for i in range(8)]; u=.5; o=Image.new('RGB',(int(w*u)*4,int(h*u)*2))
for e,i in enumerate(K): t=Image.fromarray(F[i].astype('uint8')).resize((int(w*u),int(h*u))); ImageDraw.Draw(t).text((8,8),str(i),fill=(255,0,0)); o.paste(t,(e%4*int(w*u),e//4*int(h*u)))
o.save(A[2]+'_frames.png')
