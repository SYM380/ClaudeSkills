"""参考動画と 3D の横向きを、同じ瞬間どうしで比べる。 python -X utf8 compare.py <動画> <左後ろが着くコマ> <1周のコマ数> <3D の写真の頭（_0.png から 1 周を等分）> <枚数> <出力.png>
上＝動画、下＝3D。大きさは体の高さでそろえる。頭のてっぺん・背中・鼻先の動きの幅（体の高さ=1）も両方で測る"""
import sys,av,numpy as np; from PIL import Image,ImageDraw
V,z,P,T,K,O=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4],int(sys.argv[5]),sys.argv[6]; F=[f.to_image().convert('RGB') for f in av.open(V).decode(video=0)]; h0=330
def mask(i): a=np.asarray(i).astype(int); return np.abs(a-np.median(a[:8].reshape(-1,3),0)).max(2)>24
def box(m): r=np.flatnonzero(m.sum(1)>2); c=np.flatnonzero(m.sum(0)>2); return c[0],r[0],c[-1]+1,r[-1]+1
def track(I): # 頭・背中（胴の中央あたり）・鼻先・しっぽの先
    B=[box(mask(i)) for i in I]; H=np.median([b[3]-b[1] for b in B]); fl=max(b[3] for b in B); r=[]
    for i,b in zip(I,B): m=mask(i); w=I[0].width; c0=int(np.median([(q[0]+q[2])/2 for q in B])); col=lambda x:np.flatnonzero(m[:,x])[0]; r.append(((fl-b[1])/H,(fl-np.mean([col(x) for x in range(c0+int(.12*H),c0+int(.22*H))]))/H,(b[0]-c0)/H,(fl-np.flatnonzero(m[:,int(c0+.2*H):].sum(1)>2)[0])/H))
    return np.array(r),H,fl,c0
A=[F[z+i-(P if z+i>=len(F) else 0)] for i in range(P)]; B=[Image.open(f'{T}_{i}.png').convert('RGB') for i in range(K)]; W=440; o=Image.new('RGB',(W*4,(h0+20)*2*-(-min(K,8)//4)),'white')
ra,Ha,fa,ca=track(A); rb,Hb,fb,cb=track(B)
for nm,r in (('動画',ra),('3D',rb)): print('RESULT',nm,*[f'{k} 幅 {np.ptp(r[:,j]):.3f} いちばん低いのは {r[:,j].argmin()/len(r):.2f} 周' for j,k in enumerate(('頭','背中','鼻先の前後','しっぽの先'))])
for e in range(8):
    for row,(I,H,fl,c0,i) in enumerate(((A,Ha,fa,ca,round(e*P/8)%P),(B,Hb,fb,cb,round(e*K/8)%K))):
        k=h0*.9/H; t=I[i]; t=t.resize((round(t.width*k),round(t.height*k))); x,y=e%4*W,(e//4*2+row)*(h0+20); q=Image.new('RGB',(W,h0+20),'white'); q.paste(t,(round(W/2-c0*k),round(h0+8-fl*k))); d=ImageDraw.Draw(q); d.line([(0,h0+9),(W,h0+9)],fill=(200,120,120)); d.text((6,6),('ref ' if row==0 else '3D ')+f'{e/8:.3f}',fill=(255,0,0)); o.paste(q,(x,y))
o.save(O)
