"""輪郭の一致：設定画（front/side/back.png）と look.py の 0・2・3 枚目を、高さをそろえて重ねる。 python silhouette.py <設定画のフォルダ> <look の頭> → 一致率、縁の高さが 2% より大きくずれた所、重ね図（赤=設定画だけ、青=3D だけ）
prep.py のすぐ後に raw.blend でも測る。元の形の時点のずれは、巻き付ける前に直すほうが早い。率は「大きさと位置が外れていないか」だけに使い、似ているかは同じ所の切り抜きを並べて目で決める"""
import sys,numpy as np; from PIL import Image; from scipy import ndimage as nd
R,L=sys.argv[1:]
def mask(p,t): a=np.asarray(Image.open(p).convert('RGB')).astype(int); m=np.abs(a-np.median(a[:6].reshape(-1,3),0)).sum(2)>t; m=nd.binary_opening(m); h,n=nd.label(~m); s=np.bincount(h.ravel()); q=s<m.size*1e-4; q[0]=False; m|=q[h]; r=np.flatnonzero(m.sum(1)>1); m=m[r[0]:r[-1]+1]; c=np.flatnonzero(m.any(0)); m=m[:,c[0]:c[-1]+1]; return np.asarray(Image.fromarray((m*255).astype('uint8')).resize((round(m.shape[1]*900/m.shape[0]),900)))>127
S=[]
for n,i in (('front',0),('side',2),('back',3)):
    a,b=mask(f'{R}/{n}.png',12),mask(f'{L}_{i}.png',14); W=max(a.shape[1],b.shape[1])+80; best=(0,)
    for dx in range(-40,41,2):
        P=np.zeros((900,W),bool); Q=P.copy(); x=(W-a.shape[1])//2; y=(W-b.shape[1])//2+dx; P[:,x:x+a.shape[1]]=a; Q[:,max(y,0):max(y,0)+b.shape[1]]=b[:,:W-max(y,0)]; v=(P&Q).sum()/(P|Q).sum()
        if v>best[0]: best=(v,P,Q)
    print(f'RESULT 輪郭の一致 {n} {best[0]*100:.1f}%'); c=np.flatnonzero(best[1].any(0)&best[2].any(0)); D=[]
    for x in np.linspace(c[0],c[-1],13)[1:-1].astype(int): a_,b_=[np.flatnonzero(m[:,x-3:x+4].any(1)) for m in best[1:]]; D+=[(k,(x-c[0])/(c[-1]-c[0]),(1-u/900),(u-v)/9) for k,u,v in (('上',a_[0],b_[0]),('下',a_[-1],b_[-1])) if abs(u-v)>18]
    for k,x,h,d in sorted(D,key=lambda q:-abs(q[3]))[:4]: print(f'RESULT   左から {x*100:.0f}% の{k}の縁：設定画は高さ {h:.2f}、3D は {d:+.1f}%（全高比）')
    im=np.full((900,W,3),255,np.uint8); im[best[1]&best[2]]=(190,190,190); im[best[1]&~best[2]]=(230,60,60); im[~best[1]&best[2]]=(50,90,230); S.append(im)
Image.fromarray(np.hstack(S)).save(L+'_sil.png')
